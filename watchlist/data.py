"""資料抓取：Yahoo Finance chart API（公開非官方）+ 證交所/櫃買官方外資買賣超。

只用 Python 標準函式庫。抓到的原始 JSON 快取在套件的 cache/ 目錄，
抓取失敗時退回舊快取並警告；沒有快取又抓不到就明確報錯，不編造資料。

Yahoo 缺漏日備援（2026-12-24）：Yahoo 曾整批回傳某交易日 OHLCV 全空
（美股 2026-12-22），頁面資料日期因此停在前一交易日。偵測到近 60 天
有缺漏日、或最新已收盤交易日整根缺失時，改抓 CNBC chart 日線
（ts-api.cnbc.com harmony 1Y，約 500 根）只補 Yahoo 沒有的日期，
不覆蓋 Yahoo 已有資料；補不到就維持原資料並警告，頁面誠實標示舊日期。
台股上櫃（.TWO）CNBC 查不到，不補（上市與加權指數可補）。

外資買賣超改用官方來源（2026-12-23）：證交所 T86（上市）與櫃買
insti/dailyTrade（上櫃）都是「一天一請求、全市場一次回來」，不再像
FinMind 逐檔抓 120 次撞免費額度（402）。逐日快取 cache/insti_YYYYMMDD.json，
之後每天只補抓新的一天（2 個請求）；舊 FinMind 快取若還在，會自動沿用
當歷史種子、不重抓。失敗只彙總警告一次，不逐檔刷屏。
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(PKG, "cache")
HEADERS = {"User-Agent": "Mozilla/5.0 (personal watchlist; low-rate)"}


def _nth_sunday(year, month, n):
    """該月第 n 個星期日（n 從 1 起）。"""
    d = date(year, month, 1)
    # weekday(): Mon=0 ... Sun=6；到第一個星期日的天數
    first_sunday = 1 + (6 - d.weekday()) % 7
    return date(year, month, first_sunday + 7 * (n - 1))


def _utc_offset(tz_name, utc_dt):
    """固定時區偏移 fallback，不依賴 tzdata 套件（Windows 預設沒有）。

    Asia/Taipei：UTC+8（1980 年後無夏令時間）。
    America/New_York：夏令 EDT UTC-4（3 月第 2 個星期日 07:00 UTC 起，
    至 11 月第 1 個星期日 06:00 UTC 止），其餘 EST UTC-5。
    utc_dt 須為 aware UTC datetime。
    """
    if tz_name == "Asia/Taipei":
        return timedelta(hours=8)
    if tz_name == "America/New_York":
        y = utc_dt.year
        dst_start = datetime(y, 3, _nth_sunday(y, 3, 2).day, 7, tzinfo=timezone.utc)
        dst_end = datetime(y, 11, _nth_sunday(y, 11, 1).day, 6, tzinfo=timezone.utc)
        return timedelta(hours=-4) if dst_start <= utc_dt < dst_end else timedelta(hours=-5)
    return timedelta(0)


def _local_from_ts(ts, tz_name):
    """epoch 秒 -> 該時區的 naive 本地 datetime（固定偏移換算）。"""
    utc_dt = datetime.fromtimestamp(ts, tz=timezone.utc)
    return (utc_dt + _utc_offset(tz_name, utc_dt)).replace(tzinfo=None)


def _now_local(tz_name):
    utc_dt = datetime.now(timezone.utc)
    return (utc_dt + _utc_offset(tz_name, utc_dt)).replace(tzinfo=None)


def _get_json(url, retries=3):
    last = None
    for a in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001 - 記錄後重試/退回快取
            last = e
            if "429" in str(e):
                wait = 20 * (a + 1)
                print(f"  來源限流(429)，等待 {wait}s…", file=sys.stderr)
                time.sleep(wait)
            else:
                time.sleep(2 * (a + 1))
    raise RuntimeError(f"抓取失敗 {url}: {last}")


def _cache_path(name):
    return os.path.join(CACHE, name)


_CNBC_INDEX = {"^GSPC": ".SPX", "^IXIC": ".IXIC", "^SOX": ".SOX",
               "^TWII": ".TWII", "^TW50": ".FTSETW50", "^TWOII": ".TWOII"}


def _cnbc_symbol(ticker):
    """Yahoo 代號 -> CNBC 代號；CNBC 查不到的回 None（台股上櫃 .TWO）。"""
    if ticker in _CNBC_INDEX:
        return _CNBC_INDEX[ticker]
    if ticker.endswith(".TWO"):
        return None
    if ticker.endswith(".TW"):
        return ticker[:-3] + "-TW"
    return ticker.replace("-", ".")  # BRK-B -> BRK.B


def _fetch_cnbc_bars(ticker, refresh=True):
    """CNBC chart 日線（約 500 根）：回 {date: {open,high,low,close,volume}}。

    只在 Yahoo 缺漏時呼叫。原始 JSON 快取 cache/cnbc_<代號>.json，
    抓取失敗退回快取；都沒有就回空 dict（呼叫端維持 Yahoo 原資料）。
    """
    sym = _cnbc_symbol(ticker)
    if not sym:
        return {}
    os.makedirs(CACHE, exist_ok=True)
    safe = "".join(c if c.isalnum() else "_" for c in ticker)
    path = _cache_path(f"cnbc_{safe}.json")
    data = None
    if refresh:
        url = ("https://ts-api.cnbc.com/harmony/app/charts/1Y.json?symbol="
               + urllib.parse.quote(sym))
        try:
            data = _get_json(url, retries=2)
            if not ((data.get("barData") or {}).get("priceBars")):
                raise RuntimeError("CNBC 回傳空結果")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
            time.sleep(0.15)  # 尊重來源，不要轟炸
        except Exception as e:  # noqa: BLE001
            print(f"  警告：{ticker} CNBC 備援抓取失敗（{e}），"
                  f"改用舊快取或維持 Yahoo 資料", file=sys.stderr)
            data = None
    if data is None:
        if not os.path.exists(path):
            return {}
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:  # noqa: BLE001 - 壞快取就當沒有
            return {}
    bars = {}
    for b in (data.get("barData") or {}).get("priceBars") or []:
        try:
            d = date(int(b["tradeTime"][:4]), int(b["tradeTime"][4:6]),
                     int(b["tradeTime"][6:8]))
            o, h = float(b["open"]), float(b["high"])
            lo, c = float(b["low"]), float(b["close"])
            v = int(float(b.get("volume") or 0))
        except (KeyError, TypeError, ValueError):
            continue
        if d.weekday() >= 5 or c <= 0 or h < lo:
            continue  # 週末列/壞列不採用
        bars[d] = {"open": o, "high": h, "low": lo, "close": c, "volume": v}
    return bars


def fetch_yahoo(ticker, tz_name, refresh=True, years=3):
    """回傳日線 list[dict]（還原價），剔除未收盤的盤中 K 棒。"""
    os.makedirs(CACHE, exist_ok=True)
    name = f"yahoo_{ticker.replace('^', '_')}.json"
    path = _cache_path(name)
    data = None
    if refresh:
        p1 = int((datetime.now(timezone.utc) - timedelta(days=365 * years)).timestamp())
        p2 = int(datetime.now(timezone.utc).timestamp()) + 86400
        url = (f"https://query1.finance.yahoo.com/v8/finance/chart/"
               f"{urllib.parse.quote(ticker)}?period1={p1}&period2={p2}"
               f"&interval=1d&events=div,split")
        try:
            data = _get_json(url)
            if not data.get("chart", {}).get("result"):
                raise RuntimeError("Yahoo 回傳空結果")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
            time.sleep(0.15)  # 尊重來源，不要轟炸
        except Exception as e:  # noqa: BLE001
            print(f"  警告：{ticker} 更新失敗（{e}），改用舊快取", file=sys.stderr)
            data = None
    if data is None:
        if not os.path.exists(path):
            raise RuntimeError(f"{ticker} 抓不到資料且無快取，請檢查網路後重跑")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    res = data["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    adj = (res["indicators"].get("adjclose") or [{}])[0].get("adjclose") or []
    rows = []
    meta = res.get("meta") or {}
    last_ratio = 1.0
    missing_dates = []   # Yahoo 有交易日時間戳但 OHLCV 全空的日期
    raw_by_date = {}     # 未還原收盤（與 CNBC 原始價對齊校驗用）
    ratio_by_date = {}   # 還原係數 adjclose/close（補漏日換算用）
    for i, ts in enumerate(res.get("timestamp") or []):
        close = q["close"][i]
        if close is None:
            # Yahoo 偶爾最後一根 close 為空但 OHLV 與 meta 即時價齊全：
            # 用 meta.regularMarketPrice 補（同交易日才補），不編造。
            d0 = _local_from_ts(ts, tz_name).date()
            mt = meta.get("regularMarketTime")
            mp = meta.get("regularMarketPrice")
            if mp and mt and _local_from_ts(mt, tz_name).date() == d0 \
                    and q["open"][i] is not None:
                close = mp
            else:
                missing_dates.append(d0)
                continue
        ratio = (adj[i] / close) if i < len(adj) and adj[i] else last_ratio
        if i < len(adj) and adj[i]:
            last_ratio = ratio
        d = _local_from_ts(ts, tz_name).date()
        raw_by_date[d] = close
        ratio_by_date[d] = ratio
        rows.append({
            "date": d,
            "open": (q["open"][i] or close) * ratio,
            "high": (q["high"][i] or close) * ratio,
            "low": (q["low"][i] or close) * ratio,
            "close": close * ratio,
            "volume": q["volume"][i] or 0,
        })
    # 去重、排序
    rows = sorted({r["date"]: r for r in rows}.values(), key=lambda r: r["date"])
    # 剔除未收盤盤中棒：台股 13:45 前、美股美東 16:15 前，當日棒不算收盤
    close_hm = (13, 45) if tz_name == "Asia/Taipei" else (16, 15)
    now = _now_local(tz_name)

    def _completed(rs):
        if rs and rs[-1]["date"] == now.date() \
                and (now.hour, now.minute) < close_hm:
            return rs[:-1]
        return rs

    # 最新應已收盤的交易日（不判假日：假日當天會多抓一次 CNBC，
    # 查無該日 K 棒就不補、日期維持前一交易日，不會編造）
    expect = now.date() if (now.hour, now.minute) >= close_hm \
        else now.date() - timedelta(days=1)
    while expect.weekday() >= 5:
        expect -= timedelta(days=1)
    done = _completed(rows)
    recent_missing = [d for d in missing_dates
                      if expect - timedelta(days=60) <= d <= expect]
    stale = bool(done) and done[-1]["date"] < expect
    if rows and (recent_missing or stale) and _cnbc_symbol(ticker):
        bars = _fetch_cnbc_bars(ticker, refresh=refresh)
        have = {r["date"] for r in rows}
        # 對齊校驗：最近一個兩邊都有的已收盤日，CNBC 原始收盤應與
        # Yahoo 未還原收盤一致；差異大時以該日比例縮放補漏棒，
        # 避免單位/拆股口徑不同把序列接歪
        scale = 1.0
        common = [d for d in bars if d in raw_by_date and d <= expect]
        if common:
            cd = max(common)
            if bars[cd]["close"] > 0:
                ratio_c = raw_by_date[cd] / bars[cd]["close"]
                if abs(ratio_c - 1) > 0.005:
                    scale = ratio_c
        # 只補兩種日期，避免把 CNBC 的種子/假日合成棒（量=0，如上市前
        # 一天、感恩節）誤填進序列：(1) Yahoo 明確有交易日時間戳但
        # OHLCV 全空的缺漏日；(2) 最新收盤之後、應已收盤的尾端日期。
        # 個股另要求成交量 > 0；指數 CNBC 量口徑與 Yahoo 不一致，
        # 補漏棒量一律記 0，不畫出假量柱。
        is_index = ticker.startswith("^")
        want = set(recent_missing)
        if stale:
            want |= {d for d in bars
                     if done[-1]["date"] < d <= expect}
        filled = []
        for d in sorted(bars):
            if d in have or d not in want:
                continue
            if not is_index and bars[d]["volume"] <= 0:
                continue
            # 還原係數取缺漏日之後最近一根 Yahoo 的（除權息日當天
            # 係數已換新），沒有才取之前最近一根
            after = [x for x in ratio_by_date if x > d]
            before = [x for x in ratio_by_date if x < d]
            adj_ratio = (ratio_by_date[min(after)] if after else
                         ratio_by_date[max(before)] if before else 1.0)
            b = bars[d]
            k = scale * adj_ratio
            rows.append({
                "date": d,
                "open": b["open"] * k,
                "high": b["high"] * k,
                "low": b["low"] * k,
                "close": b["close"] * k,
                "volume": 0 if is_index else b["volume"],
            })
            filled.append(d)
        if filled:
            rows.sort(key=lambda r: r["date"])
            print(f"  {ticker} Yahoo 缺漏 {', '.join(str(d) for d in filled)}"
                  f"，已用 CNBC 日線補齊", file=sys.stderr)
        elif recent_missing or stale:
            print(f"  警告：{ticker} Yahoo 缺漏且 CNBC 備援補不到"
                  f"（最新收盤 {done[-1]['date'] if done else '無'}），"
                  f"頁面維持實際資料日期", file=sys.stderr)
    return _completed(rows)


def _num(v):
    """官方報表數字字串（千分位逗號）轉 int；'--'/空值視為 0。"""
    try:
        return int(str(v).replace(",", "").strip() or 0)
    except ValueError:
        return 0


def _get_json_fast(url, retries=2):
    """官方法人資料專用抓取：短逾時、少重試，失敗交給彙總警告處理。"""
    last = None
    for a in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (a + 1))
    raise RuntimeError(str(last))


def _fetch_twse_foreign(d, codes):
    """證交所 T86：某日全上市外資買賣超（股數），只留股票池代號。

    外資合計 = 外陸資買賣超（不含外資自營商）+ 外資自營商買賣超，
    與舊 FinMind Foreign_Investor + Foreign_Dealer_Self 口徑一致
    （2026-12-22 以台積電核對，兩邊數字完全相同）。
    """
    url = ("https://www.twse.com.tw/rwd/zh/fund/T86?"
           + urllib.parse.urlencode({"date": d.strftime("%Y%m%d"),
                                     "selectType": "ALLBUT0999",
                                     "response": "json"}))
    data = _get_json_fast(url)
    rows = data.get("data") or []
    if str(data.get("stat", "")).upper() != "OK" or not rows:
        raise RuntimeError(f"T86 {d} 無資料（{data.get('stat')}，可能尚未公布）")
    fields = data.get("fields") or []
    try:
        i_ex = fields.index("外陸資買賣超股數(不含外資自營商)")
        i_dealer = fields.index("外資自營商買賣超股數")
    except ValueError:
        i_ex, i_dealer = 4, 7  # 欄位改名時的已知位置 fallback
    return {r[0].strip(): _num(r[i_ex]) + _num(r[i_dealer])
            for r in rows if r and r[0].strip() in codes}


def _fetch_tpex_foreign(d, codes):
    """櫃買 insti/dailyTrade：某日全上櫃外資買賣超（股數），只留股票池代號。

    欄位為重複的「買進/賣出/買賣超」組：第 1 組外資及陸資（不含外資
    自營商，買賣超在索引 4）、第 2 組外資自營商（索引 7），合計即外資
    買賣超（索引 10 亦同；2026-12-22 以穩懋/威剛/元太核對 FinMind 完全相同）。
    """
    url = ("https://www.tpex.org.tw/www/zh-tw/insti/dailyTrade?"
           + urllib.parse.urlencode({"date": d.strftime("%Y/%m/%d"),
                                     "type": "Daily", "sect": "EW",
                                     "id": "", "response": "json"}))
    data = _get_json_fast(url)
    tables = data.get("tables") or []
    rows = (tables[0].get("data") or []) if tables else []
    if str(data.get("stat", "")).lower() != "ok" or not rows:
        raise RuntimeError(f"櫃買 dailyTrade {d} 無資料（{data.get('stat')}，可能尚未公布）")
    return {r[0].strip(): _num(r[4]) + _num(r[7])
            for r in rows if r and len(r) > 10 and r[0].strip() in codes}


def _finmind_seed(codes):
    """舊 FinMind 逐檔快取當歷史種子（只讀本機、不連網）：{date: {code: net}}。"""
    seed = {}
    for code in codes:
        path = _cache_path(f"finmind_{code}.json")
        if not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:  # noqa: BLE001 - 壞快取就當沒有
            continue
        for r in data.get("data", []):
            if r.get("name") in ("Foreign_Investor", "Foreign_Dealer_Self"):
                try:
                    d = date.fromisoformat(r["date"])
                except (KeyError, ValueError):
                    continue
                day = seed.setdefault(d, {})
                day[code] = day.get(code, 0) + (r.get("buy", 0) - r.get("sell", 0))
    return seed


def fetch_foreign_map(universe, trading_dates, refresh=True):
    """台股外資買賣超（股數）：回傳 {code: {date: net}}。

    universe：[{code, market}]（market 為 TWSE/TPEx）；trading_dates：
    需要的交易日（date 物件，建議最近約 45 個交易日，涵蓋連買/5 日累計與
    近 30 日紙上訊號的外資分數）。
    來源順序：逐日快取 cache/insti_YYYYMMDD.json → 舊 FinMind 快取種子
    （覆蓋夠完整就直接沿用並寫入逐日快取）→ 證交所/櫃買官方逐日抓
    （一天 2 個請求、全市場一次）。之後每天只補新的一天。
    失敗（額度/限流/尚未公布）不逐檔刷屏：最後彙總警告一次，
    該日改用種子/缺漏，其他日期照常。
    """
    os.makedirs(CACHE, exist_ok=True)
    codes = [u["code"] for u in universe]
    twse_codes = {u["code"] for u in universe if u.get("market") != "TPEx"}
    tpex_codes = {u["code"] for u in universe if u.get("market") == "TPEx"}
    seed = _finmind_seed(codes)
    out = {c: {} for c in codes}
    missing = []  # (date, host) 需要連網補抓
    for d in trading_dates:
        path = _cache_path(f"insti_{d.strftime('%Y%m%d')}.json")
        day = None
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    day = json.load(f).get("foreign") or {}
            except Exception:  # noqa: BLE001
                day = None
        if day is None and len(seed.get(d, {})) >= max(1, int(len(codes) * 0.9)):
            # 舊 FinMind 快取已涵蓋這天（少數停牌缺漏可接受）：沿用、不連網
            day = dict(seed[d])
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"date": str(d), "foreign": day,
                           "source": "finmind-cache-seed"}, f)
        if day is not None:
            for c, net in day.items():
                if c in out:
                    out[c][d] = net
            continue
        # 種子有部分資料先墊底，官方抓到再覆蓋
        for c, net in seed.get(d, {}).items():
            if c in out:
                out[c][d] = net
        if refresh:
            if twse_codes:
                missing.append((d, "twse"))
            if tpex_codes:
                missing.append((d, "tpex"))
    if missing:
        days = sorted({d for d, _ in missing})
        print(f"  外資資料：補抓 {len(days)} 個交易日（證交所/櫃買官方，"
              f"一天 2 個請求，之後只補新的一天）…", file=sys.stderr)
        fetched = {}   # date -> {code: net}
        failures = []  # (date, host, err)
        # 熔斷：同一來源連續失敗 3 次就停抓該來源，避免被擋時拖很久
        host_fail_streak = {"twse": 0, "tpex": 0}
        from concurrent.futures import ThreadPoolExecutor

        def _one(task):
            d, host = task
            time.sleep(0.3)  # 對官方站台客氣一點，不要轟炸
            fn = _fetch_twse_foreign if host == "twse" else _fetch_tpex_foreign
            want = twse_codes if host == "twse" else tpex_codes
            return d, host, fn(d, want)

        # 依日期新到舊抓：最新日最重要，被擋時先保住最近的資料
        tasks = sorted(missing, key=lambda t: t[0], reverse=True)
        with ThreadPoolExecutor(max_workers=3) as ex:
            futures = {ex.submit(_one, t): t for t in tasks}
            for fut, (d, host) in list(futures.items()):
                if host_fail_streak[host] >= 3:
                    fut.cancel()
                    failures.append((d, host, "來源連續失敗，已停止補抓"))
                    continue
                try:
                    _, _, got = fut.result()
                    fetched.setdefault(d, {}).update(got)
                    host_fail_streak[host] = 0
                except Exception as e:  # noqa: BLE001
                    host_fail_streak[host] += 1
                    failures.append((d, host, str(e)[:120]))
        for d, got in fetched.items():
            for c, net in got.items():
                out[c][d] = net
            # 兩邊都抓到（或該市場無股票）才寫逐日快取；缺一邊下次再補
            hosts_ok = {h for (dd, h) in missing if dd == d} - \
                       {h for (dd, h, _) in failures if dd == d}
            if hosts_ok == {h for (dd, h) in missing if dd == d}:
                day = {c: out[c][d] for c in codes if d in out[c]}
                path = _cache_path(f"insti_{d.strftime('%Y%m%d')}.json")
                with open(path, "w", encoding="utf-8") as f:
                    json.dump({"date": str(d), "foreign": day,
                               "source": "twse-t86+tpex-dailyTrade"}, f)
        if failures:
            fdates = sorted({str(d) for d, _, _ in failures})
            print(f"  警告：外資資料 {len(fdates)} 個交易日抓取失敗/尚未公布"
                  f"（{fdates[0]}～{fdates[-1]}，例：{failures[0][2]}），"
                  f"該日改用舊快取或缺漏、其餘日期照常；"
                  f"下次運行會自動再補。", file=sys.stderr)
    return out


def fetch_foreign(code, refresh=True, days=180):
    """相容舊呼叫：只讀本機舊 FinMind 快取（不再連網逐檔抓，避免 402 刷屏）。

    新程式請用 fetch_foreign_map（官方逐日全市場）。
    """
    return {d: day[code] for d, day in _finmind_seed([code]).items()
            if code in day}

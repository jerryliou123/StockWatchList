"""台股額外指數日線：台灣50、櫃買指數、台指期近月（2026-12-24 實查）。

- 台灣50／櫃買：CNBC chart 日線（.FTSETW50／.TWOII，約 485 根）當
  歷史。櫃買 OHLCV 齊全；台灣50 CNBC 開盤/最低為昨收合成值、
  量=0，收盤/最高與官方一致——頁面註明開/低為參考、量不顯示。
  CNBC 最新一根會落後（2026-12-29 15:19 重建仍停 12/28，快照 MIS
  收盤 36145.11/300.75 已正確）：CNBC 落後於最新已收盤交易日時，
  用 Yahoo chart 補最新一根（台灣50 ^TSE50、櫃買 IX0043.TWO，
  2026-12-29 實測各只回最新一根、收盤與 MIS/證交所官方一致；
  開盤=最低同為合成值，量=0）。證交所 MI_INDEX 官方端點實測可
  取得台灣50收盤但無開高低，櫃買官方日線端點未找到可用者，
  故以 Yahoo 補根為準。補不到就維持 CNBC 並在卡片標資料日期
  （index_card last_date＋頁面落後標示），不編造。
- 台指期近月：期交所每日行情 CSV（futDataDown，一般時段、每日成交量
  最大月份為主力月接續），一次區間不超過一個月，逐月快取
  cache/taifex_tx_YYYYMM.json，當月每次重抓、過去月份用快取。
  換月日漲跌以同月份前一日收盤計算，避免月份價差算成漲跌。
抓取失敗退回快取；無快取又抓不到回空 list，呼叫端跳過該卡不編造。
"""
import csv
import http.client
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

from watchlist.data import _fetch_cnbc_bars

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(PKG, "cache")
TAIPEI = timezone(timedelta(hours=8))
HEADERS = {"User-Agent": "Mozilla/5.0 (personal watchlist; low-rate)"}


def _cnbc_index_rows(ticker, refresh):
    bars = _fetch_cnbc_bars(ticker, refresh=refresh)
    rows = [{"date": d, **bars[d]} for d in sorted(bars)
            if d.weekday() < 5]
    # 剔除未收盤盤中棒（台北 13:45 前當日棒不算收盤）
    now = datetime.now(TAIPEI)
    if rows and rows[-1]["date"] == now.date() \
            and (now.hour, now.minute) < (13, 45):
        rows = rows[:-1]
    return rows


# Yahoo 最新一根補漏代碼（歷史只有最新一根、不能當歷史來源）
_YAHOO_LATEST = {"^TW50": "^TSE50", "^TWOII": "IX0043.TWO"}


def _expected_close_date(now=None):
    """最新應已收盤的交易日（台北 13:45 後為當日，否則前一工作日；
    不判假日，假日補不到該日棒就維持原日期、不編造）。"""
    now = now or datetime.now(TAIPEI)
    d = now.date() if (now.hour, now.minute) >= (13, 45) \
        else now.date() - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _yahoo_latest_bar(code, refresh):
    """Yahoo chart 日線最新已收盤一根（^TSE50／IX0043.TWO 只回一根）。
    回 row dict 或 None（抓不到/未收盤/格式壞都不編造）。"""
    sym = _YAHOO_LATEST.get(code)
    if not sym or not refresh:
        return None
    p2 = int(datetime.now(timezone.utc).timestamp()) + 86400
    p1 = p2 - 14 * 86400
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           + urllib.parse.quote(sym)
           + f"?period1={p1}&period2={p2}&interval=1d")
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/124.0 Safari/537.36"})
    with urllib.request.urlopen(req, timeout=25) as r:
        data = json.loads(r.read().decode("utf-8", "ignore"))
    res = ((data.get("chart") or {}).get("result") or [None])[0]
    if not res:
        return None
    q = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    expect = _expected_close_date()
    best = None
    for i, ts in enumerate(res.get("timestamp") or []):
        try:
            close = float(q["close"][i])
        except (KeyError, IndexError, TypeError, ValueError):
            continue
        d = datetime.fromtimestamp(ts, TAIPEI).date()
        if d.weekday() >= 5 or d > expect or close <= 0:
            continue  # 未收盤盤中棒/週末棒不採用

        def _f(k):
            try:
                v = float(q[k][i])
                return v if v > 0 else close
            except (KeyError, IndexError, TypeError, ValueError):
                return close
        high, low = _f("high"), _f("low")
        if high < low:
            high, low = low, high
        row = {"date": d, "open": _f("open"), "high": max(high, close),
               "low": min(low, close), "close": close, "volume": 0}
        if best is None or d > best["date"]:
            best = row
    return best


def _supplement_latest(rows, code, refresh):
    """CNBC 歷史落後最新已收盤日時補 Yahoo 最新一根。
    回 (rows, supplemented)。同日已有 CNBC 棒不覆蓋；補的棒與
    CNBC 尾端之間若缺多日，缺口維持（卡片標資料日期），不合成。"""
    if not rows or rows[-1]["date"] >= _expected_close_date():
        return rows, False
    try:
        bar = _yahoo_latest_bar(code, refresh)
    except Exception as e:  # noqa: BLE001
        print(f"  警告：{code} Yahoo 最新一根補漏失敗（{e}），"
              f"維持 CNBC 資料至 {rows[-1]['date']}", file=sys.stderr)
        return rows, False
    if bar and bar["date"] > rows[-1]["date"]:
        print(f"  {code} CNBC 日線停在 {rows[-1]['date']}，"
              f"已用 Yahoo 補最新一根 {bar['date']} 收盤 {bar['close']:.2f}",
              file=sys.stderr)
        return rows + [bar], True
    print(f"  警告：{code} 日線落後（至 {rows[-1]['date']}）且 Yahoo "
          f"補不到最新一根，頁面標資料日期", file=sys.stderr)
    return rows, False


def _taifex_month(year, month, refresh):
    """某月台指期每日行情（一般時段）：回 list[dict] 原始列（主力月未挑）。"""
    name = f"taifex_tx_{year}{month:02d}.json"
    path = os.path.join(CACHE, name)
    today = datetime.now(TAIPEI).date()
    is_current = (year, month) == (today.year, today.month)
    if os.path.exists(path) and (not refresh or not is_current):
        try:
            with open(path, encoding="utf-8") as f:
                cached = json.load(f)
            if cached:
                end0 = date(year + (month == 12), month % 12 + 1, 1) \
                    - timedelta(days=1)
                if max(r["date"] for r in cached) >= str(
                        end0 - timedelta(days=5)):
                    return cached
                # 截斷的舊快取：有連網就重抓，沒連網先用它墊底
                if not refresh:
                    return cached
        except Exception:  # noqa: BLE001
            pass
    if not refresh:
        return []
    start = date(year, month, 1)
    end = min(today, date(year + (month == 12), month % 12 + 1, 1)
              - timedelta(days=1))
    if end < start:
        return []
    payload = urllib.parse.urlencode({
        "down_type": "1", "commodity_id": "TX", "commodity_id2": "",
        "queryStartDate": start.strftime("%Y/%m/%d"),
        "queryEndDate": end.strftime("%Y/%m/%d")}).encode()
    # 期交所下載經某些網路出口會被截斷（IncompleteRead）：多次重試並
    # 把每次拿到的列聯集起來，直到涵蓋到區間尾端或重試用完。
    merged = {}
    for attempt in range(3):
        raw = b""
        try:
            req = urllib.request.Request(
                "https://www.taifex.com.tw/cht/3/futDataDown",
                data=payload,
                headers={**HEADERS, "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
        except http.client.IncompleteRead as e:
            raw = e.partial or b""
        except Exception as e:  # noqa: BLE001
            if attempt == 2:
                print(f"  警告：台指期 {year}-{month:02d} 抓取失敗（{e}），"
                      f"沿用快取或缺漏", file=sys.stderr)
            time.sleep(1.5 * (attempt + 1))
            continue
        if raw:
            text = raw.decode("big5", "ignore")
            for r in csv.DictReader(io.StringIO(text)):
                try:
                    if (r.get("契約") or "").strip() != "TX":
                        continue
                    if (r.get("交易時段") or "").strip() != "一般":
                        continue
                    month_code = (r.get("到期月份(週別)") or "").strip()
                    if len(month_code) != 6 or not month_code.isdigit():
                        continue
                    def fnum(k):
                        v = (r.get(k) or "").replace(",", "").strip()
                        return float(v) if v not in ("", "-") else None
                    close = fnum("收盤價")
                    if not close:
                        continue
                    row = {
                        "date": (r.get("交易日期") or "").strip()
                                .replace("/", "-"),
                        "month": month_code,
                        "open": fnum("開盤價") or close,
                        "high": fnum("最高價") or close,
                        "low": fnum("最低價") or close,
                        "close": close,
                        "volume": int(fnum("成交量") or 0),
                        "settle": fnum("結算價"),
                    }
                    merged[(row["date"], row["month"])] = row
                except (ValueError, TypeError):
                    continue
        if merged and max(d for d, _ in merged) >= str(
                end - timedelta(days=5)):
            break
        time.sleep(1.0)
    # 與既有快取聯集：當月重抓被截斷時不丟掉先前抓到的完整列
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                for r in json.load(f):
                    merged.setdefault((r["date"], r["month"]), r)
        except Exception:  # noqa: BLE001
            pass
    rows = sorted(merged.values(), key=lambda r: (r["date"], r["month"]))
    if rows:
        # 完整性檢查：截斷下載的月檔不能當完整快取（曾把 12 月抓到 12/04
        # 就存檔，台指期停在舊合約）。不完整就用這次的列、但不寫快取，
        # 下次重抓；過去月份快取若不完整也同理在讀取端擋下見下方。
        max_d = max(r["date"] for r in rows)
        if max_d >= str(end - timedelta(days=5)):
            os.makedirs(CACHE, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(rows, f)
        else:
            print(f"  警告：台指期 {year}-{month:02d} 下載不完整"
                  f"（只到 {max_d}），不寫快取、下次重抓", file=sys.stderr)
        return rows
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:  # noqa: BLE001
            return []
    return []


def fetch_txf_rows(refresh=True, months=14):
    """台指期近月日線：每日主力月（一般時段量最大）接續。
    回 (rows, contract_month, prev_same_close)。"""
    today = datetime.now(TAIPEI).date()
    all_rows = []
    y, m = today.year, today.month
    spans = []
    for _ in range(months):
        spans.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    for yy, mm in reversed(spans):
        all_rows.extend(_taifex_month(yy, mm, refresh))
        time.sleep(0.2)
    by_date = {}
    for r in all_rows:
        cur = by_date.get(r["date"])
        if cur is None or r["volume"] > cur["volume"]:
            by_date[r["date"]] = r
    rows = []
    for dstr in sorted(by_date):
        r = by_date[dstr]
        try:
            d = date.fromisoformat(dstr)
        except ValueError:
            continue
        if d.weekday() >= 5 or d > today:
            continue
        rows.append({"date": d, "open": r["open"], "high": r["high"],
                     "low": r["low"], "close": r["close"],
                     "volume": r["volume"], "month": r["month"],
                     "settle": r.get("settle")})
    if not rows:
        return [], None, None
    contract = rows[-1]["month"]
    prev_same = None
    same = [r for r in all_rows if r["month"] == contract
            and r["date"] < str(rows[-1]["date"])]
    if same:
        prev_same = max(same, key=lambda r: r["date"])["close"]
    return rows, contract, prev_same


def fetch_tw_extra_indices(refresh=True):
    """回 {code: {rows, note_suffix, contract, prev_same_close}}，
    code 為 ^TW50／^TWOII／TXF；抓不到的指數不放（呼叫端跳過）。"""
    out = {}
    for code, suffix in (("^TW50", "CNBC日線，開/低為參考"),
                         ("^TWOII", "櫃買中心指數")):
        try:
            rows = _cnbc_index_rows(code, refresh)
        except Exception as e:  # noqa: BLE001
            print(f"  警告：{code} 日線抓取失敗（{e}），跳過該指數卡",
                  file=sys.stderr)
            rows = []
        supplemented = False
        if len(rows) >= 30:
            rows, supplemented = _supplement_latest(rows, code, refresh)
        if len(rows) >= 30:
            note = suffix + ("，最新一根Yahoo補" if supplemented else "") \
                + f"｜資料至 {rows[-1]['date']}"
            out[code] = {"rows": rows, "note_suffix": note,
                         "contract": None, "prev_same_close": None}
    try:
        rows, contract, prev_same = fetch_txf_rows(refresh=refresh)
    except Exception as e:  # noqa: BLE001
        print(f"  警告：台指期日線抓取失敗（{e}），跳過該指數卡",
              file=sys.stderr)
        rows, contract, prev_same = [], None, None
    if len(rows) >= 30:
        out["TXF"] = {"rows": rows,
                      "note_suffix": (f"近月 {contract}｜期交所日盤"
                                      f"｜資料至 {rows[-1]['date']}"),
                      "contract": contract, "prev_same_close": prev_same}
    return out

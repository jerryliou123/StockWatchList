#!/usr/bin/env python3
"""盤中報價快照（同源備援）：伺服器端抓價，寫 output/quotes_tw.json /
output/quotes_us.json，跟網站一起發布。台股主來源證交所基本市況 MIS
（mis.twse.com.tw，約 5 秒更新、含上市/上櫃/加權指數），CNBC（台股
延遲約 20 分鐘）與 TradingView 退為備援補缺；美股維持 CNBC 主、
TradingView 補缺。

為什麼需要：使用者瀏覽器/網路會擋跨域報價網域（quote.cnbc.com、
scanner.tradingview.com），MIS 也無 CORS 標頭、瀏覽器直連被擋。改由
GitHub Actions 伺服器端每約 5 分鐘抓一次寫成網站同源 JSON，瀏覽器
只讀自己網站的檔案。注意 MIS 是網頁背後介面、無服務保證，可能擋
雲端出口 IP；抓不到時自動退回 CNBC/TradingView 備援，不交空快照。

快照另含 series：每檔當日分時序列 {code: {"d": 日期, "s": 開盤,
"e": 收盤, "p": [[市場當地時間 HH:MM, 價格, 累計成交量], ...]}}，
靠舊快照（workflow 下載回 output/ 當保留底）逐輪 append 累積，每檔
最多 100 點，供頁面畫當日走勢；收盤後保留最後交易日序列、不被盤外
舊報價洗掉。序列太稀疏（功能上線/排程跳過時只有 2 點會連成斜直線）
或有 >20 分鐘缺口時，用 Yahoo chart 5 分鐘分時回補當日已走完的
歷史（spark 批次每請求 20 檔，兩市場各約 7 個請求；台灣50 用
^TSE50、櫃買用 IX0043.TWO，2026-12-29 實測 spark 可回填且收盤
與 MIS 一致；台指期 Yahoo 無代碼，維持累積、頁面點數不足畫點
不畫線並標最後一點時間）。非台指期的時段外報價時間（如美股
盤前 02:21、台股 13:33）不 append 進序列，避免污染走勢與標示。

用法：
    python fetch_quotes.py              # 台美都抓（每日 workflow 用）
    python fetch_quotes.py --only-open  # 只抓盤中市場（盤中 workflow 用）；
                                        # 都沒開盤就不寫檔、輸出 updated=false
純 Python 3.10+ 標準函式庫。報價為免費公開來源、可能延遲，僅供看盤參考，
訊號與紙上紀錄仍以收盤資料為準。
"""
import csv
import http.cookiejar
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

PKG = os.path.dirname(os.path.abspath(__file__))
TAIPEI = timezone(timedelta(hours=8))
UA = {"User-Agent": "Mozilla/5.0 (compatible; watchlist-quotes/1.0)"}
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def et_offset(now_utc):
    """美東時區偏移（不依賴 tzdata）：3 月第二個週日 ~ 11 月第一個週日 EDT(-4)，
    其餘 EST(-5)。以 UTC 日期近似切換日，盤中判斷誤差可忽略。"""
    y = now_utc.year

    def nth_sunday(month, n):
        d = datetime(y, month, 1, tzinfo=timezone.utc)
        return d + timedelta(days=(6 - d.weekday()) % 7 + 7 * (n - 1))

    dst = nth_sunday(3, 2) <= now_utc < nth_sunday(11, 1)
    return timezone(timedelta(hours=-4 if dst else -5))


def market_open(market, now_utc):
    """盤中（含收盤後寬限，抓最後一筆）：台股 09:00–13:45 台北；
    美股 09:30–16:15 美東。週末不開（假日不判，來源會回舊日期、頁面誠實標示）。"""
    if market == "tw":
        t = now_utc.astimezone(TAIPEI)
        mins = t.hour * 60 + t.minute
        # 股票盤 09:00-13:45；台指期日盤 08:45-13:45、夜盤 15:00-05:00
        # （夜盤歸屬次一交易日，週六凌晨 00:00-05:00 為週五夜盤）
        if t.weekday() < 5 and 525 <= mins <= 825:
            return True
        if t.weekday() < 5 and mins >= 900:
            return True
        if t.weekday() in (0, 1, 2, 3, 4, 5) and mins <= 300 and t.weekday() != 0:
            return True
        return False
    t = now_utc.astimezone(et_offset(now_utc))
    mins = t.hour * 60 + t.minute
    return t.weekday() < 5 and 570 <= mins <= 975


def load_universe(market):
    path = os.path.join(PKG, "data", f"{market}_universe.csv")
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if market == "tw":
        return [(r["code"], r["market"]) for r in rows]  # market: TWSE/TPEx
    return [(r["ticker"], "") for r in rows]


def _num(v):
    try:
        n = float(str(v).replace(",", ""))
        return n if n == n else None
    except (TypeError, ValueError):
        return None


def _get_json(url, payload=None, timeout=20):
    data = json.dumps(payload).encode() if payload is not None else None
    headers = dict(UA)
    if data:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def fetch_mis(universe):
    """證交所基本市況 MIS（台股主來源）：上市 tse_、上櫃 otc_、
    加權指數 tse_t00.tw。伺服器端批次抓（首輪每批 50 檔、批間停
    0.5 秒，避免高頻被擋）；欄位 z=當盤成交價、pz=前一盤成交價、
    y=昨收、o/h/l=開高低、v=累計成交量（張，換算成股）、
    d/t=報價日期/時間。
    關鍵（2026-12-31 查證）：盤中撮合間隔時多數個股 z='-'，只有
    剛撮合到的少數檔有 z；msgArray 其實有回全部檔（12/31 09:10
    diag msg=229、z_missing=205，即請求都有回、只是 z 空），舊版
    丟掉 z='-' 才只剩 17–27 檔、指數因連續計算永遠有 z 而看似
    正常、收盤後 z 填入最後成交價才抓滿 123 檔。故價格取
    z，z 空時改取 pz（前一盤成交價＝最近成交價），但須有今日
    成交證據（v>0 或 o 有值）才收，避免開盤前把昨收當今日價；
    兩者皆空（尚無成交）才不收。覆蓋率 <90% 時缺檔以小批次
    （20、10 檔）重抓兩輪，重抓仍缺才交備援補。
    診斷計數（msgArray 檔數、z/pz 使用數、無成交數、上市/上櫃/
    指數回檔數、每批 HTTP 狀態與回檔數、重抓輪數）記在
    fetch_mis.diag，build_snapshot 寫進 sources 供事後定位。"""
    items = [(("tse_" if m == "TWSE" else "otc_") + c + ".tw", c)
             for c, m in universe]
    items.append(("tse_t00.tw", "^TWII"))
    items.append(("tse_TW50.tw", "^TW50"))   # 台灣50指數（MIS 實查代碼）
    items.append(("otc_o00.tw", "^TWOII"))   # 櫃買指數
    # MIS 需要 session cookie：先開首頁暖機（失敗不擋，API 照打）
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    try:
        req = urllib.request.Request(
            "https://mis.twse.com.tw/stock/index.jsp",
            headers={"User-Agent": BROWSER_UA})
        with opener.open(req, timeout=15) as r:
            r.read()
    except Exception:
        pass
    headers = {"User-Agent": BROWSER_UA,
               "Referer": "https://mis.twse.com.tw/stock/index.jsp",
               "Accept": "application/json, text/javascript, */*; q=0.01",
               "Accept-Language": "zh-TW,zh;q=0.9",
               "X-Requested-With": "XMLHttpRequest"}
    out = {}
    diag = {"msg": 0, "z_used": 0, "pz_used": 0, "no_trade": 0,
            "tse": 0, "otc": 0, "index": 0, "rounds": 0, "batches": []}

    def fetch_chunk(chunk):
        ex_ch = "|".join(s for s, _ in chunk)
        url = ("https://mis.twse.com.tw/stock/api/getStockInfo.jsp?ex_ch="
               + urllib.parse.quote(ex_ch)
               + f"&json=1&delay=0&_={int(time.time() * 1000)}")
        last_err = None
        for attempt in range(2):
            try:
                req = urllib.request.Request(url, headers=headers)
                with opener.open(req, timeout=12) as r:
                    body = r.read().decode("utf-8", "ignore")
                    return r.status, json.loads(body)
            except Exception as e:  # MIS 可能擋雲端 IP/暫時斷線，重試一次
                last_err = e
                if attempt == 0:
                    time.sleep(0.5)
        raise last_err

    def absorb(chunk, j):
        code_map = dict(chunk)
        for m in j.get("msgArray") or []:
            diag["msg"] += 1
            sym = ("tse_" if m.get("ex") == "tse" else "otc_") \
                + str(m.get("c") or "") + ".tw"
            code = code_map.get(sym)
            if not code:
                code = {"t00": "^TWII", "TW50": "^TW50",
                        "o00": "^TWOII"}.get(str(m.get("c") or ""))
            if not code:
                continue
            lots = _num(m.get("v"))  # 累計成交量（張）
            first = code not in out  # diag 只計首次收到，重抓不重複計
            price = _num(m.get("z"))
            if price and price > 0:
                if first:
                    diag["z_used"] += 1
            else:
                # z 空＝這一盤未撮合到，pz 前一盤成交價才是最近成交價；
                # 須有今日成交證據（量>0 或開盤價有值）才收 pz，
                # 否則是尚無成交/開盤前，不把昨收冒充今日價。
                pz = _num(m.get("pz"))
                if pz and pz > 0 and ((lots or 0) > 0
                                      or (_num(m.get("o")) or 0) > 0):
                    price = pz
                    if first:
                        diag["pz_used"] += 1
                else:
                    diag["no_trade"] += 1
                    continue
            if first:
                if code.startswith("^"):
                    diag["index"] += 1
                elif m.get("ex") == "tse":
                    diag["tse"] += 1
                else:
                    diag["otc"] += 1
            vol = lots * 1000 if lots and lots > 0 else None
            d = str(m.get("d") or "")
            date = (f"{d[:4]}-{d[4:6]}-{d[6:8]}"
                    if len(d) == 8 and d.isdigit() else None)
            out[code] = {
                "price": price, "prev": _num(m.get("y")),
                "open": _num(m.get("o")), "high": _num(m.get("h")),
                "low": _num(m.get("l")),
                "volume": vol,
                "date": date,
                "time": str(m["t"]) if m.get("t") else None,
                "amount": price * vol if vol else None,
                "source": "TWSE MIS",
            }

    # 首輪 50 檔/批；覆蓋不足時缺檔小批次重抓（限流/部分回應時
    # 小批較易全回），每輪間隔拉長。單批全失敗不擋其他批，
    # 全部批次都失敗且零檔才往上丟（sources 標失敗、備援接手）。
    pending = list(items)
    errors = []
    # 總時間上限 150 秒：MIS 全逾時（2026-12-30 09:15 實例 0 檔）
    # 時不能讓重抓吃掉 workflow 時間、快照反而發不出去；超限就
    # 交給 CNBC/TV/Yahoo 補缺，下一輪再試 MIS。
    deadline = time.time() + 150
    for batch, pause in ((50, 0.5), (20, 1.0), (10, 2.0)):
        if not pending or time.time() > deadline:
            break
        if diag["rounds"] and len(out) >= len(items) * 0.9:
            break
        diag["rounds"] += 1
        still = []
        for i in range(0, len(pending), batch):
            if time.time() > deadline:
                still.extend(pending[i:])
                break
            chunk = pending[i:i + batch]
            if i or diag["rounds"] > 1:
                time.sleep(pause)
            before = len(out)
            try:
                status, j = fetch_chunk(chunk)
                absorb(chunk, j)
                diag["batches"].append(
                    {"r": diag["rounds"], "n": len(chunk), "http": status,
                     "msg": len(j.get("msgArray") or []),
                     "got": len(out) - before})
            except Exception as e:
                errors.append(e)
                diag["batches"].append(
                    {"r": diag["rounds"], "n": len(chunk),
                     "err": f"{type(e).__name__}: {e}"[:120]})
            still.extend(it for it in chunk if it[1] not in out)
        pending = still
    fetch_mis.diag = diag
    if not out and errors:
        raise errors[0]
    return out


def fetch_cnbc(market, universe):
    """CNBC restQuote。台股上市 code-TW＋加權 .TWII（上櫃查不到）；
    美股代號＋.SPX/.IXIC/.SOX。回 {頁面代號: quote}。"""
    if market == "tw":
        sym_map = {c + "-TW": c for c, m in universe if m == "TWSE"}
        sym_map[".TWII"] = "^TWII"
        sym_map[".FTSETW50"] = "^TW50"  # 櫃買 CNBC 無即時（只有日線）
    else:
        sym_map = {c: c for c, _ in universe}
        sym_map.update({".SPX": "^GSPC", ".IXIC": "^IXIC", ".SOX": "^SOX"})
    out = {}
    symbols = list(sym_map)
    for i in range(0, len(symbols), 40):
        chunk = symbols[i:i + 40]
        url = ("https://quote.cnbc.com/quote-html-webservice/restQuote/"
               "symbolType/symbol?symbols=" + urllib.parse.quote("|".join(chunk))
               + "&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json")
        j = _get_json(url)
        quotes = ((j or {}).get("FormattedQuoteResult") or {}).get("FormattedQuote") or []
        if isinstance(quotes, dict):
            quotes = [quotes]
        for q in quotes:
            code = sym_map.get(q.get("symbol"))
            price = _num(q.get("last"))
            if not code or not price or price <= 0:
                continue
            vol = _num(q.get("volume"))
            out[code] = {
                "price": price, "prev": _num(q.get("previous_day_closing")),
                "open": _num(q.get("open")), "high": _num(q.get("high")),
                "low": _num(q.get("low")),
                "volume": vol if vol and vol > 0 else None,
                "date": str(q["last_time"])[:10] if q.get("last_time") else None,
                "time": str(q["last_time"])[11:19] if q.get("last_time") else None,
                "amount": price * vol if vol and vol > 0 else None,
                "source": "CNBC",
            }
    return out


def fetch_tradingview(market, universe, now_utc):
    """TradingView scanner。台股含上櫃＋加權 TWSE:IX0001；
    美股＋SP:SPX/NASDAQ:IXIC/NASDAQ:SOX。昨收由漲跌%反推。"""
    mkt = "taiwan" if market == "tw" else "america"
    tz = TAIPEI if market == "tw" else et_offset(now_utc)
    cols = ["name", "close", "open", "high", "low", "volume", "change",
            "update_time"]
    out = {}

    def put(code, d):
        price = _num(d[1]) if len(d) > 1 else None
        if not code or not price or price <= 0:
            return
        chg = _num(d[6]) if len(d) > 6 else None
        vol = _num(d[5]) if len(d) > 5 else None
        date = qtime = None
        if len(d) > 7 and d[7]:
            dt = datetime.fromtimestamp(d[7], tz)
            date = dt.strftime("%Y-%m-%d")
            qtime = dt.strftime("%H:%M:%S")
        if code == "TXF":
            # 夜盤歸屬次一交易日：TV update_time 是實際時間，頁面以報價
            # 日期判新舊，15:00 後要標次一交易日才不會被當舊收盤擋下
            now_t = datetime.now(TAIPEI)
            dd = now_t.date()
            if now_t.hour >= 15:
                dd += timedelta(days=1)
                while dd.weekday() >= 5:
                    dd += timedelta(days=1)
            date = dd.isoformat()
        out[code] = {
            "price": price,
            "prev": price / (1 + chg / 100) if chg is not None and chg > -100 else None,
            "open": _num(d[2]), "high": _num(d[3]), "low": _num(d[4]),
            "volume": vol if vol and vol > 0 else None,
            "date": date, "time": qtime,
            "amount": None if code == "TXF" else
                      (price * vol if vol and vol > 0 else None),
            "source": "TradingView",
        }

    codes = [c for c, _ in universe]
    for i in range(0, len(codes), 60):
        j = _get_json(f"https://scanner.tradingview.com/{mkt}/scan", {
            "filter": [{"left": "name", "operation": "in_range",
                        "right": codes[i:i + 60]}],
            "columns": cols, "range": [0, 80]})
        for row in j.get("data") or []:
            d = row.get("d") or []
            if d and d[0] in codes:
                put(d[0], d)
    idx = ({"TWSE:IX0001": "^TWII", "FTSE:TW50": "^TW50",
            "TPEX:IX0043": "^TWOII", "TAIFEX:TXF1!": "TXF"}
           if market == "tw" else
           {"SP:SPX": "^GSPC", "NASDAQ:IXIC": "^IXIC", "NASDAQ:SOX": "^SOX"})
    try:
        # 指數走 global 端點（taiwan scan 偶被擋；TXF1! 為台指期近月連續，
        # TV 標示延遲約15分，期交所 MIS 抓不到時的備援）
        j = _get_json("https://scanner.tradingview.com/global/scan", {
            "symbols": {"tickers": list(idx), "query": {"types": []}},
            "columns": cols})
        for row in j.get("data") or []:
            if row.get("s") in idx:
                put(idx[row["s"]], row.get("d") or [])
    except Exception:
        pass  # 指數抓不到不影響個股
    return out


def fetch_taifex():
    """期交所 MIS 台指期近月即時（官方不延遲；可能被 Cloudflare 擋，
    失敗交給 TradingView TXF1! 備援）。回 {"TXF": quote}。

    2026-12-31 查證：GitHub Actions 上請求有回 JSON 但篩不到台指期
    （sources 錯誤是自拋的「無台指期報價」而非 HTTP 錯誤），疑
    CID 代碼或 SymbolID 格式與假設不同；本機 VM 直測則被
    Cloudflare 回 HTTP 520、無法驗證正確參數。改為 CID=TX 與
    TXF 都試、SymbolID 以 TX 開頭即收（排除 TXO 選擇權），並把
    每種組合的 RtCode/列數/前幾個 SymbolID 寫進錯誤訊息，
    下次盤中 sources 就能定位是參數錯還是被擋。"""
    out = {}
    tries = []
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    try:  # 先開首頁暖機取 cookie（失敗不擋）
        req = urllib.request.Request(
            "https://mis.taifex.com.tw/futures/",
            headers={"User-Agent": BROWSER_UA})
        with opener.open(req, timeout=10) as r:
            r.read()
    except Exception:
        pass
    for market_type in ("0", "1"):  # 一般/盤後都試，取有成交者
      for cid in ("TX", "TXF"):
        payload = {"MarketType": market_type, "SymbolType": "F",
                   "KindID": "1", "CID": cid, "ExpireMonth": "",
                   "RowSize": "", "PageNo": "", "SortColumn": "",
                   "AscDesc": "A"}
        req = urllib.request.Request(
            "https://mis.taifex.com.tw/futures/api/getQuoteList",
            data=json.dumps(payload).encode(),
            headers={"User-Agent": BROWSER_UA,
                     "Content-Type": "application/json",
                     "Referer": "https://mis.taifex.com.tw/futures/",
                     "Accept": "application/json, text/plain, */*",
                     "Accept-Language": "zh-TW,zh;q=0.9",
                     "X-Requested-With": "XMLHttpRequest"})
        try:
            with opener.open(req, timeout=15) as r:
                j = json.loads(r.read().decode("utf-8", "ignore"))
        except Exception as e:
            tries.append(f"m{market_type}/{cid}:{type(e).__name__}")
            continue
        rows = ((j.get("RtData") or {}).get("QuoteList") or [])
        syms = [str(row.get("SymbolID") or row.get("symbol") or "")
                for row in rows[:3]]
        tries.append(f"m{market_type}/{cid}:code={j.get('RtCode')}"
                     f",rows={len(rows)},syms={syms}")
        best = None
        for row in rows:
            sym = str(row.get("SymbolID") or row.get("symbol") or "")
            if not sym.startswith("TX") or sym.startswith("TXO") \
                    or len(sym) < 5:
                continue
            price = _num(row.get("CLastPrice") or row.get("lastPrice"))
            vol = _num(row.get("CTotalVolume") or row.get("volume")) or 0
            if price and price > 0 and (best is None or vol > best[1]):
                best = (row, vol, price)
        if best:
            row, vol, price = best
            now_t = datetime.now(TAIPEI)
            # 夜盤（15:00 後）歸屬次一交易日；凌晨歸屬當日
            d = now_t.date()
            if now_t.hour >= 15:
                d += timedelta(days=1)
                while d.weekday() >= 5:
                    d += timedelta(days=1)
            out["TXF"] = {
                "price": price,
                "prev": _num(row.get("CRefPrice") or row.get("refPrice")),
                "open": _num(row.get("COpenPrice") or row.get("openPrice")),
                "high": _num(row.get("CHighPrice") or row.get("highPrice")),
                "low": _num(row.get("CLowPrice") or row.get("lowPrice")),
                "volume": vol or None,
                "date": d.isoformat(),
                "time": now_t.strftime("%H:%M:%S"),
                "amount": None,
                "source": "TAIFEX MIS",
                "session": "night" if market_type == "1" or now_t.hour >= 15
                           or now_t.hour < 5 else "day",
            }
            break
      if out:
        break
    if not out:
        raise RuntimeError("TAIFEX MIS 無台指期報價（"
                           + "; ".join(tries) + "）")
    return out


def build_snapshot(market, now_utc):
    universe = load_universe(market)
    sources, merged = {}, {}
    # 合併優先序：台股 MIS（即時）> CNBC（延遲約20分）> TradingView；
    # 美股 CNBC > TradingView。低優先先放、高優先覆蓋，但報價日期較舊
    # 者不覆蓋較新者（假日/來源回舊資料時不倒退）。
    plan = [("tradingview",
             lambda: fetch_tradingview(market, universe, now_utc)),
            ("cnbc", lambda: fetch_cnbc(market, universe))]
    if market == "tw":
        plan.append(("twse_mis", lambda: fetch_mis(universe)))
        plan.append(("taifex_mis", fetch_taifex))
    for name, fn in plan:
        try:
            got = fn()
            for code, q in got.items():
                cur = merged.get(code)
                if (not cur or not cur.get("date") or not q.get("date")
                        or q["date"] >= cur["date"]):
                    merged[code] = q
            sources[name] = {"ok": True, "count": len(got), "error": None}
            if name == "twse_mis" and getattr(fetch_mis, "diag", None):
                sources[name]["diag"] = fetch_mis.diag
        except Exception as e:  # 單一來源失敗不擋另一來源
            sources[name] = {"ok": False, "count": 0, "error": repr(e)[:200]}
    mkt_tz = TAIPEI if market == "tw" else et_offset(now_utc)
    return {
        "market": market,
        "generated_at_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generated_at_taipei": now_utc.astimezone(TAIPEI).strftime("%Y-%m-%d %H:%M:%S"),
        "generated_at_market": now_utc.astimezone(mkt_tz).strftime("%Y-%m-%d %H:%M:%S"),
        "market_open": market_open(market, now_utc),
        "universe_count": len(universe),
        "sources": sources,
        "quotes": merged,
    }


SERIES_MAX_POINTS = 100
# 股票交易時段（市場當地時間）；非台指期序列只收時段內的點。
# 台指期日/夜盤時段不一，不受此窗限制（跨午夜接續也只限台指期）。
SESSION = {"tw": ("09:00", "13:30"), "us": ("09:30", "16:00")}


def _hhmm(v):
    """取 HH:MM（接受 'HH:MM'/'HH:MM:SS'/'YYYY-MM-DD HH:MM:SS'），
    格式不合回 None。"""
    s = str(v or "")
    if len(s) > 8 and s[10:11] == " ":
        s = s[11:]
    if (len(s) >= 5 and s[2] == ":" and s[:2].isdigit()
            and s[3:5].isdigit() and int(s[:2]) < 24 and int(s[3:5]) < 60):
        return s[:5]
    return None


def _series_point(hhmm, q):
    vol = _num(q.get("volume"))
    return [hhmm, round(float(q["price"]), 2),
            int(vol) if vol is not None and vol >= 0 else None]


def _clean_series_entry(entry):
    """舊 series 條目清洗成 {"d": 日期, "p": [[HH:MM, 價, 量], ...]}，
    格式壞掉回 None（當作沒有舊序列）。"""
    if not isinstance(entry, dict):
        return None
    d = entry.get("d")
    if not (isinstance(d, str) and len(d) == 10 and d[4] == d[7] == "-"):
        return None
    pts = []
    for p in entry.get("p") or []:
        if not (isinstance(p, (list, tuple)) and len(p) >= 2):
            continue
        t, price = _hhmm(p[0]), _num(p[1])
        if not t or price is None or price <= 0:
            continue
        vol = _num(p[2]) if len(p) > 2 else None
        pts.append([t, round(price, 2),
                    int(vol) if vol is not None and vol >= 0 else None])
    out = {"d": d, "p": pts[-SERIES_MAX_POINTS:]}
    for k in ("s", "e"):  # 交易時段開/收盤 HH:MM（回補來源給的，含提早收盤）
        if _hhmm(entry.get(k)):
            out[k] = _hhmm(entry[k])
    return out


def attach_series(snap, old, fresh_codes=None):
    """把當日分時序列併進 snap["series"]（純函數，不打 API、不寫檔）。

    格式：{code: {"d": "2026-12-24", "p": [["09:35", 123.45, 123456]]}}
    指數、個股、TXF 都存，每檔最多 100 點（保留最後 100 點）。
    合併規則（以 quote.date 對舊 series 的 d）：
    - 同日期：append 新點；同分鐘覆寫最後一點；時間倒退不 append，
      但 TXF 夜盤跨午夜（最後一點 >=15:00、新點 <05:00）視為接續
      （跨午夜接續只限 TXF，個股/指數不適用）。
    - 非 TXF 只收交易時段內的點（台股 09:00–13:30、美股 09:30–16:00，
      回補給的 s/e 提早收盤窗優先）：盤前/盤後報價時間（如美股
      02:21、台股 13:33）不 append，舊序列裡的時段外雜點也濾掉，
      免得走勢尾點與「更新/收盤時間」標示被污染（2026-12-29 實例）。
    - quote.date 較新：重置為單點（換交易日；時段外點不重置）。
    - quote.date 較舊或缺日期：保留舊 series 不 append（盤外舊報價
      不洗掉最後交易日走勢）。
    fresh_codes 給定時，不在其中的 code（新快照缺、靠舊報價保留者）
    series 原樣保留；舊 series 有、新快照沒有的 code 也原樣保留。
    append 時間用 quote.time 的 HH:MM，無則 generated_at_market 的。"""
    market = snap.get("market") if isinstance(snap, dict) else None
    sess = SESSION.get(market)

    def in_session(code, entry, hhmm):
        if code == "TXF" or not sess:
            return True
        lo = (entry or {}).get("s") or sess[0]
        hi = (entry or {}).get("e") or sess[1]
        return lo <= hhmm <= hi

    old_series = {}
    if isinstance(old, dict) and isinstance(old.get("series"), dict):
        for code, entry in old["series"].items():
            cleaned = _clean_series_entry(entry)
            if cleaned:
                cleaned["p"] = [p for p in cleaned["p"]
                                if in_session(code, cleaned, p[0])]
                old_series[code] = cleaned
    gen_hhmm = _hhmm(snap.get("generated_at_market"))
    series = {}
    for code, q in (snap.get("quotes") or {}).items():
        prev = old_series.get(code)
        if fresh_codes is not None and code not in fresh_codes:
            if prev:
                series[code] = prev
            continue
        price = _num(q.get("price")) if isinstance(q, dict) else None
        qdate = q.get("date") if isinstance(q, dict) else None
        if not (isinstance(qdate, str) and len(qdate) == 10
                and qdate[4] == qdate[7] == "-"):
            qdate = None
        if price is None or price <= 0 or qdate is None:
            if prev:
                series[code] = prev
            continue
        if prev and qdate < prev["d"]:
            series[code] = prev
            continue
        hhmm = _hhmm(q.get("time")) or gen_hhmm
        if not hhmm or not in_session(code, prev, hhmm):
            # 時段外點不 append、不重置換日；舊序列（已濾雜點）保留
            if prev:
                series[code] = prev
            continue
        point = _series_point(hhmm, q)
        if not prev or qdate > prev["d"]:
            series[code] = {"d": qdate, "p": [point]}
            continue
        pts = prev["p"]
        if not pts:
            pts = [point]
        elif hhmm == pts[-1][0]:
            pts = pts[:-1] + [point]  # 同分鐘重複：覆寫不新增
        elif (code == "TXF" and pts[-1][0] < "05:00" and hhmm >= "15:00"
                and any(p[0] >= "15:00" for p in pts)):
            pass  # TXF 已跨午夜後遲到的午夜前舊點：時間倒退，不 append
        elif hhmm > pts[-1][0] or (code == "TXF"
                                   and pts[-1][0] >= "15:00"
                                   and hhmm < "05:00"):
            pts = pts + [point]  # 正常接續，或 TXF 夜盤跨午夜接續（僅 TXF）
        # else 時間倒退：不 append，保留舊序列
        series[code] = {"d": prev["d"], "p": pts[-SERIES_MAX_POINTS:]}
    for code, prev in old_series.items():
        series.setdefault(code, prev)
    for code, entry in series.items():
        prev = old_series.get(code)
        if prev and prev["d"] == entry["d"]:
            for k in ("s", "e"):
                if prev.get(k) and not entry.get(k):
                    entry[k] = prev[k]
    snap["series"] = series
    return snap


# ---- 當日分時歷史回補（Yahoo chart 5 分鐘）----
# 只靠快照逐輪累積時，功能上線/排程跳過/每日重建洗掉序列後只剩
# 開盤附近與最新 2 點，頁面連成一條斜直線（2026-12-25 使用者截圖）。
# Yahoo spark range=1d&interval=5m 一次回當日已走完的 5 分鐘線
# （實測：美股指數/個股、台股上市/上櫃/加權指數皆可；台灣50 代碼
# ^TSE50、櫃買 IX0043.TWO，2026-12-29 實測各 55 點、收盤
# 36145.11/300.75 與 MIS 一致——舊清單缺此二指數，整日只有快照
# 累積 3 點；台指期仍無 Yahoo 代碼，維持累積）。批次上限 20 檔/請求
# （21 檔以上回 400），120 檔+指數兩市場各約 7 個請求。


def _mins(hhmm):
    return int(hhmm[:2]) * 60 + int(hhmm[3:5])


def yahoo_symbol_map(market):
    """{頁面代號: Yahoo 代號}（可回補者）。台股用 universe 的 yahoo 欄
    （.TW/.TWO）＋加權 ^TWII、台灣50 ^TSE50、櫃買 IX0043.TWO；
    美股 yahoo_ticker＋三指數。"""
    path = os.path.join(PKG, "data", f"{market}_universe.csv")
    out = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if market == "tw":
                if r.get("yahoo"):
                    out[r["code"]] = r["yahoo"]
            elif r.get("yahoo_ticker"):
                out[r["ticker"]] = r["yahoo_ticker"]
    if market == "tw":
        out.update({"^TWII": "^TWII", "^TW50": "^TSE50",
                    "^TWOII": "IX0043.TWO"})
    else:
        out.update({"^GSPC": "^GSPC", "^IXIC": "^IXIC", "^SOX": "^SOX"})
    return out


def fetch_yahoo_intraday(market, sym_map):
    """抓當日 5 分鐘分時，回 {code: {"d","s","e","p":[[HH:MM,價,累計量]]}}。
    量為每根 5 分鐘量，累加成累計量與快照契約一致；只留交易時段內、
    最新日期的點；s/e 取 Yahoo meta 的 regular 時段（提早收盤日 e 較早）。
    單批失敗跳過該批，不擋其他批與快照發布。"""
    tz = TAIPEI if market == "tw" else None  # 美東偏移依日期算，逐點換
    open_hm, close_hm = SESSION[market]
    rev = {v: k for k, v in sym_map.items()}
    syms = list(sym_map.values())
    out = {}
    for i in range(0, len(syms), 20):
        chunk = syms[i:i + 20]
        url = ("https://query1.finance.yahoo.com/v7/finance/spark?symbols="
               + urllib.parse.quote(",".join(chunk), safe=",^")
               + "&range=1d&interval=5m&includePrePost=false")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                j = json.loads(r.read().decode("utf-8", "ignore"))
        except Exception:
            continue
        for item in (j.get("spark") or {}).get("result") or []:
            code = rev.get(item.get("symbol"))
            resp = (item.get("response") or [None])[0]
            if not code or not resp:
                continue
            meta = resp.get("meta") or {}
            reg = ((meta.get("currentTradingPeriod") or {}).get("regular")
                   or {})
            q = ((resp.get("indicators") or {}).get("quote") or [{}])[0]
            pts_by_date = {}
            cum_vol = 0
            # spark 的 quote 只有 close、沒有 volume 欄位，不能 zip 三欄
            # （volume 空清單會讓整批點被吃掉，2026-12-25 實測）
            closes = q.get("close") or []
            vols = q.get("volume") or []
            for i, ts in enumerate(resp.get("timestamp") or []):
                close = closes[i] if i < len(closes) else None
                vol = vols[i] if i < len(vols) else None
                price = _num(close)
                if price is None or price <= 0:
                    continue
                dt = datetime.fromtimestamp(
                    ts, tz or et_offset(datetime.fromtimestamp(
                        ts, timezone.utc)))
                hm = dt.strftime("%H:%M")
                if not (open_hm <= hm <= close_hm):
                    continue
                v = _num(vol)
                cum_vol += int(v) if v and v > 0 else 0
                pts_by_date.setdefault(dt.strftime("%Y-%m-%d"), []).append(
                    [hm, round(price, 2), cum_vol or None])
            if not pts_by_date:
                continue
            d = max(pts_by_date)
            entry = {"d": d, "p": pts_by_date[d][-SERIES_MAX_POINTS:]}
            for k, key in (("s", "start"), ("e", "end")):
                if reg.get(key):
                    dt = datetime.fromtimestamp(
                        reg[key], tz or et_offset(datetime.fromtimestamp(
                            reg[key], timezone.utc)))
                    if dt.strftime("%Y-%m-%d") == d:
                        entry[k] = dt.strftime("%H:%M")
            out[code] = entry
        if i + 20 < len(syms):
            time.sleep(0.3)
    return out


def _series_sparse(entry, market):
    """序列是否稀疏到會畫成斜直線：<10 點、首點晚於開盤 30 分鐘，
    或任一相鄰點缺口 >20 分鐘。"""
    if not entry or len(entry.get("p") or []) < 10:
        return True
    pts = entry["p"]
    if _mins(pts[0][0]) > _mins(SESSION[market][0]) + 30:
        return True
    return any(_mins(b[0]) - _mins(a[0]) > 20
               for a, b in zip(pts, pts[1:]))


def merge_backfill(snap, backfill):
    """回補點與累積點合併去重（純函數）：同分鐘累積點優先（快照價
    較新），回補日期較舊不覆蓋、較新整批換；s/e 以回補為準。
    回傳實際合併檔數。"""
    series = snap.setdefault("series", {})
    merged = 0
    for code, bf in (backfill or {}).items():
        bf = _clean_series_entry(bf)
        if not bf or not bf["p"]:
            continue
        cur = series.get(code)
        if cur and bf["d"] < cur["d"]:
            continue
        if not cur or bf["d"] > cur["d"]:
            series[code] = bf
            merged += 1
            continue
        sess = SESSION.get(snap.get("market"))
        lo = bf.get("s") or (sess[0] if sess else None)
        hi = bf.get("e") or (sess[1] if sess else None)
        by_time = {p[0]: p for p in bf["p"]
                   if not lo or lo <= p[0] <= hi}
        for p in cur["p"]:  # 累積點覆寫同分鐘、保留回補後的新點
            # 時段外雜點（如提早收盤後 14:15、台股 13:33、美股盤前
            # 02:21）不留，免得時間軸/尾點標示被拉出交易時段外；
            # 回補沒給 s/e 時用市場固定時段窗，一樣要濾
            if lo and not (lo <= p[0] <= hi):
                continue
            by_time[p[0]] = p
        entry = {"d": bf["d"],
                 "p": [by_time[t] for t in sorted(by_time)][-SERIES_MAX_POINTS:]}
        for k in ("s", "e"):
            if bf.get(k) or cur.get(k):
                entry[k] = bf.get(k) or cur[k]
        series[code] = entry
        merged += 1
    return merged


def maybe_backfill(snap, backfill_fn=None):
    """序列稀疏/有缺口時才回補（避免每 5 分鐘全市場打 Yahoo）：
    可回補代號中 >20% 稀疏、或任一指數（^ 開頭）稀疏就抓——指數
    是大盤卡主角，個股都完整、只有台灣50/櫃買 3 點時不能因
    比例低就不回補（2026-12-29 實例）。抓不到不擋快照，頁面
    點數不足畫點不畫線。結果記在 sources.yahoo_intraday。"""
    market = snap["market"]
    sym_map = yahoo_symbol_map(market)
    series = snap.get("series") or {}
    # 主交易日＝排除台指期（夜盤日期次一交易日）後的最大報價日。
    # 不能取眾數：開盤初期延遲來源多數停昨收、今日價少數
    # （2026-12-30 09:10 快照 93 檔昨、31 檔今），眾數判昨天會
    # 認為舊序列完整、不回補今日分時，個股整頁停在昨收。
    quote_dates = [q.get("date") for code, q in snap["quotes"].items()
                   if code != "TXF" and isinstance(q, dict)
                   and q.get("date")]
    latest = max(quote_dates) if quote_dates else None
    mappable = [c for c in sym_map if c in snap["quotes"]]
    sparse = [c for c in mappable
              if not series.get(c) or series[c]["d"] != latest
              or _series_sparse(series[c], market)]
    idx_sparse = any(c.startswith("^") for c in sparse)
    if not mappable or (len(sparse) <= len(mappable) * 0.2
                        and not idx_sparse):
        return 0
    # 今日價覆蓋率不到半數（主來源部分失敗）時繞過節流：這時
    # Yahoo 回補不只補走勢，還要補今日現價（見下方 fill）。
    today_cov = sum(1 for c in mappable
                    if (snap["quotes"].get(c) or {}).get("date")
                    == latest)
    low_cov = today_cov < len(mappable) / 2
    # 節流：流動性低的股票 Yahoo 本來就少點、永遠判稀疏；同一交易日
    # 30 分鐘內回補過就不再抓，避免每輪快照都打 7 個請求
    prev_bf = snap.get("backfill") or {}
    if (not low_cov and prev_bf.get("date") == latest
            and prev_bf.get("at_utc")):
        try:
            age = (datetime.now(timezone.utc) - datetime.strptime(
                prev_bf["at_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(
                    tzinfo=timezone.utc)).total_seconds()
            if age < 1800:
                return 0
        except Exception:
            pass
    try:
        backfill = (backfill_fn or fetch_yahoo_intraday)(market, sym_map)
        n = merge_backfill(snap, backfill)
        # 今日現價補缺：報價還停舊日期者，用回補最後一點當現價
        # （昨收取舊報價 price，即前一交易日收盤），來源標 Yahoo
        # 分時、時間照實；主來源恢復後下一輪自然被即時價覆蓋。
        filled = 0
        for code, bf in (backfill or {}).items():
            bf = _clean_series_entry(bf)
            cur = snap["quotes"].get(code)
            if (not bf or bf["d"] != latest or not bf["p"]
                    or not isinstance(cur, dict)
                    or (cur.get("date") or "") >= latest):
                continue
            pts = bf["p"]
            prev = _num(cur.get("price"))
            snap["quotes"][code] = {
                "price": pts[-1][1], "prev": prev,
                "open": pts[0][1],
                "high": max(p[1] for p in pts),
                "low": min(p[1] for p in pts),
                "volume": pts[-1][2] if len(pts[-1]) > 2 else None,
                "date": latest, "time": pts[-1][0] + ":00",
                "amount": None, "source": "Yahoo intraday"}
            filled += 1
        if filled:
            snap.setdefault("sources", {})["yahoo_quote_fill"] = {
                "ok": True, "count": filled, "error": None}
        snap["backfill"] = {
            "date": latest,
            "at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "count": n}
        snap.setdefault("sources", {})["yahoo_intraday"] = {
            "ok": n > 0, "count": n, "error": None}
        return n
    except Exception as e:
        snap.setdefault("sources", {})["yahoo_intraday"] = {
            "ok": False, "count": 0, "error": repr(e)[:200]}
        return 0


def write_snapshot(snap, out_dir):
    """寫檔；若新快照檔數不到一半且舊檔較多，保留舊檔不覆蓋
    （避免來源全掛時把好快照洗成空的，頁面靠快照年齡誠實降級）。
    回傳 True=有寫新檔。"""
    path = os.path.join(out_dir, f"quotes_{snap['market']}.json")
    # 單一來源暫時被擋（如 TradingView 403）時，舊快照有、新快照缺的
    # 代號（尤其台指期）保留舊報價，日期欄位照實、頁面判新舊不誤套；
    # 舊 series 一併讀回來累積分時序列（缺的代號序列原樣保留）
    old = None
    fresh_codes = set(snap["quotes"])
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                old = json.load(f) or {}
            for code, q in (old.get("quotes") or {}).items():
                snap["quotes"].setdefault(code, q)
            if old.get("backfill"):
                snap.setdefault("backfill", old["backfill"])
        except Exception:
            old = None
    attach_series(snap, old, fresh_codes=fresh_codes)
    # 序列稀疏/缺口時回補當日分時歷史，避免頁面把 2 點連成斜直線
    maybe_backfill(snap)
    new_n = len(snap["quotes"])
    if new_n < snap["universe_count"] / 2 and os.path.exists(path):
        try:
            old_n = len((old or {}).get("quotes") or {})
            if old_n > new_n:
                print(f"{snap['market']}: 新快照僅 {new_n} 檔，保留舊快照 {old_n} 檔")
                return False
        except Exception:
            pass
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)
    return True


def main():
    only_open = "--only-open" in sys.argv
    now_utc = datetime.now(timezone.utc)
    out_dir = os.path.join(PKG, "output")
    os.makedirs(out_dir, exist_ok=True)
    updated = False
    for market in ("tw", "us"):
        if only_open and not market_open(market, now_utc):
            print(f"{market}: 盤外，略過")
            continue
        snap = build_snapshot(market, now_utc)
        wrote = write_snapshot(snap, out_dir)
        updated = updated or wrote
        src = "、".join(f"{k} {'OK' if v['ok'] else '失敗'} {v['count']}檔"
                        for k, v in snap["sources"].items())
        print(f"{market}: 快照 {len(snap['quotes'])} 檔"
              f"（{src}）盤中={snap['market_open']} 寫檔={wrote}")
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write(f"updated={'true' if updated else 'false'}\n")
    print(f"updated={'true' if updated else 'false'}")


if __name__ == "__main__":
    main()

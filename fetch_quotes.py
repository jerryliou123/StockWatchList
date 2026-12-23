#!/usr/bin/env python3
"""盤中報價快照（同源備援）：伺服器端抓 CNBC（主）+ TradingView（補缺），
寫 output/quotes_tw.json / output/quotes_us.json，跟網站一起發布。

為什麼需要：使用者瀏覽器/網路會擋跨域報價網域（quote.cnbc.com、
scanner.tradingview.com），頁面直連失敗。改由 GitHub Actions 伺服器端
每約 10 分鐘抓一次寫成網站同源 JSON，瀏覽器只讀自己網站的檔案。

用法：
    python fetch_quotes.py              # 台美都抓（每日 workflow 用）
    python fetch_quotes.py --only-open  # 只抓盤中市場（盤中 workflow 用）；
                                        # 都沒開盤就不寫檔、輸出 updated=false
純 Python 3.10+ 標準函式庫。報價為免費公開來源、可能延遲，僅供看盤參考，
訊號與紙上紀錄仍以收盤資料為準。
"""
import csv
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

PKG = os.path.dirname(os.path.abspath(__file__))
TAIPEI = timezone(timedelta(hours=8))
UA = {"User-Agent": "Mozilla/5.0 (compatible; watchlist-quotes/1.0)"}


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
        return t.weekday() < 5 and 540 <= mins <= 825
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


def fetch_cnbc(market, universe):
    """CNBC restQuote。台股上市 code-TW＋加權 .TWII（上櫃查不到）；
    美股代號＋.SPX/.IXIC/.SOX。回 {頁面代號: quote}。"""
    if market == "tw":
        sym_map = {c + "-TW": c for c, m in universe if m == "TWSE"}
        sym_map[".TWII"] = "^TWII"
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
        date = None
        if len(d) > 7 and d[7]:
            date = datetime.fromtimestamp(d[7], tz).strftime("%Y-%m-%d")
        out[code] = {
            "price": price,
            "prev": price / (1 + chg / 100) if chg is not None and chg > -100 else None,
            "open": _num(d[2]), "high": _num(d[3]), "low": _num(d[4]),
            "volume": vol if vol and vol > 0 else None,
            "date": date,
            "amount": price * vol if vol and vol > 0 else None,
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
    idx = ({"TWSE:IX0001": "^TWII"} if market == "tw" else
           {"SP:SPX": "^GSPC", "NASDAQ:IXIC": "^IXIC", "NASDAQ:SOX": "^SOX"})
    try:
        j = _get_json(f"https://scanner.tradingview.com/{mkt}/scan", {
            "symbols": {"tickers": list(idx), "query": {"types": []}},
            "columns": cols})
        for row in j.get("data") or []:
            if row.get("s") in idx:
                put(idx[row["s"]], row.get("d") or [])
    except Exception:
        pass  # 指數抓不到不影響個股
    return out


def build_snapshot(market, now_utc):
    universe = load_universe(market)
    sources, merged = {}, {}
    # TradingView 先放、CNBC 覆蓋（CNBC 為主來源；台股上櫃只有 TV 有）
    for name, fn in (("tradingview", lambda: fetch_tradingview(market, universe, now_utc)),
                     ("cnbc", lambda: fetch_cnbc(market, universe))):
        try:
            got = fn()
            merged.update(got)
            sources[name] = {"ok": True, "count": len(got), "error": None}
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


def write_snapshot(snap, out_dir):
    """寫檔；若新快照檔數不到一半且舊檔較多，保留舊檔不覆蓋
    （避免來源全掛時把好快照洗成空的，頁面靠快照年齡誠實降級）。
    回傳 True=有寫新檔。"""
    path = os.path.join(out_dir, f"quotes_{snap['market']}.json")
    new_n = len(snap["quotes"])
    if new_n < snap["universe_count"] / 2 and os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                old_n = len((json.load(f) or {}).get("quotes") or {})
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

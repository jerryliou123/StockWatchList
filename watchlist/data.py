"""資料抓取：Yahoo Finance chart API（公開非官方）+ FinMind 外資買賣超。

只用 Python 標準函式庫。抓到的原始 JSON 快取在套件的 cache/ 目錄，
抓取失敗時退回舊快取並警告；沒有快取又抓不到就明確報錯，不編造資料。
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
                continue
        ratio = (adj[i] / close) if i < len(adj) and adj[i] else last_ratio
        if i < len(adj) and adj[i]:
            last_ratio = ratio
        d = _local_from_ts(ts, tz_name).date()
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
    if rows and rows[-1]["date"] == now.date() and (now.hour, now.minute) < close_hm:
        rows = rows[:-1]
    return rows


def fetch_foreign(code, refresh=True, days=180):
    """FinMind 外資買賣超（股數），回傳 {date: net}。失敗回傳 {} 並警告。"""
    os.makedirs(CACHE, exist_ok=True)
    path = _cache_path(f"finmind_{code}.json")
    data = None
    if refresh:
        start = (date.today() - timedelta(days=days)).isoformat()
        url = ("https://api.finmindtrade.com/api/v4/data?"
               + urllib.parse.urlencode({
                   "dataset": "TaiwanStockInstitutionalInvestorsBuySell",
                   "data_id": code, "start_date": start}))
        try:
            data = _get_json(url, retries=2)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
            time.sleep(0.15)
        except Exception as e:  # noqa: BLE001
            print(f"  警告：{code} 外資資料更新失敗（{e}），改用舊快取", file=sys.stderr)
    if data is None:
        if not os.path.exists(path):
            return {}
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    out = {}
    for r in data.get("data", []):
        if r.get("name") in ("Foreign_Investor", "Foreign_Dealer_Self"):
            d = date.fromisoformat(r["date"])
            out[d] = out.get(d, 0) + (r.get("buy", 0) - r.get("sell", 0))
    return out

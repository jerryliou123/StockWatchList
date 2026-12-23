"""生活 dashboard 即時資料抓取（只用免金鑰公開來源，抓不到就誠實回傳 None）。

每個函式回傳 dict（含 source / data_time）或 None；呼叫端負責顯示「資料暫缺」。
純 Python 3.10+ 標準函式庫，不依賴 zoneinfo（台北固定 UTC+8）。
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

TAIPEI = timezone(timedelta(hours=8))
UA = {"User-Agent": "Mozilla/5.0 (life-dashboard; personal use)"}
TIMEOUT = 12


def now_taipei() -> datetime:
    return datetime.now(TAIPEI)


def _get_json(url: str):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def fetch_fx():
    """匯率：open.er-api.com（每日更新，免金鑰）。回傳 USD/JPY/EUR 對台幣。"""
    try:
        d = _get_json("https://open.er-api.com/v6/latest/USD")
        rates = d["rates"]
        twd = float(rates["TWD"])
        return {
            "usd_twd": twd,
            "jpy_twd": twd / float(rates["JPY"]),   # 1 日圓 = ? 台幣
            "eur_twd": twd / float(rates["EUR"]),   # 1 歐元 = ? 台幣
            "source": "ExchangeRate-API (open.er-api.com)",
            "source_url": "https://www.exchangerate-api.com",
            "data_time": d.get("time_last_update_utc", ""),
            "note": "每日更新的參考匯率，不是銀行買賣牌告價",
        }
    except Exception:
        return None


def _yahoo_quote(symbol: str):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           + urllib.parse.quote(symbol) + "?range=5d&interval=1d")
    d = _get_json(url)
    meta = d["chart"]["result"][0]["meta"]
    ts = meta.get("regularMarketTime")
    when = (datetime.fromtimestamp(ts, TAIPEI).strftime("%Y-%m-%d %H:%M")
            if ts else "")
    return float(meta["regularMarketPrice"]), meta.get("currency", ""), when


def fetch_gold_oil(usd_twd=None):
    """國際金價（GC=F）與原油（CL=F 西德州、BZ=F 布蘭特）：Yahoo Finance。"""
    out = {"source": "Yahoo Finance", "source_url": "https://finance.yahoo.com"}
    try:
        price, cur, when = _yahoo_quote("GC=F")
        out["gold_usd_oz"] = price
        out["gold_time"] = when
        if usd_twd:
            # 1 金衡盎司 = 31.1035 克；1 錢 = 3.75 克
            out["gold_twd_per_qian"] = price * usd_twd * 3.75 / 31.1035
    except Exception:
        out["gold_usd_oz"] = None
    for key, sym in (("wti", "CL=F"), ("brent", "BZ=F")):
        try:
            price, cur, when = _yahoo_quote(sym)
            out[key + "_usd"] = price
            out[key + "_time"] = when
        except Exception:
            out[key + "_usd"] = None
    if out.get("gold_usd_oz") is None and out.get("wti_usd") is None:
        return None
    return out


_WEATHER_TEXT = {
    0: "晴", 1: "大致晴朗", 2: "多雲", 3: "陰", 45: "霧", 48: "霧",
    51: "毛毛雨", 53: "毛毛雨", 55: "毛毛雨", 61: "小雨", 63: "雨",
    65: "大雨", 71: "小雪", 73: "雪", 75: "大雪", 80: "陣雨",
    81: "陣雨", 82: "大陣雨", 95: "雷雨", 96: "雷雨", 99: "雷雨",
}


def fetch_weather():
    """台北天氣警示 + 空氣品質：Open-Meteo（免金鑰）。只做警示，不取代天氣 app。"""
    out = {"source": "Open-Meteo", "source_url": "https://open-meteo.com",
           "city": "台北"}
    ok = False
    try:
        d = _get_json(
            "https://api.open-meteo.com/v1/forecast?latitude=25.03&longitude=121.56"
            "&current=temperature_2m,precipitation,weather_code"
            "&hourly=precipitation_probability&forecast_days=2"
            "&timezone=Asia%2FTaipei")
        cur = d["current"]
        out["temp_c"] = cur.get("temperature_2m")
        out["weather_text"] = _WEATHER_TEXT.get(cur.get("weather_code"), "—")
        out["data_time"] = str(cur.get("time", "")).replace("T", " ")
        # 未來 12 小時最高降雨機率
        times = d["hourly"]["time"]
        probs = d["hourly"]["precipitation_probability"]
        now_h = str(cur.get("time", ""))[:13]
        future = [p for t, p in zip(times, probs)
                  if t[:13] >= now_h and p is not None][:12]
        out["rain_prob_12h"] = max(future) if future else None
        ok = True
    except Exception:
        pass
    try:
        d = _get_json(
            "https://air-quality-api.open-meteo.com/v1/air-quality"
            "?latitude=25.03&longitude=121.56&current=us_aqi,pm2_5"
            "&timezone=Asia%2FTaipei")
        out["aqi"] = d["current"].get("us_aqi")
        out["pm25"] = d["current"].get("pm2_5")
        ok = True
    except Exception:
        pass
    return out if ok else None


def _espn_events(path: str, sport_zh: str, league_zh: str):
    d = _get_json(f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard")
    events = []
    for e in d.get("events", []):
        comp = (e.get("competitions") or [{}])[0]
        teams = []
        for c in comp.get("competitors", []):
            teams.append({
                "name": c.get("team", {}).get("displayName", "?"),
                "score": c.get("score", ""),
            })
        status = e.get("status", {}).get("type", {})
        when = ""
        try:
            dt = datetime.fromisoformat(str(e.get("date", "")).replace("Z", "+00:00"))
            when = dt.astimezone(TAIPEI).strftime("%m/%d %H:%M")
        except Exception:
            pass
        events.append({
            "sport": sport_zh, "league": league_zh, "name": e.get("name", ""),
            "teams": teams, "status": status.get("detail", ""),
            "state": status.get("state", ""), "time_taipei": when,
        })
    return events


def fetch_basketball():
    """NBA 比分：ESPN 公開 scoreboard（免金鑰）。"""
    try:
        events = _espn_events("basketball/nba", "籃球", "NBA")
        return {"events": events, "source": "ESPN",
                "source_url": "https://www.espn.com/nba/scoreboard",
                "data_time": now_taipei().strftime("%Y-%m-%d %H:%M")}
    except Exception:
        return None


def fetch_other_sports():
    """其他運動（進娛樂分頁才搜尋）：ESPN 公開 scoreboard。"""
    leagues = [("baseball/mlb", "棒球", "MLB"),
               ("football/nfl", "美式足球", "NFL"),
               ("soccer/eng.1", "足球", "英超")]
    events, ok = [], False
    for path, sport, league in leagues:
        try:
            events += _espn_events(path, sport, league)
            ok = True
        except Exception:
            continue
    if not ok:
        return None
    return {"events": events, "source": "ESPN",
            "source_url": "https://www.espn.com/scores",
            "data_time": now_taipei().strftime("%Y-%m-%d %H:%M")}

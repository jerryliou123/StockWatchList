"""生活 dashboard 即時資料抓取（只用免金鑰公開來源，抓不到就誠實回傳 None）。

每個函式回傳 dict（含 source / data_time）或 None；呼叫端負責顯示「資料暫缺」。
純 Python 3.10+ 標準函式庫，不依賴 zoneinfo（台北固定 UTC+8）。
"""
from __future__ import annotations

import json
import os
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
    """台北天氣 + 空氣品質：Open-Meteo（免金鑰）。

    摘要（氣溫/降雨機率/AQI）之外，也抓細項展開要用的逐時與每日預報；
    瀏覽器定位成功後會用同一組欄位即時刷新所在地區。抓不到就誠實降級。
    """
    out = {"source": "Open-Meteo", "source_url": "https://open-meteo.com",
           "city": "台北"}
    ok = False
    try:
        d = _get_json(
            "https://api.open-meteo.com/v1/forecast?latitude=25.03&longitude=121.56"
            "&current=temperature_2m,apparent_temperature,relative_humidity_2m,"
            "wind_speed_10m,precipitation,weather_code"
            "&hourly=temperature_2m,precipitation_probability,weather_code"
            "&daily=weather_code,temperature_2m_max,temperature_2m_min,"
            "precipitation_probability_max"
            "&forecast_days=7&timezone=Asia%2FTaipei")
        cur = d["current"]
        out["temp_c"] = cur.get("temperature_2m")
        out["feels_c"] = cur.get("apparent_temperature")
        out["humidity"] = cur.get("relative_humidity_2m")
        out["wind_kmh"] = cur.get("wind_speed_10m")
        out["weather_text"] = _WEATHER_TEXT.get(cur.get("weather_code"), "—")
        out["data_time"] = str(cur.get("time", "")).replace("T", " ")
        # 未來 12 小時逐時氣溫/降雨機率 + 最高降雨機率
        hourly = d.get("hourly") or {}
        times = hourly.get("time") or []
        probs = hourly.get("precipitation_probability") or []
        temps = hourly.get("temperature_2m") or []
        now_h = str(cur.get("time", ""))[:13]
        idx = [i for i, t in enumerate(times) if t[:13] >= now_h][:12]
        out["hourly12"] = [{
            "time": times[i][11:16],
            "temp_c": temps[i] if i < len(temps) else None,
            "rain_prob": probs[i] if i < len(probs) else None,
        } for i in idx]
        future = [probs[i] for i in idx
                  if i < len(probs) and probs[i] is not None]
        out["rain_prob_12h"] = max(future) if future else None
        # 今日高低溫 + 未來 7 天摘要
        daily = d.get("daily") or {}
        dtimes = daily.get("time") or []
        out["daily7"] = [{
            "date": dtimes[i],
            "weather_text": _WEATHER_TEXT.get(
                (daily.get("weather_code") or [None] * len(dtimes))[i], "—"),
            "hi_c": (daily.get("temperature_2m_max") or [None] * len(dtimes))[i],
            "lo_c": (daily.get("temperature_2m_min") or [None] * len(dtimes))[i],
            "rain_prob": (daily.get("precipitation_probability_max")
                          or [None] * len(dtimes))[i],
        } for i in range(min(7, len(dtimes)))]
        if out["daily7"]:
            out["today_hi_c"] = out["daily7"][0]["hi_c"]
            out["today_lo_c"] = out["daily7"][0]["lo_c"]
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
                "logo": c.get("team", {}).get("logo", ""),
                "abbr": c.get("team", {}).get("abbreviation", ""),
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
    """其他運動（進娛樂分頁才搜尋）：ESPN 公開 scoreboard。

    只保留今天（台北）進行中或已結束的比賽；未開打的未來賽程
    （例如 MLB 明年 2 月、英超未開踢場次顯示 0-0）不列出，
    頁面只留搜尋框。
    """
    leagues = [("baseball/mlb", "棒球", "MLB"),
               ("football/nfl", "美式足球", "NFL"),
               ("soccer/eng.1", "足球", "英超")]
    today = now_taipei().strftime("%m/%d")
    events, ok = [], False
    for path, sport, league in leagues:
        try:
            for e in _espn_events(path, sport, league):
                if e.get("state") in ("in", "post") and \
                        str(e.get("time_taipei", "")).startswith(today):
                    events.append(e)
            ok = True
        except Exception:
            continue
    if not ok:
        return None
    return {"events": events, "source": "ESPN",
            "source_url": "https://www.espn.com/scores",
            "data_time": now_taipei().strftime("%Y-%m-%d %H:%M")}


def _yahoo_history(symbol: str, days_range: str = "3mo"):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           + urllib.parse.quote(symbol) + f"?range={days_range}&interval=1d")
    d = _get_json(url)
    res = d["chart"]["result"][0]
    stamps = res.get("timestamp") or []
    closes = (res.get("indicators", {}).get("quote", [{}])[0]
              .get("close") or [])
    series = []
    for ts, c in zip(stamps, closes):
        if c is None:
            continue
        day = datetime.fromtimestamp(ts, TAIPEI).strftime("%Y-%m-%d")
        series.append([day, float(c)])
    return series


def fetch_history():
    """近 90 日走勢：匯率（USDTWD/JPYTWD/EURTWD）、原油、金價（Yahoo Finance）。"""
    symbols = {"usd": "USDTWD=X", "jpy": "JPYTWD=X", "eur": "EURTWD=X",
               "wti": "CL=F", "brent": "BZ=F", "gold": "GC=F"}
    out = {"source": "Yahoo Finance", "source_url": "https://finance.yahoo.com",
           "data_time": now_taipei().strftime("%Y-%m-%d %H:%M"), "series": {}}
    for key, sym in symbols.items():
        try:
            s = _yahoo_history(sym)
            if len(s) >= 10:
                out["series"][key] = s
        except Exception:
            continue
    return out if out["series"] else None


def _fetch_freeway_tdx():
    """TDX 國道即時路況（需免費註冊 key，放 GitHub Secrets，不進 repo）。

    環境變數 TDX_CLIENT_ID / TDX_CLIENT_SECRET 有設定才啟用；
    無 key 時 TDX 一律回 401，所以不嘗試。
    """
    cid, secret = os.environ.get("TDX_CLIENT_ID"), os.environ.get("TDX_CLIENT_SECRET")
    if not cid or not secret:
        return None
    import urllib.parse
    body = urllib.parse.urlencode({
        "grant_type": "client_credentials", "client_id": cid,
        "client_secret": secret}).encode()
    req = urllib.request.Request(
        "https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token",
        data=body, headers={**UA, "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        token = json.load(resp)["access_token"]
    url = ("https://tdx.transportdata.tw/api/basic/v2/Road/Traffic/Live/Highway"
           "?%24top=3000&%24format=JSON")
    req = urllib.request.Request(url, headers={**UA, "Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.load(resp)
    sections = []
    def walk(node):
        if isinstance(node, dict):
            speed = None
            for k in ("TravelSpeed", "Speed", "AvgSpeed"):
                try:
                    speed = float(node.get(k))
                    break
                except (TypeError, ValueError):
                    continue
            if speed is not None and 0 <= speed <= 130:
                name = (node.get("SectionName") or node.get("RoadName")
                        or node.get("SectionID") or "路段")
                sections.append({"name": str(name), "speed": speed})
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(payload)
    if not sections:
        return None
    sections.sort(key=lambda x: x["speed"])
    return {"slowest": sections[:8], "total": len(sections),
            "source": "交通部 TDX 國道即時路況",
            "source_url": "https://tdx.transportdata.tw",
            "data_time": now_taipei().strftime("%Y-%m-%d %H:%M")}


def fetch_freeway():
    """國道即時路段速率：高公局交通資料庫 TISVCloud（免金鑰 XML.gz）。

    依序嘗試已知檔案位置；全部失敗回傳 None，頁面改連 1968 官方頁。
    解析 SectionLive 類 XML：找含 Speed 的路段節點，取最慢路段。
    """
    import gzip
    import xml.etree.ElementTree as ET

    try:
        tdx = _fetch_freeway_tdx()
        if tdx:
            return tdx
    except Exception:
        pass

    # data.gov.tw 資料集 37658/37662/37652 的正式資源檔名為 .xml（非 .xml.gz）
    urls = [
        "https://tisvcloud.freeway.gov.tw/history/motc20/LiveTraffic.xml",
        "https://tisvcloud.freeway.gov.tw/history/motc20/VDLive.xml",
        "https://tisvcloud.freeway.gov.tw/history/motc20/Section.xml",
        "https://tisvcloud.freeway.gov.tw/history/motc20/Section.xml.gz",
    ]
    errors = []
    for url in urls:
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read()
            try:
                text = gzip.decompress(raw).decode("utf-8", "replace")
            except Exception:
                text = raw.decode("utf-8", "replace")
            root = ET.fromstring(text)
            sections = []
            for el in root.iter():
                tag = el.tag.split("}")[-1]
                if tag not in ("SectionLive", "Section", "VDLive", "LiveTraffic", "SectionData"):
                    continue
                fields = {c.tag.split("}")[-1]: (c.text or "").strip()
                          for c in el.iter() if c is not el}
                speed = None
                for k in ("Speed", "AvgSpeed", "TravelSpeed", "speed"):
                    try:
                        speed = float(fields.get(k, ""))
                        break
                    except (TypeError, ValueError):
                        continue
                if speed is None or speed < 0 or speed > 130:
                    continue
                name = (fields.get("SectionName") or fields.get("RoadName")
                        or fields.get("SectionID") or fields.get("VDID") or "路段")
                sections.append({"name": name, "speed": speed})
            if sections:
                sections.sort(key=lambda s: s["speed"])
                return {"slowest": sections[:8], "total": len(sections),
                        "source": "高公局交通資料庫 TISVCloud",
                        "source_url": "https://tisvcloud.freeway.gov.tw",
                        "data_time": now_taipei().strftime("%Y-%m-%d %H:%M")}
        except Exception as e:
            errors.append(f"{url} -> {type(e).__name__}: {e}")
            continue
    return {"slowest": [], "errors": errors,
            "source": "高公局交通資料庫 TISVCloud",
            "source_url": "https://tisvcloud.freeway.gov.tw",
            "data_time": now_taipei().strftime("%Y-%m-%d %H:%M")}

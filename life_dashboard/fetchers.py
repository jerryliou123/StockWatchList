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


def _get_bytes(url: str, timeout: int = TIMEOUT):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _get_json(url: str, timeout: int = TIMEOUT):
    return json.loads(_get_bytes(url, timeout).decode("utf-8", "replace"))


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


# ---- 國際新聞（白名單：國際通訊社 + 公共媒體 RSS）----
# 篩選原則：只收國際通訊社與公共廣播媒體的官方 RSS；不收政黨/政治傾向
# 鮮明媒體、內容農場、論壇、未具名爆料與純評論/社論。Reuters/AP/AFP/NHK
# 目前無公開可用 RSS（實測 401/403/連不上），有公開 feed 時再加入白名單。
NEWS_SOURCES = [
    {"name": "中央社 CNA", "url": "https://feeds.feedburner.com/rsscna/intworld",
     "lang": "zh", "kind": "通訊社", "boost_h": 3},
    {"name": "BBC 中文", "url": "https://feeds.bbci.co.uk/zhongwen/trad/rss.xml",
     "lang": "zh", "kind": "公共媒體", "boost_h": 2},
    {"name": "BBC World", "url": "https://feeds.bbci.co.uk/news/world/rss.xml",
     "lang": "en", "kind": "公共媒體", "boost_h": 0},
    {"name": "DW 德國之聲", "url": "https://rss.dw.com/xml/rss-en-world",
     "lang": "en", "kind": "公共媒體", "boost_h": 0},
    {"name": "UN News 聯合國新聞",
     "url": "https://news.un.org/feed/subscribe/en/news/all/rss.xml",
     "lang": "en", "kind": "國際組織", "boost_h": 0},
    {"name": "NPR", "url": "https://feeds.npr.org/1004/rss.xml",
     "lang": "en", "kind": "公共媒體", "boost_h": 0},
    {"name": "PBS NewsHour", "url": "https://www.pbs.org/newshour/feeds/rss/headlines",
     "lang": "en", "kind": "公共媒體", "boost_h": 0},
    {"name": "CBC News", "url": "https://www.cbc.ca/cmlink/rss-world",
     "lang": "en", "kind": "公共媒體", "boost_h": 0},
    {"name": "Yonhap 韓聯社", "url": "https://en.yna.co.kr/RSS/news.xml",
     "lang": "en", "kind": "通訊社", "boost_h": 0},
]

_CLICKBAIT = ("驚呆", "震驚", "必看", "嚇壞", "傻眼", "曝光！", "快看",
              "you won't believe", "shocking", "mind-blowing", "jaw-dropping")
_OPINION = ("社論", "評論：", "專欄", "opinion:", "opinion |", "commentary:",
            "editorial:", "analysis:")
_CATEGORY_KEYWORDS = [
    ("氣候災害", ("地震", "颱風", "颶風", "洪水", "水災", "野火", "氣候", "乾旱",
                  "earthquake", "hurricane", "typhoon", "flood", "wildfire",
                  "climate", "drought", "storm", "tsunami", "volcano")),
    ("科技", ("晶片", "半導體", "人工智慧", "太空", "火箭", "衛星", "網路攻擊",
              "chip", "semiconductor", "artificial intelligence", " ai ",
              "space", "rocket", "satellite", "cyber", "nasa", "tech")),
    ("經濟", ("經濟", "股市", "通膨", "利率", "央行", "貿易", "關稅", "油價",
              "economy", "economic", "stock", "inflation", "interest rate",
              "central bank", "trade", "tariff", "oil price", "gdp", "market")),
    ("國際政治", ("總統", "選舉", "戰爭", "停火", "外交", "制裁", "峰會", "政府",
                  "president", "election", "war", "ceasefire", "diplomat",
                  "sanction", "summit", "government", "minister", "military",
                  "troops", "peace")),
]


def _news_category(title: str, summary: str) -> str:
    title_low, text = title.lower(), f" {title} {summary} ".lower()
    best, best_score = "其他國際", 0
    for cat, words in _CATEGORY_KEYWORDS:
        score = sum(2 if w in title_low else 1 for w in words if w in text)
        if score > best_score:
            best, best_score = cat, score
    return best


def _strip_html(text: str) -> str:
    import html as _html
    import re as _re
    text = _re.sub(r"<[^>]+>", " ", text or "")
    return " ".join(_html.unescape(text).split())


def _feed_image(el, fields):
    """從 RSS item 抓縮圖：media:content/thumbnail、enclosure、image、
    itunes:image，或 description/content 內嵌 <img>。只收 http(s) 圖，
    已知寬度 <200 的追蹤圖不收；多張取最寬的。"""
    import re as _re
    cands = []  # (width, url)
    for node in el.iter():
        tag = node.tag.split("}")[-1]
        url = None
        if tag in ("content", "thumbnail") and node.get("url"):
            medium = (node.get("medium") or "").lower()
            typ = (node.get("type") or "").lower()
            if medium in ("", "image") or typ.startswith("image"):
                url = node.get("url")
        elif tag == "enclosure" and node.get("url"):
            if (node.get("type") or "").lower().startswith("image"):
                url = node.get("url")
        elif tag == "image":
            url = node.get("href") or node.get("url") or (node.text or "").strip()
        if url and url.startswith("http"):
            try:
                width = int(node.get("width") or 0)
            except Exception:
                width = 0
            if width and width < 200:
                continue
            cands.append((width, url.strip()))
    if not cands:
        for key in ("description", "summary", "content", "encoded"):
            m = (_re.search(r'<img[^>]+src="([^"]+)"',
                            fields.get(key) or "", _re.I)
                 or _re.search(r"<img[^>]+src='([^']+)'",
                               fields.get(key) or "", _re.I))
            if m and m.group(1).startswith("http"):
                cands.append((0, m.group(1).strip()))
                break
    if not cands:
        return ""
    cands.sort(key=lambda x: x[0], reverse=True)
    return cands[0][1]


def _parse_feed(raw: bytes):
    """解析 RSS 2.0 / Atom，回傳 [{title, link, summary, image, published}]。"""
    import gzip
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime

    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    root = ET.fromstring(raw)
    atom = "{http://www.w3.org/2005/Atom}"
    items = []
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        fields = {}
        for child in el:
            ctag = child.tag.split("}")[-1]
            if ctag == "link" and child.get("href"):
                fields.setdefault("link", child.get("href"))
            elif child.text:
                fields.setdefault(ctag, child.text.strip())
        title = _strip_html(fields.get("title", ""))
        link = (fields.get("link") or "").strip()
        if not title or not link.startswith("http"):
            continue
        summary = _strip_html(fields.get("description") or fields.get("summary")
                              or fields.get("content") or "")
        published = None
        for key in ("pubDate", "published", "updated", "date"):
            val = fields.get(key)
            if not val:
                continue
            try:
                published = parsedate_to_datetime(val)
            except Exception:
                try:
                    published = datetime.fromisoformat(
                        val.replace("Z", "+00:00"))
                except Exception:
                    published = None
            if published:
                break
        if published is not None and published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        items.append({"title": title, "link": link,
                      "summary": summary[:220],
                      "image": _feed_image(el, fields),
                      "published": published})
    return items


def _title_tokens(title: str):
    import re as _re
    low = title.lower()
    words = set(_re.findall(r"[a-z0-9]{3,}", low))
    zh = _re.findall(r"[\u4e00-\u9fff]", low)
    words |= {"".join(zh[i:i + 2]) for i in range(len(zh) - 1)}
    return words


def fetch_news(max_items: int = 60):
    """抓白名單 RSS → 篩選（48h 內、去聳動/評論）→ 去重合併多來源 → 排序。

    中文來源（中央社/BBC 中文）排序加權提前，方便閱讀；顯示時間仍是實際
    發布時間。全部來源失敗回傳 None。
    """
    now = now_taipei()
    cutoff = now - timedelta(hours=48)
    collected, source_status = [], []
    for src in NEWS_SOURCES:
        try:
            req = urllib.request.Request(src["url"], headers=UA)
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                raw = resp.read()
            entries = _parse_feed(raw)
            kept = 0
            for e in entries:
                pub = e["published"]
                if pub is None:
                    continue
                pub_tp = pub.astimezone(TAIPEI)
                if pub_tp < cutoff or pub_tp > now + timedelta(hours=2):
                    continue
                low = e["title"].lower()
                if any(w in low for w in _CLICKBAIT):
                    continue
                if any(w in low for w in _OPINION):
                    continue
                if len(e["title"]) < 8:
                    continue
                e.update({"source": src["name"], "lang": src["lang"],
                          "published_tp": pub_tp, "boost_h": src["boost_h"]})
                collected.append(e)
                kept += 1
            source_status.append({"name": src["name"], "kind": src["kind"],
                                  "lang": src["lang"], "ok": True,
                                  "count": kept})
        except Exception as exc:
            source_status.append({"name": src["name"], "kind": src["kind"],
                                  "lang": src["lang"], "ok": False,
                                  "count": 0,
                                  "error": type(exc).__name__})
    if not collected:
        return None
    # 去重：標題詞彙重疊高視為同一事件，保留排序權重高者為主、其餘列 also
    # 單一來源最多取最新 15 則，避免韓聯社等高頻 feed 洗版
    per_source = {}
    capped = []
    for e in sorted(collected, key=lambda x: x["published_tp"], reverse=True):
        per_source[e["source"]] = per_source.get(e["source"], 0) + 1
        if per_source[e["source"]] <= 15:
            capped.append(e)
    collected = capped
    collected.sort(key=lambda e: (e["published_tp"]
                                  + timedelta(hours=e["boost_h"])),
                   reverse=True)
    merged = []
    for e in collected:
        tokens = _title_tokens(e["title"])
        hit = None
        for m in merged:
            inter = len(tokens & m["_tokens"])
            union = len(tokens | m["_tokens"]) or 1
            contain = inter / (min(len(tokens), len(m["_tokens"])) or 1)
            if inter / union >= 0.35 or contain >= 0.6:
                hit = m
                break
        if hit is None:
            e["_tokens"] = tokens
            e["also"] = []
            merged.append(e)
        elif e["source"] != hit["source"] and all(
                a["source"] != e["source"] for a in hit["also"]):
            hit["also"].append({"source": e["source"], "link": e["link"],
                                "image": e.get("image", "")})
            if not hit.get("image") and e.get("image"):
                hit["image"] = e["image"]
    items = []
    for e in merged[:max_items]:
        items.append({
            "title": e["title"], "link": e["link"], "source": e["source"],
            "lang": e["lang"], "summary": e["summary"],
            "category": _news_category(e["title"], e["summary"]),
            "published": e["published_tp"].strftime("%Y-%m-%d %H:%M"),
            "published_iso": e["published_tp"].isoformat(),
            "also": e["also"],
            "image": e.get("image", ""),
            "multi": 1 + len(e["also"]),
        })
    _fill_news_images(items)
    return {"items": items, "sources": source_status,
            "generated_at": now.strftime("%Y-%m-%d %H:%M"),
            "generated_iso": now.isoformat()}



def _og_image(link: str, source: str) -> str:
    """補抓文章頁 og:image（CNA/DW 的 RSS 不附圖時用）。

    只讀前 64KB（og 在 head 前段），單請求逾時 6 秒，失敗回空字串。
    CNA 全站預設圖 pic_fb.jpg 視為無圖；DW 無 og 時用 hero preload
    圖 ID 拼 _6.jpg（實測慣例，失效就留空）。"""
    import re as _re
    try:
        req = urllib.request.Request(link, headers=UA)
        with urllib.request.urlopen(req, timeout=6) as resp:
            head = resp.read(65536).decode("utf-8", "replace")
    except Exception:
        return ""
    m = (_re.search(r'property="og:image"[^>]*content="([^"]+)"', head)
         or _re.search(r'content="([^"]+)"[^>]*property="og:image"', head)
         or _re.search(r'name="twitter:image"[^>]*content="([^"]+)"', head)
         or _re.search(r'content="([^"]+)"[^>]*name="twitter:image"', head))
    url = m.group(1).strip() if m else ""
    if url and "pic_fb.jpg" in url:
        return ""
    if not url and "DW" in source:
        m2 = _re.search(r'static\.dw\.com/image/(\d+)_', head)
        if m2:
            url = f"https://static.dw.com/image/{m2.group(1)}_6.jpg"
    return url if url.startswith("http") else ""


def _fill_news_images(items):
    """對最終顯示且無圖的 CNA/DW 項目補抓 og:image（併發 4、總量限額）。

    快取 cache/news_img_cache.json 以文章連結為 key（含無圖的負快取），
    7 天清除，避免盤中快照重跑反覆打來源站。任何失敗都留空，不擋新聞。"""
    targets = [it for it in items if not it.get("image")
               and ("CNA" in it["source"] or "DW" in it["source"])][:25]
    if not targets:
        return
    cache_path = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "cache", "news_img_cache.json")
    cache = {}
    try:
        with open(cache_path, encoding="utf-8") as f:
            cache = json.load(f)
    except Exception:
        cache = {}
    now_ts = now_taipei().timestamp()
    cache = {k: v for k, v in cache.items()
             if isinstance(v, dict) and now_ts - v.get("ts", 0) < 7 * 86400}
    todo = []
    for it in targets:
        hit = cache.get(it["link"])
        if hit is not None:
            it["image"] = hit.get("image", "")
        else:
            todo.append(it)
    if todo:
        from concurrent.futures import ThreadPoolExecutor
        try:
            with ThreadPoolExecutor(max_workers=4) as ex:
                results = list(ex.map(
                    lambda it: _og_image(it["link"], it["source"]), todo))
        except Exception:
            results = [""] * len(todo)
        for it, img in zip(todo, results):
            it["image"] = img
            cache[it["link"]] = {"image": img, "ts": now_ts}
    try:
        os.makedirs(os.path.dirname(cache_path), exist_ok=True)
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)
    except Exception:
        pass


def write_news_json(path: str, news: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(news, f, ensure_ascii=False, indent=1)


# ---- 薪資：公司層（公開資訊觀測站非主管全時員工薪資，年度）----
# 行業層（主計總處年薪中位數/平均、月薪中位數）為查證後填入
# data_life/salary.json 的種子資料（每年 11 月底/每月公布，人工更新）；
# 公司層每年 6 月底統一揭示，種子年度落後時自動向 MOPS 抓新年度，
# 抓不到就用種子，不編數字。使用者個人薪資只存在瀏覽器，不經此處。
def _mops_salary_year(roc_year: int):
    """抓上市+上櫃該年度非主管全時員工薪資，回傳 (產業名表, 公司陣列) 或 None。
    公司陣列格式與 salary.json 種子相同：
    [代號, 名稱, 產業索引, 上櫃1/上市0, 員工人數, 平均仟元, 平均年增%, 中位數仟元]"""
    import html as _html
    import re as _re

    def clean(s):
        return _html.unescape(_re.sub(r"<[^>]+>", "", s)).replace("\xa0", "").strip()

    def num(s):
        s = clean(s).replace(",", "").rstrip("%")
        try:
            return float(s)
        except Exception:
            return None

    companies = []
    for typek in ("sii", "otc"):
        data = urllib.parse.urlencode(
            {"step": "1", "firstin": "1", "TYPEK": typek,
             "RYEAR": str(roc_year), "code": ""}).encode()
        req = urllib.request.Request(
            "https://mopsov.twse.com.tw/mops/web/ajax_t100sb15", data=data,
            headers={**UA, "Referer": "https://mopsov.twse.com.tw/mops/web/t100sb15"})
        with urllib.request.urlopen(req, timeout=90) as resp:
            body = resp.read().decode("utf-8", "ignore")
        for row in _re.findall(r"<tr[^>]*>(.*?)</tr>", body, _re.S):
            cells = _re.findall(r"<td[^>]*>(.*?)</td>", row, _re.S)
            if len(cells) < 11:
                continue
            code = clean(cells[1])
            if not _re.fullmatch(r"\d{4}", code):
                continue
            companies.append({
                "industry": clean(cells[0]), "code": code,
                "name": clean(cells[2]), "otc": 1 if typek == "otc" else 0,
                "employees": num(cells[4]), "avg_k": num(cells[5]),
                "avg_yoy": num(cells[7]), "median_k": num(cells[8])})
    if len(companies) < 500:  # 明顯不完整就不用，避免半套資料
        return None
    inds = sorted({c["industry"] for c in companies})
    idx = {n: i for i, n in enumerate(inds)}
    arr = [[c["code"], c["name"], idx[c["industry"]], c["otc"],
            int(c["employees"]) if c["employees"] else None,
            int(c["avg_k"]) if c["avg_k"] else None,
            c["avg_yoy"],
            int(c["median_k"]) if c["median_k"] else None]
           for c in companies]
    return inds, arr


# 職類別薪資：勞動部開放資料 16 個行業別資料集（政府資料開放平臺，
# 每年更新為最新調查年度），按受僱員工人數加權彙總成全行業職類表。
# 與官方全行業表可能小幅差異（未含礦業、部分細格保密未公布）。
_MOL_OCC_CSVS = [
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030089-jka",  # 製造業
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030090-LEO",  # 電力及燃氣
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030091-Fm9",  # 用水及污染整治
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030092-bB0",  # 營建工程
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030093-F0a",  # 批發及零售
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030094-xR6",  # 運輸及倉儲
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030095-O63",  # 住宿及餐飲
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030096-HbR",  # 出版影音及資通訊
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030097-Uz7",  # 金融及保險
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030098-Lwz",  # 不動產
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030099-AJQ",  # 專業科學及技術
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030100-3AF",  # 支援服務
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030101-Q9u",  # 教育
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030102-fI8",  # 醫療保健及社工
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030103-BA5",  # 藝術娛樂休閒
    "https://apiservice.mol.gov.tw/OdService/download/A17000000J-030104-ZDJ",  # 其他服務
]


def _mol_occupations():
    """抓 16 行業職類別薪資 CSV（只取大行業總計列）加權彙總。
    回傳 (調查年度, [[職類, 人數, 7月經常性薪資元, 前年全年薪資所得萬元], ...])
    或 None（任一檔失敗/資料明顯不完整就不用，避免半套）。"""
    import csv as _csv
    import io as _io
    import re as _re

    agg = {}
    year = None
    for url in _MOL_OCC_CSVS:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=60) as resp:
            text = resp.read().decode("utf-8-sig", "ignore")
        rows = [r for r in _csv.DictReader(_io.StringIO(text))
                if _re.fullmatch(r"[A-Z]0{9}", (r.get("行業別") or "").strip())]
        if not rows:
            return None
        for r in rows:
            def num(k):
                v = (r.get(k) or "").strip().replace(",", "")
                try:
                    return float(v)
                except Exception:
                    return None
            y = num("年度")
            if y:
                year = int(y)
            emp = num("7月底受僱員工人數")
            mon = num("7月經常性薪資（金額元）")
            ann_key = [k for k in r if "全年薪資所得" in k]
            ann = num(ann_key[0]) if ann_key else None
            a = agg.setdefault((r.get("職類別") or "").strip(),
                               {"emp": 0.0, "mon_w": 0.0, "ann_w": 0.0, "ann_emp": 0.0})
            if emp and mon:
                a["emp"] += emp
                a["mon_w"] += emp * mon
                if ann:
                    a["ann_w"] += emp * ann
                    a["ann_emp"] += emp
    occs = [[o, int(round(a["emp"])), int(round(a["mon_w"] / a["emp"])),
             round(a["ann_w"] / a["ann_emp"], 1) if a["ann_emp"] else None]
            for o, a in agg.items() if a["emp"] > 0]
    occs.sort(key=lambda x: -x[1])
    if len(occs) < 150 or not any(o[0] == "護理人員" for o in occs):
        return None
    return year, occs


def fetch_salary(seed: dict) -> dict:
    """回傳薪資資料 dict（種子 + 必要時更新公司層/職類別年度）。
    公司薪資每年 6 月底揭示前一年度：7 月起最新年度 = 今年-1，之前 = 今年-2。
    職類別薪資調查每年 5 月底公布前一年度調查：6 月起最新調查年 = 今年-1。"""
    if not seed:
        return {}
    out = dict(seed)
    now = now_taipei()
    occ_latest = now.year - 1 if now.month >= 6 else now.year - 2
    if int(out.get("occupation_year") or 0) < occ_latest:
        try:
            got_occ = _mol_occupations()
        except Exception:
            got_occ = None
        if got_occ and got_occ[0] and got_occ[0] > int(out.get("occupation_year") or 0):
            oy, occs = got_occ
            out["occupations"] = occs
            out["occupation_year"] = oy
            out["occupation_label"] = (
                f"{oy - 1911}年職類別薪資調查：{oy - 1911}年7月平均經常性薪資"
                f"（月薪）與{oy - 1912}年全年平均薪資所得（年薪）")
            out["occupation_fetched"] = now.strftime("%Y-%m-%d")
    latest_year = now.year - 1 if now.month >= 7 else now.year - 2
    if int(out.get("company_year") or 0) < latest_year:
        try:
            got = _mops_salary_year(latest_year - 1911)
        except Exception:
            got = None
        if got:
            inds, arr = got
            out["mops_industries"] = inds
            out["companies"] = arr
            out["company_year"] = latest_year
            out["company_label"] = (
                f"{latest_year - 1911}年度上市櫃公司非擔任主管職務之"
                "全時員工薪資（平均數/中位數，仟元）")
            out["company_fetched"] = now.strftime("%Y-%m-%d")
    return out


# ---------- 經濟/房市指標 + 中油零售油價 ----------
import re as _re

def _roc_date(s):
    s = str(s).strip()
    if len(s) == 7 and s.isdigit():
        return f"{int(s[:3]) + 1911:04d}-{s[3:5]}-{s[5:7]}"
    return s

def fetch_cpc_oil():
    """中油零售牌價（官方 open data）+ 近 13 週歷史（官方歷史 web service）。
    回傳 {fuels:[{key,label,price}], effective, next_announced, history:{key:[[date,price]...]}, weekly_change:{key:diff}}"""
    data = _get_json("https://vipmbr.cpc.com.tw/openData/MainProdListPrice", timeout=15)
    want = [("92", "92無鉛"), ("95", "95無鉛"), ("98", "98無鉛"), ("diesel", "超級柴油")]
    names = {"92": "92無鉛汽油", "95": "95無鉛汽油", "98": "98無鉛汽油", "diesel": "超級柴油"}
    fuels, effective = [], ""
    for key, label in want:
        for r in data:
            if r.get("型別名稱") == "汽柴油零售" and r.get("產品名稱") == names[key]:
                fuels.append({"key": key, "label": label, "price": float(r["參考牌價_金額"])})
                effective = _roc_date(r.get("牌價生效日期", ""))
                break
    if len(fuels) != 4:
        raise RuntimeError("CPC fuels incomplete")
    # 歷史週價（prodid 1=92,2=95,3=98,4=柴油）
    history, weekly = {}, {}
    for (key, _label), pid in zip(want, (1, 2, 3, 4)):
        try:
            raw = _get_bytes(
                "https://vipmbr.cpc.com.tw/CPCSTN/ListPriceWebService.asmx/"
                f"getCPCMainProdListPrice_Historical?prodid={pid}", timeout=20).decode("utf-8", "ignore")
            rows = []
            for m in _re.finditer(r"<牌價生效時間>(\d{4}-\d{2}-\d{2})[^<]*</牌價生效時間>\s*<產品名>[^<]*</產品名>\s*<參考牌價>([\d.]+)</參考牌價>", raw):
                rows.append((m.group(1), float(m.group(2))))
            rows = sorted(dict(rows).items())[-13:]
            history[key] = [[d, p] for d, p in rows]
            if len(rows) >= 2:
                weekly[key] = round(rows[-1][1] - rows[-2][1], 2)
        except Exception:
            history[key] = []
    today = datetime.now(TAIPEI).strftime("%Y-%m-%d")
    return {"fuels": fuels, "effective": effective,
            "next_announced": effective > today if effective else False,
            "history": history, "weekly_change": weekly,
            "source": "台灣中油官方 open data（牌價）", "url": "https://www.cpc.com.tw/"}

def fetch_econ_indicators():
    """CPI 年增率 / 失業率（主計總處新聞稿標題）/ 央行重貼現率（官網利率表）。
    各自獨立 try，抓不到的 key 不回傳（頁面用種子值）。"""
    out = {}
    try:
        html = _get_bytes("https://www.dgbas.gov.tw/News.aspx?n=3602&sms=10980&_CSN=133",
                          timeout=15).decode("utf-8", "ignore")
        m = _re.search(r"(\d+)年(\d+)月消費者物價指數\(CPI\)年增率(漲|跌)([\d.]+)[％%]", html)
        if m:
            out["cpi"] = {"value": float(m.group(4)) * (1 if m.group(3) == "漲" else -1),
                          "period": f"{int(m.group(1)) + 1911}年{int(m.group(2))}月"}
    except Exception:
        pass
    try:
        html = _get_bytes("https://www.dgbas.gov.tw/News.aspx?n=3602&sms=10980&_CSN=125",
                          timeout=15).decode("utf-8", "ignore")
        m = _re.search(r"失業率為\s*([\d.]+)%", html)
        mp = _re.search(r"(\d+)年(\d+)月[^<]{0,30}?失業率", html)
        if m:
            out["unemployment"] = {"value": float(m.group(1)),
                "period": f"{int(mp.group(1)) + 1911}年{int(mp.group(2))}月" if mp else ""}
    except Exception:
        pass
    try:
        html = _get_bytes("https://www.cbc.gov.tw/tw/lp-640-1.html",
                          timeout=15).decode("utf-8", "ignore")
        m = _re.search(r"(\d{4}/\d{1,2}/\d{1,2})\s*</t[dh]>\s*<t[dh][^>]*>\s*([\d.]+)", html)
        if m and 0 < float(m.group(2)) < 10:
            out["rediscount"] = {"value": float(m.group(2)), "period": m.group(1).replace("/", "-") + " 生效"}
    except Exception:
        pass
    return out

def fetch_commodities():
    """比特幣/天然氣/銅（Yahoo chart，帶 UA、query1/query2 輪替）。"""
    syms = [("btc", "BTC-USD", "比特幣 BTC", "美元"), ("ng", "NG=F", "天然氣期貨", "美元/MMBtu"),
            ("hg", "HG=F", "銅期貨", "美元/磅")]
    out = {}
    for key, sym, label, unit in syms:
        for host in ("query1", "query2"):
            try:
                d = _get_json(f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}?range=3mo&interval=1d",
                              timeout=15)
                r = d["chart"]["result"][0]
                meta = r["meta"]
                ts = r.get("timestamp") or []
                closes = (r.get("indicators", {}).get("quote", [{}])[0].get("close") or [])
                series = [[datetime.fromtimestamp(t, TAIPEI).strftime("%Y-%m-%d"), round(c, 4)]
                          for t, c in zip(ts, closes) if c]
                out[key] = {"label": label, "unit": unit,
                            "price": meta.get("regularMarketPrice"),
                            "change_pct": meta.get("regularMarketChangePercent"),
                            "series": series[-90:]}
                break
            except Exception:
                continue
    return out


def _flight_query(token, code, depart=None, ret=None, limit=10):
    """Aviasales prices_for_dates 一次查詢；depart/ret 可為 YYYY-MM-DD 或 YYYY-MM。
    回傳 rows（list）。官方文件：日期接受 YYYY-MM 與 YYYY-MM-DD，
    價格是使用者近48小時搜尋的快取最低價，不是即時可訂價。"""
    q = {"origin": "TPE", "destination": code, "currency": "usd",
         "sorting": "price", "limit": limit, "one_way": "false",
         "unique": "false"}
    if depart:
        q["departure_at"] = depart
    if ret:
        q["return_at"] = ret
    url = ("https://api.travelpayouts.com/aviasales/v3/prices_for_dates?"
           + urllib.parse.urlencode(q))
    req = urllib.request.Request(url, headers={**UA, "X-Access-Token": token})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        payload = json.loads(resp.read().decode("utf-8", "replace"))
    return [r for r in (payload.get("data") or []) if isinstance(r, dict)]


def _row_dates(row):
    dep = str(row.get("departure_at") or "")[:10]
    ret = str(row.get("return_at") or "")[:10]
    return dep, ret


def fetch_flight_prices(flights_cfg, usd_twd=None, today=None):
    """每日機票查價（可選）：Travelpayouts/Aviasales 快取價 API，依出發區間查。

    沒有免費免金鑰的即時票價 API（Skyscanner/Google Flights 都沒有公開免費 API，
    硬爬會被 captcha/擋）；這支需要免費申請的 token，放在 GitHub Secrets 的
    TRAVELPAYOUTS_TOKEN（絕不寫進 repo）。沒設 token 就不抓，頁面用
    data_life/flights.json 的查證種子價並標查價日期，不假裝每日更新。
    價格是 Aviasales 使用者近48小時搜尋的快取最低價，不是即時可訂價。

    查法（指定日期比價）：
    - 彈性日期最低（淡季參考）：每檔 1 請求，不帶日期。
    - 連假區間：最近 3 個未出發區間，每檔帶 departure_at/return_at 精確日期查；
      精確日期無快取價時退回月份查（YYYY-MM），再篩出發/回程在區間 ±3 天內的最低價，
      並記錄實際出發/回程日期。
    目錄（catalog）不每日查。請求上限 150/日，最近區間優先；
    全年逐月趨勢（monthly_trend）每日輪替更新 2 個目的地×12 個月抽樣點。回傳實際更新筆數
    （彈性價 + 各區間價）。"""
    import time as _time
    from datetime import date as _date, timedelta as _td
    token = os.environ.get("TRAVELPAYOUTS_TOKEN", "").strip()
    dests = (flights_cfg or {}).get("destinations", [])
    if not token or not usd_twd:
        return 0
    today = today or now_taipei().strftime("%Y-%m-%d")
    try:
        today_d = _date.fromisoformat(today)
    except Exception:
        today_d = _date.today()
    windows = []
    for w in (flights_cfg or {}).get("windows") or []:
        try:
            dep_d = _date.fromisoformat(str(w.get("depart"))[:10])
        except Exception:
            continue
        if dep_d >= today_d:
            windows.append(w)
    windows.sort(key=lambda w: w["depart"])
    near_windows = windows[:3]
    updated = 0
    requests = 0

    def query(code, depart=None, ret=None, limit=10):
        nonlocal requests
        if requests >= 150:
            return []
        requests += 1
        try:
            rows = _flight_query(token, code, depart, ret, limit)
        except Exception:
            rows = []
        _time.sleep(0.2)
        return rows

    def to_twd(row):
        try:
            twd = int(round(float(row["price"]) * float(usd_twd)))
        except Exception:
            return None
        return twd if 1000 <= twd <= 300000 else None

    dests = [d for d in dests[:25]
             if len((d.get("code") or "").strip()) == 3]
    # 第一輪：彈性最低（淡季參考）全清單
    for dest in dests:
        code = dest["code"].strip().upper()
        rows = query(code, limit=5)
        priced = [(to_twd(r), r) for r in rows]
        priced = [(t, r) for t, r in priced if t]
        if priced:
            twd, row = min(priced, key=lambda x: x[0])
            dep, ret = _row_dates(row)
            dest["current_price_twd"] = twd
            dest["price_date"] = today
            dest["price_depart"] = dep or None
            dest["price_return"] = ret or None
            dest["tax_included"] = True
            dest["source_name"] = "Aviasales 快取價（近48小時搜尋最低）"
            dest["source_url"] = "https://www.aviasales.com/search/TPE" + code + "1"
            dest["travel_dates_note"] = (
                "台北出發來回經濟艙 · 彈性日期快取最低價（美元換算、含稅），"
                "訂票前點 Google Flights 確認即時可訂價與行李")
            updated += 1
    # 第二輪：連假區間價，最近區間優先，
    # 請求上限先到時犧牲較遠區間，不犧牲清單尾巴的目的地
    tasks = []
    for wi, w in enumerate(near_windows):
        for dest in dests:
            tasks.append((wi + 1, dest, w))
    seen = set()
    uniq_tasks = []
    for pri, dest, w in sorted(tasks, key=lambda x: x[0]):
        k = (dest["code"], w["id"])
        if k in seen:
            continue
        seen.add(k)
        uniq_tasks.append((dest, w))
    for dest, w in uniq_tasks:
        code = dest["code"].strip().upper()
        dep_s, ret_s = w["depart"], w["return"]
        rows = query(code, dep_s, ret_s, limit=10)
        cands = []
        for r in rows:
            t = to_twd(r)
            if t:
                cands.append((t, r))
        if not cands:
            # 精確日期無快取：退回月份查，篩區間 ±3 天
            rows = query(code, dep_s[:7], ret_s[:7], limit=30)
            dep_d = _date.fromisoformat(dep_s)
            ret_d = _date.fromisoformat(ret_s)
            for r in rows:
                t = to_twd(r)
                if not t:
                    continue
                rd, rr = _row_dates(r)
                try:
                    rd_d = _date.fromisoformat(rd)
                    rr_d = _date.fromisoformat(rr) if rr else None
                except Exception:
                    continue
                if abs((rd_d - dep_d).days) > 3:
                    continue
                if rr_d and abs((rr_d - ret_d).days) > 3:
                    continue
                cands.append((t, r))
        if not cands:
            continue
        twd, row = min(cands, key=lambda x: x[0])
        rd, rr = _row_dates(row)
        dest.setdefault("window_prices", {})[w["id"]] = {
            "price_twd": twd,
            "source_name": "Aviasales 快取價（近48小時搜尋最低）",
            "source_url": "https://www.aviasales.com/search/TPE" + code + "1",
            "checked_date": today,
            "depart": rd or dep_s,
            "return": rr or ret_s,
            "tax_included": True,
            "note": "指定區間查價（美元換算、含稅），非即時可訂價",
        }
        updated += 1
    # 第三輪：全年逐月趨勢輪替更新（每日 2 個目的地，依日期輪替，12 個月抽樣：
    # 每月15日出發、22日回；月份查快取價篩出發15±3天/回程22±3天最低）
    try:
        from datetime import date as _d2
        _yr = today_d.year if today_d.month < 12 else today_d.year + 1
        _start = (today_d.toordinal() * 2) % max(1, len(dests))
        for _off in range(min(2, len(dests))):
            dest = dests[(_start + _off) % len(dests)]
            code = dest["code"].strip().upper()
            months = []
            for mo in range(1, 13):
                dep_s = f"{_yr}-{mo:02d}-15"; ret_s = f"{_yr}-{mo:02d}-22"
                if _d2.fromisoformat(dep_s) < today_d:
                    continue
                rows = query(code, dep_s[:7], ret_s[:7], limit=30)
                dep_d = _d2.fromisoformat(dep_s); ret_d = _d2.fromisoformat(ret_s)
                cands = []
                for r in rows:
                    t = to_twd(r)
                    if not t:
                        continue
                    rd, rr = _row_dates(r)
                    try:
                        if abs((_d2.fromisoformat(rd) - dep_d).days) > 3:
                            continue
                        if rr and abs((_d2.fromisoformat(rr) - ret_d).days) > 3:
                            continue
                    except Exception:
                        continue
                    cands.append(t)
                if cands:
                    months.append([f"{_yr}-{mo:02d}", min(cands), None])
            if len(months) >= 6:
                dest["monthly_trend"] = {
                    "checked": today,
                    "source": "Aviasales 快取價（近48小時搜尋最低）",
                    "method": "每月15日出發、22日回（7晚）抽樣最低來回含稅",
                    "months": months,
                }
                updated += 1
    except Exception:
        pass
    return updated

#!/usr/bin/env python3
"""台股／美股觀察清單每日產生器（紙上觀察，不是買進推薦）。

用法：
    python run_daily.py --market all     # 台股＋美股
    python run_daily.py --market tw      # 只跑台股 -> output/tw.html
    python run_daily.py --market us      # 只跑美股 -> output/us.html
    python run_daily.py --market tw --no-download   # 只用 cache/ 快取

資料：Yahoo Finance 日線（公開非官方，還原價）＋ 證交所/櫃買官方外資買賣超（台股）。
未收盤的盤中 K 棒會自動剔除；頁面標示實際資料日期。
"""
import argparse
import csv
import math
import os
import re
import sys
from datetime import datetime, timedelta, timezone

# 台北固定 UTC+8（無夏令時間），不依賴 tzdata 套件（Windows 預設沒有）
TAIPEI = timezone(timedelta(hours=8))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from watchlist.all_tw import fetch_all_tw
from watchlist.all_us import fetch_all_us
from watchlist.aux import aux_levels
from watchlist.chips import fetch_chips
from watchlist.data import fetch_foreign_map, fetch_yahoo
from watchlist.indicators import enrich
from watchlist.indices import fetch_tw_extra_indices
from watchlist.i18n import company_desc_en, translate_industry
from watchlist.render import render_page
from watchlist.strategies import (candidate_indicators, exclusion_reasons,
                                  indicator_score, reference_prices,
                                  reversal_reasons, reversal_score,
                                  reversal_signal_type, scan_candidates,
                                  scan_reversal_paper, settle, trend_score)

PKG = os.path.dirname(os.path.abspath(__file__))
# 趨勢股 16 檔（台美一致，放在題材輪動與 A級之間）：大型權值股趨勢強弱參考，
# 趨勢分與右下角評分不同（見 strategies.trend_score），不是進場訊號。
# 美股為最早指定的 16 檔；台股為權值股（半導體/AI/金融/電信/航運代表）。
TREND16 = {
    "tw": ["2330", "2454", "2317", "2308", "2303", "3711", "2382", "3231",
           "2345", "3008", "2891", "2881", "2412", "2603", "2376", "6669"],
    "us": ["NVDA", "SPCX", "ANT", "MU", "TSM", "GOOGL", "MSFT", "AAPL",
           "AMZN", "META", "AVGO", "AMD", "TSLA", "BRK.B", "JPM", "LLY"],
}
CHART_DAYS = 260


def _safe(fn, arg):
    try:
        rows, foreign = fn(arg)
        return rows, foreign, None
    except Exception as e:  # noqa: BLE001
        return None, None, e


def load_universe(market):
    path = os.path.join(PKG, "data", f"{market}_universe.csv")
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def stock_payload(code, name, industry, desc, rows, industry_en='', desc_en='', foreign=None, yahoo=''):
    tail = rows[-CHART_DAYS:]
    offset = len(rows) - len(tail)
    last = rows[-1]
    return {
        "code": code, "name": name, "industry": industry, "desc": desc, "yahoo": yahoo,
        "industry_en": industry_en or translate_industry(industry),
        "desc_en": desc_en or company_desc_en(name, industry),
        "spark": [round(r["close"], 2) for r in rows[-30:]],
        "last_date": str(last["date"]), "close": round(last["close"], 2),
        "ema9": round(last["ema9"], 2),
        "rsi14": round(last["rsi14"], 1) if last["rsi14"] == last["rsi14"] else None,
        # 台股外資小標（證交所/櫃買官方，單位：張）；美股/指數為 None，卡片不顯示
        "foreign": foreign,
        "gain_pct": round(last["gain"] * 100, 2) if "gain" in last and not math.isnan(last["gain"]) else None,
        "k": round(last["k"], 1) if last["k"] == last["k"] else None,
        "d": round(last["d"], 1) if last["d"] == last["d"] else None,
        "offset": offset,
        # 價格取 2 位小數、量取整數：頁面檔案明顯變小、載入更快，圖表精度不受影響
        "ohlc": [[str(r["date"]), round(r["open"], 2), round(r["high"], 2),
                  round(r["low"], 2), round(r["close"], 2),
                  int(r["volume"] or 0), round(r["ema9"], 2),
                  round(r["ma5"], 2), round(r["ma10"], 2),
                  round(r["ma20"], 2), round(r["ma60"], 2),
                  round(r["k"], 1), round(r["d"], 1)] for r in tail],
        "aux": aux_levels(rows),
    }


INDEX_NAME_EN = {"^TWII": "TAIEX", "^TW50": "Taiwan 50", "^TWOII": "TPEx Index",
                 "TXF": "TAIEX Futures (near month)",
                 "^GSPC": "S&P 500", "^IXIC": "Nasdaq",
                 "^SOX": "Philadelphia Semiconductor (SOX)"}


def index_card(code, name, rows, note, prev_close=None):
    last, prev = rows[-1], rows[-2]
    base = prev_close or prev["close"]
    return {"code": code, "name": name,
            "name_en": INDEX_NAME_EN.get(code, name),
            # 指數自身資料日期：落後全域 data_date 時頁面要標落後，
            # applyLive 也逐檔以此判快照收盤價可否套用（不能用全域
            # data_date 擋掉落後指數的較新快照價，2026-12-29 實例）
            "last_date": str(last["date"]),
            "close": round(last["close"], 2),
            "gain_pct": round((last["close"] / base - 1) * 100, 2),
            "spark": [round(r["close"], 2) for r in rows[-30:]],
            "note": note}


# 題材分組（熱力圖／題材頁／產業篩選共用）：相近產業合併成一類，
# 避免分太多類看不出輪動；卡片上的產業標籤仍保留細分類（如 IC設計服務、CCL材料）。
# 台股：43 個產業主分類合併為 24 個題材（2026-12-22 review）。
TW_THEME_MAP = {
    "IC設計": "IC設計／矽智財", "IC設計服務": "IC設計／矽智財",
    "矽智財": "IC設計／矽智財",
    "CCL": "CCL／材料", "CCL材料": "CCL／材料",
    "PCB": "PCB", "PCB設備耗材": "PCB",
    "晶圓代工": "晶圓代工／矽晶圓", "矽晶圓": "晶圓代工／矽晶圓",
    "記憶體": "記憶體", "記憶體模組": "記憶體",
    "光通訊": "光通訊／化合物半導體", "化合物半導體": "光通訊／化合物半導體",
    "資訊服務": "軟體／資訊服務", "資安": "軟體／資訊服務",
    "軟體": "軟體／資訊服務", "遊戲": "軟體／資訊服務",
    "網通設備": "網通／衛星通訊", "衛星通訊": "網通／衛星通訊",
    "AI伺服器": "AI伺服器／電腦品牌", "電腦品牌": "AI伺服器／電腦品牌",
    "面板": "面板／電子紙", "電子紙": "面板／電子紙",
    "光學鏡頭": "光學鏡頭／電子材料", "電子材料": "光學鏡頭／電子材料",
    "電源供應器": "電源供應器／連接器", "連接器": "電源供應器／連接器",
    "工業電腦": "工業／航太零組件", "工業控制": "工業／航太零組件",
    "滑軌機殼": "工業／航太零組件", "汽車零組件": "工業／航太零組件",
    "無人機": "工業／航太零組件",
    # 以下為獨立題材、不合併（封測／散熱／ABF／被動元件等是台股輪動主角）：
    # 封測、半導體設備、散熱、ABF載板、被動元件、電子通路、金融、航運、電信、生技、傳產
}

# 美股題材細分（2026-12-24 使用者要求接近台股 24 區的細度）：
# 原 8 個大題材拆為 20 區，每區至少 3 檔、無單檔題材（120 檔全覆蓋）。
# 規則順序即優先序：先比對的先贏，關鍵字刻意避開會誤判的泛詞
# （如不用「晶片」泛稱、不用「軟體」泛稱、投行排在銀行前因「投資銀行」含「銀行」）。
US_THEME_RULES = [
    ("AI晶片／算力", ("AI晶片", "GPU", "AI連接", "IP授權")),
    ("記憶體／儲存", ("記憶體", "儲存")),
    ("EDA／光通訊／網通晶片", ("EDA", "光通訊", "網通晶片")),
    ("半導體設備／晶圓代工", ("半導體設備", "測試設備", "晶圓")),
    ("類比／車用／手機晶片", ("類比", "手機晶片", "車用晶片", "電源晶片", "MCU")),
    ("社群／搜尋／廣告", ("社群", "搜尋", "廣告")),
    ("企業軟體／資安", ("資安", "企業軟體", "雲端軟體", "創意軟體", "財稅軟體", "資訊服務")),
    ("雲端／AI平台", ("雲端", "AI模型", "AI數據", "資料庫", "企業IT")),
    ("網通／硬體／電信", ("網通設備", "伺服器", "消費電子", "電信")),
    ("製藥／生技", ("製藥", "生技")),
    ("醫療器材／服務", ("醫療器材", "醫療服務", "生命科學", "健康")),
    ("投行／資產管理／保險", ("投資銀行", "資產管理", "保險")),
    ("銀行", ("銀行",)),
    ("支付／金融科技", ("支付", "消費金融")),
    ("航太／國防／太空", ("航太", "國防", "太空")),
    ("工業／運輸／電動車", ("工程機械", "工業", "鐵路", "農機", "電動車")),
    ("能源／公用事業", ("石油", "天然氣", "電力", "公用", "能源")),
    ("零售／量販／電商", ("零售", "量販", "電商", "居家")),
    ("餐飲／飲料／民生", ("飲料", "食品", "速食", "咖啡", "民生", "菸草")),
    ("平台／旅遊／娛樂", ("串流", "叫車", "外送", "旅遊", "旅宿", "影視", "遊戲")),
]

# 關鍵字比對會誤判的個股，依主分類直接指定題材
US_THEME_OVERRIDE = {
    "健康保險/醫療服務": "醫療器材／服務",  # UNH：健康保險為主，不是金融
    "電商/支付": "零售／量販／電商",        # MELI：電商平台為主
    "電商/雲端": "零售／量販／電商",        # AMZN：電商零售為主，AWS 為輔
    "AI雲端": "AI晶片／算力",              # NBIS/CRWV：GPU 算力基礎設施
    "比特幣/軟體": "支付／金融科技",        # MSTR：比特幣持有＋軟體，歸金融科技
    "銀行/金融": "銀行",                  # JPM：明細含投行/資產管理，但主體是綜合銀行
}

# 大型權值股優先序：熱力圖裡靠左、靠上排（題材區與區內個股都適用），
# 格子大小仍依今日成交額，不因優先序放大。未列入者依成交額排在其後。
LARGE_CAP_PRIORITY = {
    "tw": ["2330", "2454", "2303", "2317", "2308", "3711", "2382", "2891",
           "2881", "2882", "2345", "3008", "2412", "2887", "2883", "2890",
           "2885", "3231", "2376", "6669", "2301", "2603", "2327", "3037",
           "2383", "3653", "3017", "3045", "2408", "2618", "6770", "6488",
           "3661", "3443", "5274", "8299", "2379", "2344", "3189", "8046",
           "7769", "2368", "2313", "2059", "2395", "2357", "8069", "6446",
           "1303", "1301", "2615", "2409", "3481", "3036", "3702", "6285",
           "3491", "3665", "3533", "6213", "6274", "8996", "3324", "2449"],
    "us": ["NVDA", "TSM", "TSLA", "AAPL", "MSFT", "GOOGL", "AMZN", "META",
           "AVGO", "BRK.B", "JPM", "LLY", "WMT", "UNH", "XOM", "V", "MA",
           "COST", "NFLX", "MU", "AMD", "ORCL", "PLTR", "APP", "SPCX",
           "ANT", "GE", "CRM", "ACN", "IBM", "CSCO", "ANET", "DELL", "QCOM",
           "TXN", "AMGN", "MRK", "ABBV", "PEP", "KO", "HD", "PG", "CVX",
           "GEV", "LIN", "RTX", "BA", "CAT", "SHOP", "UBER", "DIS", "BKNG",
           "MELI", "AXP", "GS", "MS", "BAC", "WFC", "C", "BLK", "SCHW",
           "COF", "TMUS", "VZ", "T"],
}


def theme_category(market, industry):
    """題材輪動分組：台美都把相近產業合併成大題材（見 TW_THEME_MAP／US_THEME_RULES）。"""
    main = industry.split("｜")[0]
    if market == "tw":
        return TW_THEME_MAP.get(main, main)
    if main in US_THEME_OVERRIDE:
        return US_THEME_OVERRIDE[main]
    for theme, keys in US_THEME_RULES:
        if any(k in industry for k in keys):
            return theme
    return main


def build(market, refresh=True):
    tz = "Asia/Taipei" if market == "tw" else "America/New_York"
    uni = load_universe(market)
    index_defs = ([("^TWII", "加權指數"), ("^TW50", "台灣50指數"),
                   ("^TWOII", "櫃買指數"), ("TXF", "台指期近月")]
                  if market == "tw" else
                  [("^GSPC", "S&P 500"), ("^IXIC", "Nasdaq"), ("^SOX", "費城半導體 SOX")])
    extra_idx = fetch_tw_extra_indices(refresh=refresh) if market == "tw" else {}
    indices, index_rows = [], {}
    for sym, label in index_defs:
        if sym in extra_idx:
            rows = enrich(extra_idx[sym]["rows"])
        elif market == "tw" and sym != "^TWII":
            continue  # 額外指數抓不到就跳過該卡，不編造
        else:
            rows = enrich(fetch_yahoo(sym, tz, refresh=refresh))
        index_rows[sym] = rows
        last = rows[-1]
        if market == "tw":
            def _ma(v):
                return f"{v:,.0f}" if v == v else "—"
            note = (f"月線 {_ma(last['ma20'])}｜季線 {_ma(last['ma60'])}｜"
                    + ("站上季線" if last["close"] > last["ma60"] else "季線之下，大盤偏弱"))
            if sym in extra_idx:
                note += "｜" + extra_idx[sym]["note_suffix"]
        else:
            note = (f"50日 {last['ma50']:,.0f}｜200日 {last['ma200']:,.0f}｜"
                    + ("站上50/200日" if last["close"] > last["ma50"] and last["close"] > last["ma200"]
                       else "未同時站上50/200日"))
        indices.append(index_card(
            sym, label, rows, note,
            prev_close=(extra_idx.get(sym) or {}).get("prev_same_close")))
    main_index = index_rows[index_defs[0][0]]
    index_close = {r["date"]: r["close"] for r in main_index}
    index_ret20 = {r["date"]: r["ret20"] for r in main_index}
    idx_last = main_index[-1]
    if market == "tw":
        market_ok = idx_last["close"] > idx_last["ma60"]
        market_note = ("大盤站上季線，符合條件者列入觀察。" if market_ok else
                       "大盤偏弱（指數在季線之下），符合條件者先擱置。")
    else:
        market_ok = idx_last["close"] > idx_last["ma50"] and idx_last["close"] > idx_last["ma200"]
        market_note = ("S&P 500 站上 50 日與 200 日均線。" if market_ok else
                       "大盤偏弱（S&P 500 未同時站上 50/200 日均線），符合條件者先擱置。")

    if market == "tw":
        market_ok_by_date = {r["date"]: r["close"] > r["ma60"]
                             for r in main_index if not math.isnan(r["ma60"])}
    else:
        market_ok_by_date = {r["date"]: (r["close"] > r["ma50"]
                                         and r["close"] > r["ma200"])
                             for r in main_index
                             if not math.isnan(r["ma50"])
                             and not math.isnan(r["ma200"])}
    stocks, reversal_all, candidates, candidates_b, unpassed, recent, recent_b, recent_rev, trend16 = {}, [], [], [], [], [], [], [], []
    rotation_rows = []  # (code,name,industry,last_date,gain,amount,gain5,gain20) treemap 用；amount=今日成交額（收盤×量），gain5/20=近5/20日漲跌%
    failures = []
    data_date = None
    # 平行抓取（6 路）縮短每日運行；失敗退回快取，仍失敗記錄不編造
    from concurrent.futures import ThreadPoolExecutor

    # 台股外資：官方逐日全市場一次抓（證交所 T86＋櫃買 dailyTrade），
    # 最近 45 個交易日涵蓋連買/5 日累計與近 30 日紙上訊號；逐日快取，
    # 之後每天只補新的一天（2 個請求），不再逐檔撞 FinMind 免費額度。
    foreign_map = {}
    chips_map = {}
    if market == "tw":
        trading_dates = [r["date"] for r in main_index][-45:]
        foreign_map = fetch_foreign_map(uni, trading_dates, refresh=refresh)
        # 籌碼：三大法人10日＋融資10日＋集保大戶（週），官方全市場逐日抓
        chips_map = fetch_chips(uni, trading_dates[-15:], refresh=refresh)

    def _fetch(u):
        code = u["code"] if market == "tw" else u["ticker"]
        yahoo = u["yahoo"] if market == "tw" else u["yahoo_ticker"]
        rows = fetch_yahoo(yahoo, tz, refresh=refresh)
        foreign = (foreign_map.get(code) or None) if market == "tw" else None
        return rows, foreign

    with ThreadPoolExecutor(max_workers=6) as ex:
        fetched = list(ex.map(lambda u: _safe(_fetch, u), uni))
    for n, (u, (rows, foreign, err)) in enumerate(zip(uni, fetched), 1):
        code = u["code"] if market == "tw" else u["ticker"]
        if err is not None:
            failures.append((code, str(err)[:100]))
            print(f"[{n}/{len(uni)}] {code} 失敗：{err}", file=sys.stderr)
            continue
        rows = enrich(rows, index_close, foreign)
        if not rows or math.isnan(rows[-1]["ma20"]):
            failures.append((code, "歷史資料不足"))
            continue
        data_date = max(data_date or rows[-1]["date"], rows[-1]["date"])
        industry, desc = u["industry_tag_zh"], u["company_desc_zh"]
        industry_en = u.get("industry_tag_en") or translate_industry(industry)
        desc_en = u.get("company_desc_en") or company_desc_en(
            u["name"], industry, industry_en)
        foreign_tag = None
        if market == "tw" and foreign:
            fdates = [d for d in foreign if d <= rows[-1]["date"]]
            if fdates:
                fd = max(fdates)
                foreign_tag = {
                    "date": str(fd),
                    "net_lots": round(foreign[fd] / 1000),
                    "streak": int(rows[-1]["foreign_streak"]),
                    "net5_lots": (round(rows[-1]["foreign_5d"] / 1000)
                                  if rows[-1]["foreign_5d"] == rows[-1]["foreign_5d"] else None),
                }
        stocks[code] = stock_payload(
            code, u["name"], industry, desc, rows, industry_en, desc_en,
            foreign_tag,
            yahoo=(u["yahoo"] if market == "tw" else u["yahoo_ticker"]))
        stocks[code]["theme"] = theme_category(market, industry)
        if market == "tw" and code in chips_map:
            stocks[code]["chips"] = chips_map[code]
        if not math.isnan(rows[-1]["gain"]):
            amount = rows[-1]["close"] * float(rows[-1]["volume"] or 0)
            if not amount or math.isnan(amount):
                amount = rows[-1].get("turnover20") or 0
            def _gain_n(n):
                return (round((rows[-1]["close"] / rows[-1 - n]["close"] - 1) * 100, 2)
                        if len(rows) > n and rows[-1 - n]["close"] else None)
            rotation_rows.append((code, u["name"], theme_category(market, industry),
                                  rows[-1]["date"], rows[-1]["gain"] * 100,
                                  float(amount), _gain_n(5), _gain_n(20)))
        i = len(rows) - 1
        r = rows[i]
        score, comp = reversal_score(rows, i, market.upper())
        sig_type = reversal_signal_type(r)
        qualifies = bool(sig_type and score >= 70)
        status = ("符合條件" if qualifies and market_ok else
                  "符合條件，但大盤偏弱先擱置" if qualifies else "未列入")
        ref = reference_prices(r)
        reversal_all.append({
            "code": code, "name": u["name"], "industry": industry, "desc": desc,
            "industry_en": industry_en, "desc_en": desc_en,
            "score": score, "score_detail": comp, "signal_type": sig_type,
            "close": round(r["close"], 4), "status": status,
            "qualifies": qualifies, "held_back": qualifies and not market_ok,
            "reasons": reversal_reasons(r, market.upper()),
            "exclusion": "" if qualifies else exclusion_reasons(r, score),
            "entry": round(ref["entry"], 4), "stop": round(ref["stop"], 4),
            "t1": round(ref["t1"], 4), "t15": round(ref["t15"], 4),
            "t2": round(ref["t2"], 4), "dual": False,
        })
        # 右下角近30日紙上紀錄（與A/B分開；最新訊號已在上方清單，不重複）
        for s in scan_reversal_paper(rows, market.upper(), market_ok_by_date):
            sig_date = rows[s["_i"]]["date"]
            if sig_date == rows[-1]["date"]:
                continue
            if sig_date < rows[-1]["date"] - timedelta(days=30):
                continue
            latest_close = rows[-1]["close"]
            if s["status"] == "shelved":
                status_zh = "擱置未進場（訊號日大盤偏弱，不計損益）"
            elif s["status"] == "abandoned_gap_up":
                status_zh = f"已放棄（隔日開盤 {s['entry_price']} 跳空高開>5%）"
            elif s["status"] == "open":
                unreal = (latest_close / s["entry_price"] - 1) * 100
                status_zh = (f"持有中第{s['hold_days']}日，紙上進場 {s['entry_price']}，"
                             f"最新收盤 {latest_close:.2f}（{unreal:+.1f}%）")
            elif s["status"] == "closed":
                status_zh = f"已結算：{s['result']} {s['net_return_pct']:+.2f}%"
            else:
                status_zh = "待進場（隔日開盤判斷）"
            recent_rev.append({
                "code": code, "name": u["name"], "industry": industry,
                "desc": desc, "industry_en": industry_en, "desc_en": desc_en,
                "signal_date": str(sig_date),
                "signal_type": s["signal_type"], "score": s["score"],
                "close": s["close"], "entry_ref": s["entry_ref"],
                "entry_date": s["entry_date"], "entry_price": s["entry_price"],
                "stop": s["stop"], "target": s["target"],
                "status": s["status"], "status_zh": status_zh,
                "result": s["result"], "net_return_pct": s["net_return_pct"],
                "hold_days": s["hold_days"], "reasons": s["reasons"],
                "dual": False,
            })
        # 候選訊號
        for s in scan_candidates(rows, market.upper()):
            si = s["_i"]
            sig_date = rows[si]["date"]
            ind = candidate_indicators(rows, si, market.upper(),
                                       index_ret20.get(sig_date))
            iscore, idetail = indicator_score(market.upper(), ind)
            passed = iscore >= 40 if s["strategy"] == "US-E06" else True
            # 美股分級：A=US-E06W（分數>=40）；B=US-E06分數<40 或 US-A17對照
            grade, source_zh, hist_win = (s.get("grade", ""), s.get("source_zh", ""),
                                          s.get("hist_win", ""))
            if market == "us":
                if s["strategy"] == "US-E06" and passed:
                    grade, source_zh = "A", "A級｜US-E06W 分數≥40"
                    hist_win = "歷史勝率67.6%（樣本外65.3%）"
                elif s["strategy"] == "US-E06":
                    grade, source_zh = "B", "B級｜US-E06 分數<40（未過門檻）"
                    hist_win = "歷史勝率57.1%（樣本外53.1%）"
                elif s["strategy"] == "US-A17":
                    grade, source_zh = "B", "B級｜US-A17 對照（小賺出場）"
                    hist_win = "歷史勝率70.0%但期望值僅+0.70%（對照組）"
            st = settle(rows, si, s["tp_pct"], s["sl_dist"], s["max_hold"],
                        market.upper())
            ref_close = rows[si]["close"]
            latest_close = rows[-1]["close"]
            if st["status"] == "pending_entry":
                status_zh = "待進場（隔日開盤判斷）"
            elif st["status"] == "abandoned_gap_up":
                status_zh = "已放棄（跳空高開>5%）"
            elif st["status"] == "open":
                unreal = (latest_close / st["entry_price"] - 1) * 100
                status_zh = (f"持有中第{st['hold_days']}日，紙上進場 {st['entry_price']}，"
                             f"最新收盤 {latest_close:.2f}（{unreal:+.1f}%）")
            else:
                status_zh = f"已結算：{st['result']} {st['net_return_pct']:+.2f}%"
            # 止盈/止損是進場後才看的出場價，與進場前的放棄門檻分開：
            # 待進場以訊號日收盤預估，進場後依實際進場價；已放棄未進場不列（None）。
            if st["status"] == "abandoned_gap_up":
                tp_price = sl_price = None
            else:
                base_price = st["entry_price"] or ref_close
                tp_price = round(base_price * (1 + s["tp_pct"]), 4)
                sl_price = round(base_price * (1 - s["sl_dist"]), 4)
            row = {
                "code": code, "name": u["name"], "industry": industry, "desc": desc,
            "industry_en": industry_en, "desc_en": desc_en,
                "grade": grade, "source_zh": source_zh,
                "hist_win": hist_win,
                "strategy": s["strategy"] + ("W" if s["strategy"] == "US-E06" and passed else ""),
                "signal_date": str(sig_date), "close": round(ref_close, 4),
                "abandon": round(ref_close * 1.05, 4),
                "tp": tp_price, "sl": sl_price,
                "entry_date": st["entry_date"], "entry_price": st["entry_price"],
                "indicator_score": iscore, "indicator_score_detail": idetail,
                "tags": "、".join(ind["tags_zh"]), "reason": s["reason"],
                "status_zh": status_zh, "status": st["status"],
                "passed": passed, "dual": False,
                "net_return_pct": st["net_return_pct"],
            }
            if sig_date == rows[-1]["date"]:
                if grade == "B":
                    candidates_b.append(row)
                else:
                    candidates.append(row)
            elif sig_date >= rows[-1]["date"] - timedelta(days=30):
                # 近30日紙上紀錄 A/B 分開列，不混算；最新訊號已在上方清單，不重複
                (recent_b if grade == "B" else recent).append(row)
        if code in TREND16[market]:
            trend16.append({
                "code": code, "name": u["name"], "industry": industry, "desc": desc,
            "industry_en": industry_en, "desc_en": desc_en,
                "close": round(r["close"], 4), "gain_pct": round(r["gain"] * 100, 2),
                "trend_score": trend_score(r), "rsi14": round(r["rsi14"], 1),
                "dual": False,
            })
        if n % 20 == 0:
            print(f"[{n}/{len(uni)}] 完成")
    # 指數也放進 stocks 供點開看圖
    for sym, label in index_defs:
        if sym not in index_rows:
            continue
        rows = index_rows[sym]
        stocks[sym] = stock_payload(sym, label, "指數", f"{label} 指數走勢。", rows,
                                    yahoo=sym)

    for _x in reversal_all:
        _x.pop("desc", None); _x.pop("desc_en", None)
    reversal_all.sort(key=lambda x: -x["score"])
    qualifying = [x for x in reversal_all if x["status"] == "符合條件"]
    held = [x for x in reversal_all if x["held_back"]]
    reversal_list = qualifying + held
    # 雙訊號：右下角符合條件（非擱置）＋候選最新待進場
    cand_codes = {x["code"] for x in candidates if x["status"] == "pending_entry"}
    dual_codes = {x["code"] for x in qualifying} & cand_codes
    for lst in (reversal_list, candidates):
        for x in lst:
            x["dual"] = x["code"] in dual_codes
    recent.sort(key=lambda x: x["signal_date"], reverse=True)
    recent_b.sort(key=lambda x: x["signal_date"], reverse=True)

    def _paper_note(rows_recent, label):
        settled = [x for x in rows_recent if x["status"] == "closed"]
        if not settled:
            return ""
        wins = [x for x in settled if (x["net_return_pct"] or 0) > 0]
        avg = sum(x["net_return_pct"] for x in settled) / len(settled)
        return (f"{label}近30日已結算 {len(settled)} 筆，勝率 {len(wins)/len(settled)*100:.1f}%，"
                f"平均 {avg:+.2f}%/筆（紙上紀錄，樣本小，不與另一級混算）。")
    paper_note = _paper_note(recent, "A級")
    paper_note_b = _paper_note(recent_b, "B級")
    recent_rev.sort(key=lambda x: x["signal_date"], reverse=True)
    reversal_paper_note = _paper_note(recent_rev, "右下角正式進場")
    # 今日題材輪動（台股＋美股）：依題材分組統計當日漲跌，平均漲幅排序
    rotation, rotation_note = [], ""
    if rotation_rows:
        fresh = [x for x in rotation_rows if x[3] == data_date]
        stale = len(rotation_rows) - len(fresh)
        groups = {}
        for code, name, cat, _d, gain, amount, gain5, gain20 in fresh:
            groups.setdefault(cat, []).append((code, name, gain, amount, gain5, gain20))
        prio = {c: i for i, c in enumerate(LARGE_CAP_PRIORITY[market])}
        for cat, items in groups.items():
            gains = [g for _c, _n, g, _a, _g5, _g20 in items]
            top = max(items, key=lambda x: x[2])
            rotation.append({
                "industry": cat, "industry_en": translate_industry(cat),
                "n": len(items),
                "avg_pct": round(sum(gains) / len(gains), 2),
                "up": sum(1 for g in gains if g > 0),
                "down": sum(1 for g in gains if g < 0),
                "limit_up": sum(1 for g in gains if g >= 9.5),
                "top_code": top[0], "top_name": top[1],
                "top_gain_pct": round(top[2], 2),
                "members": [c for c, _n, _g, _a, _g5, _g20 in sorted(items, key=lambda x: -x[2])],
                # treemap 格子：大小依今日成交額（無市值資料，以成交額代替）；
                # 排序大型權值股優先（靠左靠上），其餘依成交額
                "member_rows": [{"code": c, "name": n,
                                 "gain_pct": round(g, 2),
                                 "gain5_pct": g5, "gain20_pct": g20,
                                 "amount": round(a),
                                 "priority": prio.get(c, 999)}
                                for c, n, g, a, g5, g20 in sorted(
                                    items, key=lambda x: (prio.get(x[0], 999), -x[3]))],
                "amount": round(sum(a for _c, _n, _g, a, _g5, _g20 in items)),
                "priority_rank": min((prio.get(c, 999) for c, _n, _g, _a, _g5, _g20 in items),
                                     default=999),
            })
        # 題材區排序：含前三名權值股的題材靠左上，其餘依題材總成交額；
        # 平均漲跌標在題材標題上，不再用平均漲跌決定位置
        rotation.sort(key=lambda x: (0 if x["priority_rank"] <= 2 else 1,
                                     x["priority_rank"] if x["priority_rank"] <= 2 else 0,
                                     -x["amount"]))
        # 題材輪動描述精簡短版（用戶要求）：只留範圍、紅漲綠跌、格子大小、
        # 點選方式與不是買進依據；細節（平方根縮放、權值股位置、期間切換）
        # 放在 heat_hint 一行，不再整段重複。
        rotation_note = (
            f"觀察池 {len(fresh)} 檔（{data_date}）依題材分區，紅漲綠跌、"
            "格子大小依今日成交額。點股票看詳情、點題材看全部。"
            + (f"另有 {stale} 檔資料較舊未計入。" if stale else "")
            + "僅看輪動方向，不是買進依據。")
    # 載入速度：清單項目不再重複帶公司介紹（stocks 裡有一份，卡片/搜尋改查 stocks）
    for _lst in (reversal_list, candidates, candidates_b, recent, recent_b,
                 recent_rev, trend16):
        for _x in _lst:
            _x.pop("desc", None)
            _x.pop("desc_en", None)
    payload = {
        "rotation": rotation, "rotation_note": rotation_note, "market": market,
        "title": "台股技術分析" if market == "tw" else "美股技術分析",
        "data_date": str(data_date),
        "generated_at": datetime.now(TAIPEI).strftime("%Y-%m-%d %H:%M"),
        "indices": indices, "market_note": market_note, "market_ok": market_ok,
        "reversal": reversal_list,
        "top_scores": [x for x in reversal_all if not x["qualifies"]][:10],
        "candidates": candidates, "candidates_b": candidates_b,
        "candidates_unpassed": unpassed, "graded": True,
        "grade_a_title": ("A級候選訊號（歷史勝率62.8%，紙上觀察）" if market == "tw"
                          else "A級候選訊號（US-E06W，歷史勝率67.6%、樣本外65.3%，紙上觀察）"),
        "grade_b_title": ("B級觀察訊號（歷史勝率約50-55%，不與A級混算）" if market == "tw"
                          else "B級觀察訊號（未過門檻／對照組，不與A級混算）"),
        "recent": recent[:30], "recent_b": recent_b[:30],
        "recent_rev": recent_rev[:30],
        "reversal_paper_note": reversal_paper_note, "trend16": sorted(
            trend16, key=lambda x: TREND16[market].index(x["code"])),
        # 趨勢股描述：不列 16 檔名單、不寫與右下角評分不同（用戶要求精簡）
        "trend_note": (
            "趨勢分看均線排列／斜率、價格相對均線、RSI/MACD、量能、"
            "相對大盤強弱（滿分100），只是大型股趨勢強弱參考，不是進場訊號。"),
        "stocks": stocks,
        # 全部上市股票搜尋清單（普通股+ETF；台股上市櫃、美股各交易所，
        # 2027-01-01 起台美都全市場可搜）。抓取失敗自動退快取/種子，
        # 永遠不擋每日重建（見 watchlist/all_tw.py、all_us.py）
        "all_tw": fetch_all_tw(refresh=refresh) if market == "tw" else None,
        "all_us": fetch_all_us(refresh=refresh) if market == "us" else None,
        "candidate_note": (
"A級 TW-GAP15：跳空上漲>5%收黑（歷史勝率62.8%、樣本外64.6%），隔日開盤進場，+15%止盈、ATR止損、最長20日；指標分數僅參考、不設門檻。" + paper_note
            if market == "tw" else
            "A級 US-E06W：60日漲>20%且RSI2<20且指標分數≥40（歷史勝率67.6%、樣本外65.3%），隔日開盤進場，+10%止盈/-10%止損、最長60日。" + paper_note),
        "grade_b_note": (
            "B級觀察（不與A級混算）：跳空4-5%收黑增量歷史勝率54.5%；"
            "低檔放量長紅7%歷史勝率50.6%。同出場（隔日開盤、跳空>5%放棄、"
            "+15%止盈、ATR止損、最長20日），品質低於A級，紙上觀察累積紀錄。"
            if market == "tw" else
            "B級觀察（不與A級混算）：US-E06指標分數<40（未過門檻）歷史勝率57.1%、"
            "樣本外53.1%、樣本外期望值+0.85%/筆；US-A17對照組勝率70.0%但平均獲利僅"
            "+3.12%、期望值+0.70%/筆（小賺出場，且為搜尋後挑選、證據不足），同列B級。"
            "美股低檔放量長紅尚未回測，不列入，避免套用台股數字。"
            "品質／證據低於A級，紙上觀察累積紀錄。") + paper_note_b,
        "method_note": (
            "右下角反轉：築底結構、量能、均線、外資（台股）、KD/RSI、相對強度評分，門檻70，"
            "防追高過濾（單日漲幅、距月線、量能）在評分後；參考進場為近30日頸線，止損依ATR/築底低點，目標1R/1.5R/2R。"
            "回測（扣成本）：台股勝率約31-38%、最高約45.9%，未達50%標準；美股基準約39-42%，"
            "2R無時間停損變體約53-57%但證據不足。候選策略回測：台股TW-GAP15樣本外勝率約64.5%、"
            "期望值約+4.87%/筆；美股US-E06W樣本外約65.3%、+2.91%/筆。股票池有倖存者偏誤、"
            "參數經搜尋挑選，數字系統性偏樂觀；紙上觀察累積紀錄再評估，不投入真實資金。"
            "資料：Yahoo Finance公開非官方還原價（缺漏日以CNBC日線補齊）、證交所/櫃買官方三大法人與融資、集保結算所股權分散表（週資料）；籌碼乾淨度為參考判讀、未回測，不改策略訊號；輔助畫線未回測驗證。"),
    }
    return payload, failures


def _existing_data_date(path):
    """從既有頁面讀資料日期（只跑單一市場時，入口頁仍誠實標示另一頁日期）。"""
    try:
        with open(path, encoding="utf-8") as f:
            m = re.search(r"資料日期\s*(\d{4}-\d{2}-\d{2})｜產生時間", f.read())
        return m.group(1) if m else None
    except OSError:
        return None


def write_index(out_dir, dates):
    """產生 output/index.html 入口頁，連結台股／美股頁並標示各自資料日期。"""
    cards = []
    for market, label, desc in (
            ("tw", "台股技術分析", "趨勢股 16 檔＋A級候選＋B級觀察＋右下角反轉（來源分級）"),
            ("us", "美股技術分析", "趨勢股 16 檔＋A級候選＋B級觀察＋右下角反轉（來源分級）")):
        date = dates.get(market) or _existing_data_date(
            os.path.join(out_dir, f"{market}.html"))
        if date:
            cards.append(
                f'<a class="card" data-market="{market}" href="{market}.html">'
                f'<h2>{label}</h2><p class="desc">{desc}</p>'
                f'<p class="date">資料日期 {date}</p></a>')
        else:
            cards.append(
                f'<div class="card off" data-market="{market}"><h2>{label}</h2>'
                f'<p class="desc">{desc}</p>'
                f'<p class="date">尚未產生，請先跑一次 '
                f'python run_daily.py --market {market}</p></div>')
    generated = datetime.now(TAIPEI).strftime("%Y-%m-%d %H:%M")
    html = f"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>台股／美股技術分析</title>
<style>
body{{font-family:-apple-system,"PingFang TC","Microsoft JhengHei",sans-serif;
margin:0;padding:24px 16px;background:#f6f7f9;color:#1a1d21}}
main{{max-width:1600px;margin:0 auto;padding:0 20px}} .cards{{display:grid;grid-template-columns:1fr;gap:14px}} @media(min-width:700px){{.cards{{grid-template-columns:1fr 1fr}}}}
h1{{font-size:22px;margin:0 0 6px}} .sub{{color:#5b6470;font-size:14px;margin:0 0 20px}}
.card{{display:block;background:#fff;border:1px solid #e2e6ea;border-radius:14px;
padding:18px;text-decoration:none;color:inherit}}
.card h2{{margin:0 0 6px;font-size:18px}} .card p{{margin:0 0 4px;color:#5b6470;font-size:14px}}
.card .date{{color:#1a1d21;font-weight:600}} .off{{opacity:.65}}
.note{{color:#5b6470;font-size:13px;line-height:1.7}}
@media (prefers-color-scheme:dark){{body{{background:#14171b;color:#e8ebee}}
.card{{background:#1d2126;border-color:#2c323a}}.card .date{{color:#e8ebee}}}}
</style></head><body><main>
<div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
<h1 id="h1">台股／美股技術分析</h1>
<select id="lang" aria-label="Language" onchange="setLang(this.value)">
<option value="zh-Hant">繁體中文</option><option value="en">English</option>
<option value="vi">Tiếng Việt</option><option value="th">ไทย</option>
<option value="es">Español</option><option value="de">Deutsch</option></select></div>
<p class="sub" id="sub">入口頁產生時間 {generated}（台北時間）｜各頁資料日期如下</p>
<div class="cards">{''.join(cards)}</div>
<p class="note" id="note">紙上觀察用，不是買進推薦，也不預測漲跌。策略回測證據不足以投入真實資金，
先累積紙上紀錄再評估。參考進場／止損／止盈為規則計算的參考價格，不是保證成交價。</p>
</main>
<script>
const GEN="{generated}";
const L={{
"zh-Hant":{{h1:"台股／美股技術分析",sub:"入口頁產生時間 "+GEN+"（台北時間）｜各頁資料日期如下",tw:"台股技術分析",usd:"美股技術分析",twd:"趨勢股 16 檔＋A級候選＋B級觀察＋右下角反轉（來源分級）",usdd:"趨勢股 16 檔＋A級候選＋B級觀察＋右下角反轉（來源分級）",date:"資料日期 ",note:"紙上觀察用，不是買進推薦，也不預測漲跌。策略回測證據不足以投入真實資金，先累積紙上紀錄再評估。參考進場／止損／止盈為規則計算的參考價格，不是保證成交價。"}},
en:{{h1:"Taiwan / US Technical Analysis",sub:"Index generated "+GEN+" (Taipei) | Data dates below",tw:"Taiwan Technical Analysis",usd:"US Technical Analysis",twd:"16 Trend Stocks + Grade A + Grade B + Reversal",usdd:"16 Trend Stocks + Grade A + Grade B + Reversal",date:"Data date ",note:"Paper observation only — not a buy recommendation, no price prediction. Evidence is insufficient for real money; accumulate paper records first. Reference entry/stop/target are rule-based reference prices, not guaranteed fills."}},
vi:{{h1:"Phân tích kỹ thuật Đài Loan / Mỹ",sub:"Trang mục lục tạo lúc "+GEN+" (Đài Bắc) | Ngày dữ liệu bên dưới",tw:"Phân tích kỹ thuật Đài Loan",usd:"Phân tích kỹ thuật Mỹ",twd:"16 cổ phiếu xu hướng + Hạng A + Hạng B + Đảo chiều",usdd:"16 cổ phiếu xu hướng + Hạng A + Hạng B + Đảo chiều",date:"Ngày dữ liệu ",note:"Chỉ quan sát trên giấy — không phải khuyến nghị mua. Bằng chứng chưa đủ cho tiền thật; hãy tích lũy hồ sơ giấy trước."}},
th:{{h1:"วิเคราะห์เทคนิคไต้หวัน / สหรัฐ",sub:"สร้างหน้าแรก "+GEN+" (ไทเป) | วันที่ข้อมูลด้านล่าง",tw:"วิเคราะห์เทคนิคไต้หวัน",usd:"วิเคราะห์เทคนิคสหรัฐ",twd:"หุ้นแนวโน้ม 16 ตัว + เกรด A + เกรด B + กลับตัว",usdd:"หุ้นแนวโน้ม 16 ตัว + เกรด A + เกรด B + กลับตัว",date:"วันที่ข้อมูล ",note:"สังเกตบนกระดาษเท่านั้น ไม่ใช่คำแนะนำซื้อ หลักฐานไม่พอสำหรับเงินจริง สะสมบันทึกกระดาษก่อน"}},
es:{{h1:"Análisis técnico de Taiwán / EE. UU.",sub:"Índice generado "+GEN+" ( Taipéi) | Fechas abajo",tw:"Análisis técnico de Taiwán",usd:"Análisis técnico de EE. UU.",twd:"16 en tendencia + Grado A + Grado B + Reversión",usdd:"16 en tendencia + Grado A + Grado B + Reversión",date:"Fecha de datos ",note:"Solo papel: no es recomendación de compra. Evidencia insuficiente para dinero real; acumula registros en papel primero."}},
de:{{h1:"Taiwan / US Technische Analyse",sub:"Index erstellt "+GEN+" (Taipeh) | Datendaten unten",tw:"Taiwan Technische Analyse",usd:"US Technische Analyse",twd:"16 Trendaktien + Stufe A + Stufe B + Umkehr",usdd:"16 Trendaktien + Stufe A + Stufe B + Umkehr",date:"Datendatum ",note:"Nur Papierbeobachtung, keine Kaufempfehlung. Evidenz für echtes Geld unzureichend; erst Papierbilanz sammeln."}}
}};
function setLang(l){{if(!L[l])l="zh-Hant";localStorage.setItem("wl-lang",l);
document.documentElement.lang=l;document.getElementById("lang").value=l;
const d=L[l];document.title=d.h1;document.getElementById("h1").textContent=d.h1;
document.getElementById("sub").textContent=d.sub;document.getElementById("note").textContent=d.note;
document.querySelectorAll(".card").forEach(c=>{{const m=c.dataset.market;
c.querySelector("h2").textContent=m==="tw"?d.tw:d.usd;
const desc=c.querySelector(".desc");if(desc)desc.textContent=m==="tw"?d.twd:d.usdd;
const dt=c.querySelector(".date");if(dt){{const mm=dt.textContent.match(/[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}/);
if(mm)dt.textContent=d.date+mm[0]}}}})}}
setLang(localStorage.getItem("wl-lang")||"zh-Hant");
</script></body></html>
"""
    path = os.path.join(out_dir, "index.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"已產生入口頁 {path}")
    return path


def main():
    ap = argparse.ArgumentParser(description="台股/美股觀察清單每日產生器")
    ap.add_argument("--market", choices=["tw", "us", "all"], default="all")
    ap.add_argument("--no-download", action="store_true",
                    help="只用 cache/ 快取，不連網更新")
    args = ap.parse_args()
    markets = ["tw", "us"] if args.market == "all" else [args.market]
    out_dir = os.path.join(PKG, "output")
    os.makedirs(out_dir, exist_ok=True)
    dates = {}
    for market in markets:
        print(f"=== {market.upper()} ===")
        payload, failures = build(market, refresh=not args.no_download)
        html = render_page(payload)
        path = os.path.join(out_dir, f"{market}.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"資料日期 {payload['data_date']}｜右下角 {len(payload['reversal'])} 檔｜"
              f"A級 {len(payload['candidates'])} 檔｜B級 {len(payload.get('candidates_b', []))} 檔｜"
              f"右下角近30日紙上 {len(payload.get('recent_rev', []))} 筆｜"
              f"雙訊號 {sum(1 for x in payload['reversal'] if x['dual'])} 檔")
        if failures:
            print(f"失敗 {len(failures)} 檔：{failures}", file=sys.stderr)
        dates[market] = payload["data_date"]
        print(f"已產生 {path}（{os.path.getsize(path)/1024:.0f} KB），用瀏覽器開啟即可")
    write_index(out_dir, dates)


if __name__ == "__main__":
    main()

"""美股全部上市股票清單（搜尋用，2027-01-01 使用者要求，取代
先前「美股維持 120 池」；比照台股 all_tw.py 做法）。

範圍：Nasdaq / NYSE / NYSE American(AMEX) / NYSE Arca / Cboe BZX /
IEX 等交易所掛牌的普通股（含 ADS、class shares 如 BRK.B）與 ETF
可搜；排除 test issue、權證（warrant）、unit、right、特別股
（preferred，含代號帶 $ 者）、senior notes 等債券型證券——這些不是
一般股票搜尋需求，放進來只會讓搜尋結果被洗版（2027-01-01 實測
兩檔合計 13,295 列，篩後約 11,900 檔，其中 ETF 約 5,900 檔）。

來源（Nasdaq 官方 symbol directory，每日重建時抓，任一失敗不讓
重建整體失敗）：
1. nasdaqlisted.txt：Nasdaq 掛牌（Symbol|Security Name|...|Test
   Issue|...|ETF|...）。
2. otherlisted.txt：其他交易所（ACT Symbol|Security Name|Exchange|
   CQS Symbol|ETF|...|Test Issue|NASDAQ Symbol），Exchange 代碼
   N=NYSE、A=NYSE American、P=NYSE Arca、Z=Cboe BZX、V=IEX、
   F=TXSE、M=MEMX 等，ETF 多在 Arca/BZX，故不只收 NYSE/Nasdaq/AMEX。

Fallback 順序：即時抓取合併 → cache/us_all_list.json（上次成功合併）
→ data/us_all_seed.csv（包內種子，標明日期）。單一來源失敗時用
種子/快取補缺的那部分，並在 source 欄標明，頁面會顯示清單日期。

rows 格式與台股一致：[code, name, market, etf0/1]，market 為交易所
代碼（Q=Nasdaq，其餘同 otherlisted Exchange 欄），name 已去掉
「- Common Stock」等尾綴縮短頁面體積（約 620KB 嵌入）。
"""
import csv
import json
import os
import re
import sys
import urllib.request

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_FILE = os.path.join(PKG, "cache", "us_all_list.json")
SEED_FILE = os.path.join(PKG, "data", "us_all_seed.csv")
HEADERS = {"User-Agent": "Mozilla/5.0 (personal watchlist; low-rate)"}
BASE = "https://www.nasdaqtrader.com/dynamic/SymDir/"

# 非普通股/ETF 的名稱關鍵字（ETF 不套用：preferred/bond ETF 是 ETF 本身）
_EXCLUDE_NAME = re.compile(
    r"\bwarrants?\b|\bunits?\b|\brights?\b|preferred|\bsenior notes?\b"
    r"|\bsubordinated notes?\b", re.I)
# 代號尾綴 .W/.U/.R = warrant/unit/right；.A/.B 等 class shares 保留
_EXCLUDE_SUFFIX = re.compile(r"\.[WUR]$")


def _short_name(name):
    """去掉證券全名尾綴，保留可搜尋的公司名（頁面體積控制）。"""
    n = re.sub(r"\s*-\s*Common Stock.*$", "", name, flags=re.I)
    n = re.sub(r"\s+Common Stock.*$", "", n, flags=re.I)
    n = re.sub(r"\s*-\s*American Depositary.*$", " ADS", n, flags=re.I)
    n = re.sub(r",?\s*each representing.*$", "", n, flags=re.I)
    n = re.sub(r"\s+", " ", n).strip(" ,-")
    return n[:64].strip()


def _keep(code, name, etf, test):
    if test == "Y" or not code or not name:
        return False
    if "$" in code or _EXCLUDE_SUFFIX.search(code):
        return False
    if not etf and _EXCLUDE_NAME.search(name):
        return False
    return True


def _get_text(url, timeout=30, retries=2):
    last = None
    for _ in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001 - 呼叫端決定 fallback
            last = e
    raise last


def _parse(text):
    """回傳 (rows, file_date)：rows 為欄位 list（去表頭/檔尾時間列）。"""
    rows, date = [], None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("File Creation Time:"):
            # 1231202618:01 -> 2026-12-31
            m = re.search(r"(\d{2})(\d{2})(\d{4})", line)
            if m:
                date = f"{m.group(3)}-{m.group(1)}-{m.group(2)}"
            continue
        rows.append(line.split("|"))
    return rows[1:], date


def _load_seed():
    rows, date = [], None
    try:
        with open(SEED_FILE, encoding="utf-8") as f:
            lines = []
            for line in f:
                if line.startswith("#"):
                    m = re.search(r"date=(\d{4}-\d{2}-\d{2})", line)
                    if m:
                        date = m.group(1)
                    continue
                lines.append(line)
        for r in csv.DictReader(lines):
            rows.append([r["code"], r["name"], r["market"], int(r["etf"])])
    except Exception as e:  # noqa: BLE001
        print(f"  美股全清單種子讀取失敗：{e}", file=sys.stderr)
    return rows, date


def _load_cache():
    try:
        with open(CACHE_FILE, encoding="utf-8") as f:
            d = json.load(f)
        if d.get("rows") and len(d["rows"]) >= 8000:
            return d
    except Exception:  # noqa: BLE001 - 無快取屬正常
        pass
    return None


def fetch_all_us(refresh=True):
    """回傳 {date, source, rows:[[code,name,exchange,etf0/1],...]}。

    永遠不丟例外：全部來源失敗時退回快取/種子，連種子都沒有才回空
    rows（頁面搜尋退回池內，不讓每日重建失敗）。
    """
    seed_rows, seed_date = _load_seed()
    cache = _load_cache()
    if not refresh:
        if cache:
            return {"date": cache.get("date"), "source": "cache",
                    "rows": cache["rows"]}
        return {"date": seed_date, "source": "seed", "rows": seed_rows}

    merged = {}          # code -> [code, name, exchange, etf]
    got = {"nasdaq": False, "other": False}
    dates = []

    def add(code, name, exchange, etf, test):
        code, name = str(code or "").strip(), str(name or "").strip()
        if not _keep(code, name, etf, test):
            return
        merged[code] = [code, _short_name(name), exchange, 1 if etf else 0]

    # 1) Nasdaq 掛牌
    try:
        rows, date = _parse(_get_text(BASE + "nasdaqlisted.txt"))
        for r in rows:
            if len(r) >= 8:
                add(r[0], r[1], "Q", r[6] == "Y", r[3])
        if date:
            dates.append(date)
        got["nasdaq"] = sum(1 for v in merged.values()
                            if v[2] == "Q") >= 3000
    except Exception as e:  # noqa: BLE001
        print(f"  美股全清單：Nasdaq 清單抓取失敗（{e}），用快取/種子補",
              file=sys.stderr)

    # 2) 其他交易所（NYSE/AMEX/Arca/BZX/IEX...）
    try:
        rows, date = _parse(_get_text(BASE + "otherlisted.txt"))
        before = len(merged)
        for r in rows:
            if len(r) >= 8:
                add(r[0], r[1], r[2].strip() or "N", r[4] == "Y", r[6])
        if date:
            dates.append(date)
        got["other"] = len(merged) - before >= 4000
    except Exception as e:  # noqa: BLE001
        print(f"  美股全清單：otherlisted 清單抓取失敗（{e}），用快取/種子補",
              file=sys.stderr)

    # 缺的部分用快取（優先）/種子補，不讓清單缺一整塊
    fallback_rows = (cache or {}).get("rows") or seed_rows
    filled = []
    if not got["nasdaq"]:
        filled.append("Nasdaq")
        for row in fallback_rows:
            if row[2] == "Q" and row[0] not in merged:
                merged[row[0]] = row
    if not got["other"]:
        filled.append("other")
        for row in fallback_rows:
            if row[2] != "Q" and row[0] not in merged:
                merged[row[0]] = row

    rows = sorted(merged.values(), key=lambda r: r[0])
    if len(rows) < 8000:
        # 合併結果不合理（來源回了殘缺資料）：整份退回快取/種子
        print(f"  美股全清單：合併僅 {len(rows)} 檔不合理，退回快取/種子",
              file=sys.stderr)
        if cache:
            return {"date": cache.get("date"), "source": "cache",
                    "rows": cache["rows"]}
        return {"date": seed_date, "source": "seed", "rows": seed_rows}

    date = max(dates) if dates else seed_date
    source = "official" if not filled else "official+fallback:" + ",".join(filled)
    result = {"date": date, "source": source, "rows": rows}
    try:
        os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False)
    except Exception as e:  # noqa: BLE001 - 快取寫失敗不擋重建
        print(f"  美股全清單快取寫入失敗：{e}", file=sys.stderr)
    print(f"  美股全清單 {len(rows)} 檔（ETF "
          f"{sum(1 for r in rows if r[3])}，清單日期 {date}，{source}）")
    return result

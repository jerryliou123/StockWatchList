"""台股全部上市櫃清單（搜尋用，2026-12-31 使用者確認範圍）。

範圍：上市＋上櫃普通股與 ETF 可搜；權證、ETN、特別股、REIT 排除
（權證數量上萬且到期就消失、ETN/特別股不是一般股票搜尋需求，
放進來只會讓搜尋結果被洗版）。

來源（官方 open data，每日重建時抓，任一失敗不讓重建整體失敗）：
1. 證交所 STOCK_DAY_ALL：上市普通股＋上市 ETF（代號/名稱乾淨，
   無權證；2026-12-31 實測 1,406 列、323KB）。
2. 櫃買 mopsfin_t187ap03_O：上櫃公司基本資料（普通股，906 家）。
3. 櫃買 tpex_mainboard_daily_close_quotes：只取上櫃 ETF 代號
   （債券 ETF 多在上櫃；此檔約 5MB 含上萬檔權證，只篩 ETF 代號型式，
   抓取失敗就用快取/種子的上櫃 ETF 部分，不擋重建）。

Fallback 順序：即時抓取合併 → cache/tw_all_list.json（上次成功合併）
→ data/tw_all_seed.csv（包內種子，標明日期）。部分來源失敗時用
種子/快取補缺的那部分，並在 source 欄標明，頁面會顯示清單日期。
"""
import csv
import json
import os
import re
import sys
import urllib.request

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_FILE = os.path.join(PKG, "cache", "tw_all_list.json")
SEED_FILE = os.path.join(PKG, "data", "tw_all_seed.csv")
HEADERS = {"User-Agent": "Mozilla/5.0 (personal watchlist; low-rate)"}

_ETF_RE = re.compile(r"00\d{2,4}[A-Z]?")
_ORD_RE = re.compile(r"\d{4}")


def _kind(code):
    """回傳 1=ETF、0=普通股、None=排除（權證/ETN/特別股/REIT/TDR 等）。"""
    if _ETF_RE.fullmatch(code):
        return 1
    if _ORD_RE.fullmatch(code):
        return 0
    return None


def _roc_date(s):
    """民國日期 1151230 -> 2026-12-30；解析不了回 None。"""
    s = str(s or "").strip()
    if re.fullmatch(r"\d{7}", s):
        return f"{int(s[:3]) + 1911}-{s[3:5]}-{s[5:7]}"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s
    return None


def _get_json(url, timeout=30, retries=2):
    last = None
    for _ in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001 - 呼叫端決定 fallback
            last = e
    raise last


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
        print(f"  台股全清單種子讀取失敗：{e}", file=sys.stderr)
    return rows, date


def _load_cache():
    try:
        with open(CACHE_FILE, encoding="utf-8") as f:
            d = json.load(f)
        if d.get("rows") and len(d["rows"]) >= 1500:
            return d
    except Exception:  # noqa: BLE001 - 無快取屬正常
        pass
    return None


def fetch_all_tw(refresh=True):
    """回傳 {date, source, rows:[[code,name,'L'/'O',etf0/1],...]}。

    永遠不丟例外：全部來源失敗時退回快取/種子，連種子都沒有才回空 rows
    （頁面搜尋退回池內，不讓每日重建失敗）。
    """
    seed_rows, seed_date = _load_seed()
    cache = _load_cache()
    if not refresh:
        if cache:
            return {"date": cache.get("date"), "source": "cache",
                    "rows": cache["rows"]}
        return {"date": seed_date, "source": "seed", "rows": seed_rows}

    merged = {}          # code -> [code, name, market, etf]
    got = {"listed": False, "otc": False, "otc_etf": False}
    dates = []

    def add(code, name, market):
        code, name = str(code or "").strip(), str(name or "").strip()
        kind = _kind(code)
        if kind is None or not name:
            return
        merged[code] = [code, name, market, kind]

    # 1) 上市普通股＋ETF
    try:
        data = _get_json(
            "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL",
            timeout=30)
        for r in data:
            add(r.get("Code"), r.get("Name"), "L")
            d = _roc_date(r.get("Date"))
            if d:
                dates.append(d)
        got["listed"] = sum(1 for v in merged.values()
                            if v[2] == "L") >= 1000
    except Exception as e:  # noqa: BLE001
        print(f"  台股全清單：證交所清單抓取失敗（{e}），用快取/種子補上市部分",
              file=sys.stderr)

    # 2) 上櫃普通股
    try:
        data = _get_json(
            "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O",
            timeout=30)
        before = len(merged)
        for r in data:
            add(r.get("SecuritiesCompanyCode"),
                r.get("CompanyAbbreviation"), "O")
            d = _roc_date(r.get("Date"))
            if d:
                dates.append(d)
        got["otc"] = len(merged) - before >= 700
    except Exception as e:  # noqa: BLE001
        print(f"  台股全清單：櫃買公司清單抓取失敗（{e}），用快取/種子補上櫃部分",
              file=sys.stderr)

    # 3) 上櫃 ETF（大檔、只篩 ETF 代號；失敗不擋）
    try:
        data = _get_json(
            "https://www.tpex.org.tw/openapi/v1/"
            "tpex_mainboard_daily_close_quotes", timeout=60, retries=1)
        before = len(merged)
        for r in data:
            code = str(r.get("SecuritiesCompanyCode") or "").strip()
            if _ETF_RE.fullmatch(code):
                add(code, r.get("CompanyName"), "O")
        got["otc_etf"] = len(merged) - before >= 50
    except Exception as e:  # noqa: BLE001
        print(f"  台股全清單：櫃買 ETF 清單抓取失敗（{e}），用快取/種子補上櫃 ETF",
              file=sys.stderr)

    # 缺的部分用快取（優先）/種子補，不讓清單缺一整塊
    fallback_rows = (cache or {}).get("rows") or seed_rows
    filled = []
    if not got["listed"]:
        filled.append("上市")
        for row in fallback_rows:
            if row[2] == "L" and row[0] not in merged:
                merged[row[0]] = row
    if not got["otc"]:
        filled.append("上櫃")
        for row in fallback_rows:
            if row[2] == "O" and not row[3] and row[0] not in merged:
                merged[row[0]] = row
    if not got["otc_etf"]:
        filled.append("上櫃ETF")
        for row in fallback_rows:
            if row[2] == "O" and row[3] and row[0] not in merged:
                merged[row[0]] = row

    rows = sorted(merged.values(), key=lambda r: r[0])
    if len(rows) < 1500:
        # 合併結果不合理（來源回了殘缺資料）：整份退回快取/種子
        print(f"  台股全清單：合併僅 {len(rows)} 檔不合理，退回快取/種子",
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
        print(f"  台股全清單快取寫入失敗：{e}", file=sys.stderr)
    print(f"  台股全清單 {len(rows)} 檔（上市 "
          f"{sum(1 for r in rows if r[2] == 'L')}／上櫃 "
          f"{sum(1 for r in rows if r[2] == 'O')}，清單日期 {date}，{source}）")
    return result

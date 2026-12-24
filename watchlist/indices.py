"""台股額外指數日線：台灣50、櫃買指數、台指期近月（2026-12-24 實查）。

- 台灣50／櫃買：Yahoo 無此指數，改 CNBC chart 日線（.FTSETW50／.TWOII，
  約 485 根）。櫃買 OHLCV 齊全；台灣50 CNBC 開盤/最低為昨收合成值、
  量=0，收盤/最高與官方一致——頁面註明開/低為參考、量不顯示。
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
        if len(rows) >= 30:
            out[code] = {"rows": rows, "note_suffix": suffix,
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

"""台股籌碼資料：三大法人買賣超（10日）、融資餘額（10日）、集保大戶占比（週）。

官方來源（2026-12-24 實查欄位）：
- 三大法人：證交所 T86（上市）＋櫃買 insti/dailyTrade（上櫃），一天一請求
  全市場；外資口徑與既有外資標籤一致（上市 [4]+[7]、上櫃 [10]），
  投信/自營/合計同表擴欄。快取 cache/insti3_YYYYMMDD.json（股數）。
- 融資：證交所 MI_MARGN（上市，tables[1]，張）＋櫃買 margin/balance
  （上櫃，張，使用率官方直接給；上市使用率=餘額/次一營業日限額自算）。
  融資約晚間 21:00 後才公布當日值，20:54 排程可能只拿到前一日，
  頁面標實際資料日期、隔日排程自動補齊。個股融資維持率官方無資料，不放。
  快取 cache/margin_YYYYMMDD.json（張）。
- 集保：TDCC opendata id=1-5 CSV 全市場週資料（只有最新一週，歷史靠
  逐週存檔累積 cache/tdcc_YYYYMMDD.json，只抽股票池）。
  400張以上=分級12-15、1000張以上=分級15、50張以下=分級1-8，
  占比以股數/合計股數自算。抓取失敗退回快取、不擋 build。

「籌碼乾淨度」是參考判讀（大戶占比/變化＋融資水位/變化），未回測、
不改策略訊號；頁面明說。
"""
import csv
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(PKG, "cache")
HEADERS = {"User-Agent": "Mozilla/5.0 (personal watchlist; low-rate)"}
TAIPEI = timezone(timedelta(hours=8))


def _num(v):
    try:
        return int(str(v).replace(",", "").strip() or 0)
    except ValueError:
        return 0


def _get_json(url, timeout=25):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _read_cache(name):
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None


def _write_cache(name, obj):
    os.makedirs(CACHE, exist_ok=True)
    with open(os.path.join(CACHE, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)


# ---------------- 三大法人 ----------------

def _insti3_twse(d, codes):
    url = ("https://www.twse.com.tw/rwd/zh/fund/T86?"
           + urllib.parse.urlencode({"date": d.strftime("%Y%m%d"),
                                     "selectType": "ALLBUT0999",
                                     "response": "json"}))
    data = _get_json(url)
    rows = data.get("data") or []
    if str(data.get("stat", "")).upper() != "OK" or not rows:
        raise RuntimeError(f"T86 {d} 無資料")
    out = {}
    for r in rows:
        c = r[0].strip() if r else ""
        if c in codes and len(r) > 18:
            out[c] = {"foreign": _num(r[4]) + _num(r[7]),
                      "trust": _num(r[10]), "dealer": _num(r[11]),
                      "total": _num(r[18])}
    return out


def _insti3_tpex(d, codes):
    url = ("https://www.tpex.org.tw/www/zh-tw/insti/dailyTrade?"
           + urllib.parse.urlencode({"date": d.strftime("%Y/%m/%d"),
                                     "type": "Daily", "sect": "EW",
                                     "id": "", "response": "json"}))
    data = _get_json(url)
    tables = data.get("tables") or []
    rows = (tables[0].get("data") or []) if tables else []
    if str(data.get("stat", "")).lower() != "ok" or not rows:
        raise RuntimeError(f"櫃買 dailyTrade {d} 無資料")
    out = {}
    for r in rows:
        c = r[0].strip() if r else ""
        if c in codes and len(r) > 23:
            out[c] = {"foreign": _num(r[10]), "trust": _num(r[13]),
                      "dealer": _num(r[22]), "total": _num(r[23])}
    return out


# ---------------- 融資 ----------------

def _margin_twse(d, codes):
    url = ("https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN?"
           + urllib.parse.urlencode({"date": d.strftime("%Y%m%d"),
                                     "selectType": "ALL",
                                     "response": "json"}))
    data = _get_json(url)
    tables = data.get("tables") or []
    rows = (tables[1].get("data") or []) if len(tables) > 1 else []
    if not rows:
        raise RuntimeError(f"MI_MARGN {d} 無資料")
    out = {}
    for r in rows:
        c = r[0].strip() if r else ""
        if c in codes and len(r) > 13:
            bal, prev, limit = _num(r[6]), _num(r[5]), _num(r[7])
            out[c] = {"bal": bal, "chg": bal - prev,
                      "use": round(bal / limit * 100, 2) if limit else None,
                      "short": _num(r[12])}
    return out


def _margin_tpex(d, codes):
    url = ("https://www.tpex.org.tw/www/zh-tw/margin/balance?"
           + urllib.parse.urlencode({"date": d.strftime("%Y/%m/%d"),
                                     "response": "json"}))
    data = _get_json(url)
    tables = data.get("tables") or []
    rows = (tables[0].get("data") or []) if tables else []
    if str(data.get("stat", "")).lower() != "ok" or not rows:
        raise RuntimeError(f"櫃買 margin {d} 無資料")
    out = {}
    for r in rows:
        c = r[0].strip() if r else ""
        if c in codes and len(r) > 14:
            bal, prev = _num(r[6]), _num(r[2])
            try:
                use = round(float(str(r[8]).replace(",", "")), 2)
            except ValueError:
                use = None
            out[c] = {"bal": bal, "chg": bal - prev, "use": use,
                      "short": _num(r[14])}
    return out


def _fetch_daily(universe, trading_dates, refresh, prefix, twse_fn, tpex_fn,
                 label):
    """逐日全市場抓取共用：回 {code: {date_str: row}}，逐日快取、失敗彙總警告。"""
    twse_codes = {u["code"] for u in universe if u.get("market") != "TPEx"}
    tpex_codes = {u["code"] for u in universe if u.get("market") == "TPEx"}
    out = {u["code"]: {} for u in universe}
    failures = []
    todo = []
    for d in trading_dates:
        name = f"{prefix}_{d.strftime('%Y%m%d')}.json"
        day = (_read_cache(name) or {}).get("rows")
        if day is None and refresh:
            todo.append(d)
        elif day:
            for c, row in day.items():
                if c in out:
                    out[c][str(d)] = row
    if todo:
        # 櫃買站台回應慢（實測約9秒），3 路平行逐日抓、請求間隔 0.3 秒
        from concurrent.futures import ThreadPoolExecutor

        def _one(task):
            d, codes, fn = task
            time.sleep(0.3)
            return d, fn(d, codes)

        tasks = []
        for d in todo:
            if twse_codes:
                tasks.append((d, twse_codes, twse_fn))
            if tpex_codes:
                tasks.append((d, tpex_codes, tpex_fn))
        fetched, failed_days = {}, set()
        with ThreadPoolExecutor(max_workers=3) as ex:
            futures = {ex.submit(_one, t): t for t in tasks}
            for fut, (d, _codes, _fn) in list(futures.items()):
                try:
                    _, got = fut.result()
                    fetched.setdefault(d, {}).update(got)
                except Exception as e:  # noqa: BLE001
                    failed_days.add(d)
                    failures.append((str(d), str(e)[:100]))
        for d, day in fetched.items():
            if day and d not in failed_days:
                _write_cache(f"{prefix}_{d.strftime('%Y%m%d')}.json",
                             {"date": str(d), "rows": day})
            for c, row in day.items():
                if c in out:
                    out[c][str(d)] = row
    if failures:
        print(f"  警告：{label} {len(failures)} 次抓取失敗/尚未公布"
              f"（例 {failures[0][0]} {failures[0][1]}），頁面標實際日期、"
              f"下次運行自動補。", file=sys.stderr)
    return out


# ---------------- 集保大戶 ----------------

def _tdcc_caches():
    """既有 tdcc 快取 {date_str: rows}，依日期排序。"""
    out = {}
    if os.path.isdir(CACHE):
        for fn in sorted(os.listdir(CACHE)):
            if fn.startswith("tdcc_") and fn.endswith(".json"):
                obj = _read_cache(fn) or {}
                if obj.get("date") and obj.get("rows"):
                    out[obj["date"]] = obj
    return out


def fetch_tdcc(universe, refresh=True):
    """回 (latest_obj, prev_obj)；每週抓一次 CSV（3 天內抓過就用快取）。"""
    caches = _tdcc_caches()
    codes = {u["code"] for u in universe}
    need = refresh
    if caches:
        latest = caches[max(caches)]
        fetched = latest.get("fetched_at") or ""
        try:
            age = datetime.now(TAIPEI) - datetime.fromisoformat(fetched)
            if age < timedelta(days=3):
                need = False
        except ValueError:
            pass
    if need:
        try:
            req = urllib.request.Request(
                "https://opendata.tdcc.com.tw/getOD.ashx?id=1-5",
                headers=HEADERS)
            with urllib.request.urlopen(req, timeout=60) as r:
                text = r.read().decode("utf-8-sig")
            per = {}
            data_date = None
            for row in csv.DictReader(io.StringIO(text)):
                code = (row.get("證券代號") or "").strip()
                if code not in codes:
                    continue
                data_date = (row.get("資料日期") or "").strip()
                try:
                    lvl = int(row.get("持股分級") or 0)
                    shares = int(str(row.get("股數") or 0).replace(",", ""))
                    people = int(str(row.get("人數") or 0).replace(",", ""))
                except ValueError:
                    continue
                per.setdefault(code, {})[lvl] = (shares, people)
            if per and data_date and len(data_date) == 8:
                rows = {}
                for code, lv in per.items():
                    total = (lv.get(17) or (0, 0))[0]
                    if not total:
                        continue
                    def pct(levels):
                        return round(sum((lv.get(x) or (0, 0))[0]
                                         for x in levels) / total * 100, 2)
                    rows[code] = {
                        "big400": pct((12, 13, 14, 15)),
                        "big1000": pct((15,)),
                        "retail50": pct(tuple(range(1, 9))),
                        "people": (lv.get(17) or (0, 0))[1],
                        "big400_people": sum((lv.get(x) or (0, 0))[1]
                                             for x in (12, 13, 14, 15)),
                    }
                dstr = f"{data_date[:4]}-{data_date[4:6]}-{data_date[6:8]}"
                obj = {"date": dstr, "rows": rows,
                       "fetched_at": datetime.now(TAIPEI).isoformat()}
                _write_cache(f"tdcc_{data_date}.json", obj)
                caches[dstr] = obj
            else:
                print("  警告：TDCC 集保 CSV 無股票池資料，沿用快取",
                      file=sys.stderr)
        except Exception as e:  # noqa: BLE001
            print(f"  警告：TDCC 集保抓取失敗（{str(e)[:100]}），沿用快取、"
                  f"頁面標資料日期", file=sys.stderr)
    if not caches:
        return None, None
    dates = sorted(caches)
    latest = caches[dates[-1]]
    prev = caches[dates[-2]] if len(dates) > 1 else None
    return latest, prev


# ---------------- 組裝 payload ----------------

def _streak(vals):
    """由最新往回連買/連賣天數：回 (方向, 天數)，方向 1/-1/0。"""
    if not vals:
        return 0, 0
    sign = 1 if vals[-1] > 0 else -1 if vals[-1] < 0 else 0
    if sign == 0:
        return 0, 0
    n = 0
    for v in reversed(vals):
        if (v > 0) == (sign > 0) and v != 0:
            n += 1
        else:
            break
    return sign, n


def _cleanliness(tdcc_row, tdcc_prev_row, margin_rows):
    """籌碼乾淨度參考判讀：回 {label, reasons:[key...]}，未回測、不改訊號。"""
    score, reasons = 0, []
    if tdcc_row:
        if tdcc_row["big400"] >= 70:
            score += 2; reasons.append("big_high")
        elif tdcc_row["big400"] >= 50:
            score += 1; reasons.append("big_mid")
        else:
            reasons.append("big_low")
        if tdcc_prev_row:
            chg = tdcc_row["big400"] - tdcc_prev_row["big400"]
            if chg >= 0.3:
                score += 1; reasons.append("big_up")
            elif chg <= -0.3:
                score -= 1; reasons.append("big_down")
    if margin_rows:
        use = margin_rows[-1].get("use")
        if use is not None:
            if use < 10:
                score += 1; reasons.append("margin_low")
            elif use >= 40:
                score -= 1; reasons.append("margin_high")
        if len(margin_rows) >= 5:
            base = margin_rows[-5]["bal"]
            if base > 0:
                chg5 = (margin_rows[-1]["bal"] / base - 1) * 100
                if chg5 <= -5:
                    score += 1; reasons.append("margin_down")
                elif chg5 >= 15:
                    score -= 1; reasons.append("margin_surge")
    label = ("clean" if score >= 3 else "mixed" if score >= 1
             else "messy" if score <= -1 else "neutral")
    return {"label": label, "score": score, "reasons": reasons}


def fetch_chips(universe, trading_dates, refresh=True):
    """回 {code: chips_payload}。trading_dates 建議最近 15 個交易日，
    取有資料的最近 10 日（融資晚公布時自動少一日並標日期）。"""
    insti = _fetch_daily(universe, trading_dates, refresh, "insti3",
                         _insti3_twse, _insti3_tpex, "三大法人")
    margin = _fetch_daily(universe, trading_dates, refresh, "margin",
                          _margin_twse, _margin_tpex, "融資")
    tdcc_latest, tdcc_prev = fetch_tdcc(universe, refresh=refresh)
    out = {}
    for u in universe:
        code = u["code"]
        idates = sorted(insti.get(code, {}))[-10:]
        irows = [[d] + [round(insti[code][d][k] / 1000)
                        for k in ("foreign", "trust", "dealer", "total")]
                 for d in idates]
        totals = [sum(r[i] for r in irows) for i in range(1, 5)]
        streaks = {}
        for i, k in enumerate(("foreign", "trust", "dealer", "total"), 1):
            sign, n = _streak([r[i] for r in irows])
            streaks[k] = [sign, n]
        mdates = sorted(margin.get(code, {}))[-10:]
        mrows = [{"date": d, **margin[code][d]} for d in mdates]
        trow = (tdcc_latest or {}).get("rows", {}).get(code)
        tprev = (tdcc_prev or {}).get("rows", {}).get(code)
        tdcc = None
        if trow:
            tdcc = {"date": tdcc_latest["date"], **trow,
                    "prev_date": tdcc_prev["date"] if tdcc_prev else None,
                    "big400_chg": (round(trow["big400"] - tprev["big400"], 2)
                                   if tprev else None),
                    "big1000_chg": (round(trow["big1000"] - tprev["big1000"], 2)
                                    if tprev else None)}
        out[code] = {
            "insti": irows, "insti_total10": totals, "streaks": streaks,
            "margin": [[r["date"], r["bal"], r["chg"], r["use"],
                        r.get("short")] for r in mrows],
            "tdcc": tdcc,
            "clean": _cleanliness(trow, tprev, mrows),
        }
    return out

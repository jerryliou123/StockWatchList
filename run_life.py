#!/usr/bin/env python3
"""產生生活 dashboard：output/life.html

用法：python run_life.py
純 Python 3.10+ 標準函式庫。網路抓不到時仍會產生頁面，
抓不到的區塊顯示「資料暫缺」，不會編數字。

機票歷史（指定日期比價）：每次執行把查價依「目的地 × 出發區間」存進
cache/flight_history.json（flex=彈性日期最低/淡季參考，其餘為連假區間 id）。
紀錄存在 GitHub Actions 的快取裡，不在 repo、也不在使用者電腦；
快取若被 GitHub 清除，基準會重新累積（設定檔種子紀錄保留第一筆）。
每個目的地每個區間每天只記一筆（同一天多次重建以最後一次查價為準）。
比較基準：同區間歷次查價中位數（彈性價用近90日）、去年同區間中位數、
淡季參考價；不用平常累積價當主基準。
"""
import json
import os
import statistics
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from life_dashboard import fetchers, render


def _median_int(vals):
    return int(statistics.median(vals)) if vals else None


def apply_flight_history(base, configs):
    """依目的地×出發區間累積查價歷史，算同區間/去年同區間基準。

    history 格式：{目的地key: {區間id: [{date, price}, ...]}}
    舊格式 {key: [entries]} 自動遷移為 flex 區間。
    每個 dest 寫入 _win_stats[區間id] = {count, range, baseline, drop_pct,
    last_year, last_year_count}；flex 另寫 usual_price_twd/_hist_count 相容舊欄位。
    基準 = 該區間「本次查價之前」的歷次查價中位數（彈性價只取近90日），
    至少 3 筆才啟用跌幅；去年同區間 = 同名連假前一年區間的歷次中位數。"""
    import re as _re
    flights = configs.get("flights", {})
    dests = flights.get("destinations", [])
    windows = flights.get("windows") or []
    cache_dir = os.path.join(base, "cache")
    hist_path = os.path.join(cache_dir, "flight_history.json")
    history = {}
    try:
        with open(hist_path, encoding="utf-8") as f:
            history = json.load(f)
    except Exception:
        history = {}
    # 舊格式遷移 + 種子（種子可為舊 {key:[...]} 或新 {key:{wid:[...]}}）
    def _norm(raw):
        out = {}
        for key, val in (raw or {}).items():
            if isinstance(val, list):
                out[key] = {"flex": list(val)}
            elif isinstance(val, dict):
                out[key] = {wid: list(es) for wid, es in val.items()}
        return out
    history = _norm(history)
    for key, wins in _norm(flights.get("history_seed")).items():
        for wid, entries in wins.items():
            history.setdefault(key, {}).setdefault(wid, list(entries))
    today = fetchers.now_taipei().strftime("%Y-%m-%d")
    today_d = date.fromisoformat(today)

    def record(key, wid, obs_date, price):
        if not price or not obs_date:
            return
        entries = history.setdefault(key, {}).setdefault(wid, [])
        entries[:] = [e for e in entries if e.get("date") != obs_date]
        entries.append({"date": obs_date, "price": price})
        entries.sort(key=lambda e: e["date"])
        del entries[:-500]  # 保留夠久，去年同區間才比得到

    for d in dests:
        key = f'{d.get("country")}-{d.get("city")}'
        record(key, "flex", d.get("price_date") or today,
               d.get("current_price_twd"))
        for wid, wp in (d.get("window_prices") or {}).items():
            if isinstance(wp, dict):
                record(key, wid, wp.get("checked_date") or today,
                       wp.get("price_twd"))

    def stats_for(key, wid, cur_price, cur_date):
        entries = [e for e in history.get(key, {}).get(wid, [])
                   if e.get("price") and e.get("date")]
        prior = [e for e in entries if e["date"] < (cur_date or today)]
        if wid == "flex":
            prior = [e for e in prior
                     if date.fromisoformat(e["date"]) >= today_d - timedelta(days=89)]
        baseline = (_median_int([e["price"] for e in prior])
                    if len(prior) >= 3 else None)
        drop = ((cur_price - baseline) / baseline * 100
                if cur_price and baseline else None)
        last_year = last_year_count = None
        m = _re.match(r"^(.+)-(\d{4})$", wid)
        if m:
            prev_entries = [e for e in history.get(key, {}).get(
                f"{m.group(1)}-{int(m.group(2)) - 1}", []) if e.get("price")]
            if prev_entries:
                last_year = _median_int([e["price"] for e in prev_entries])
                last_year_count = len(prev_entries)
        return {
            "count": len(entries),
            "prior_count": len(prior),
            "range": (f'{entries[0]["date"]} 至 {entries[-1]["date"]}'
                      if entries else ""),
            "baseline": baseline,
            "drop_pct": round(drop, 1) if drop is not None else None,
            "last_year": last_year,
            "last_year_count": last_year_count,
        }

    for d in dests:
        key = f'{d.get("country")}-{d.get("city")}'
        stats = {"flex": stats_for(key, "flex", d.get("current_price_twd"),
                                   d.get("price_date") or today)}
        for w in windows:
            wp = (d.get("window_prices") or {}).get(w["id"]) or {}
            stats[w["id"]] = stats_for(
                key, w["id"], wp.get("price_twd"),
                wp.get("checked_date") or today)
        d["_win_stats"] = stats
        flex = stats["flex"]
        d["_hist_count"] = flex["count"]
        d["_hist_range"] = flex["range"]
        d["_baseline_kind"] = ("同區間歷史" if flex["baseline"] else "")
        d["usual_price_twd"] = flex["baseline"]
    try:
        os.makedirs(cache_dir, exist_ok=True)
        with open(hist_path, "w", encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def main():
    base = os.path.dirname(os.path.abspath(__file__))
    fx = fetchers.fetch_fx()
    data = {
        "fx": fx,
        "gold_oil": fetchers.fetch_gold_oil(fx["usd_twd"] if fx else None),
        "weather": fetchers.fetch_weather(),
        "nba": fetchers.fetch_basketball(),
        "other_sports": fetchers.fetch_other_sports(),
        "history": fetchers.fetch_history(),
        "freeway": fetchers.fetch_freeway(),
        "news": fetchers.fetch_news(),
    }
    # 經濟/房市慢速指標與中油零售油價：抓不到用 data_life/economy.json 種子
    for _name, _fn in (("cpc_oil", fetchers.fetch_cpc_oil),
                       ("econ", fetchers.fetch_econ_indicators),
                       ("commodities", fetchers.fetch_commodities)):
        try:
            data[_name] = _fn()
        except Exception:
            data[_name] = None
        print(f"{_name}: {'OK' if data[_name] else '資料暫缺（用種子值）'}")
    for name, val in data.items():
        if name in ("cpc_oil", "econ", "commodities"):
            continue
        ok = bool(val) and not (name == "freeway" and not val.get("slowest"))
        print(f"{name}: {'OK' if ok else '資料暫缺（來源連不上）'}")
        if name == "freeway" and val and val.get("errors"):
            for e in val["errors"]:
                print(f"  freeway error: {e}")
    configs = render.load_configs(base)
    # 機票每日查價（可選）：有 TRAVELPAYOUTS_TOKEN 才抓追蹤清單，沒設用種子價
    _nf = fetchers.fetch_flight_prices(
        configs.get("flights") or {}, fx["usd_twd"] if fx else None)
    print(f"flights: 每日查價更新 {_nf} 筆（彈性價+連假區間價）"
          + ("" if _nf else "（未設 TRAVELPAYOUTS_TOKEN 或無快取價，用查證種子價）"))
    apply_flight_history(base, configs)
    # 薪資公司層：種子年度落後時自動抓 MOPS 新年度，抓不到用種子
    configs["salary"] = fetchers.fetch_salary(configs.get("salary") or {})
    sal = configs["salary"]
    if sal:
        print(f"salary: 行業 {len(sal.get('industries', []))} 類、"
              f"公司 {len(sal.get('companies', []))} 家"
              f"（{sal.get('company_year')} 年度）、"
              f"職類 {len(sal.get('occupations', []))} 類"
              f"（{sal.get('occupation_year')} 年調查）")
    generated = fetchers.now_taipei().strftime("%Y-%m-%d %H:%M")
    html_text = render.render(data, configs, generated)
    out_dir = os.path.join(base, "output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "life.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_text)
    print(f"已產生 {out_path}（{len(html_text)} bytes）")
    # 同源新聞快照：頁面開著時每 15 分鐘讀 news.json 更新，失敗保留頁面內新聞
    if data.get("news"):
        fetchers.write_news_json(os.path.join(out_dir, "news.json"),
                                 data["news"])
        print(f"news.json：{len(data['news']['items'])} 則國際新聞")


if __name__ == "__main__":
    main()

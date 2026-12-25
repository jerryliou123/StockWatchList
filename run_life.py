#!/usr/bin/env python3
"""產生生活 dashboard：output/life.html

用法：python run_life.py
純 Python 3.10+ 標準函式庫。網路抓不到時仍會產生頁面，
抓不到的區塊顯示「資料暫缺」，不會編數字。

機票歷史：每次執行把設定檔裡的查價存進 cache/flight_history.json。
這份紀錄存在 GitHub Actions 的快取裡，不在 repo、也不在使用者電腦；
快取若被 GitHub 清除，基準會重新累積（設定檔種子紀錄保留第一筆）。
每個目的地每天只記一筆
（同一天多次重建以最後一次查價為準）；平常價基準 = 最近 30 天
查價的中位數，3-13 個查價日為暫定基準、>=14 個為正式基準，
跌幅排名與最優惠排序依基準啟用。
"""
import json
import os
import statistics
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from life_dashboard import fetchers, render


def apply_flight_history(base, configs):
    flights = configs.get("flights", {})
    dests = flights.get("destinations", [])
    cache_dir = os.path.join(base, "cache")
    hist_path = os.path.join(cache_dir, "flight_history.json")
    history = {}
    try:
        with open(hist_path, encoding="utf-8") as f:
            history = json.load(f)
    except Exception:
        history = {}
    for key, entries in (flights.get("history_seed") or {}).items():
        if key not in history:
            history[key] = list(entries)
    today = fetchers.now_taipei().strftime("%Y-%m-%d")
    today_d = date.fromisoformat(today)
    for d in dests:
        key = f'{d.get("country")}-{d.get("city")}'
        price = d.get("current_price_twd")
        obs_date = d.get("price_date") or today
        if price:
            entries = history.setdefault(key, [])
            # 同一天多次重建只留一筆：以當天最後一次查價為準（覆蓋同日舊筆）
            entries[:] = [e for e in entries if e.get("date") != obs_date]
            entries.append({"date": obs_date, "price": price})
            entries.sort(key=lambda e: e["date"])
            del entries[:-90]
        # 平常價基準：最近 30 天內查價的中位數（每天一筆）
        # 3-13 個查價日 = 暫定基準；>=14 個查價日 = 正式基準
        window = []
        for e in history.get(key, []):
            if not e.get("price"):
                continue
            try:
                ed = date.fromisoformat(str(e.get("date"))[:10])
            except Exception:
                continue
            if today_d - timedelta(days=29) <= ed <= today_d:
                window.append((ed, e["price"]))
        d["_hist_count"] = len(window)
        d["_hist_range"] = (f'{window[0][0].isoformat()} 至 {window[-1][0].isoformat()}'
                            if window else "")
        d["_baseline_kind"] = ("正式基準" if len(window) >= 14 else
                               "暫定基準" if len(window) >= 3 else "")
        if not d.get("usual_price_twd") and len(window) >= 3:
            d["usual_price_twd"] = int(statistics.median(
                [pr for _, pr in window]))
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
    print(f"flights: 每日查價更新 {_nf} 檔"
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

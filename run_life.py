#!/usr/bin/env python3
"""產生生活 dashboard：output/life.html

用法：python run_life.py
純 Python 3.10+ 標準函式庫。網路抓不到時仍會產生頁面，
抓不到的區塊顯示「資料暫缺」，不會編數字。

機票歷史：每次執行把設定檔裡的查價存進 cache/flight_history.json
（GitHub Actions 快取會保留 cache/），累積 >=3 筆不同日期後，
以歷史中位數當平常價，跌幅排名自動啟用。
"""
import json
import os
import statistics
import sys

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
    today = fetchers.now_taipei().strftime("%Y-%m-%d")
    for d in dests:
        key = f'{d.get("country")}-{d.get("city")}'
        price = d.get("current_price_twd")
        obs_date = d.get("price_date") or today
        if price:
            entries = history.setdefault(key, [])
            if not any(e.get("date") == obs_date for e in entries):
                entries.append({"date": obs_date, "price": price})
                entries.sort(key=lambda e: e["date"])
                del entries[:-60]
        # 平常價：設定檔有填就用設定檔；否則用歷史中位數（>=3 筆）
        if not d.get("usual_price_twd"):
            prices = [e["price"] for e in history.get(key, [])
                      if e.get("price")]
            if len(prices) >= 3:
                d["usual_price_twd"] = int(statistics.median(prices))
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
    }
    for name, val in data.items():
        print(f"{name}: {'OK' if val else '資料暫缺（來源連不上）'}")
    configs = render.load_configs(base)
    apply_flight_history(base, configs)
    generated = fetchers.now_taipei().strftime("%Y-%m-%d %H:%M")
    html_text = render.render(data, configs, generated)
    out_dir = os.path.join(base, "output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "life.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_text)
    print(f"已產生 {out_path}（{len(html_text)} bytes）")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""產生生活 dashboard：output/life.html

用法：python run_life.py
純 Python 3.10+ 標準函式庫。網路抓不到時仍會產生頁面，
抓不到的區塊顯示「資料暫缺」，不會編數字。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from life_dashboard import fetchers, render


def main():
    base = os.path.dirname(os.path.abspath(__file__))
    fx = fetchers.fetch_fx()
    data = {
        "fx": fx,
        "gold_oil": fetchers.fetch_gold_oil(fx["usd_twd"] if fx else None),
        "weather": fetchers.fetch_weather(),
        "nba": fetchers.fetch_basketball(),
        "other_sports": fetchers.fetch_other_sports(),
    }
    for name, val in data.items():
        print(f"{name}: {'OK' if val else '資料暫缺（來源連不上）'}")
    configs = render.load_configs(base)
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

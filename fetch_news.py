#!/usr/bin/env python3
"""國際新聞快照：伺服器端抓白名單 RSS，寫 output/news.json 同源發布。

盤中 workflow 約每 5 分鐘跑一次，但新聞不需要那麼頻繁：output/news.json
若不到 25 分鐘就跳過抓取（禮貌請求、省 Actions 時間），只在新聞快照
真的更新時輸出 news_updated=true 讓 workflow 發布。抓取失敗不擋報價快照：
保留舊 news.json、輸出 news_updated=false、永遠 exit 0。

用法：python fetch_news.py [--force]
"""
import json
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from life_dashboard import fetchers

PKG = os.path.dirname(os.path.abspath(__file__))
MIN_AGE_MIN = 25


def _age_minutes(path):
    try:
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
        gen = datetime.fromisoformat(old["generated_iso"])
        return (fetchers.now_taipei() - gen).total_seconds() / 60
    except Exception:
        return None


def main():
    out_dir = os.path.join(PKG, "output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "news.json")
    updated = False
    age = _age_minutes(path)
    if "--force" not in sys.argv and age is not None and age < MIN_AGE_MIN:
        print(f"news.json 才 {age:.0f} 分鐘，跳過抓取")
    else:
        try:
            news = fetchers.fetch_news()
        except Exception as exc:
            news = None
            print(f"新聞抓取失敗（保留舊快照）：{type(exc).__name__}")
        if news and news.get("items"):
            fetchers.write_news_json(path, news)
            updated = True
            ok = sum(1 for s in news["sources"] if s["ok"])
            print(f"news.json 已更新：{len(news['items'])} 則，"
                  f"來源 {ok}/{len(news['sources'])} 通")
        else:
            print("新聞來源全數抓不到，保留舊快照")
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write(f"news_updated={'true' if updated else 'false'}\n")
    print(f"news_updated={'true' if updated else 'false'}")


if __name__ == "__main__":
    main()

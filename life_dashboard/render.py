"""把抓到的資料 + 設定檔渲染成單一 life.html（五分頁，純靜態）。"""
from __future__ import annotations

import html
import json
import os

CSS = """
*{box-sizing:border-box}
:root{color-scheme:light dark;--bg:#f6f7f9;--surface:#fff;--text:#1c2430;--muted:#667085;--border:#dde3ea;--accent:#2563eb;--on-accent:#fff}
@media(prefers-color-scheme:dark){:root{--bg:#10141b;--surface:#1a212d;--text:#e8edf4;--muted:#9aa7b8;--border:#2c3646;--accent:#5b8cff;--on-accent:#0b1220}}
body{margin:0;background:var(--bg);color:var(--text);font-family:-apple-system,"PingFang TC","Microsoft JhengHei",sans-serif}
.wrap{max-width:1600px;margin:0 auto;padding:16px}
h1{font-size:24px;margin:0}.sub{color:var(--muted);font-size:13px;margin-top:4px;line-height:1.6}
.alert{border:1px solid var(--border);border-left:4px solid var(--accent);background:var(--surface);border-radius:12px;padding:11px 13px;font-size:14px;margin:14px 0;line-height:1.7}
.tabs{display:flex;gap:6px;flex-wrap:wrap;position:sticky;top:0;background:var(--bg);padding:10px 0;z-index:5}
.tab{border:1px solid var(--border);background:var(--surface);color:var(--text);border-radius:999px;padding:8px 16px;font-size:14px;cursor:pointer}
.tab.on{background:var(--accent);color:var(--on-accent);border-color:var(--accent);font-weight:700}
.grid{display:grid;grid-template-columns:1fr;gap:12px}
@media(min-width:700px){.grid{grid-template-columns:repeat(2,1fr)}}
@media(min-width:1100px){.grid{grid-template-columns:repeat(3,1fr)}}
@media(min-width:1500px){.grid{grid-template-columns:repeat(4,1fr)}}
.card{border:1px solid var(--border);background:var(--surface);border-radius:14px;padding:14px}
.label{font-size:12px;color:var(--muted);margin-bottom:6px}
.value{font-size:22px;font-weight:700;line-height:1.35}
.note{font-size:12px;color:var(--muted);margin-top:6px;line-height:1.65}
.src{font-size:11px;color:var(--muted);margin-top:8px}
a{color:var(--accent);text-decoration:none}
.rows{border:1px solid var(--border);background:var(--surface);border-radius:14px;overflow:hidden;margin-bottom:12px}
.row{display:flex;justify-content:space-between;gap:12px;padding:12px 14px;border-top:1px solid var(--border);font-size:14px;align-items:center}
.row:first-child{border-top:none}.muted{color:var(--muted);font-size:12px;margin-top:2px;line-height:1.55}
.right{text-align:right;white-space:nowrap}
.section{font-size:15px;font-weight:700;margin:18px 0 10px}
.search{width:100%;border:1px solid var(--border);background:var(--surface);color:var(--text);border-radius:12px;padding:12px;font-size:15px;margin-bottom:12px}
.down{color:#159467;font-weight:700}.up{color:#d64545;font-weight:700}.warn{color:#d97706;font-weight:700}
table{width:100%;border-collapse:collapse;font-size:14px;background:var(--surface)}
th,td{padding:11px;border-top:1px solid var(--border);text-align:right;vertical-align:top}
th:first-child,td:first-child{text-align:left}th{color:var(--muted);font-size:12px;border-top:none}
.tblwrap{border:1px solid var(--border);border-radius:14px;overflow-x:auto}
.panel{display:none}.panel.on{display:block}
.foot{color:var(--muted);font-size:12px;line-height:1.7;margin-top:18px}
"""

JS = """
function showTab(id,btn){
  document.querySelectorAll('.panel').forEach(p=>p.classList.toggle('on',p.id==='panel-'+id));
  document.querySelectorAll('.tab').forEach(t=>t.classList.toggle('on',t===btn));
  window.scrollTo({top:0});
}
function filterRows(inputId,listId){
  var q=document.getElementById(inputId).value.trim().toLowerCase();
  document.querySelectorAll('#'+listId+' .row').forEach(function(r){
    r.style.display=(!q||r.dataset.search.toLowerCase().includes(q))?'flex':'none';
  });
}
"""


def esc(x) -> str:
    return html.escape("" if x is None else str(x))


def src_line(source, url, when, manual=False):
    tag = "設定檔資料" if manual else "來源"
    date = f" · 資料日期 {esc(when)}" if when else " · 日期待更新"
    link = f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(source)}</a>' if url else esc(source)
    return f'<div class="src">{tag}：{link}{date}</div>'


def missing_card(label, source, url):
    return (f'<div class="card"><div class="label">{esc(label)}</div>'
            f'<div class="value">資料暫缺</div>'
            f'<div class="note">來源連不上或尚未更新，不顯示猜測數字。</div>'
            f'{src_line(source, url, None)}</div>')


def config_rows(cfg, empty_note):
    rows = []
    for it in cfg.get("items", []):
        val = it.get("value")
        shown = (f"{esc(val)}{esc(it.get('unit',''))}" if val is not None
                 else '<span class="warn">待更新</span>')
        rows.append(
            f'<div class="row"><div><b>{esc(it.get("label"))}</b>'
            f'<div class="muted">{esc(it.get("source_name",""))}</div></div>'
            f'<div class="right"><b>{shown}</b></div></div>')
    body = "".join(rows) or f'<div class="row">{esc(empty_note)}</div>'
    return f'<div class="rows">{body}</div>' + src_line(
        "data_life 設定檔（手動更新）", None, cfg.get("updated"), manual=True)


def flight_drop(d):
    cur, usual = d.get("current_price_twd"), d.get("usual_price_twd")
    if cur and usual:
        return (cur - usual) / usual * 100
    return None


def render(data: dict, configs: dict, generated_at: str) -> str:
    fx, go, wx = data.get("fx"), data.get("gold_oil"), data.get("weather")
    nba, other = data.get("nba"), data.get("other_sports")
    flights = configs["flights"]
    dests = flights.get("destinations", [])
    ranked = sorted([d for d in dests if flight_drop(d) is not None],
                    key=flight_drop)

    # ---- 總覽警示（只用真實抓到/設定檔有的資訊）----
    alerts = []
    if wx and wx.get("rain_prob_12h") is not None and wx["rain_prob_12h"] >= 60:
        alerts.append(f"台北未來12小時降雨機率最高 {wx['rain_prob_12h']}%")
    if wx and wx.get("aqi") is not None and wx["aqi"] > 100:
        alerts.append(f"台北空氣品質 AQI {wx['aqi']}，敏感族群注意")
    if ranked:
        d = ranked[0]
        alerts.append(f"機票跌最兇：{d['country']} {d['city']} 比平常 {flight_drop(d):.0f}%")
    if nba and nba["events"]:
        alerts.append(f"今日 NBA {len(nba['events'])} 場")
    alert_html = ("今日提醒　" + " · ".join(esc(a) for a in alerts)) if alerts \
        else "今日提醒　目前沒有特別警示（或部分來源暫缺，見各分頁標示）"

    # ---- 總覽卡片 ----
    cards = []
    if wx:
        rain = wx.get("rain_prob_12h")
        cards.append(f'<div class="card"><div class="label">天氣警示 · 台北</div>'
                     f'<div class="value">{esc(wx.get("weather_text","—"))} {esc(wx.get("temp_c",""))}°C</div>'
                     f'<div class="note">未來12小時降雨機率最高 {esc(rain if rain is not None else "—")}%'
                     f' · AQI {esc(wx.get("aqi","—"))}<br>只放警示，完整天氣用手機 app</div>'
                     f'{src_line(wx["source"], wx["source_url"], wx.get("data_time"))}</div>')
    else:
        cards.append(missing_card("天氣警示", "Open-Meteo", "https://open-meteo.com"))
    if fx:
        cards.append(f'<div class="card"><div class="label">美元匯率</div>'
                     f'<div class="value">{fx["usd_twd"]:.2f}</div>'
                     f'<div class="note">日圓 {fx["jpy_twd"]:.4f} · 歐元 {fx["eur_twd"]:.2f}（對台幣）</div>'
                     f'{src_line(fx["source"], fx["source_url"], fx.get("data_time"))}</div>')
    else:
        cards.append(missing_card("匯率", "ExchangeRate-API", "https://www.exchangerate-api.com"))
    if go and go.get("wti_usd"):
        cards.append(f'<div class="card"><div class="label">國際油價（西德州原油）</div>'
                     f'<div class="value">US$ {go["wti_usd"]:.2f} / 桶</div>'
                     f'<div class="note">布蘭特 US$ {go.get("brent_usd") or "—"} · 台灣零售油價見錢與房分頁</div>'
                     f'{src_line(go["source"], go["source_url"], go.get("wti_time"))}</div>')
    else:
        cards.append(missing_card("國際油價", "Yahoo Finance", "https://finance.yahoo.com"))
    if go and go.get("gold_usd_oz"):
        qian = go.get("gold_twd_per_qian")
        cards.append(f'<div class="card"><div class="label">國際金價</div>'
                     f'<div class="value">US$ {go["gold_usd_oz"]:,.0f} / 盎司</div>'
                     f'<div class="note">' + (f'換算約 NT$ {qian:,.0f} / 錢（參考）' if qian else '') + '</div>'
                     f'{src_line(go["source"], go["source_url"], go.get("gold_time"))}</div>')
    else:
        cards.append(missing_card("國際金價", "Yahoo Finance", "https://finance.yahoo.com"))
    if ranked:
        top = " · ".join(f'{esc(d["country"])} {esc(d["city"])} '
                         f'<span class="down">{flight_drop(d):.0f}%</span>'
                         for d in ranked[:3])
        cards.append(f'<div class="card"><div class="label">便宜機票 · 比平常跌最兇</div>'
                     f'<div class="value" style="font-size:18px">{top}</div>'
                     f'<div class="note">跟近30日平常價比。點「出行」搜尋想去的國家。</div>'
                     f'{src_line("data_life/flights.json 設定檔", None, flights.get("updated"), manual=True)}</div>')
    else:
        cards.append(f'<div class="card"><div class="label">便宜機票</div>'
                     f'<div class="value" style="font-size:18px">價格資料待更新</div>'
                     f'<div class="note">追蹤 {len(dests)} 個目的地，點「出行」可搜尋國家並連到 Google Flights 查即時價。</div>'
                     f'{src_line("data_life/flights.json 設定檔", None, flights.get("updated"), manual=True)}</div>')
    if nba:
        cards.append(f'<div class="card"><div class="label">今日籃球 · NBA</div>'
                     f'<div class="value">{len(nba["events"])} 場</div>'
                     f'<div class="note">比分見娛樂分頁；台灣職籃與其他運動也在娛樂分頁</div>'
                     f'{src_line(nba["source"], nba["source_url"], nba.get("data_time"))}</div>')
    else:
        cards.append(missing_card("今日籃球 · NBA", "ESPN", "https://www.espn.com/nba/scoreboard"))
    ent = configs["entertainment"]
    cards.append(f'<div class="card"><div class="label">娛樂精選</div>'
                 f'<div class="value" style="font-size:18px">電影 {len(ent.get("movies",[]))} 部 · 演唱會 {len(ent.get("concerts",[]))} 場</div>'
                 f'<div class="note">電影只挑大作／高評價；演唱會先列熱門場次，歌手名單之後再給。</div>'
                 f'{src_line("data_life/entertainment.json 設定檔", None, ent.get("updated"), manual=True)}</div>')
    goods = configs["goods"]
    cards.append(f'<div class="card"><div class="label">民生用品</div>'
                 f'<div class="value" style="font-size:18px">市場 / 超市 / 百貨分欄比</div>'
                 f'<div class="note">同品項換算單位價，見民生用品分頁。</div>'
                 f'{src_line("data_life/goods.json 設定檔", None, goods.get("updated"), manual=True)}</div>')

    # ---- 錢與房 ----
    money = ['<div class="section">匯率 / 油價 / 金價（即時抓取）</div><div class="grid">']
    money += cards[1:4]
    money.append('</div><div class="section">利率（房貸 / 定存 / 信貸）</div>')
    money.append(config_rows(configs["rates"], "尚未設定"))
    money.append('<div class="section">房價指數 / 水電價 / 台灣零售油價</div>')
    money.append(config_rows(configs["house_utilities"], "尚未設定"))
    money.append('<div class="foot">利率、房價指數、水電價沒有免費即時 API，用設定檔手動更新並標日期；來源連結在 data_life 設定檔裡。</div>')

    # ---- 出行 ----
    travel = ['<div class="section">天氣警示（台北）</div><div class="grid">', cards[0], '</div>']
    fw = configs["freeway"]
    travel.append('<div class="section">國道壅塞</div><div class="rows"><div class="row">'
                  f'<div><b>{esc(fw.get("status") or "即時路況請點官方查詢")}</b>'
                  f'<div class="muted">即時路況需要交通部 TDX 金鑰，本站不放金鑰，改連官方頁。</div></div>'
                  f'<div class="right"><a href="{esc(fw.get("source_url"))}" target="_blank" rel="noopener">1968 即時路況</a></div></div></div>'
                  + src_line(fw.get("source_name", ""), fw.get("source_url"), fw.get("updated"), manual=True))
    travel.append('<div class="section">便宜機票 · 搜尋想去的國家或城市</div>')
    travel.append('<input class="search" id="flight-q" placeholder="搜尋國家或城市，例如：日本、東京、越南、澳洲" oninput="filterRows(\'flight-q\',\'flight-list\')">')
    rows = []
    for d in dests:
        drop = flight_drop(d)
        if drop is not None:
            price = (f'<b>NT$ {d["current_price_twd"]:,}</b>'
                     f'<div class="muted">平常 NT$ {d["usual_price_twd"]:,} · '
                     f'<span class="{"down" if drop < 0 else "up"}">{drop:.0f}%</span></div>')
        else:
            price = '<b>價格待更新</b><div class="muted">點右邊查即時價</div>'
        note = esc(d.get("travel_dates_note") or "台北出發來回 · 彈性日期")
        rows.append(f'<div class="row" data-search="{esc(d["country"])} {esc(d["city"])} {esc(d.get("city_en",""))}">'
                    f'<div><b>{esc(d["country"])} · {esc(d["city"])}</b><div class="muted">{note}</div></div>'
                    f'<div class="right">{price}'
                    f'<div class="muted"><a href="{esc(d.get("google_flights_url"))}" target="_blank" rel="noopener">Google Flights 查價</a></div></div></div>')
    travel.append(f'<div class="rows" id="flight-list">{"".join(rows)}</div>')
    travel.append(src_line("data_life/flights.json 設定檔", None, flights.get("updated"), manual=True))
    travel.append('<div class="foot">機票價格由設定檔更新（目前價 vs 近30日平常價），總覽依跌幅排名；訂票前請點 Google Flights 確認即時可訂價格與行李條件。</div>')

    # ---- 娛樂 ----
    fun = ['<div class="section">籃球（主要）· NBA</div>']
    if nba and nba["events"]:
        rows = []
        for e in nba["events"]:
            score = " - ".join(f'{esc(t["name"])} {esc(t["score"])}' for t in e["teams"])
            rows.append(f'<div class="row" data-search="{esc(e["name"])}"><div><b>{score}</b>'
                        f'<div class="muted">{esc(e["time_taipei"])} 台北時間</div></div>'
                        f'<div class="right"><b>{esc(e["status"])}</b></div></div>')
        fun.append(f'<div class="rows">{"".join(rows)}</div>')
        fun.append(src_line(nba["source"], nba["source_url"], nba.get("data_time")))
    elif nba:
        fun.append('<div class="rows"><div class="row">今日 NBA 無賽事（ESPN 資料）</div></div>')
        fun.append(src_line(nba["source"], nba["source_url"], nba.get("data_time")))
    else:
        fun.append('<div class="rows"><div class="row">NBA 資料暫缺，來源連不上。</div></div>')
    tb = ent.get("taiwan_basketball", {})
    tb_links = " · ".join(f'<a href="{esc(s["url"])}" target="_blank" rel="noopener">{esc(s["name"])}</a>'
                          for s in tb.get("sources", []))
    if tb.get("games"):
        grows = "".join(f'<div class="row"><div><b>{esc(g.get("name"))}</b>'
                        f'<div class="muted">{esc(g.get("time",""))}</div></div>'
                        f'<div class="right"><b>{esc(g.get("score",""))}</b></div></div>'
                        for g in tb["games"])
        fun.append(f'<div class="section">台灣職籃</div><div class="rows">{grows}</div>')
    else:
        fun.append(f'<div class="section">台灣職籃</div><div class="rows"><div class="row">'
                   f'<div><b>賽程／比分待更新</b><div class="muted">沒有免費即時 API，先附官方連結：{tb_links}</div></div></div></div>')
    fun.append('<div class="section">其他運動（搜尋隊伍或賽事）</div>')
    fun.append('<input class="search" id="sport-q" placeholder="搜尋其他運動，例如：MLB、英超、隊伍名" oninput="filterRows(\'sport-q\',\'sport-list\')">')
    if other and other["events"]:
        rows = []
        for e in other["events"]:
            score = " - ".join(f'{esc(t["name"])} {esc(t["score"])}' for t in e["teams"])
            rows.append(f'<div class="row" data-search="{esc(e["sport"])} {esc(e["league"])} {esc(e["name"])}">'
                        f'<div><b>{esc(e["sport"])} · {esc(e["league"])}</b><div class="muted">{score} · {esc(e["time_taipei"])}</div></div>'
                        f'<div class="right"><b>{esc(e["status"])}</b></div></div>')
        fun.append(f'<div class="rows" id="sport-list">{"".join(rows)}</div>')
        fun.append(src_line(other["source"], other["source_url"], other.get("data_time")))
    else:
        fun.append('<div class="rows" id="sport-list"><div class="row">其他運動今日無賽事或資料暫缺（ESPN）。</div></div>')
    fun.append('<div class="section">電影精選（只挑大作 / 評價最好）</div>')
    if ent.get("movies"):
        rows = "".join(f'<div class="row"><div><b>{esc(m.get("title"))}</b>'
                       f'<div class="muted">{esc(m.get("tag",""))} · 上映 {esc(m.get("release_date",""))}</div></div>'
                       f'<div class="right"><b>{esc(m.get("rating",""))}</b></div></div>'
                       for m in ent["movies"])
        fun.append(f'<div class="rows">{rows}</div>')
    else:
        links = " · ".join(f'<a href="{esc(s["url"])}" target="_blank" rel="noopener">{esc(s["name"])}</a>'
                           for s in ent.get("movie_sources", []))
        fun.append(f'<div class="rows"><div class="row"><div><b>本週精選待更新</b>'
                   f'<div class="muted">只挑少數大作或評價最好的，不列全部新片。來源：{links}</div></div></div></div>')
    fun.append('<div class="section">演唱會（先列熱門場次）</div>')
    watch = ent.get("singer_watchlist", [])
    if ent.get("concerts"):
        rows = "".join(f'<div class="row"><div><b>{esc(c.get("name"))}</b>'
                       f'<div class="muted">{esc(c.get("date",""))} · 售票 {esc(c.get("ticket_date",""))}</div></div>'
                       f'<div class="right">' + (f'<a href="{esc(c["url"])}" target="_blank" rel="noopener">售票頁</a>' if c.get("url") else '') + '</div></div>'
                       for c in ent["concerts"])
        fun.append(f'<div class="rows">{rows}</div>')
    else:
        links = " · ".join(f'<a href="{esc(s["url"])}" target="_blank" rel="noopener">{esc(s["name"])}</a>'
                           for s in ent.get("concert_sources", []))
        fun.append(f'<div class="rows"><div class="row"><div><b>熱門場次待更新</b>'
                   f'<div class="muted">售票來源：{links}</div></div></div></div>')
    fun.append(f'<div class="foot">追蹤歌手名單：{esc("、".join(watch)) if watch else "尚未設定（之後給名單，填進 data_life/entertainment.json 的 singer_watchlist）"}。</div>')
    fun.append(src_line("data_life/entertainment.json 設定檔", None, ent.get("updated"), manual=True))

    # ---- 民生用品 ----
    channels = goods.get("channels", {})
    head = "".join(f"<th>{esc(channels.get(k, k))}</th>"
                   for k in ("market", "supermarket", "department"))
    trs = []
    for it in goods.get("items", []):
        tds = []
        for k in ("market", "supermarket", "department"):
            c = it.get("channels", {}).get(k, {})
            if c.get("price") is not None:
                tds.append(f'<td><b>{esc(c["price"])}</b>'
                           f'<div class="muted">{esc(c.get("promo_type") or "")} · {esc(c.get("date") or "")}<br>{esc(c.get("source") or "")}</div></td>')
            else:
                tds.append('<td><span class="warn">待更新</span></td>')
        trs.append(f'<tr><td><b>{esc(it.get("name"))}</b><div class="muted">{esc(it.get("unit"))}</div></td>{"".join(tds)}</tr>')
    goods_html = (f'<div class="section">民生用品比價（單位價）</div>'
                  f'<div class="tblwrap"><table><tr><th>品項</th>{head}</tr>{"".join(trs)}</table></div>'
                  + src_line("data_life/goods.json 設定檔", None, goods.get("updated"), manual=True)
                  + '<div class="foot">比較方法：同一品項換算單位價（每顆／每公升／每公斤／每抽），傳統市場、超市、百貨超市分欄；特價、會員價、買一送一分開標，每筆標查價日期與來源。台灣沒有官方即時超市比價 API，這裡每週手動更新特價與重點品項，不假裝即時。</div>')

    tabs = [("overview", "總覽"), ("money", "錢與房"), ("travel", "出行"),
            ("fun", "娛樂"), ("goods", "民生用品")]
    tab_html = "".join(
        f'<button class="tab{" on" if i == 0 else ""}" onclick="showTab(\'{tid}\',this)">{name}</button>'
        for i, (tid, name) in enumerate(tabs))
    panels = {
        "overview": f'<div class="grid">{"".join(cards)}</div>',
        "money": "".join(money), "travel": "".join(travel),
        "fun": "".join(fun), "goods": goods_html,
    }
    panel_html = "".join(
        f'<section class="panel{" on" if i == 0 else ""}" id="panel-{tid}">{panels[tid]}</section>'
        for i, (tid, _) in enumerate(tabs))

    return f"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>生活總覽</title><style>{CSS}</style></head>
<body><div class="wrap">
<h1>生活總覽</h1>
<div class="sub">匯率、油金、天氣警示、機票、籃球、電影、演唱會、民生用品 · 產生時間 {esc(generated_at)}（台北）· 每個數字都標來源與日期，抓不到就顯示資料暫缺，不編數字</div>
<div class="alert">{alert_html}</div>
<nav class="tabs">{tab_html}</nav>
{panel_html}
<div class="foot">即時抓取：匯率（ExchangeRate-API）、國際金價/油價（Yahoo Finance）、台北天氣/AQI（Open-Meteo）、NBA 與其他運動比分（ESPN）。設定檔手動更新：機票價格、利率、房價指數、水電價、國道提醒、電影、演唱會、台灣職籃、民生用品價格（data_life/*.json）。</div>
</div><script>{JS}</script></body></html>
"""


def load_configs(base_dir: str) -> dict:
    configs = {}
    for name in ("flights", "rates", "house_utilities", "freeway",
                 "entertainment", "goods"):
        path = os.path.join(base_dir, "data_life", name + ".json")
        try:
            with open(path, encoding="utf-8") as f:
                configs[name] = json.load(f)
        except Exception:
            configs[name] = {}
    return configs

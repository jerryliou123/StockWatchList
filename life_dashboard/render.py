"""把抓到的資料 + 設定檔渲染成單一 life.html（五分頁，純靜態 + 瀏覽器即時刷新）。

- 總覽卡片可點，跳到對應分頁細項。
- 天氣：瀏覽器定位（需使用者允許）+ Open-Meteo 即時抓所在地區；
  定位被拒/失敗時顯示伺服器端台北資料並標明。
- NBA：開頁後瀏覽器端向 ESPN 即時刷新比分（CORS 允許）。
- 匯率/油價/金價：近 90 日走勢圖 + 高低點與距離。
"""
from __future__ import annotations

import html
import json
import os
import re
from datetime import date, timedelta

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
.card.click{cursor:pointer}.card.click:hover{border-color:var(--accent)}
.more{float:right;color:var(--accent);font-size:12px}
.label{font-size:12px;color:var(--muted);margin-bottom:6px}
.value{font-size:22px;font-weight:700;line-height:1.35}
.note{font-size:12px;color:var(--muted);margin-top:6px;line-height:1.65}
.src{font-size:11px;color:var(--muted);margin-top:8px}
a{color:var(--accent);text-decoration:none}
.rows{border:1px solid var(--border);background:var(--surface);border-radius:14px;overflow:hidden;margin-bottom:12px}
.row{display:flex;justify-content:space-between;gap:12px;padding:12px 14px;border-top:1px solid var(--border);font-size:14px;align-items:center}
.row:first-child{border-top:none}.muted{color:var(--muted);font-size:12px;margin-top:2px;line-height:1.55}
.right{text-align:right;white-space:nowrap}
.section{font-size:15px;font-weight:700;margin:18px 0 10px;scroll-margin-top:64px}
.search{width:100%;border:1px solid var(--border);background:var(--surface);color:var(--text);border-radius:12px;padding:12px;font-size:15px;margin-bottom:12px}
.down{color:#159467;font-weight:700}.up{color:#d64545;font-weight:700}.warn{color:#d97706;font-weight:700}
table{width:100%;border-collapse:collapse;font-size:14px;background:var(--surface)}
th,td{padding:11px;border-top:1px solid var(--border);text-align:right;vertical-align:top}
th:first-child,td:first-child{text-align:left}th{color:var(--muted);font-size:12px;border-top:none}
.tblwrap{border:1px solid var(--border);border-radius:14px;overflow-x:auto}
.panel{display:none}.panel.on{display:block}
.foot{color:var(--muted);font-size:12px;line-height:1.7;margin-top:18px}
.chart{width:100%;height:auto;display:block;margin-top:8px}
.spark{width:100%;height:34px;display:block;margin-top:8px}
.ic{display:inline-flex;vertical-align:-4px;margin-right:6px}
.ic svg{width:19px;height:19px}
.tab .ic svg{width:16px;height:16px}.section .ic svg{width:20px;height:20px}
.logo{width:26px;height:26px;object-fit:contain;vertical-align:-7px;margin-right:5px}
.badge{display:inline-flex;align-items:center;justify-content:center;min-width:30px;height:26px;padding:0 5px;border-radius:8px;background:var(--accent);color:var(--on-accent);font-size:11px;font-weight:700;vertical-align:-7px;margin-right:6px}
.rem{display:inline-block;cursor:pointer;text-decoration:underline;text-underline-offset:3px;margin-right:4px}
.pos{color:#d64545;font-weight:700}.neg{color:#159467;font-weight:700}
"""

JS = """
function showTab(id,btn){
  document.querySelectorAll('.panel').forEach(p=>p.classList.toggle('on',p.id==='panel-'+id));
  document.querySelectorAll('.tab').forEach(t=>t.classList.toggle('on',t.dataset.tab===id));
  if(!btn) window.scrollTo({top:0});
}
function goTab(id,anchor){
  showTab(id,true);
  var el=anchor&&document.getElementById(anchor);
  if(el){el.scrollIntoView({behavior:'smooth',block:'start'});}
  else window.scrollTo({top:0});
}
function filterGoods(){
  var q=document.getElementById('goods-q').value.trim().toLowerCase();
  var shown=0;
  document.querySelectorAll('#goods-table tr[data-search]').forEach(function(r){
    var ok=!q||r.dataset.search.toLowerCase().includes(q);
    r.style.display=ok?'':'none'; if(ok)shown++;
  });
  document.getElementById('goods-none').style.display=shown?'none':'block';
}
function filterRows(inputId,listId){
  var q=document.getElementById(inputId).value.trim().toLowerCase();
  document.querySelectorAll('#'+listId+' .row').forEach(function(r){
    r.style.display=(!q||r.dataset.search.toLowerCase().includes(q))?'flex':'none';
  });
}
var WX_TEXT={0:'晴',1:'大致晴朗',2:'多雲',3:'陰',45:'霧',48:'霧',51:'毛毛雨',53:'毛毛雨',55:'毛毛雨',61:'小雨',63:'雨',65:'大雨',71:'小雪',73:'雪',75:'大雪',80:'陣雨',81:'陣雨',82:'大陣雨',95:'雷雨',96:'雷雨',99:'雷雨'};
function setAll(cls,txt){document.querySelectorAll('.'+cls).forEach(function(e){e.textContent=txt;});}
function liveWeather(lat,lon,place){
  var u='https://api.open-meteo.com/v1/forecast?latitude='+lat+'&longitude='+lon+
    '&current=temperature_2m,weather_code&hourly=precipitation_probability&forecast_days=2&timezone=auto';
  fetch(u).then(function(r){return r.json();}).then(function(d){
    var cur=d.current, times=d.hourly.time, probs=d.hourly.precipitation_probability;
    var nowH=String(cur.time).slice(0,13), fut=[];
    for(var i=0;i<times.length;i++){if(times[i].slice(0,13)>=nowH&&probs[i]!=null)fut.push(probs[i]);}
    fut=fut.slice(0,12);
    var rain=fut.length?Math.max.apply(null,fut):null;
    setAll('wx-place',place);
    setAll('wx-main',(WX_TEXT[cur.weather_code]||'—')+' '+cur.temperature_2m+'°C');
    setAll('wx-rain',rain==null?'—':rain+'%');
    setAll('wx-live','即時刷新 '+new Date().toLocaleTimeString('zh-TW',{hour:'2-digit',minute:'2-digit'})+'（所在地區，Open-Meteo）');
  }).catch(function(){});
  fetch('https://air-quality-api.open-meteo.com/v1/air-quality?latitude='+lat+'&longitude='+lon+'&current=us_aqi&timezone=auto')
    .then(function(r){return r.json();}).then(function(d){setAll('wx-aqi',d.current.us_aqi);}).catch(function(){});
}
function initWeather(){
  if(!navigator.geolocation) return;
  navigator.geolocation.getCurrentPosition(function(pos){
    var lat=pos.coords.latitude.toFixed(3), lon=pos.coords.longitude.toFixed(3);
    liveWeather(lat,lon,'所在地區');
    fetch('https://api.bigdatacloud.net/data/reverse-geocode-client?latitude='+lat+'&longitude='+lon+'&localityLanguage=zh-Hant')
      .then(function(r){return r.json();}).then(function(d){
        var name=d.city||d.locality||d.principalSubdivision;
        if(name) setAll('wx-place',name);
      }).catch(function(){});
    setInterval(function(){liveWeather(lat,lon,document.querySelector('.wx-place').textContent);},600000);
  },function(){/* 定位被拒：維持台北伺服器資料，頁面已標明 */},{timeout:8000});
}
function liveNBA(){
  fetch('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard')
    .then(function(r){return r.json();}).then(function(d){
      var evs=d.events||[];
      setAll('nba-count',evs.length+' 場');
      var box=document.getElementById('nba-list');
      if(box&&evs.length){
        box.innerHTML=evs.map(function(e){
          var comp=(e.competitions||[{}])[0];
          var score=(comp.competitors||[]).map(function(c){
            var logo=c.team.logo?'<img class="logo" src="'+c.team.logo+'" alt="'+c.team.displayName+' 隊徽" onerror="this.style.display=\\'none\\'">':'';
            return logo+c.team.displayName+' '+(c.score||'');
          }).join(' - ');
          var st=(e.status&&e.status.type&&e.status.type.detail)||'';
          return '<div class="row"><div><b>'+score+'</b></div><div class="right"><b>'+st+'</b></div></div>';
        }).join('');
      }
      setAll('nba-live','即時刷新 '+new Date().toLocaleTimeString('zh-TW',{hour:'2-digit',minute:'2-digit'})+'（ESPN）');
    }).catch(function(){});
}
document.addEventListener('DOMContentLoaded',function(){
  initWeather(); liveNBA(); setInterval(liveNBA,60000);
});
"""


def esc(x) -> str:
    return html.escape("" if x is None else str(x))


_ICON_PATHS = {
 "cloud": '<path d="M7 18h10a4 4 0 0 0 .5-7.97A6 6 0 0 0 6.2 8.6 4.5 4.5 0 0 0 7 18z"/><circle cx="17.5" cy="6" r="2.4"/>',
 "fx": '<circle cx="12" cy="12" r="9"/><path d="M12 6v12M15 8.5c-.7-1-1.8-1.5-3-1.5-1.7 0-3 1-3 2.3 0 3.4 6 1.9 6 4.4 0 1.3-1.3 2.3-3 2.3-1.2 0-2.3-.5-3-1.5"/>',
 "oil": '<path d="M12 3c3.5 4.2 6 7.6 6 11a6 6 0 1 1-12 0c0-3.4 2.5-6.8 6-11z"/>',
 "gold": '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><path d="M12 3.5v3M12 17.5v3M3.5 12h3M17.5 12h3"/>',
 "plane": '<path d="M3 11l18-7-5 16-4.5-6L6 16l1.5-4L3 11z"/><path d="M11.5 14L21 4"/>',
 "ball": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3v18M5.5 5.5c4 3.5 4 9.5 0 13M18.5 5.5c-4 3.5-4 9.5 0 13"/>',
 "film": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 5v14M17 5v14M3 9h4M3 15h4M17 9h4M17 15h4"/>',
 "cart": '<path d="M3 4h2.5l2.2 11h10.6l2-8H7"/><circle cx="9" cy="20" r="1.6"/><circle cx="17" cy="20" r="1.6"/>',
 "road": '<path d="M6 21L10 3M18 21L14 3M12 18v-2.5M12 12.5V10M12 7V4.5"/>',
 "house": '<path d="M4 11l8-7 8 7M6.5 9.5V20h11V9.5M10 20v-5h4v5"/>',
 "percent": '<path d="M19 5L5 19"/><circle cx="7.5" cy="7.5" r="2.8"/><circle cx="16.5" cy="16.5" r="2.8"/>',
 "ticket": '<path d="M4 8a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v2a2.5 2.5 0 0 0 0 5v1a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-1a2.5 2.5 0 0 0 0-5z"/><path d="M13 6v2M13 11v2M13 16v2"/>',
 "chart": '<path d="M4 20V6M4 20h16"/><path d="M7 15l4-5 3.5 3L19 7"/>',
 "home": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
 "bolt": '<path d="M13 2L4.5 13.5H11L9.5 22 19 10h-6.5z"/>',
}
_ICON_COLORS = {"cloud":"#38bdf8","fx":"#16a34a","oil":"#b45309","gold":"#d97706",
 "plane":"#2563eb","ball":"#ea580c","film":"#9333ea","cart":"#db2777",
 "road":"#64748b","house":"#0f766e","percent":"#dc2626","ticket":"#7c3aed",
 "chart":"#2563eb","home":"#0891b2","bolt":"#eab308"}

def icon(name):
    path = _ICON_PATHS.get(name, "")
    color = _ICON_COLORS.get(name, "var(--accent)")
    return (f'<span class="ic" style="color:{color}" aria-hidden="true">'
            f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            f'{path}</svg></span>')

def src_line(source, url, when, manual=False):
    tag = "設定檔資料" if manual else "來源"
    date = f" · 資料日期 {esc(when)}" if when else " · 日期待更新"
    link = f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(source)}</a>' if url else esc(source)
    return f'<div class="src">{tag}：{link}{date}</div>'


def chart_svg(series, height=90, spark=False):
    """series: [[date, value], ...] → inline SVG 折線。"""
    if not series or len(series) < 2:
        return ""
    vals = [v for _, v in series]
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1
    w, h, pad = 320, height, 6
    pts = []
    for i, v in enumerate(vals):
        x = pad + i * (w - 2 * pad) / (len(vals) - 1)
        y = pad + (hi - v) / span * (h - 2 * pad)
        pts.append(f"{x:.1f},{y:.1f}")
    hi_i, lo_i = vals.index(hi), vals.index(lo)
    def dot(i, color):
        x = pad + i * (w - 2 * pad) / (len(vals) - 1)
        y = pad + (hi - vals[i]) / span * (h - 2 * pad)
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{color}"/>'
    cls = "spark" if spark else "chart"
    return (f'<svg class="{cls}" viewBox="0 0 {w} {h}" preserveAspectRatio="none" '
            f'role="img" aria-label="近90日走勢圖">'
            f'<polyline points="{" ".join(pts)}" fill="none" '
            f'stroke="var(--accent)" stroke-width="2"/>'
            f'{dot(hi_i, "#d64545")}{dot(lo_i, "#159467")}</svg>')


def hi_lo_note(series, fmt="{:,.2f}"):
    if not series:
        return ""
    vals = [v for _, v in series]
    hi, lo, cur = max(vals), min(vals), vals[-1]
    hi_d = series[vals.index(hi)][0]
    lo_d = series[vals.index(lo)][0]
    from_hi = (cur - hi) / hi * 100 if hi else 0
    from_lo = (cur - lo) / lo * 100 if lo else 0
    return (f'近90日高 <b>{fmt.format(hi)}</b>（{esc(hi_d)}）· '
            f'低 <b>{fmt.format(lo)}</b>（{esc(lo_d)}）<br>'
            f'目前距高點 {from_hi:+.1f}% · 距低點 {from_lo:+.1f}%')


def trend_card(label, value_html, series, fmt, source, url, when, tab=None, anchor=None):
    click = f' class="card click" onclick="goTab(\'{tab}\',\'{anchor}\')"' if tab else ' class="card"'
    more = '<span class="more">點看細項 ›</span>' if tab else ''
    return (f'<div{click}><div class="label">{esc(label)}{more}</div>'
            f'<div class="value">{value_html}</div>'
            f'{chart_svg(series)}'
            f'<div class="note">{hi_lo_note(series, fmt)}</div>'
            f'{src_line(source, url, when)}</div>')


def missing_card(label, source, url, tab=None, anchor=None):
    click = f' class="card click" onclick="goTab(\'{tab}\',\'{anchor}\')"' if tab else ' class="card"'
    return (f'<div{click}><div class="label">{esc(label)}</div>'
            f'<div class="value">資料暫缺</div>'
            f'<div class="note">來源連不上或尚未更新，不顯示猜測數字。</div>'
            f'{src_line(source, url, None)}</div>')


def config_rows(cfg, empty_note):
    rows = []
    for it in cfg.get("items", []):
        val = it.get("value")
        shown = (f"{esc(val)}{esc(it.get('unit',''))}" if val is not None
                 else '<span class="warn">待更新</span>')
        src = esc(it.get("source_name", ""))
        if it.get("source_url"):
            src = f'<a href="{esc(it["source_url"])}" target="_blank" rel="noopener">{src}</a>'
        meta = " · ".join(x for x in [src, esc(it.get("date") or ""),
                                      esc(it.get("note") or "")] if x)
        rows.append(
            f'<div class="row"><div><b>{esc(it.get("label"))}</b>'
            f'<div class="muted">{meta}</div></div>'
            f'<div class="right"><b>{shown}</b></div></div>')
    body = "".join(rows) or f'<div class="row">{esc(empty_note)}</div>'
    return f'<div class="rows">{body}</div>' + src_line(
        "data_life 設定檔（查證後填入，依公告/月更新）", None,
        cfg.get("updated"), manual=True)


def flight_drop(d):
    cur, usual = d.get("current_price_twd"), d.get("usual_price_twd")
    if cur and usual:
        return (cur - usual) / usual * 100
    return None


def house_index_html(cfg):
    hi = cfg.get("house_index") or {}
    rows_data = hi.get("rows") or []
    if not rows_data:
        return ""
    def pct(v):
        if v is None:
            return "—"
        cls = "pos" if v > 0 else "neg" if v < 0 else ""
        return f'<span class="{cls}">{v:+.2f}%</span>'
    trs = "".join(
        f'<tr><td><b>{esc(r.get("area"))}</b></td><td><b>{esc(r.get("index"))}</b></td>'
        f'<td>{pct(r.get("qoq_pct"))}</td><td>{pct(r.get("yoy_pct"))}</td></tr>'
        for r in rows_data)
    src = esc(hi.get("source_name", "內政部不動產資訊平台"))
    if hi.get("source_url"):
        src = f'<a href="{esc(hi["source_url"])}" target="_blank" rel="noopener">{src}</a>'
    return (f'<div class="label">{icon("house")}住宅價格指數（{esc(hi.get("period"))}，'
            f'基期 {esc(hi.get("base_period"))}）</div>'
            f'<div class="tblwrap"><table><tr><th>地區</th><th>指數</th>'
            f'<th>季增減（比上一季）</th><th>年增減（比去年同季）</th></tr>{trs}</table></div>'
            f'<div class="src">設定檔資料：{src} · 資料期間 {esc(hi.get("period"))}'
            + (f' · 公布 {esc(hi["published"])}' if hi.get("published") else '')
            + '</div>'
            f'<div class="foot">{esc(hi.get("note") or "")}</div>'
            + _hsinchu_html(hi))


def _hsinchu_html(hi):
    h = hi.get("hsinchu_private") or {}
    if not h:
        return ""
    def pct(v):
        if v is None:
            return "—"
        cls = "pos" if v > 0 else "neg" if v < 0 else ""
        return f'<span class="{cls}">{v:+.2f}%</span>'
    src = esc(h.get("source_name", ""))
    if h.get("source_url"):
        src = f'<a href="{esc(h["source_url"])}" target="_blank" rel="noopener">{src}</a>'
    return (f'<div class="rows" style="margin-top:10px"><div class="row">'
            f'<div><b>{esc(h.get("label"))}</b>'
            f'<div class="muted">{esc(h.get("period"))} · 季增減 {pct(h.get("qoq_pct"))} · '
            f'年增減 {pct(h.get("yoy_pct"))}<br>{esc(h.get("note") or "")}</div></div>'
            f'<div class="right"><b>{esc(h.get("index"))}</b>'
            f'<div class="muted">{src}</div></div></div></div>')


def render(data: dict, configs: dict, generated_at: str) -> str:
    fx, go, wx = data.get("fx"), data.get("gold_oil"), data.get("weather")
    nba, other = data.get("nba"), data.get("other_sports")
    hist = (data.get("history") or {}).get("series", {})
    hist_src = (data.get("history") or {}).get("source", "Yahoo Finance")
    hist_url = (data.get("history") or {}).get("source_url", "https://finance.yahoo.com")
    hist_time = (data.get("history") or {}).get("data_time")
    freeway = data.get("freeway")
    flights = configs["flights"]
    dests = flights.get("destinations", [])
    ranked = sorted([d for d in dests if flight_drop(d) is not None],
                    key=flight_drop)
    priced = sorted([d for d in dests if d.get("current_price_twd")],
                    key=lambda d: d["current_price_twd"])

    # ---- 今日提醒（規則式，從真實資料觸發）----
    try:
        gen_date = date.fromisoformat(generated_at[:10])
    except Exception:
        gen_date = date.today()
    reminders = []  # (text, tab, anchor)
    if wx and wx.get("rain_prob_12h") is not None and wx["rain_prob_12h"] >= 50:
        reminders.append((f"台北未來12小時降雨機率最高 {wx['rain_prob_12h']}%，出門記得帶傘", "travel", "sec-weather"))
    if wx and wx.get("aqi") is not None and wx["aqi"] > 100:
        reminders.append((f"台北空氣品質 AQI {wx['aqi']}，敏感族群注意", "travel", "sec-weather"))
    for key, label, thr in (("usd", "美元匯率", 1.0), ("gold", "金價", 1.5), ("wti", "國際油價", 2.0)):
        ser = hist.get(key) or []
        if len(ser) >= 2 and ser[-2][1]:
            chg = (ser[-1][1] - ser[-2][1]) / ser[-2][1] * 100
            if abs(chg) >= thr:
                reminders.append((f"{label}單日{'大漲' if chg > 0 else '大跌'} {chg:+.1f}%", "money", "sec-fx" if key == "usd" else ("sec-gold" if key == "gold" else "sec-oil")))
    if gen_date.weekday() in (5, 6):
        reminders.append(("中油油價每週一凌晨調整，週末留意下週漲跌公告", "money", "sec-house"))
    if ranked and flight_drop(ranked[0]) <= -10:
        d0 = ranked[0]
        reminders.append((f"機票優惠：{d0['country']} {d0['city']} 比平常價低 {abs(flight_drop(d0)):.0f}%", "travel", "sec-flights"))
    elif priced:
        d0 = priced[0]
        reminders.append((f"目前查到最低機票：{d0['country']} {d0['city']} NT$ {d0['current_price_twd']:,}", "travel", "sec-flights"))
    if freeway and freeway.get("slowest") and freeway["slowest"][0]["speed"] < 40:
        s0 = freeway["slowest"][0]
        reminders.append((f"國道壅塞：{s0['name']} 僅 {s0['speed']:.0f} km/h", "travel", "sec-freeway"))
    ent0 = configs["entertainment"]
    for c in ent0.get("concerts", []):
        for m in re.findall(r"(20\d\d)-(\d\d)-(\d\d)", str(c.get("ticket_date") or "")):
            try:
                td = date(int(m[0]), int(m[1]), int(m[2]))
            except Exception:
                continue
            if gen_date <= td <= gen_date + timedelta(days=7):
                reminders.append((f"演唱會售票：{c.get('name','')} {td.isoformat()} 開賣", "fun", "sec-concerts"))
                break
    for mv in ent0.get("movies", []):
        try:
            rd = date.fromisoformat(str(mv.get("release_date"))[:10])
        except Exception:
            continue
        if gen_date <= rd <= gen_date + timedelta(days=7):
            reminders.append((f"電影本週上映：{mv.get('title','')}（{rd.isoformat()}）", "fun", "sec-movies"))
    for cfg_name, label in (("rates", "利率"), ("house_utilities", "房價/水電")):
        upd = str(configs[cfg_name].get("updated") or "")
        try:
            ud = date.fromisoformat(upd[:10])
            if gen_date - timedelta(days=7) <= ud <= gen_date:
                reminders.append((f"{label}資料已更新（{upd[:10]} 查證）", "money", "sec-rates" if cfg_name == "rates" else "sec-house"))
        except Exception:
            pass
    if nba and nba["events"]:
        reminders.append((f"今日 NBA {len(nba['events'])} 場", "fun", "sec-nba"))
    reminders = reminders[:5]
    if reminders:
        alert_html = "今日提醒　" + " · ".join(
            f'<span class="rem" onclick="goTab(\'{t}\',\'{a}\')">{esc(txt)}</span>'
            for txt, t, a in reminders)
    else:
        alert_html = "今日提醒　今日無特別提醒"

    # ---- 天氣卡（總覽 + 出行共用，class 供即時刷新）----
    if wx:
        rain = wx.get("rain_prob_12h")
        wx_card = (
            '<div class="card click" onclick="goTab(\'travel\',\'sec-weather\')">'
            f'<div class="label">{icon("cloud")}天氣 · <span class="wx-place">台北</span>'
            '<span class="more">點看細項 ›</span></div>'
            f'<div class="value wx-main">{esc(wx.get("weather_text","—"))} {esc(wx.get("temp_c",""))}°C</div>'
            f'<div class="note">未來12小時降雨機率最高 <b class="wx-rain">{esc(str(rain) + "%" if rain is not None else "—")}</b>'
            f' · AQI <span class="wx-aqi">{esc(wx.get("aqi","—"))}</span><br>'
            '<span class="wx-live">允許定位後自動改顯示所在地區氣溫與降雨機率；未定位先顯示台北</span></div>'
            f'{src_line(wx["source"], wx["source_url"], wx.get("data_time"))}</div>')
    else:
        wx_card = missing_card("天氣", "Open-Meteo", "https://open-meteo.com",
                               "travel", "sec-weather")

    # ---- 總覽卡片（全部可點）----
    cards = [wx_card]
    if fx:
        cards.append(
            '<div class="card click" onclick="goTab(\'money\',\'sec-fx\')">'
            f'<div class="label">{icon("fx")}美元匯率<span class="more">點看趨勢 ›</span></div>'
            f'<div class="value">{fx["usd_twd"]:.2f}</div>'
            f'{chart_svg(hist.get("usd"), height=40, spark=True)}'
            f'<div class="note">日圓 {fx["jpy_twd"]:.4f} · 歐元 {fx["eur_twd"]:.2f}（對台幣）<br>'
            f'{hi_lo_note(hist.get("usd"))}</div>'
            f'{src_line(fx["source"], fx["source_url"], fx.get("data_time"))}</div>')
    else:
        cards.append(missing_card("匯率", "ExchangeRate-API",
                                  "https://www.exchangerate-api.com", "money", "sec-fx"))
    if go and go.get("wti_usd"):
        cards.append(
            '<div class="card click" onclick="goTab(\'money\',\'sec-oil\')">'
            f'<div class="label">{icon("oil")}國際油價（西德州原油）<span class="more">點看趨勢 ›</span></div>'
            f'<div class="value">US$ {go["wti_usd"]:.2f} / 桶</div>'
            f'{chart_svg(hist.get("wti"), height=40, spark=True)}'
            f'<div class="note">布蘭特 US$ {go.get("brent_usd") or "—"}<br>'
            f'{hi_lo_note(hist.get("wti"))}</div>'
            f'{src_line(go["source"], go["source_url"], go.get("wti_time"))}</div>')
    else:
        cards.append(missing_card("國際油價", "Yahoo Finance",
                                  "https://finance.yahoo.com", "money", "sec-oil"))
    if go and go.get("gold_usd_oz"):
        qian = go.get("gold_twd_per_qian")
        cards.append(
            '<div class="card click" onclick="goTab(\'money\',\'sec-gold\')">'
            f'<div class="label">{icon("gold")}國際金價<span class="more">點看趨勢 ›</span></div>'
            f'<div class="value">US$ {go["gold_usd_oz"]:,.0f} / 盎司</div>'
            f'{chart_svg(hist.get("gold"), height=40, spark=True)}'
            '<div class="note">'
            + (f'換算約 NT$ {qian:,.0f} / 錢（參考）<br>' if qian else '')
            + f'{hi_lo_note(hist.get("gold"), "{:,.0f}")}</div>'
            f'{src_line(go["source"], go["source_url"], go.get("gold_time"))}</div>')
    else:
        cards.append(missing_card("國際金價", "Yahoo Finance",
                                  "https://finance.yahoo.com", "money", "sec-gold"))
    if ranked:
        top = " · ".join(f'{esc(d["country"])} {esc(d["city"])} '
                         f'<span class="down">{flight_drop(d):.0f}%</span>'
                         for d in ranked[:3])
        cards.append(
            '<div class="card click" onclick="goTab(\'travel\',\'sec-flights\')">'
            f'<div class="label">{icon("plane")}便宜機票 · 比平常跌最兇<span class="more">點看細項 ›</span></div>'
            f'<div class="value" style="font-size:18px">{top}</div>'
            '<div class="note">跟平常價比。點進出行搜尋想去的國家。</div>'
            f'{src_line("data_life/flights.json 設定檔", None, flights.get("updated"), manual=True)}</div>')
    elif priced:
        top = " · ".join(f'{esc(d["country"])} {esc(d["city"])} NT$ {d["current_price_twd"]:,}'
                         for d in priced[:3])
        cards.append(
            '<div class="card click" onclick="goTab(\'travel\',\'sec-flights\')">'
            f'<div class="label">{icon("plane")}便宜機票 · 目前查到最低<span class="more">點看細項 ›</span></div>'
            f'<div class="value" style="font-size:17px">{top}</div>'
            '<div class="note">台北出發來回含稅查價（日期見出行分頁）；'
            '平常價基準累積中（滿3個查價日啟用暫定基準），目前先依查價最低排序。</div>'
            f'{src_line("data_life/flights.json 設定檔", None, flights.get("updated"), manual=True)}</div>')
    else:
        cards.append(
            '<div class="card click" onclick="goTab(\'travel\',\'sec-flights\')">'
            f'<div class="label">{icon("plane")}便宜機票<span class="more">點看細項 ›</span></div>'
            '<div class="value" style="font-size:18px">價格資料待更新</div>'
            f'<div class="note">追蹤 {len(dests)} 個目的地，點進出行搜尋國家並連到 Google Flights 查即時價。</div>'
            f'{src_line("data_life/flights.json 設定檔", None, flights.get("updated"), manual=True)}</div>')
    if nba:
        cards.append(
            '<div class="card click" onclick="goTab(\'fun\',\'sec-nba\')">'
            f'<div class="label">{icon("ball")}今日籃球 · NBA<span class="more">點看比分 ›</span></div>'
            f'<div class="value nba-count">{len(nba["events"])} 場</div>'
            '<div class="note">開頁後每分鐘即時刷新比分；台灣職籃與其他運動也在娛樂分頁<br>'
            '<span class="nba-live"></span></div>'
            f'{src_line(nba["source"], nba["source_url"], nba.get("data_time"))}</div>')
    else:
        cards.append(missing_card("今日籃球 · NBA", "ESPN",
                                  "https://www.espn.com/nba/scoreboard", "fun", "sec-nba"))
    ent = configs["entertainment"]
    cards.append(
        '<div class="card click" onclick="goTab(\'fun\',\'sec-movies\')">'
        f'<div class="label">{icon("film")}娛樂精選<span class="more">點看細項 ›</span></div>'
        f'<div class="value" style="font-size:18px">電影 {len(ent.get("movies",[]))} 部 · 演唱會 {len(ent.get("concerts",[]))} 場</div>'
        '<div class="note">電影只挑大作／高評價；演唱會先列熱門場次，歌手名單之後再給。</div>'
        f'{src_line("data_life/entertainment.json 設定檔", None, ent.get("updated"), manual=True)}</div>')
    goods = configs["goods"]
    cards.append(
        '<div class="card click" onclick="goTab(\'goods\',\'sec-goods\')">'
        f'<div class="label">{icon("cart")}民生用品<span class="more">點看比價 ›</span></div>'
        '<div class="value" style="font-size:18px">市場 / 超市 / 百貨分欄比</div>'
        '<div class="note">同品項換算單位價，點進去看三欄比價表。</div>'
        f'{src_line("data_life/goods.json 設定檔", None, goods.get("updated"), manual=True)}</div>')

    # ---- 錢與房 ----
    money = [f'<div class="section" id="sec-fx">{icon("fx")}匯率趨勢（近90日）</div><div class="grid">']
    if fx:
        money.append(trend_card("美元 / 台幣", f'{fx["usd_twd"]:.2f}',
                                hist.get("usd"), "{:,.2f}",
                                hist_src, hist_url, hist_time))
        money.append(trend_card("日圓 / 台幣（1日圓）", f'{fx["jpy_twd"]:.4f}',
                                hist.get("jpy"), "{:,.4f}",
                                hist_src, hist_url, hist_time))
        money.append(trend_card("歐元 / 台幣", f'{fx["eur_twd"]:.2f}',
                                hist.get("eur"), "{:,.2f}",
                                hist_src, hist_url, hist_time))
    else:
        money.append(missing_card("匯率", "ExchangeRate-API",
                                  "https://www.exchangerate-api.com"))
    money.append('</div><div class="foot">紅點＝近90日高點、綠點＝低點；'
                 '匯率為參考價，不是銀行買賣牌告價。</div>')
    money.append(f'<div class="section" id="sec-oil">{icon("oil")}油價趨勢（近90日）</div><div class="grid">')
    if go and go.get("wti_usd"):
        money.append(trend_card("西德州原油 US$/桶", f'{go["wti_usd"]:.2f}',
                                hist.get("wti"), "{:,.2f}",
                                hist_src, hist_url, hist_time))
    if go and go.get("brent_usd"):
        money.append(trend_card("布蘭特原油 US$/桶", f'{go["brent_usd"]:.2f}',
                                hist.get("brent"), "{:,.2f}",
                                hist_src, hist_url, hist_time))
    if not (go and (go.get("wti_usd") or go.get("brent_usd"))):
        money.append(missing_card("國際油價", "Yahoo Finance", "https://finance.yahoo.com"))
    money.append(f'</div><div class="section" id="sec-gold">{icon("gold")}金價趨勢（近90日）</div><div class="grid">')
    if go and go.get("gold_usd_oz"):
        qian = go.get("gold_twd_per_qian")
        money.append(trend_card(
            "國際金價 US$/盎司", f'{go["gold_usd_oz"]:,.0f}',
            hist.get("gold"), "{:,.0f}", hist_src, hist_url, hist_time))
        if qian:
            money.append(f'<div class="card"><div class="label">換算台幣（參考）</div>'
                         f'<div class="value">NT$ {qian:,.0f} / 錢</div>'
                         '<div class="note">以美元匯率換算，未含銀樓買賣價差與工錢。</div>'
                         f'{src_line(go["source"], go["source_url"], go.get("gold_time"))}</div>')
    else:
        money.append(missing_card("國際金價", "Yahoo Finance", "https://finance.yahoo.com"))
    money.append(f'</div><div class="section" id="sec-rates">{icon("percent")}利率（房貸 / 定存 / 信貸）</div>')
    money.append(config_rows(configs["rates"], "尚未設定"))
    money.append(f'<div class="section" id="sec-house">{icon("house")}房價指數 / 水電價 / 台灣零售油價</div>')
    money.append(house_index_html(configs["house_utilities"]))
    money.append(config_rows(configs["house_utilities"], "尚未設定"))
    money.append('<div class="foot">利率、房價指數、水電價沒有免費即時 API：'
                 '以下數字是查證官方來源後填入設定檔，標資料日期，'
                 '依公告或每月更新，不是即時跳動的數字。</div>')

    # ---- 出行 ----
    travel = [f'<div class="section" id="sec-weather">{icon("cloud")}天氣（所在地區）</div>'
              '<div class="grid">', wx_card, '</div>',
              '<div class="foot">允許瀏覽器定位後，這裡自動改顯示你所在地區的'
              '氣溫與未來12小時降雨機率（Open-Meteo，每10分鐘刷新）；'
              '拒絕定位或定位失敗就顯示台北。位置只在你的瀏覽器使用，不會上傳。</div>']
    fw = configs["freeway"]
    travel.append(f'<div class="section" id="sec-freeway">{icon("road")}國道壅塞</div>')
    if freeway and freeway.get("slowest"):
        rows = "".join(
            f'<div class="row"><div><b>{esc(s["name"])}</b></div>'
            f'<div class="right"><b class="{"warn" if s["speed"] < 60 else ""}">'
            f'{s["speed"]:.0f} km/h</b></div></div>'
            for s in freeway["slowest"])
        travel.append(f'<div class="rows">{rows}</div>')
        travel.append(src_line(freeway["source"], freeway["source_url"],
                               freeway.get("data_time")))
        travel.append('<div class="foot">上面是目前最慢的路段（頁面產生當下）；'
                      '即時路況請點 <a href="https://1968.freeway.gov.tw" '
                      'target="_blank" rel="noopener">1968 官方即時路況</a>。</div>')
    else:
        travel.append(
            '<div class="rows"><div class="row">'
            '<div><b>即時路段速率暫時抓不到，點官方頁看即時路況</b>'
            '<div class="muted">高公局開放資料（TISVCloud）本次連不上：實測該主機所有路徑'
            '都連線逾時、0 bytes、連 HTTP 狀態碼都拿不到（與路徑或瀏覽器設定無關，'
            '是該主機對外連線層級的問題；政府開放資料平台的國道資料集也都指回同一主機，'
            '沒有免金鑰鏡像）。程式每次產生頁面都會再試，GitHub 機房網路不同，'
            '若那邊連得上就會在這裡列最慢路段。出發前請以 1968 官方即時路況為準。</div></div>'
            f'<div class="right"><a href="{esc(fw.get("source_url") or "https://1968.freeway.gov.tw")}" '
            'target="_blank" rel="noopener">1968 即時路況</a></div></div></div>')
        travel.append(src_line(fw.get("source_name", "高速公路局 1968 即時路況"),
                               fw.get("source_url"), fw.get("updated"), manual=True))
    travel.append(f'<div class="section" id="sec-flights">{icon("plane")}便宜機票 · 搜尋想去的國家或城市</div>')
    travel.append('<input class="search" id="flight-q" placeholder="搜尋國家或城市，例如：日本、東京、越南、澳洲" oninput="filterRows(\'flight-q\',\'flight-list\')">')
    def _sort_key(d):
        drop = flight_drop(d)
        if drop is not None:
            return (0, drop)                      # 有基準：跌幅最大（最優惠）排最前
        if d.get("current_price_twd"):
            return (1, d["current_price_twd"])    # 無基準：目前價最低排最前
        return (2, 0)                             # 未查價放最後
    dests_sorted = sorted(dests, key=_sort_key)
    if ranked:
        sort_note = "排序：有平常價基準（含暫定）的目的地依跌幅由大到小（最優惠在最上面），其餘依目前查價由低到高，未查價放最後。"
    else:
        sort_note = "排序：平常價基準尚未啟用，先依目前查價由低到高（最便宜在最上面），未查價放最後；基準啟用後改依跌幅排序。"
    travel.append(f'<div class="foot" style="margin:0 0 10px">{sort_note}</div>')
    rows = []
    for d in dests_sorted:
        drop = flight_drop(d)
        if d.get("current_price_twd"):
            price = f'<b>NT$ {d["current_price_twd"]:,}</b>'
            if drop is not None:
                kind = d.get("_baseline_kind") or "平常價"
                cnt = d.get("_hist_count") or 0
                rng = d.get("_hist_range") or ""
                price += (f'<div class="muted">{kind} NT$ {d["usual_price_twd"]:,}'
                          f'（近30日 {cnt} 個查價日中位數'
                          + (f'，{esc(rng)}' if rng else '') + ') · '
                          f'<span class="{"down" if drop < 0 else "up"}">{drop:.0f}%</span></div>')
            else:
                cnt = d.get("_hist_count") or 0
                rng = d.get("_hist_range") or ""
                price += (f'<div class="muted">平常價基準累積中（近30日已累積 {cnt} 個查價日'
                          + (f'，{esc(rng)}' if rng else '')
                          + '；滿 3 日啟用暫定基準）</div>')
            if d.get("source_name"):
                src = esc(d["source_name"])
                if d.get("source_url"):
                    src = f'<a href="{esc(d["source_url"])}" target="_blank" rel="noopener">{src}</a>'
                price += f'<div class="muted">{src} · 查價 {esc(d.get("price_date") or "")}</div>'
        else:
            price = '<b>價格待更新</b><div class="muted">點右邊查即時價</div>'
        note = esc(d.get("travel_dates_note") or "台北出發來回 · 彈性日期")
        rows.append(f'<div class="row" data-search="{esc(d["country"])} {esc(d["city"])} {esc(d.get("city_en",""))}">'
                    f'<div><b>{esc(d["country"])} · {esc(d["city"])}</b><div class="muted">{note}</div></div>'
                    f'<div class="right">{price}'
                    f'<div class="muted"><a href="{esc(d.get("google_flights_url"))}" target="_blank" rel="noopener">Google Flights 查價</a></div></div></div>')
    travel.append(f'<div class="rows" id="flight-list">{"".join(rows)}</div>')
    travel.append(src_line("data_life/flights.json 設定檔", None, flights.get("updated"), manual=True))
    travel.append('<div class="foot">「平常價基準」怎麼來的：目前沒有免費的歷史票價資料庫，'
                  '所以不能跟去年同期或整年度比。做法是每個目的地每天記一筆查價'
                  '（同一天頁面重建多次，只留當天最後一筆），平常價 = 最近 30 天查價的中位數。'
                  '累積 3-13 個查價日叫「暫定基準」（先啟用跌幅排序，但樣本少、參考就好），'
                  '滿 14 個查價日叫「正式基準」；每列都標樣本天數與日期範圍。'
                  '排序依跌幅由大到小，最優惠排最上面；還沒有基準的目的地依目前查價由低到高排在後面。'
                  '機票也不是即時價：沒有免費即時票價 API，上面是查證來源後填入的查價（標來源與查價日期），'
                  '訂票前請點 Google Flights 確認即時可訂價格與行李條件，廉航可能未含托運行李。</div>')

    # ---- 娛樂 ----
    fun = [f'<div class="section" id="sec-nba">{icon("ball")}籃球（主要）· NBA</div>']
    if nba and nba["events"]:
        rows = []
        for e in nba["events"]:
            def _team(t):
                logo = (f'<img class="logo" src="{esc(t["logo"])}" alt="{esc(t["name"])} 隊徽" '
                        f'onerror="this.style.display=\'none\'">' if t.get("logo") else "")
                return f'{logo}{esc(t["name"])} {esc(t["score"])}'
            score = " - ".join(_team(t) for t in e["teams"])
            rows.append(f'<div class="row"><div><b>{score}</b>'
                        f'<div class="muted">{esc(e["time_taipei"])} 台北時間</div></div>'
                        f'<div class="right"><b>{esc(e["status"])}</b></div></div>')
        fun.append(f'<div class="rows" id="nba-list">{"".join(rows)}</div>')
        fun.append('<div class="foot"><span class="nba-live">開頁後每分鐘向 ESPN 即時刷新比分。</span></div>')
        fun.append(src_line(nba["source"], nba["source_url"], nba.get("data_time")))
    elif nba:
        fun.append('<div class="rows" id="nba-list"><div class="row">今日 NBA 無賽事（ESPN 資料）</div></div>')
        fun.append(src_line(nba["source"], nba["source_url"], nba.get("data_time")))
    else:
        fun.append('<div class="rows" id="nba-list"><div class="row">NBA 資料暫缺，來源連不上（開頁後會再向 ESPN 即時抓）。</div></div>')
    tb = ent.get("taiwan_basketball", {})
    tb_links = " · ".join(f'<a href="{esc(s["url"])}" target="_blank" rel="noopener">{esc(s["name"])}</a>'
                          for s in tb.get("sources", []))
    fun.append(f'<div class="section" id="sec-twbb">{icon("ball")}台灣職籃</div>')
    if tb.get("games"):
        def _badges(name):
            parts = [x.strip() for x in str(name or "").split(" vs ")]
            return "".join(f'<span class="badge">{esc(x[:2])}</span>' for x in parts if x)
        grows = "".join(
            f'<div class="row"><div>{_badges(g.get("name"))}<b>{esc(g.get("name"))}</b>'
            f'<div class="muted">{esc(g.get("time",""))}'
            + (f' · {esc(g["venue"])}' if g.get("venue") else '')
            + (f' · <a href="{esc(g["url"])}" target="_blank" rel="noopener">來源</a>' if g.get("url") else '')
            + f'</div></div><div class="right"><b>{esc(g.get("score",""))}</b></div></div>'
            for g in tb["games"])
        fun.append(f'<div class="rows">{grows}</div>')
        fun.append(f'<div class="foot">官方連結：{tb_links}；賽程以聯盟公告為準。</div>')
    else:
        fun.append(f'<div class="rows"><div class="row">'
                   f'<div><b>賽程／比分待更新</b><div class="muted">沒有免費即時 API，先附官方連結：{tb_links}</div></div></div></div>')
    fun.append('<div class="section" id="sec-sports">其他運動（搜尋隊伍或賽事）</div>')
    fun.append('<input class="search" id="sport-q" placeholder="搜尋其他運動，例如：MLB、英超、隊伍名" oninput="filterRows(\'sport-q\',\'sport-list\')">')
    if other and other["events"]:
        rows = []
        for e in other["events"]:
            def _team(t):
                logo = (f'<img class="logo" src="{esc(t["logo"])}" alt="{esc(t["name"])} 隊徽" '
                        f'onerror="this.style.display=\'none\'">' if t.get("logo") else "")
                return f'{logo}{esc(t["name"])} {esc(t["score"])}'
            score = " - ".join(_team(t) for t in e["teams"])
            rows.append(f'<div class="row" data-search="{esc(e["sport"])} {esc(e["league"])} {esc(e["name"])}">'
                        f'<div><b>{esc(e["sport"])} · {esc(e["league"])}</b><div class="muted">{score} · {esc(e["time_taipei"])}</div></div>'
                        f'<div class="right"><b>{esc(e["status"])}</b></div></div>')
        fun.append(f'<div class="rows" id="sport-list">{"".join(rows)}</div>')
        fun.append(src_line(other["source"], other["source_url"], other.get("data_time")))
    else:
        fun.append('<div class="rows" id="sport-list"><div class="row">今天沒有進行中或已結束的其他運動比賽（未開打的未來賽程不列出，可用上面搜尋框找隊伍/賽事；資料來源 ESPN）。</div></div>')
    fun.append(f'<div class="section" id="sec-movies">{icon("film")}電影精選（只挑大作 / 評價最好）</div>')
    if ent.get("movies"):
        rows = "".join(
            f'<div class="row"><div><b>{esc(m.get("title"))}</b>'
            f'<div class="muted">{esc(m.get("tag",""))} · 上映 {esc(m.get("release_date",""))}'
            + (f' · <a href="{esc(m["url"])}" target="_blank" rel="noopener">來源</a>' if m.get("url") else '')
            + f'</div></div><div class="right"><b>{esc(m.get("rating",""))}</b></div></div>'
            for m in ent["movies"])
        fun.append(f'<div class="rows">{rows}</div>')
    else:
        links = " · ".join(f'<a href="{esc(s["url"])}" target="_blank" rel="noopener">{esc(s["name"])}</a>'
                           for s in ent.get("movie_sources", []))
        fun.append(f'<div class="rows"><div class="row"><div><b>本週精選待更新</b>'
                   f'<div class="muted">只挑少數大作或評價最好的，不列全部新片。來源：{links}</div></div></div></div>')
    fun.append(f'<div class="section" id="sec-concerts">{icon("ticket")}演唱會（先列熱門場次）</div>')
    watch = ent.get("singer_watchlist", [])
    if ent.get("concerts"):
        rows = "".join(
            f'<div class="row"><div><b>{esc(c.get("name"))}</b>'
            f'<div class="muted">{esc(c.get("date",""))}'
            + (f' · {esc(c["venue"])}' if c.get("venue") else '')
            + (f' · 售票 {esc(c["ticket_date"])}' if c.get("ticket_date") else '')
            + '</div></div><div class="right">'
            + (f'<a href="{esc(c["url"])}" target="_blank" rel="noopener">售票/來源</a>' if c.get("url") else '')
            + '</div></div>'
            for c in ent["concerts"])
        fun.append(f'<div class="rows">{rows}</div>')
    else:
        links = " · ".join(f'<a href="{esc(s["url"])}" target="_blank" rel="noopener">{esc(s["name"])}</a>'
                           for s in ent.get("concert_sources", []))
        fun.append(f'<div class="rows"><div class="row"><div><b>熱門場次待更新</b>'
                   f'<div class="muted">售票來源：{links}</div></div></div></div>')
    fun.append(f'<div class="foot">追蹤歌手名單：{esc("、".join(watch)) if watch else "尚未設定（之後給名單，填進 data_life/entertainment.json 的 singer_watchlist）"}。餘票以官方售票頁為準。</div>')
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
                src = esc(c.get("source") or "")
                if c.get("source_url"):
                    src = f'<a href="{esc(c["source_url"])}" target="_blank" rel="noopener">{src}</a>'
                spec = f'<br>{esc(c["spec"])}' if c.get("spec") else ''
                tds.append(f'<td><b>{esc(c["price"])}</b>'
                           f'<div class="muted">{esc(c.get("promo_type") or "")} · {esc(c.get("date") or "")}<br>{src}{spec}</div></td>')
            else:
                tds.append('<td><span class="warn">待更新</span></td>')
        search_text = esc(it.get("name")) + " " + " ".join(
            esc(channels.get(k, k)) + " " + esc((it.get("channels", {}).get(k) or {}).get("source") or "")
            for k in ("market", "supermarket", "department"))
        trs.append(f'<tr data-search="{search_text}"><td><b>{esc(it.get("name"))}</b><div class="muted">{esc(it.get("unit"))}</div></td>{"".join(tds)}</tr>')
    goods_html = (f'<div class="section" id="sec-goods">{icon("cart")}民生用品比價（單位價）</div>'
                  '<input class="search" id="goods-q" placeholder="搜尋品項或通路，例如：雞蛋、全聯、市場、百貨" oninput="filterGoods()">'
                  f'<div class="tblwrap"><table id="goods-table"><tr><th>品項</th>{head}</tr>{"".join(trs)}</table></div>'
                  '<div class="foot" id="goods-none" style="display:none">查不到符合的品項，換個關鍵字試試。</div>'
                  + src_line("data_life/goods.json 設定檔", None, goods.get("updated"), manual=True)
                  + '<div class="foot">為什麼不是即時價：台灣沒有官方即時超市比價 API，'
                    '上面是查證來源後填入的價格（每格標來源、查價日期與原始規格），'
                    '每週更新。同一品項換算單位價（每顆／每公升／每公斤／每抽），'
                    '傳統市場、超市、百貨超市分欄；特價、會員價、買一送一分開標。'
                    '查不到可靠價格的格子顯示待更新，不編數字。</div>')

    tabs = [("overview", "總覽", "home"), ("money", "錢與房", "fx"),
            ("travel", "出行", "plane"), ("fun", "娛樂", "ball"),
            ("goods", "民生用品", "cart")]
    tab_html = "".join(
        f'<button class="tab{" on" if i == 0 else ""}" data-tab="{tid}" '
        f'onclick="showTab(\'{tid}\')">{icon(ic)}{name}</button>'
        for i, (tid, name, ic) in enumerate(tabs))
    panels = {
        "overview": f'<div class="grid">{"".join(cards)}</div>',
        "money": "".join(money), "travel": "".join(travel),
        "fun": "".join(fun), "goods": goods_html,
    }
    panel_html = "".join(
        f'<section class="panel{" on" if i == 0 else ""}" id="panel-{tid}">{panels[tid]}</section>'
        for i, (tid, _, _ic) in enumerate(tabs))

    return f"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>生活總覽</title><style>{CSS}</style></head>
<body><div class="wrap">
<h1>生活總覽</h1>
<div class="sub">匯率、油金、天氣、機票、籃球、電影、演唱會、民生用品 · 頁面產生時間 {esc(generated_at)}（台北）<br>
刷新方式：GitHub 每天 07:10、08:23、20:54（台北）重建整頁；天氣（定位後）與 NBA 比分開頁後即時刷新。總覽卡片都可以點，跳到對應分頁細項。每個數字都標來源與日期，抓不到就顯示資料暫缺，不編數字。</div>
<div class="alert">{alert_html}</div>
<nav class="tabs">{tab_html}</nav>
{panel_html}
<div class="foot">自動抓取：匯率（ExchangeRate-API）、匯率/油價/金價近90日走勢（Yahoo Finance）、天氣/AQI（Open-Meteo，定位後改所在地區）、NBA 與其他運動比分（ESPN，開頁即時刷新）、國道最慢路段（高公局 TISVCloud，抓不到改連 1968）。查證後填入設定檔：機票查價、利率、房價指數、水電價、電影、演唱會、台灣職籃、民生用品價格（data_life/*.json，標來源與日期）。</div>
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

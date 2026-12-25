"""把抓到的資料 + 設定檔渲染成單一 life.html（七分頁，純靜態 + 瀏覽器即時刷新）。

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
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#10141b;--surface:#1a212d;--text:#e8edf4;--muted:#9aa7b8;--border:#2c3646;--accent:#5b8cff;--on-accent:#0b1220}}
:root[data-theme=dark]{color-scheme:dark;--bg:#10141b;--surface:#1a212d;--text:#e8edf4;--muted:#9aa7b8;--border:#2c3646;--accent:#5b8cff;--on-accent:#0b1220}
:root[data-theme=light]{color-scheme:light}
.themeseg{display:inline-flex;border:1px solid var(--border);border-radius:999px;overflow:hidden;background:var(--surface)}
.themeseg button{border:none;background:transparent;color:var(--text);padding:7px 12px;font-size:13px;cursor:pointer}
.themeseg button.on{background:var(--accent);color:var(--on-accent);font-weight:700}
.headctl{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.anomaly{display:inline-block;background:#d97706;color:#fff;border-radius:999px;padding:1px 9px;font-size:11px;font-weight:700;margin-bottom:6px}
body{margin:0;background:var(--bg);color:var(--text);font-family:-apple-system,"PingFang TC","Microsoft JhengHei",sans-serif}
.wrap{max-width:1600px;margin:0 auto;padding:16px}
h1{font-size:24px;margin:0}.sub{color:var(--muted);font-size:13px;margin-top:4px;line-height:1.6}
.alert{border:1px solid var(--border);border-left:4px solid var(--accent);background:var(--surface);border-radius:12px;padding:11px 13px;font-size:14px;margin:14px 0;line-height:1.7}
.tabs{display:flex;gap:6px;flex-wrap:wrap;position:sticky;top:0;background:var(--bg);padding:10px 0;z-index:5}
.tab{flex:0 0 auto;white-space:nowrap;border:1px solid var(--border);background:var(--surface);color:var(--text);border-radius:999px;padding:8px 14px;font-size:14px;cursor:pointer}
@media(max-width:560px){.tab{padding:6px 9px;font-size:13px}.tab .ic svg{width:14px;height:14px}.tab .ic{margin-right:4px}}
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
.row>div:first-child{min-width:0;flex:1 1 auto}
.right{text-align:right;white-space:normal;overflow-wrap:break-word;min-width:0;flex:0 1 auto;max-width:62%}
.pill{display:inline-block;border:1px solid var(--border);border-radius:999px;padding:2px 9px;font-size:11px;color:var(--muted);white-space:normal;overflow-wrap:break-word;max-width:100%;text-align:center;margin-top:3px}
.fold{color:var(--muted);font-size:12px;line-height:1.7;margin-top:14px}
.fold summary{cursor:pointer;color:var(--accent);font-weight:700}
.value,.label,.note,.alert{overflow-wrap:break-word}
.section{font-size:15px;font-weight:700;margin:18px 0 10px;scroll-margin-top:64px}
.search{width:100%;border:1px solid var(--border);background:var(--surface);color:var(--text);border-radius:12px;padding:12px;font-size:15px;margin-bottom:12px}
.flight-controls{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 10px}
.flight-controls select,.flight-controls input[type=date]{border:1px solid var(--border);background:var(--surface);color:var(--text);border-radius:12px;padding:10px 11px;font-size:14px;min-width:0}
.flight-controls select{flex:1 1 230px}
.flight-controls input[type=date]{flex:1 1 140px}
.flight-controls button{border:1px solid var(--accent);background:var(--surface);color:var(--accent);border-radius:999px;padding:9px 14px;font-size:13px;font-weight:700;cursor:pointer}
.flight-controls label{font-size:12px;color:var(--muted)}
.fl-trend-btn{border:1px solid var(--border);background:var(--surface);color:var(--accent);border-radius:999px;padding:4px 11px;font-size:12px;font-weight:700;cursor:pointer;margin-top:5px}
.fl-trend{display:none;flex-basis:100%;margin-top:8px}
.fl-trend.on{display:block}
.fl-trend svg{width:100%;height:auto;display:block}
.fl-bar{fill:var(--accent);opacity:.55}.fl-bar.peak{fill:#e67e22;opacity:.9}.fl-bar.low{fill:#1e8e3e;opacity:.9}
.fl-ax{font-size:9px;fill:var(--muted)}.fl-val{font-size:9px;fill:var(--text);font-weight:700}
.row.fl-wrap{flex-wrap:wrap}
.flight-chips{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 10px}
.flight-chips button{border:1px solid var(--border);background:var(--surface);color:var(--text);border-radius:999px;padding:6px 11px;font-size:12px;cursor:pointer}
.flight-chips button.on{border-color:var(--accent);color:var(--accent);font-weight:700}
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
.rem{cursor:pointer;color:var(--accent)}
.rem-list{margin:6px 0 0;padding-left:20px}
.rem-list li{margin:3px 0;line-height:1.6}
.pos{color:#d64545;font-weight:700}.neg{color:#159467;font-weight:700}
.headrow{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap}
.langsel{border:1px solid var(--border);background:var(--surface);color:var(--text);border-radius:999px;padding:7px 12px;font-size:13px}
.utilgrid{display:grid;grid-template-columns:1fr;gap:12px;margin-bottom:12px}
@media(min-width:900px){.utilgrid{grid-template-columns:1fr 1fr}}
.tiers{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.tier{border:1px solid var(--border);border-radius:10px;padding:6px 9px;text-align:center;background:var(--bg)}
.tier .r{font-size:11px;color:var(--muted);white-space:nowrap}
.tier .p{font-size:16px;font-weight:700;white-space:nowrap}
.waze{width:100%;height:420px;border:1px solid var(--border);border-radius:14px;margin-top:10px}
.btn{display:inline-block;border:1px solid var(--accent);color:var(--accent);border-radius:999px;padding:7px 14px;font-weight:700}
.wx-detail{display:none;border-top:1px solid var(--border);margin-top:10px;padding-top:10px}
.wx-detail.on{display:block}
.wx-meta{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}
.wx-meta span{border:1px solid var(--border);border-radius:999px;padding:3px 9px;font-size:12px;color:var(--muted);white-space:nowrap}
.wx-meta b{color:var(--text)}
.wx-h{font-size:12px;font-weight:700;color:var(--muted);margin:8px 0 6px}
.wx-chart{width:100%;max-width:640px;height:auto;display:block}
.ind-chart{width:100%;height:auto;display:block;margin-top:6px}
.ind-chart text{font-size:9px;fill:var(--muted)}
.ind-trend{font-size:12px;color:var(--muted);line-height:1.6;margin-top:2px}
.wx-sum{font-size:12.5px;color:var(--muted);margin:2px 0 8px;line-height:1.6}
.wx-sum b{color:var(--text)}
.wx-grid{stroke:var(--border);stroke-width:1}
.wx-grid.dash{stroke-dasharray:3 3}
.wx-ax{font-size:9px;fill:var(--muted)}
.wx-xl{font-size:9.5px;fill:var(--muted)}
.wx-leg{font-size:9.5px;fill:var(--muted)}
.wx-bar{fill:var(--accent);opacity:.42}
.wx-bar.max{opacity:.95}
.wx-anno{font-size:10.5px;font-weight:700;fill:var(--text)}
.wx-annoline{stroke:var(--accent);stroke-width:1;stroke-dasharray:2 2}
.wx-tline{fill:none;stroke:#f59e0b;stroke-width:2.2;stroke-linejoin:round;stroke-linecap:round}
.wx-tdot{fill:#f59e0b;stroke:var(--surface);stroke-width:1.2}
.wx-tlab{font-size:9.5px;font-weight:700;fill:#e8930c}
.wx-band{fill:#f59e0b;opacity:.16}
.wx-hiline{fill:none;stroke:#f97316;stroke-width:2.2;stroke-linejoin:round;stroke-linecap:round}
.wx-loline{fill:none;stroke:#38bdf8;stroke-width:2.2;stroke-linejoin:round;stroke-linecap:round}
.wx-hilab{font-size:9.5px;font-weight:700;fill:#ea580c}
.wx-lolab{font-size:9.5px;font-weight:700;fill:#0284c7}
.wx-wtext{font-size:9px;fill:var(--muted)}
.wx-rlab{font-size:9px;fill:var(--muted)}
.wx-rlab.in{fill:var(--on-accent);font-weight:700}
.wx-empty{font-size:12px;color:var(--muted);line-height:1.65}
.fs-seg{display:inline-flex;border:1px solid var(--border);border-radius:999px;overflow:hidden;background:var(--surface)}
.fs-seg button{border:none;background:transparent;color:var(--text);padding:8px 20px;font-size:14px;cursor:pointer}
.fs-seg button.on{background:var(--accent);color:var(--on-accent);font-weight:700}
.fs-looks{display:grid;grid-template-columns:1fr;gap:12px}
@media(min-width:700px){.fs-looks{grid-template-columns:repeat(3,1fr)}}
.fs-photo{position:relative;overflow:hidden;border-radius:12px;background:linear-gradient(135deg,#3a4a63,#8a6a4a);margin-bottom:10px}
.fs-photo .fs-fallback{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:#fff;font-size:13px;padding:12px;text-align:center}
.fs-photo img{position:relative;width:100%;height:100%;object-fit:cover;display:block}
.fs-look-photo{aspect-ratio:3/4}
.fs-look-photo img,.fs-ov-photo img,.fs-model-photo img{object-position:center top}
.fs-ov-photo{aspect-ratio:16/8;margin:6px 0}
.fs-collage{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:10px}
.fs-collage .fs-photo{margin:0;aspect-ratio:1/1}
.fs-collage .fs-photo:first-child{grid-column:1/3;aspect-ratio:16/10}
.fs-collage .tag2{position:absolute;left:6px;bottom:6px;z-index:2;background:rgba(0,0,0,.55);color:#fff;border-radius:999px;padding:2px 9px;font-size:11px}
.fs-itemgrid{display:flex;gap:6px;overflow-x:auto;padding-bottom:6px;scrollbar-width:thin;-webkit-overflow-scrolling:touch}
.fs-item{flex:0 0 78px}
.fs-season{margin-bottom:10px;font-size:14px}
.fs-mat{color:var(--muted);font-size:11px}
.fs-badge{display:inline-block;background:var(--accent);color:var(--on-accent);border-radius:999px;padding:0 7px;font-size:10px;font-weight:700}
.fs-swrow{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin:4px 0 2px}
.fs-swlabel{font-size:12px;color:var(--muted)}
.fs-dot{width:26px;height:26px;border-radius:50%;border:2px solid var(--border);cursor:pointer;padding:0}
.fs-dot.on{border-color:var(--accent);box-shadow:0 0 0 2px var(--accent)}
@media(max-width:560px){.fs-item{flex-basis:70px}.fs-dot{width:30px;height:30px}}
.fs-item{border:2px solid var(--border);background:var(--surface);color:var(--text);border-radius:12px;padding:0;overflow:hidden;cursor:pointer;text-align:center;font-size:11px;line-height:1.4}
.fs-item.on{border-color:var(--accent);box-shadow:0 0 0 2px var(--accent)}
.fs-item .fs-photo{margin:0;border-radius:0;aspect-ratio:1/1}
.fs-item .iname{display:block;padding:5px 2px;overflow-wrap:break-word}
.fs-favthumbs{display:inline-flex;gap:3px}
.fs-favthumbs img{width:34px;height:34px;object-fit:cover;border-radius:7px;border:1px solid var(--border)}
.fs-items{font-size:13px;line-height:1.7;overflow-wrap:break-word}
.fs-swatches{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}
.fs-sw{flex:1 1 0;min-width:84px;border:1px solid var(--border);border-radius:12px;overflow:hidden;cursor:pointer;background:var(--surface);color:var(--text);padding:0;text-align:left;font-size:12px}
.fs-sw .chip{display:block;height:44px}
.fs-sw .meta{display:block;padding:7px 9px;line-height:1.5;overflow-wrap:break-word}
.fs-sw .hex{color:var(--muted);font-family:ui-monospace,monospace}
.fs-mixer{display:grid;grid-template-columns:1fr;gap:12px}
@media(min-width:900px){.fs-mixer{grid-template-columns:320px 1fr}}
.fs-preview{text-align:center}
.fs-score{font-size:30px;font-weight:800}
.fs-part{margin-bottom:12px}
.fs-part .plabel{font-size:12px;color:var(--muted);margin-bottom:6px;font-weight:700}
.fs-actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.fs-btn{border:1px solid var(--accent);background:var(--surface);color:var(--accent);border-radius:999px;padding:8px 16px;font-size:14px;font-weight:700;cursor:pointer}
.fs-btn.solid{background:var(--accent);color:var(--on-accent)}
.fs-fav{display:flex;align-items:center;gap:8px;padding:9px 0;border-top:1px solid var(--border);font-size:13px;flex-wrap:wrap}
.fs-fav:first-child{border-top:none}
.fs-toast{font-size:12px;color:var(--accent);min-height:18px;margin-top:6px}
.fs-model-photo{aspect-ratio:auto;background:var(--surface2,#222)}
.fs-model-photo img{height:auto;max-height:620px;object-fit:contain;object-position:center}
.fs-none-tile{display:flex;align-items:center;justify-content:center;aspect-ratio:1/1;font-size:22px;color:var(--muted);background:var(--surface)}
.fs-pal-desc{font-size:13px;line-height:1.7;margin:4px 0 2px}
.fs-illus{border-radius:12px;overflow:hidden;margin-bottom:8px}.fs-illus svg{width:100%;height:auto;display:block}
.fs-real-photo{max-width:230px;margin:0 auto}
.fs-match{font-size:12px;line-height:1.7;text-align:left;margin:6px 0;overflow-wrap:break-word}
.fs-selstrip{display:flex;gap:4px;justify-content:center;margin:6px 0;flex-wrap:wrap}
.fs-selstrip img{width:44px;height:44px;object-fit:cover;border-radius:8px;border:1px solid var(--border)}
@keyframes fsFlash{0%,100%{box-shadow:0 0 0 0 rgba(0,0,0,0)}30%{box-shadow:0 0 0 4px var(--accent)}}
.fs-flash{animation:fsFlash 1.5s ease 2;border-radius:12px}
.ov-sw{display:flex;gap:6px;margin:8px 0 2px}
.ov-sw i{flex:1;height:26px;border-radius:8px;border:1px solid var(--border);display:block}
.news-item{display:flex;gap:12px;border:1px solid var(--border);background:var(--surface);border-radius:14px;padding:13px 14px;margin-bottom:10px}
.news-thumb{flex:0 0 132px;aspect-ratio:3/2;border-radius:10px;overflow:hidden;position:relative;background:var(--accent);align-self:flex-start}
.news-thumb img{width:100%;height:100%;object-fit:cover;display:block}
.news-thumb .news-ph{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:var(--on-accent);font-size:12px;font-weight:700;text-align:center;padding:6px}
.news-body{flex:1;min-width:0}
@media(max-width:560px){.news-thumb{flex-basis:96px}}
.news-ov-item{display:flex;gap:10px;align-items:flex-start}
.news-ov-thumb{flex:0 0 76px;aspect-ratio:3/2;border-radius:8px;overflow:hidden;position:relative;background:var(--accent)}
.news-ov-thumb img{width:100%;height:100%;object-fit:cover;display:block}
.news-ov-thumb .news-ph{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:var(--on-accent);font-size:10px;font-weight:700;text-align:center;padding:4px}
.news-title{font-size:16px;font-weight:700;line-height:1.5;color:var(--text);overflow-wrap:break-word}
.news-title:hover{color:var(--accent)}
.news-meta{font-size:12px;color:var(--muted);margin-top:5px;line-height:1.7;overflow-wrap:break-word}
.news-sum{font-size:13px;color:var(--muted);line-height:1.65;margin-top:6px;overflow-wrap:break-word}
.news-badge{display:inline-block;background:var(--accent);color:var(--on-accent);border-radius:999px;padding:1px 8px;font-size:11px;font-weight:700;margin-left:4px;white-space:nowrap}
.news-ov-item{font-size:14px;line-height:1.55;padding:5px 0;border-top:1px solid var(--border);overflow-wrap:break-word}
.news-ov-item:first-child{border-top:none;padding-top:2px}
.news-cats{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}
.news-cats button{border:1px solid var(--border);background:var(--surface);color:var(--text);border-radius:999px;padding:7px 14px;font-size:13px;cursor:pointer}
.news-cats button.on{background:var(--accent);color:var(--on-accent);border-color:var(--accent);font-weight:700}
.sal-controls{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:12px}
.sal-controls select,.sal-controls input[type=number]{border:1px solid var(--border);background:var(--surface);color:var(--text);border-radius:12px;padding:11px 12px;font-size:15px}
.sal-controls select{flex:1 1 220px;min-width:0}
.sal-own{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.sal-own input{width:150px}
.sal-bar{position:relative;height:34px;border-radius:10px;background:linear-gradient(90deg,#93c5fd,#2563eb 55%,#7c3aed);margin:26px 4px 8px}
.sal-mark{position:absolute;top:-4px;width:2px;height:42px;background:var(--text);opacity:.55}
.sal-mark span{position:absolute;top:-20px;left:50%;transform:translateX(-50%);font-size:11px;color:var(--muted);white-space:nowrap}
.sal-me{position:absolute;top:-9px;width:4px;height:52px;background:#d64545;border-radius:2px;box-shadow:0 0 0 2px var(--surface)}
.sal-me span{position:absolute;top:-24px;left:50%;transform:translateX(-50%);font-size:12px;font-weight:800;color:#d64545;white-space:nowrap}
.sal-big{font-size:30px;font-weight:800;line-height:1.3}
.sal-ladder{margin-top:8px}
.sal-step{display:flex;align-items:center;gap:10px;margin:7px 0;font-size:14px}
.sal-step .nm{flex:0 0 118px;color:var(--muted)}
.sal-step .track{flex:1;height:20px;border:1px solid var(--border);border-radius:6px;position:relative;min-width:0;overflow:hidden}
.sal-step .fill{height:100%;border-radius:5px;background:linear-gradient(90deg,#93c5fd,#2563eb)}
.sal-step.me .nm{color:#d64545;font-weight:800}
.sal-step.me .fill{background:linear-gradient(90deg,#f0a35e,#d64545)}
.sal-step .vl{flex:0 0 auto;font-weight:700;white-space:nowrap}
@media(max-width:560px){.sal-step .nm{flex-basis:92px;font-size:13px}.sal-step{font-size:13px}}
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
/* 機票指定日期比價：區間下拉（連假/彈性最低）+ 自訂日期 + 全年逐月趨勢。
   價格資料由 Python 嵌入 window.FLIGHTS；靜態頁不能即時抓價，
   自訂日期只產生 Google Flights/Skyscanner 查價連結。 */
var FLIGHT_WIN={id:'flex',name:'彈性日期最低（淡季參考）',depart:null,ret:null};
function flEsc(x){return String(x==null?'':x).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}
function flMoney(n){return 'NT$ '+Number(n).toLocaleString('en-US');}
function flGfUrl(en,dep,ret){
  var q='Flights from Taipei to '+en+(dep?(' on '+dep):'')+(ret?(' returning '+ret):'');
  return 'https://www.google.com/travel/flights?q='+encodeURIComponent(q);
}
function flSkyUrl(code,dep,ret){
  var c=String(code||'').toLowerCase();
  if(dep&&ret){
    var f=function(d){return d.replace(/-/g,'').slice(2);};
    return 'https://www.skyscanner.com.tw/transport/flights/tpet/'+c+'/'+f(dep)+'/'+f(ret)+'/?adultsv2=1&cabinclass=economy&rtn=1';
  }
  return 'https://www.skyscanner.com.tw/transport/flights/tpet/'+c+'/';
}
function flWinPrice(d,win){
  if(win.id==='flex'){
    if(!d.current_price_twd)return null;
    return {price:d.current_price_twd,source:d.source_name,source_url:d.source_url,
      checked:d.price_date,depart:d.price_depart,ret:d.price_return,note:d.travel_dates_note};
  }
  var wp=(d.window_prices||{})[win.id];
  if(!wp||!wp.price_twd)return null;
  return {price:wp.price_twd,source:wp.source_name,source_url:wp.source_url,
    checked:wp.checked_date,depart:wp.depart||win.depart,ret:wp['return']||win.ret,note:wp.note};
}

var FL_PEAK={'02':'春節','04':'清明','06':'端午','07':'暑假','08':'暑假','09':'中秋','10':'國慶','12':'跨年'};
function flTrendSvg(d){
  var mt=d.monthly_trend||{}; var months=(mt.months||[]).filter(function(m){return m&&m[1];});
  if(months.length<3)return '';
  var W=640,H=190,L=8,R=632,T=26,B=158;
  var vals=months.map(function(m){return m[1];});
  var lo=Math.min.apply(null,vals),hi=Math.max.apply(null,vals);
  var lowIdx=vals.indexOf(lo);
  var bw=(R-L)/12;
  var out='<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+flEsc(d.city)+'全年逐月價格趨勢">';
  for(var slot=1;slot<=12;slot++){
    if(months.some(function(m){return Number(String(m[0]).slice(5,7))===slot;}))continue;
    var gx=L+(slot-1)*bw+3;
    out+='<text class="fl-ax" x="'+(gx+(bw-6)/2).toFixed(1)+'" y="'+(B+14)+'" text-anchor="middle">'+slot+'月</text>'
      +'<text class="fl-ax" x="'+(gx+(bw-6)/2).toFixed(1)+'" y="'+(B-4)+'" text-anchor="middle">未查</text>';
  }
  months.forEach(function(m,i){
    var ym=String(m[0]),mm=ym.slice(5,7),price=m[1];
    var h=hi===lo?40:18+(price-lo)/(hi-lo)*(B-T-18);
    var x=L+(Number(mm)-1)*bw+3,y=B-h;
    var cls=i===lowIdx?'fl-bar low':(FL_PEAK[mm]?'fl-bar peak':'fl-bar');
    out+='<rect class="'+cls+'" x="'+x.toFixed(1)+'" y="'+y.toFixed(1)+'" width="'+(bw-6).toFixed(1)+'" height="'+h.toFixed(1)+'" rx="3"><title>'
      +ym+' 最低來回 '+flMoney(price)+(m[2]!=null?(' · '+(m[2]===0?'直飛':'轉機'+m[2]+'次')):'')+(FL_PEAK[mm]?(' · '+FL_PEAK[mm]+'旺季'):'')+'</title></rect>';
    out+='<text class="fl-val" x="'+(x+(bw-6)/2).toFixed(1)+'" y="'+(y-4).toFixed(1)+'" text-anchor="middle">'+(price>=10000?Math.round(price/1000)+'k':price.toLocaleString('en-US'))+'</text>';
    out+='<text class="fl-ax" x="'+(x+(bw-6)/2).toFixed(1)+'" y="'+(B+14)+'" text-anchor="middle">'+Number(mm)+'月</text>';
    if(FL_PEAK[mm])out+='<text class="fl-ax" x="'+(x+(bw-6)/2).toFixed(1)+'" y="'+(B+27)+'" text-anchor="middle">'+FL_PEAK[mm]+'</text>';
  });
  out+='</svg>';
  var lowM=months[lowIdx];
  out+='<div class="muted">全年逐月趨勢：每月15日出發、22日回（7晚）最低來回含稅，'
    +flEsc(mt.source||'Google Flights')+' 查價 '+flEsc(mt.checked||'')+'；橘色=連假/暑假旺季月份，綠色=最低月（'
    +String(lowM[0])+' '+flMoney(lowM[1])+'）。逐月抽樣同一組日期比趨勢，不是該月最低價；「未查」月份尚未查證（多為2027年底航班未開賣），連假實際日期價格看上方區間。</div>';
  return out;
}
function toggleFlTrend(btn){
  var box=btn.closest('.row').querySelector('.fl-trend');
  if(!box)return;
  var on=box.classList.toggle('on');
  btn.textContent=on?'收合全年趨勢':'全年價格趨勢';
  btn.setAttribute('aria-expanded',on?'true':'false');
}
function flRowHtml(d,win){
  var wp=flWinPrice(d,win);
  var st=(d._win_stats||{})[win.id]||{};
  var priceHtml, noteParts=[];
  if(win.id!=='flex'&&d.current_price_twd){
    var vsFlex=wp?Math.round((wp.price-d.current_price_twd)/d.current_price_twd*100):null;
    noteParts.push('淡季參考（彈性最低）'+flMoney(d.current_price_twd));
    if(vsFlex!=null)noteParts.push('旺季溢價：本區間比淡季 '+(vsFlex>=0?'+':'')+vsFlex+'%');
  }
  if(st.last_year){
    noteParts.push('去年同區間中位數 '+flMoney(st.last_year)+'（'+st.last_year_count+' 筆查價）');
  }
  if(wp){
    priceHtml='<b>'+flMoney(wp.price)+'</b>';
    if(st.baseline&&st.drop_pct!=null){
      priceHtml+='<div class="muted">同區間歷史中位數 '+flMoney(st.baseline)+' · <span class="'+(st.drop_pct<0?'down':'up')+'">'+(st.drop_pct>0?'+':'')+st.drop_pct+'%</span></div>'
        +'<div class="muted">歷次查價 '+(st.prior_count||0)+' 筆'+(st.range?(' · '+flEsc(st.range)):'')+'</div>';
    }else{
      priceHtml+='<div><span class="pill">同區間歷史累積中（'+(st.count||0)+' 筆，滿3筆比中位數）</span></div>';
    }
    var src=wp.source?flEsc(wp.source):'';
    if(wp.source_url)src='<a href="'+flEsc(wp.source_url)+'" target="_blank" rel="noopener">'+src+'</a>';
    var dates=(wp.depart&&wp.ret)?('出發 '+wp.depart+' ~ '+wp.ret):'彈性日期最低';
    priceHtml+='<div class="muted">'+src+' · 查價 '+flEsc(wp.checked||'')+'<br>'+dates+' · 來回含稅</div>';
    if(wp.note)noteParts.unshift(wp.note);
  }else{
    priceHtml='<b>尚未查證該區間價格</b><div class="muted">點右邊用該日期即時查價</div>';
  }
  var gf=flGfUrl(d.city_en||d.city,win.depart,win.ret);
  var sky=flSkyUrl(d.code,win.depart,win.ret);
  var trend=flTrendSvg(d);
  return '<div class="row fl-wrap" data-search="'+flEsc(d.country+' '+d.city+' '+(d.city_en||'')+' '+(d.code||'')+' '+(d.aliases||''))+'">'
    +'<div><b>'+flEsc(d.country)+' · '+flEsc(d.city)+(d.code?('（'+flEsc(d.code)+'）'):'')+'</b> <span class="pill">追蹤中</span>'
    +(noteParts.length?('<div class="muted">'+noteParts.map(flEsc).join('<br>')+'</div>'):'')
    +(trend?'<button type="button" class="fl-trend-btn" aria-expanded="false" onclick="toggleFlTrend(this)">全年價格趨勢</button>':'')
    +'</div><div class="right">'+priceHtml
    +'<div class="muted"><a href="'+flEsc(gf)+'" target="_blank" rel="noopener">Google Flights 查價</a> · <a href="'+flEsc(sky)+'" target="_blank" rel="noopener">Skyscanner 查價</a></div>'
    +'</div>'+(trend?'<div class="fl-trend">'+trend+'</div>':'')+'</div>';
}
function renderFlights(){
  var data=window.FLIGHTS||{destinations:[],windows:[]};
  var win=FLIGHT_WIN;
  var dests=(data.destinations||[]).slice();
  dests.sort(function(a,b){
    var pa=flWinPrice(a,win),pb=flWinPrice(b,win);
    var da=((a._win_stats||{})[win.id]||{}).drop_pct,db=((b._win_stats||{})[win.id]||{}).drop_pct;
    if(da!=null&&db!=null)return da-db;
    if(da!=null)return -1; if(db!=null)return 1;
    if(pa&&pb)return pa.price-pb.price;
    if(pa)return -1; if(pb)return 1;
    return 0;
  });
  var list=document.getElementById('flight-list');
  if(list)list.innerHTML=dests.map(function(d){return flRowHtml(d,win);}).join('');
  var note=document.getElementById('flight-win-note');
  if(note){
    note.textContent=win.id==='flex'
      ?'目前看：彈性日期最低（淡季參考）。選上方連假區間，看指定日期的價格與同區間歷史比較。'
      :('目前看：'+win.name+'，出發 '+(win.depart||'')+' ~ 回程 '+(win.ret||'')+(win.note?('（'+win.note+'）'):'')+'。排序：比同區間歷史跌最多在最上面，其餘依價格低到高，未查證放最後。');
  }
  document.querySelectorAll('#flight-catalog .row').forEach(function(r){
    var gf=r.querySelector('a[data-fl-gf]'),sky=r.querySelector('a[data-fl-sky]');
    if(gf)gf.href=flGfUrl(r.dataset.en||'',win.depart,win.ret);
    if(sky)sky.href=flSkyUrl(r.dataset.code||'',win.depart,win.ret);
  });
  filterFlights();
  var lang='zh'; try{lang=localStorage.getItem('life-lang')||'zh';}catch(e){}
  if(lang!=='zh'&&window.I18N&&I18N[lang]&&!renderFlights._tr){
    renderFlights._tr=true; try{applyLang(lang);}catch(e){} renderFlights._tr=false;
  }
}
function setFlightWindow(id){
  var data=window.FLIGHTS||{windows:[]};
  if(id==='flex'){FLIGHT_WIN={id:'flex',name:'彈性日期最低（淡季參考）',depart:null,ret:null};}
  else{
    var w=(data.windows||[]).filter(function(x){return x.id===id;})[0];
    if(!w)return;
    FLIGHT_WIN={id:w.id,name:w.name,depart:w.depart,ret:w['return'],note:w.note};
  }
  var sel=document.getElementById('flight-window'); if(sel)sel.value=id;
  document.querySelectorAll('#flight-custom-chips button').forEach(function(b){b.classList.remove('on');});
  renderFlights();
}
function applyCustomFlight(save){
  var dep=document.getElementById('flight-depart').value;
  var ret=document.getElementById('flight-return').value;
  if(!dep||!ret||ret<dep){alert('請選出發與回程日期（回程不能早於出發）');return;}
  var data=window.FLIGHTS||{windows:[]};
  var match=(data.windows||[]).filter(function(w){return w.depart===dep&&w['return']===ret;})[0];
  if(match){setFlightWindow(match.id);return;}
  FLIGHT_WIN={id:'custom',name:'自訂日期',depart:dep,ret:ret,note:'自訂區間沒有追蹤查價，點連結即時查'};
  var sel=document.getElementById('flight-window'); if(sel)sel.value='custom';
  if(save){
    try{
      var arr=[]; try{arr=JSON.parse(localStorage.getItem('flight-custom-windows')||'[]');}catch(e2){}
      if(!Array.isArray(arr))arr=[];
      arr=arr.filter(function(x){return !(x.depart===dep&&x.ret===ret);});
      arr.unshift({depart:dep,ret:ret}); arr=arr.slice(0,6);
      localStorage.setItem('flight-custom-windows',JSON.stringify(arr));
    }catch(e){}
    renderCustomChips();
  }
  renderFlights();
}
function renderCustomChips(){
  var box=document.getElementById('flight-custom-chips'); if(!box)return;
  var arr=[]; try{arr=JSON.parse(localStorage.getItem('flight-custom-windows')||'[]');}catch(e){}
  if(!Array.isArray(arr))arr=[];
  box.innerHTML=arr.map(function(x,i){
    return '<button type="button" onclick="useCustomFlight('+i+')">常用 '+flEsc(x.depart)+' ~ '+flEsc(x.ret)+'</button>'
      +'<button type="button" aria-label="刪除常用區間" onclick="delCustomFlight('+i+')">×</button>';
  }).join('');
}
function useCustomFlight(i){
  var arr=[]; try{arr=JSON.parse(localStorage.getItem('flight-custom-windows')||'[]');}catch(e){}
  var x=arr[i]; if(!x)return;
  document.getElementById('flight-depart').value=x.depart;
  document.getElementById('flight-return').value=x.ret;
  applyCustomFlight(false);
}
function delCustomFlight(i){
  try{
    var arr=JSON.parse(localStorage.getItem('flight-custom-windows')||'[]');
    if(Array.isArray(arr)){arr.splice(i,1);localStorage.setItem('flight-custom-windows',JSON.stringify(arr));}
  }catch(e){}
  renderCustomChips();
}
function initFlights(){
  if(!document.getElementById('flight-list'))return;
  renderCustomChips();
  renderFlights();
}
function filterFlights(){
  var qEl=document.getElementById('flight-q'); if(!qEl)return;
  var q=qEl.value.trim().toLowerCase();
  var shown=0;
  document.querySelectorAll('#flight-list .row').forEach(function(r){
    var ok=!q||r.dataset.search.toLowerCase().includes(q);
    r.style.display=ok?'flex':'none'; if(ok)shown++;
  });
  var cat=document.getElementById('flight-catalog');
  var catShown=0;
  if(cat){
    cat.querySelectorAll('.row').forEach(function(r){
      var ok=!!q&&r.dataset.search.toLowerCase().includes(q);
      r.style.display=ok?'flex':'none'; if(ok)catShown++;
    });
    cat.style.display=q?'':'none';
  }
  shown+=catShown;
  var cnt=document.getElementById('flight-count');
  if(cnt)cnt.textContent=q?('找到 '+shown+' 個目的地'):'';
  var none=document.getElementById('flight-none');
  if(none){
    none.style.display=(q&&!shown)?'block':'none';
    if(q&&!shown){
      var a=document.getElementById('flight-none-link');
      if(a)a.href=flGfUrl(qEl.value.trim(),FLIGHT_WIN.depart,FLIGHT_WIN.ret);
    }
  }
}
var WX_TEXT={0:'晴',1:'大致晴朗',2:'多雲',3:'陰',45:'霧',48:'霧',51:'毛毛雨',53:'毛毛雨',55:'毛毛雨',61:'小雨',63:'雨',65:'大雨',71:'小雪',73:'雪',75:'大雪',80:'陣雨',81:'陣雨',82:'大陣雨',95:'雷雨',96:'雷雨',99:'雷雨'};
function setAll(cls,txt){document.querySelectorAll('.'+cls).forEach(function(e){e.textContent=txt;});}
function toggleWx(el,ev){
  if(ev&&ev.target.closest&&ev.target.closest('a')) return;
  var d=el.querySelector('.wx-detail'); if(!d) return;
  var on=d.classList.toggle('on');
  el.setAttribute('aria-expanded',on?'true':'false');
  var m=el.querySelector('.more'); if(m) m.textContent=on?'收合細項 ›':'點看細項 ›';
}
/* 天氣時間軸圖（SVG）：左軸降雨機率%柱、右軸氣溫°C折線/高低溫帶。
   幾何公式與 Python 端 _wx_hours_svg/_wx_days_svg 一致，兩端產出相同圖。 */
function wxF(x){return x.toFixed(1);}
function wxTempScale(vals){
  var lo=Math.min.apply(null,vals)-2, hi=Math.max.apply(null,vals)+2;
  if(hi-lo<6){var mid=(hi+lo)/2; lo=mid-3; hi=mid+3;}
  return [lo,hi];
}
function wxGrid(L,R,T,B,thi,tlo){
  var s='';
  [0,25,50,75,100].forEach(function(p){
    var y=B-p/100*(B-T);
    s+='<line class="wx-grid'+(p?' dash':'')+'" x1="'+L+'" y1="'+wxF(y)+'" x2="'+R+'" y2="'+wxF(y)+'"/>'
      +'<text class="wx-ax" x="'+(L-4)+'" y="'+wxF(y+3)+'" text-anchor="end">'+p+'%</text>';
  });
  if(thi!=null){
    s+='<text class="wx-ax" x="'+(R+4)+'" y="'+(T+3)+'">'+Math.round(thi)+'°</text>'
      +'<text class="wx-ax" x="'+(R+4)+'" y="'+(B+3)+'">'+Math.round(tlo)+'°</text>';
  }
  return s;
}
function wxLegend(items){
  var s='',x=30;
  items.forEach(function(it){
    if(it[0]==='bar') s+='<rect class="wx-bar" x="'+x+'" y="5" width="11" height="8" rx="1.5"/>';
    else s+='<line class="'+it[0]+'" x1="'+x+'" y1="9" x2="'+(x+14)+'" y2="9"/>';
    s+='<text class="wx-leg" x="'+(x+(it[0]==='bar'?14:17))+'" y="13">'+it[1]+'</text>';
    x+=17+it[1].length*9.5+22;
  });
  return s;
}
function wxHoursHtml(times,temps,probs,nowH){
  var pts=[];
  for(var i=0;i<times.length&&pts.length<12;i++){
    if(times[i].slice(0,13)<nowH) continue;
    pts.push({t:times[i].slice(11,16),temp:temps[i],prob:probs[i]});
  }
  var tvals=pts.filter(function(p){return p.temp!=null;}).map(function(p){return p.temp;});
  var pvals=pts.filter(function(p){return p.prob!=null;}).map(function(p){return p.prob;});
  if(!pts.length||(!tvals.length&&!pvals.length))
    return '<div class="wx-empty">逐時預報暫缺，定位成功後即時載入。</div>';
  var L=30,R=286,T=36,B=166,n=pts.length,slot=(R-L)/n,bw=Math.min(20,slot*0.62);
  var cx=function(i){return L+slot*(i+0.5);};
  var sc=tvals.length?wxTempScale(tvals):[null,null], tlo=sc[0],thi=sc[1];
  var ty=function(v){return B-(v-tlo)/(thi-tlo)*(B-T);};
  var maxI=-1,maxP=null;
  pts.forEach(function(p,i){if(p.prob!=null&&(maxP==null||p.prob>maxP)){maxP=p.prob;maxI=i;}});
  var s='<svg class="wx-chart" viewBox="0 0 320 188" role="img" aria-label="未來12小時降雨機率與氣溫時間軸圖">'
    +wxLegend([['bar','降雨機率'],['wx-tline','氣溫 °C']])
    +wxGrid(L,R,T,B,thi,tlo);
  pts.forEach(function(p,i){
    if(p.prob==null) return;
    var h=p.prob/100*(B-T);
    s+='<rect class="wx-bar'+(i===maxI&&maxP>0?' max':'')+'" x="'+wxF(cx(i)-bw/2)
      +'" y="'+wxF(B-h)+'" width="'+wxF(bw)+'" height="'+wxF(h)+'" rx="1.5"/>';
  });
  if(tvals.length){
    var seg=[];
    var flush=function(){
      if(seg.length>1) s+='<polyline class="wx-tline" points="'+seg.join(' ')+'"/>';
      seg=[];
    };
    pts.forEach(function(p,i){
      if(p.temp==null){flush();return;}
      seg.push(wxF(cx(i))+','+wxF(ty(p.temp)));
    });
    flush();
    pts.forEach(function(p,i){
      if(p.temp!=null) s+='<circle class="wx-tdot" cx="'+wxF(cx(i))+'" cy="'+wxF(ty(p.temp))+'" r="2.2"/>';
    });
    var hiI=-1,loI=-1;
    pts.forEach(function(p,i){
      if(p.temp==null) return;
      if(hiI<0||p.temp>pts[hiI].temp) hiI=i;
      if(loI<0||p.temp<pts[loI].temp) loI=i;
    });
    var lab=function(i,dy){
      var x=Math.max(38,Math.min(278,cx(i)));
      return '<text class="wx-tlab" x="'+wxF(x)+'" y="'+wxF(ty(pts[i].temp)+dy)
        +'" text-anchor="middle">'+Math.round(pts[i].temp)+'°</text>';
    };
    s+=lab(hiI,-7);
    if(loI!==hiI) s+=lab(loI,13);
  }
  if(maxP!=null&&maxP>0){
    var ax=Math.max(66,Math.min(254,cx(maxI)));
    var barTop=B-maxP/100*(B-T);
    if(barTop>32) s+='<line class="wx-annoline" x1="'+wxF(cx(maxI))+'" y1="29" x2="'
      +wxF(cx(maxI))+'" y2="'+wxF(barTop-2)+'"/>';
    s+='<text class="wx-anno" x="'+wxF(ax)+'" y="26" text-anchor="middle">'
      +pts[maxI].t+' 降雨 '+maxP+'%（最高）</text>';
  }
  pts.forEach(function(p,i){
    s+='<line class="wx-grid" x1="'+wxF(cx(i))+'" y1="'+B+'" x2="'+wxF(cx(i))+'" y2="'+(B+4)+'"/>';
    if(i%2===0) s+='<text class="wx-xl" x="'+wxF(cx(i))+'" y="182" text-anchor="middle">'+p.t+'</text>';
  });
  s+='</svg>';
  var sum=[];
  if(maxP!=null) sum.push('最高降雨 <b>'+(maxP>0?pts[maxI].t+' · ':'')+maxP+'%</b>');
  if(tvals.length) sum.push('氣溫 <b>'+Math.round(Math.min.apply(null,tvals))+'–'
    +Math.round(Math.max.apply(null,tvals))+'°C</b>');
  if(sum.length) s+='<div class="wx-sum">'+sum.join(' · ')+'</div>';
  return s;
}
function wxDaysHtml(daily){
  var days=[];
  for(var i=0;i<Math.min(7,(daily.time||[]).length);i++){
    days.push({date:daily.time[i],text:WX_TEXT[daily.weather_code[i]]||'—',
      hi:daily.temperature_2m_max[i],lo:daily.temperature_2m_min[i],
      prob:(daily.precipitation_probability_max||[])[i]});
  }
  var tvals=[];
  days.forEach(function(d){if(d.hi!=null)tvals.push(d.hi);if(d.lo!=null)tvals.push(d.lo);});
  var pvals=days.filter(function(d){return d.prob!=null;}).map(function(d){return d.prob;});
  if(!days.length||(!tvals.length&&!pvals.length))
    return '<div class="wx-empty">每日預報暫缺，定位成功後即時載入。</div>';
  var L=30,R=286,T=40,B=162,n=days.length,slot=(R-L)/n,bw=Math.min(20,slot*0.62);
  var cx=function(i){return L+slot*(i+0.5);};
  var sc=tvals.length?wxTempScale(tvals):[null,null], tlo=sc[0],thi=sc[1];
  var ty=function(v){return B-(v-tlo)/(thi-tlo)*(B-T);};
  var maxI=-1,maxP=null;
  days.forEach(function(d,i){if(d.prob!=null&&(maxP==null||d.prob>maxP)){maxP=d.prob;maxI=i;}});
  var s='<svg class="wx-chart" viewBox="0 0 320 196" role="img" aria-label="未來7天高低溫與降雨機率時間軸圖">'
    +wxLegend([['bar','降雨機率'],['wx-hiline','高溫'],['wx-loline','低溫']])
    +wxGrid(L,R,T,B,thi,tlo);
  days.forEach(function(d,i){
    s+='<text class="wx-wtext" x="'+wxF(cx(i))+'" y="30" text-anchor="middle">'+d.text+'</text>';
    if(d.prob!=null){
      var h=d.prob/100*(B-T);
      s+='<rect class="wx-bar'+(i===maxI&&maxP>0?' max':'')+'" x="'+wxF(cx(i)-bw/2)
        +'" y="'+wxF(B-h)+'" width="'+wxF(bw)+'" height="'+wxF(h)+'" rx="1.5"/>';
    }
  });
  if(tvals.length){
    var run=[];
    var flushRun=function(){
      if(run.length>1){
        var hiPts=run.map(function(i){return wxF(cx(i))+','+wxF(ty(days[i].hi));});
        var loPts=run.slice().reverse().map(function(i){return wxF(cx(i))+','+wxF(ty(days[i].lo));});
        s+='<polygon class="wx-band" points="'+hiPts.concat(loPts).join(' ')+'"/>';
      }
      run=[];
    };
    days.forEach(function(d,i){
      if(d.hi==null||d.lo==null){flushRun();return;}
      run.push(i);
    });
    flushRun();
    [['hi','wx-hiline'],['lo','wx-loline']].forEach(function(kv){
      var seg=[];
      var flush=function(){
        if(seg.length>1) s+='<polyline class="'+kv[1]+'" points="'+seg.join(' ')+'"/>';
        seg=[];
      };
      days.forEach(function(d,i){
        if(d[kv[0]]==null){flush();return;}
        seg.push(wxF(cx(i))+','+wxF(ty(d[kv[0]])));
      });
      flush();
    });
    days.forEach(function(d,i){
      if(d.hi!=null) s+='<text class="wx-hilab" x="'+wxF(cx(i))+'" y="'+wxF(ty(d.hi)-5)
        +'" text-anchor="middle">'+Math.round(d.hi)+'°</text>';
      if(d.lo!=null) s+='<text class="wx-lolab" x="'+wxF(cx(i))+'" y="'+wxF(ty(d.lo)+12)
        +'" text-anchor="middle">'+Math.round(d.lo)+'°</text>';
    });
  }
  days.forEach(function(d,i){
    if(d.prob!=null&&d.prob>0){
      var barTop=B-d.prob/100*(B-T);
      if(d.prob>=18) s+='<text class="wx-rlab in" x="'+wxF(cx(i))+'" y="'+(B-4)
        +'" text-anchor="middle">'+d.prob+'%</text>';
      else s+='<text class="wx-rlab" x="'+wxF(cx(i))+'" y="'+wxF(barTop-3)
        +'" text-anchor="middle">'+d.prob+'%</text>';
    }
    var parts=String(d.date).split('-');
    var md=(+parts[1])+'/'+(+parts[2]);
    var wd='日一二三四五六'[new Date(+parts[0],+parts[1]-1,+parts[2]).getDay()];
    s+='<text class="wx-xl" x="'+wxF(cx(i))+'" y="176" text-anchor="middle">'+md+'</text>'
      +'<text class="wx-xl" x="'+wxF(cx(i))+'" y="190" text-anchor="middle">週'+wd+'</text>';
  });
  s+='</svg>';
  var sum=[];
  if(tvals.length) sum.push('氣溫 <b>'+Math.round(Math.min.apply(null,tvals))+'–'
    +Math.round(Math.max.apply(null,tvals))+'°C</b>');
  if(maxP!=null){
    var mp=String(days[maxI].date).split('-');
    sum.push('最高降雨 <b>'+(maxP>0?(+mp[1])+'/'+(+mp[2])+' · ':'')+maxP+'%</b>');
  }
  if(sum.length) s+='<div class="wx-sum">'+sum.join(' · ')+'</div>';
  return s;
}
function setHtmlAll(cls,html){document.querySelectorAll('.'+cls).forEach(function(e){e.innerHTML=html;});}
function liveWeather(lat,lon,place){
  var u='https://api.open-meteo.com/v1/forecast?latitude='+lat+'&longitude='+lon+
    '&current=temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code'+
    '&hourly=temperature_2m,precipitation_probability,weather_code'+
    '&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max'+
    '&forecast_days=7&timezone=auto';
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
    setAll('wx-feels',cur.apparent_temperature==null?'—':cur.apparent_temperature+'°C');
    setAll('wx-hum',cur.relative_humidity_2m==null?'—':cur.relative_humidity_2m+'%');
    setAll('wx-wind',cur.wind_speed_10m==null?'—':cur.wind_speed_10m+' km/h');
    var hi=d.daily.temperature_2m_max[0],lo=d.daily.temperature_2m_min[0];
    setAll('wx-hilo',(lo==null?'—':lo+'°')+' – '+(hi==null?'—':hi+'°C'));
    setHtmlAll('wx-hours',wxHoursHtml(times,d.hourly.temperature_2m,probs,nowH));
    setHtmlAll('wx-days',wxDaysHtml(d.daily));
    /* 重繪出的圖標籤是繁中原文；若介面已切其他語言，立刻再套一次翻譯 */
    try{
      var lg=localStorage.getItem('life-lang');
      if(lg&&lg!=='zh'&&typeof I18N!=='undefined'&&I18N[lg]) applyLang(lg);
    }catch(e){}
    setAll('wx-detail-note','所在地區即時資料（Open-Meteo，每10分鐘刷新）');
    if(window.fashionSetWeather) fashionSetWeather(cur.temperature_2m,rain);
  }).catch(function(){
    setAll('wx-detail-note','即時天氣抓不到，先顯示每日重建的台北資料；稍後會自動再試');
  });
  fetch('https://air-quality-api.open-meteo.com/v1/air-quality?latitude='+lat+'&longitude='+lon+'&current=us_aqi,pm2_5&timezone=auto')
    .then(function(r){return r.json();}).then(function(d){
      setAll('wx-aqi',d.current.us_aqi);
      setAll('wx-pm25',d.current.pm2_5==null?'—':d.current.pm2_5);
    }).catch(function(){});
}
function initWeather(){
  if(!navigator.geolocation){setAll('wx-detail-note','此瀏覽器不支援定位，先顯示台北資料');return;}
  navigator.geolocation.getCurrentPosition(function(pos){
    var lat=pos.coords.latitude.toFixed(3), lon=pos.coords.longitude.toFixed(3);
    liveWeather(lat,lon,'所在地區');
    fetch('https://api.bigdatacloud.net/data/reverse-geocode-client?latitude='+lat+'&longitude='+lon+'&localityLanguage=zh-Hant')
      .then(function(r){return r.json();}).then(function(d){
        var name=d.city||d.locality||d.principalSubdivision;
        if(name) setAll('wx-place',name);
      }).catch(function(){});
    setInterval(function(){liveWeather(lat,lon,document.querySelector('.wx-place').textContent);},600000);
  },function(){setAll('wx-detail-note','未取得定位，先顯示台北資料；允許定位後自動改所在地區');},{timeout:8000});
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


/* ---- 國際新聞：白名單通訊社/公共媒體，頁面每15分鐘讀同源 news.json ---- */
var newsData = window.NEWS0 || null;
var newsCat = '全部';
var NEWS_L10N = {
 zh:{multi:'多家媒體報導',min:'分鐘前',hour:'小時前',day:'天前',just:'剛剛',also:'其他來源',updated:'新聞更新',srcOk:'來源連通',empty:'目前沒有符合的新聞',cats:{'全部':'全部','國際政治':'國際政治','經濟':'經濟','科技':'科技','氣候災害':'氣候災害','其他國際':'其他國際'}},
 en:{multi:'Multiple outlets',min:' min ago',hour:' h ago',day:' d ago',just:'just now',also:'Also',updated:'News updated',srcOk:'sources OK',empty:'No matching news',cats:{'全部':'All','國際政治':'World politics','經濟':'Economy','科技':'Technology','氣候災害':'Climate & disasters','其他國際':'Other world'}},
 vi:{multi:'Nhiều hãng đưa tin',min:' phút trước',hour:' giờ trước',day:' ngày trước',just:'vừa xong',also:'Nguồn khác',updated:'Tin cập nhật',srcOk:'nguồn OK',empty:'Không có tin phù hợp',cats:{'全部':'Tất cả','國際政治':'Chính trị quốc tế','經濟':'Kinh tế','科技':'Công nghệ','氣候災害':'Khí hậu & thiên tai','其他國際':'Quốc tế khác'}},
 th:{multi:'หลายสำนักรายงาน',min:' นาทีที่แล้ว',hour:' ชม.ที่แล้ว',day:' วันที่แล้ว',just:'เมื่อครู่',also:'แหล่งอื่น',updated:'ข่าวอัปเดต',srcOk:'แหล่งเชื่อมต่อได้',empty:'ไม่มีข่าวที่ตรง',cats:{'全部':'ทั้งหมด','國際政治':'การเมืองโลก','經濟':'เศรษฐกิจ','科技':'เทคโนโลยี','氣候災害':'สภาพอากาศและภัยพิบัติ','其他國際':'ข่าวโลกอื่น ๆ'}},
 es:{multi:'Varios medios',min:' min',hour:' h',day:' d',just:'ahora',also:'También',updated:'Noticias actualizadas',srcOk:'fuentes OK',empty:'Sin noticias',cats:{'全部':'Todo','國際政治':'Política mundial','經濟':'Economía','科技':'Tecnología','氣候災害':'Clima y desastres','其他國際':'Otro mundo'}},
 de:{multi:'Mehrere Medien',min:' Min.',hour:' Std.',day:' Tg.',just:'gerade eben',also:'Auch',updated:'News aktualisiert',srcOk:'Quellen OK',empty:'Keine passenden Nachrichten',cats:{'全部':'Alle','國際政治':'Weltpolitik','經濟':'Wirtschaft','科技':'Technologie','氣候災害':'Klima & Katastrophen','其他國際':'Sonstige Welt'}}
};
function newsL(){return NEWS_L10N[localStorage.getItem('life-lang')||'zh']||NEWS_L10N.zh;}
function newsEsc(s){return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}
function newsAgo(iso){
  var L=newsL(), t=new Date(iso).getTime();
  if(isNaN(t)) return '';
  var m=Math.max(0,Math.round((Date.now()-t)/60000));
  if(m<1) return L.just;
  if(m<60) return m+L.min;
  if(m<1440) return Math.round(m/60)+L.hour;
  return Math.round(m/1440)+L.day;
}
function newsThumb(i,cls){
  var ph='<span class="news-ph">'+newsEsc(i.source)+'</span>';
  if(!i.image)return '<div class="'+cls+'">'+ph+'</div>';
  return '<div class="'+cls+'">'+ph+'<img src="'+newsEsc(i.image)+'" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()"></div>';
}
function renderNews(){
  var L=newsL();
  var items=(newsData&&newsData.items)||[];
  var list=document.getElementById('news-list');
  if(list){
    var shown=items.filter(function(i){return newsCat==='全部'||i.category===newsCat;});
    list.innerHTML=shown.length?shown.map(function(i){
      var also=(i.also&&i.also.length)?'<br>'+L.also+'：'+i.also.map(function(a){
        return '<a href="'+newsEsc(a.link)+'" target="_blank" rel="noopener">'+newsEsc(a.source)+'</a>';
      }).join('、'):'';
      var badge=i.multi>=2?'<span class="news-badge">'+L.multi+' ×'+i.multi+'</span>':'';
      return '<div class="news-item">'+newsThumb(i,'news-thumb')
        +'<div class="news-body"><a class="news-title" href="'+newsEsc(i.link)+'" target="_blank" rel="noopener">'+newsEsc(i.title)+'</a>'
        +'<div class="news-meta">'+newsEsc(i.source)+' · '+newsAgo(i.published_iso)+'（'+newsEsc(i.published)+' 台北）'
        +' · '+(L.cats[i.category]||i.category)+badge+also+'</div>'
        +(i.summary?'<div class="news-sum">'+newsEsc(i.summary)+'</div>':'')+'</div></div>';
    }).join(''):'<div class="card">'+L.empty+'</div>';
  }
  var ov=document.getElementById('news-ov');
  if(ov){
    var lead=items.slice(0,8).filter(function(i){return i.image;})[0];
    var ovItems=lead?[lead].concat(items.filter(function(i){return i!==lead;}).slice(0,3)):items.slice(0,4);
    ov.innerHTML=ovItems.map(function(i){
      return '<div class="news-ov-item">'+newsThumb(i,'news-ov-thumb')
        +'<div style="flex:1;min-width:0"><b>'+newsEsc(i.title)+'</b>'
        +'<div class="muted">'+newsEsc(i.source)+' · '+newsAgo(i.published_iso)+'</div></div></div>';
    }).join('')||'<div class="news-ov-item">'+L.empty+'</div>';
  }
  var st=document.getElementById('news-status');
  if(st&&newsData){
    var ok=(newsData.sources||[]).filter(function(s){return s.ok;}).length;
    st.textContent=L.updated+' '+newsData.generated_at+'（台北）· '+L.srcOk+' '+ok+'/'+(newsData.sources||[]).length;
  }
  document.querySelectorAll('.news-cats button').forEach(function(b){
    b.classList.toggle('on',b.dataset.cat===newsCat);
  });
}
function newsFilter(cat){newsCat=cat;renderNews();}
function refreshNews(){
  fetch('news.json?t='+Date.now()).then(function(r){
    if(!r.ok) throw new Error(r.status);
    return r.json();
  }).then(function(d){
    if(d&&d.items&&d.items.length&&(!newsData||d.generated_iso>newsData.generated_iso)){
      newsData=d;renderNews();
    }
  }).catch(function(){/* 抓不到保留頁面內建新聞與其更新時間 */});
}

/* ---- 時尚：今日穿搭 / 每日配色 / 自由搭配器（真人模特兒照片，來源 Pexels 免費圖庫）---- */
function fsImg(id,w,alt,cls){
  var url='https://images.pexels.com/photos/'+id+'/pexels-photo-'+id+'.jpeg?auto=compress&cs=tinysrgb&w='+(w||700);
  return '<div class="fs-photo '+(cls||'')+'"><span class="fs-fallback">'+fsEsc(alt)+'</span>'
    +'<img src="'+url+'" alt="'+fsEsc(alt)+'" loading="lazy" onerror="this.remove()"></div>';
}
var FS_COLORS=[
 {n:'白',hex:'#f7f7f4',neu:1},{n:'黑',hex:'#23262b',neu:1},{n:'灰',hex:'#9aa1ab',neu:1},
 {n:'米白',hex:'#ece1cf',neu:1},{n:'卡其',hex:'#b8a27e',neu:1},{n:'駝色',hex:'#c08a4e',neu:1},
 {n:'深藍',hex:'#27436e'},{n:'牛仔藍',hex:'#4a6fa5'},{n:'淺藍',hex:'#a8c8e8'},
 {n:'墨綠',hex:'#2e5e4e'},{n:'酒紅',hex:'#7e2a3a'},{n:'粉紅',hex:'#f2b8c6'},
 {n:'黃',hex:'#f2c94c'},{n:'橘',hex:'#ef8354'},{n:'紫',hex:'#7c6aae'},{n:'咖啡',hex:'#6b4a35'}];
var FS_PALETTES=[
 {name:'深藍海岸',desc:'深藍為主、白打底、橘色小面積點綴的清爽配法，適合春夏通勤與日常，照主60／輔30／點綴10比例穿。',en:'Navy Coast',colors:['#27436e','#f7f7f4','#ef8354'],names:['深藍','白','橘']},
 {name:'奶茶大地',desc:'駝色為主、米白打底、墨綠點綴的溫暖大地色配法，適合秋冬日常與約會，照主60／輔30／點綴10比例穿。',en:'Milky Earth',colors:['#c08a4e','#ece1cf','#2e5e4e'],names:['駝色','米白','墨綠']},
 {name:'黑白極簡',desc:'黑為主、白打底、紅色一點點提亮的俐落配法，適合上班與正式場合，照主60／輔30／點綴10比例穿。',en:'Mono Minimal',colors:['#23262b','#f7f7f4','#d64545'],names:['黑','白','紅']},
 {name:'櫻花粉灰',desc:'粉紅為主、灰色壓穩、白打底的柔和配法，適合春日約會與日常，照主60／輔30／點綴10比例穿。',en:'Sakura Grey',colors:['#f2b8c6','#9aa1ab','#f7f7f4'],names:['粉紅','灰','白']},
 {name:'森林晨光',desc:'墨綠為主、米白打底、黃色點綴的自然配法，適合秋冬外出與日常，照主60／輔30／點綴10比例穿。',en:'Forest Morning',colors:['#2e5e4e','#ece1cf','#f2c94c'],names:['墨綠','米白','黃']},
 {name:'酒紅夜幕',desc:'酒紅為主、黑壓色、米白提亮的沉穩配法，適合晚間約會與正式場合，照主60／輔30／點綴10比例穿。',en:'Wine Night',colors:['#7e2a3a','#23262b','#ece1cf'],names:['酒紅','黑','米白']},
 {name:'牛仔丹寧',desc:'牛仔藍為主、白打底、卡其點綴的休閒配法，適合日常與週末外出，照主60／輔30／點綴10比例穿。',en:'Denim Day',colors:['#4a6fa5','#f7f7f4','#b8a27e'],names:['牛仔藍','白','卡其']},
 {name:'薰衣草霧',desc:'紫為主、米白打底、淺藍點綴的柔霧配法，適合春日日常與約會，照主60／輔30／點綴10比例穿。',en:'Lavender Mist',colors:['#7c6aae','#ece1cf','#a8c8e8'],names:['紫','米白','淺藍']},
 {name:'焦糖咖啡',desc:'咖啡棕為主、米白打底、橘色小面積點綴的暖色配法，適合秋冬與約會，照主60／輔30／點綴10比例穿。',en:'Caramel Coffee',colors:['#6b4a35','#ece1cf','#ef8354'],names:['咖啡','米白','橘']},
 {name:'檸檬海鹽',desc:'黃為主、淺藍輔助、白打底的明亮配法，適合夏日日常與外出，照主60／輔30／點綴10比例穿。',en:'Lemon Sea Salt',colors:['#f2c94c','#a8c8e8','#f7f7f4'],names:['黃','淺藍','白']},
 {name:'橄欖軍裝',desc:'橄欖綠為主、黑壓色、米白提亮的工裝感配法，適合日常與戶外，照主60／輔30／點綴10比例穿。',en:'Olive Utility',colors:['#6b7250','#23262b','#ece1cf'],names:['橄欖綠','黑','米白']},
 {name:'莓果奶油',desc:'莓果紅為主、白打底、深藍點綴的甜而不膩配法，適合約會與日常，照主60／輔30／點綴10比例穿。',en:'Berry Cream',colors:['#a63d5c','#f7f7f4','#27436e'],names:['莓果紅','白','深藍']},
 {name:'霧藍清晨',desc:'淺藍為主、灰輔助、白打底的清爽配法，適合春夏通勤與日常，照主60／輔30／點綴10比例穿。',en:'Mist Blue',colors:['#a8c8e8','#9aa1ab','#f7f7f4'],names:['淺藍','灰','白']},
 {name:'落日橘棕',desc:'橘為主、咖啡壓穩、米白打底的暖陽配法，適合秋日外出與約會，照主60／輔30／點綴10比例穿。',en:'Sunset Brown',colors:['#ef8354','#6b4a35','#ece1cf'],names:['橘','咖啡','米白']}];
/* 亞洲模特兒穿搭照片庫（Pexels，臉孔清楚、人佔主要畫面）：暖>26°C / 涼18-26°C / 冷<18°C，依日期輪替，雨天日常改深色款 */
var FS_LOOKS={"m": [{"band": "warm", "occ": "日常休閒", "img": 32222712, "items": "深色襯衫＋白短褲＋白運動鞋＋斜背包", "why": "西門町街拍，短褲配襯衫清爽有型", "tags": {"top": ["襯衫", "黑"], "outer": null, "bottom": ["短褲", "白"], "shoes": ["運動鞋", "白"], "acc": ["包", "黑"]}}, {"band": "warm", "occ": "約會／外出", "img": 7593962, "items": "酒紅圖案襯衫＋白背心＋黑長褲", "why": "圖案襯衫有記憶點，適合外出拍照", "tags": {"top": ["襯衫", "酒紅"], "outer": null, "bottom": ["長褲", "黑"], "shoes": ["運動鞋", "黑"], "acc": null}}, {"band": "mild", "occ": "日常休閒", "img": 914472, "items": "白T恤＋灰夾克＋牛仔褲＋白運動鞋", "why": "韓系休閒層次，春秋剛好", "tags": {"top": ["T恤", "白"], "outer": ["夾克", "灰"], "bottom": ["牛仔褲", "牛仔藍"], "shoes": ["運動鞋", "白"], "acc": null}}, {"band": "mild", "occ": "日常休閒", "img": 28144503, "items": "白T恤＋牛仔外套＋牛仔褲＋卡其鞋", "why": "丹寧成套街頭感，日常耐看", "tags": {"top": ["T恤", "白"], "outer": ["牛仔外套", "牛仔藍"], "bottom": ["牛仔褲", "牛仔藍"], "shoes": ["運動鞋", "卡其"], "acc": ["包", "黑"]}}, {"band": "mild", "occ": "上班通勤", "img": 9522561, "items": "灰格紋西裝外套＋白T＋黑褲＋白鞋", "why": "西裝外套配白鞋，正式又不拘謹。", "tags": {"acc": null, "bottom": ["長褲", "黑"], "outer": ["西裝外套", "灰"], "shoes": ["運動鞋", "白"], "top": ["T恤", "白"]}}, {"band": "mild", "occ": "上班通勤", "img": 28446973, "items": "白T恤＋灰西裝外套＋灰西裝褲", "why": "西裝內搭T恤，正式中帶輕鬆", "tags": {"top": ["T恤", "白"], "outer": ["西裝外套", "灰"], "bottom": ["西裝褲", "灰"], "shoes": ["皮鞋", "黑"], "acc": null}}, {"band": "cold", "occ": "日常休閒", "img": 29715857, "items": "深藍長大衣＋黑長褲", "why": "長大衣抗寒，古城街景有氛圍", "tags": {"top": ["大衣", "深藍"], "outer": ["大衣", "深藍"], "bottom": ["長褲", "黑"], "shoes": ["靴", "黑"], "acc": null}}, {"band": "cold", "occ": "上班通勤", "img": 9895712, "items": "黑高領毛衣＋咖啡大衣＋黑長褲", "why": "高領加大衣，日系沉穩通勤", "tags": {"top": ["毛衣", "黑"], "outer": ["大衣", "咖啡"], "bottom": ["長褲", "黑"], "shoes": ["皮鞋", "黑"], "acc": null}}, {"band": "cold", "occ": "約會／外出", "img": 37347065, "items": "黑高領毛衣＋米白大衣＋黑長褲", "why": "米白長大衣韓系氛圍感強", "tags": {"top": ["毛衣", "黑"], "outer": ["大衣", "米白"], "bottom": ["長褲", "黑"], "shoes": ["皮鞋", "黑"], "acc": null}}, {"img": 35145461, "band": "warm", "occ": "約會／外出", "items": "淺藍條紋襯衫＋深藍破洞牛仔褲", "why": "淺藍襯衫配牛仔褲，夏日清爽有型", "tags": {"top": ["襯衫", "淺藍"], "outer": null, "bottom": ["牛仔褲", "深藍"], "shoes": null, "acc": null}}, {"img": 17251267, "band": "warm", "occ": "日常休閒", "items": "米白短袖襯衫＋黑T恤＋黑長褲", "why": "短袖襯衫外搭，夏天層次不悶熱", "tags": {"top": ["襯衫", "米白"], "outer": null, "bottom": ["長褲", "黑"], "shoes": null, "acc": null}}, {"img": 17117908, "band": "warm", "occ": "日常休閒", "items": "牛仔藍圖案短袖襯衫", "why": "圖案短袖襯衫有記憶點，適合外出", "tags": {"top": ["襯衫", "牛仔藍"], "outer": null, "bottom": null, "shoes": null, "acc": null}}, {"img": 35181260, "band": "warm", "occ": "上班通勤", "items": "牛仔藍圖案Polo衫＋灰長褲＋咖啡涼鞋", "why": "Polo衫配長褲，通勤清爽不隨便", "tags": {"top": ["Polo衫", "牛仔藍"], "outer": null, "bottom": ["長褲", "灰"], "shoes": ["涼鞋", "咖啡"], "acc": null}}, {"img": 9775828, "band": "warm", "occ": "日常休閒", "items": "白寬版T恤＋深藍長褲", "why": "白T基本款，夏天最不出錯", "tags": {"top": ["T恤", "白"], "outer": null, "bottom": ["長褲", "深藍"], "shoes": null, "acc": null}}, {"img": 8626755, "band": "warm", "occ": "日常休閒", "items": "白T恤＋卡其長褲＋卡其帽", "why": "白T配卡其褲，乾淨俐落", "tags": {"top": ["T恤", "白"], "outer": null, "bottom": ["長褲", "卡其"], "shoes": null, "acc": ["帽", "卡其"]}}, {"img": 20562307, "band": "warm", "occ": "日常休閒", "items": "深藍襯衫＋卡其長褲＋灰運動鞋＋卡其斜背包", "why": "深藍配卡其，日常街頭感", "tags": {"top": ["襯衫", "深藍"], "outer": null, "bottom": ["長褲", "卡其"], "shoes": ["運動鞋", "灰"], "acc": ["包", "卡其"]}}, {"img": 31862091, "band": "mild", "occ": "約會／外出", "items": "酒紅襯衫＋灰西裝褲", "why": "酒紅襯衫是全身亮點，約會顯氣色", "tags": {"top": ["襯衫", "酒紅"], "outer": null, "bottom": ["西裝褲", "灰"], "shoes": null, "acc": null}}, {"img": 8460436, "band": "mild", "occ": "約會／外出", "items": "粉紅襯衫＋米白長褲＋白運動鞋＋黑西裝外套搭肩", "why": "粉紅配米白柔和乾淨，外套搭肩有型", "tags": {"top": ["襯衫", "粉紅"], "outer": ["西裝外套", "黑"], "bottom": ["長褲", "米白"], "shoes": ["運動鞋", "白"], "acc": null}}, {"img": 9583920, "band": "mild", "occ": "日常休閒", "items": "咖啡格紋襯衫＋黑長褲＋黑斜背包", "why": "格紋襯衫日系日常，耐看好搭", "tags": {"top": ["襯衫", "咖啡"], "outer": null, "bottom": ["長褲", "黑"], "shoes": null, "acc": ["包", "黑"]}}, {"img": 8114358, "band": "mild", "occ": "日常休閒", "items": "白T恤＋卡其夾克＋黑長褲＋米白運動鞋＋黑包", "why": "卡其夾克工裝感，春秋剛好", "tags": {"top": ["T恤", "白"], "outer": ["夾克", "卡其"], "bottom": ["長褲", "黑"], "shoes": ["運動鞋", "米白"], "acc": ["包", "黑"]}}, {"img": 12168833, "band": "mild", "occ": "日常休閒", "items": "黑T恤＋淺藍牛仔外套＋淺藍牛仔褲", "why": "丹寧成套，街頭感十足", "tags": {"top": ["T恤", "黑"], "outer": ["牛仔外套", "牛仔藍"], "bottom": ["牛仔褲", "淺藍"], "shoes": null, "acc": null}}, {"img": 7066825, "band": "mild", "occ": "日常休閒", "items": "橘T恤＋黑牛仔外套＋咖啡長褲＋黑運動鞋", "why": "橘色內搭跳出黑外套，活力街頭風", "tags": {"top": ["T恤", "橘"], "outer": ["牛仔外套", "黑"], "bottom": ["長褲", "咖啡"], "shoes": ["運動鞋", "黑"], "acc": null}}, {"img": 6434157, "band": "cold", "occ": "約會／外出", "items": "黑圖案襯衫＋墨綠長大衣＋黑長褲＋黑靴", "why": "墨綠大衣是冬日亮點，氣場足", "tags": {"top": ["襯衫", "黑"], "outer": ["大衣", "墨綠"], "bottom": ["長褲", "黑"], "shoes": ["靴", "黑"], "acc": null}}, {"img": 34068193, "band": "cold", "occ": "日常休閒", "items": "黑毛衣＋墨綠長大衣", "why": "墨綠長大衣擋風，低調有質感", "tags": {"top": ["毛衣", "黑"], "outer": ["大衣", "墨綠"], "bottom": null, "shoes": null, "acc": null}}, {"img": 8460720, "band": "cold", "occ": "上班通勤", "items": "深藍毛衣＋深藍長大衣＋黑長褲＋咖啡皮鞋", "why": "深藍大衣沉穩，冬日通勤經典", "tags": {"top": ["毛衣", "深藍"], "outer": ["大衣", "深藍"], "bottom": ["長褲", "黑"], "shoes": ["皮鞋", "咖啡"], "acc": null}}, {"img": 30886736, "band": "cold", "occ": "上班通勤", "items": "白襯衫＋墨綠毛衣＋黑長褲", "why": "毛衣內搭襯衫領，正式又保暖", "tags": {"top": ["毛衣", "墨綠"], "outer": null, "bottom": ["長褲", "黑"], "shoes": null, "acc": null}}, {"img": 37846985, "band": "cold", "occ": "約會／外出", "items": "灰條紋襯衫＋駝色風衣＋深藍牛仔褲", "why": "駝色風衣配條紋，秋冬氛圍感", "tags": {"top": ["襯衫", "灰"], "outer": ["風衣", "駝色"], "bottom": ["牛仔褲", "深藍"], "shoes": null, "acc": null}}, {"img": 6213869, "band": "rain", "occ": "上班通勤", "items": "白襯衫＋黑長大衣＋黑長褲＋黑皮鞋＋透明雨傘", "why": "雨天長大衣撐傘，防潑又體面", "tags": {"top": ["襯衫", "白"], "outer": ["大衣", "黑"], "bottom": ["長褲", "黑"], "shoes": ["皮鞋", "黑"], "acc": ["雨傘", "白"]}}, {"img": 12303976, "band": "mild", "occ": "日常休閒", "items": "黑T恤＋淺藍牛仔外套＋淺藍牛仔褲＋白運動鞋", "why": "丹寧成套配白鞋，街頭感乾淨俐落", "tags": {"top": ["T恤", "黑"], "outer": ["牛仔外套", "淺藍"], "bottom": ["牛仔褲", "淺藍"], "shoes": ["運動鞋", "白"], "acc": null}}, {"img": 27384490, "band": "warm", "occ": "上班通勤", "items": "灰Polo衫＋卡其長褲＋白運動鞋＋手錶", "why": "Polo配卡其褲，通勤清爽不隨便", "tags": {"top": ["Polo衫", "灰"], "outer": null, "bottom": ["長褲", "卡其"], "shoes": ["運動鞋", "白"], "acc": ["手錶", "灰"]}}, {"img": 22042267, "band": "warm", "occ": "日常休閒", "items": "白T恤＋米白短褲＋白運動鞋", "why": "白T配米色短褲，夏日最不出錯", "tags": {"top": ["T恤", "白"], "outer": null, "bottom": ["短褲", "米白"], "shoes": ["運動鞋", "白"], "acc": null}}, {"img": 9461463, "band": "warm", "occ": "日常休閒", "items": "紅T恤＋黑長褲＋咖啡運動鞋＋黑後背包＋黑帽", "why": "紅T加後背包，日常街頭活力感", "tags": {"top": ["T恤", "紅"], "outer": null, "bottom": ["長褲", "黑"], "shoes": ["運動鞋", "咖啡"], "acc": ["包", "黑"]}}, {"img": 17050928, "band": "cold", "occ": "上班通勤", "items": "白襯衫＋駝色長大衣＋黑西裝褲＋咖啡皮鞋", "why": "駝色大衣配皮鞋，冬日通勤經典", "tags": {"top": ["襯衫", "白"], "outer": ["大衣", "駝色"], "bottom": ["西裝褲", "黑"], "shoes": ["皮鞋", "咖啡"], "acc": null}}, {"img": 32222723, "band": "warm", "occ": "日常休閒", "items": "墨綠Polo衫＋黑長褲＋白運動鞋＋咖啡斜背包", "why": "西門町街拍，墨綠Polo沉穩有型", "tags": {"top": ["Polo衫", "墨綠"], "outer": null, "bottom": ["長褲", "黑"], "shoes": ["運動鞋", "白"], "acc": ["包", "咖啡"]}}, {"img": 32222713, "band": "warm", "occ": "日常休閒", "items": "黑襯衫＋白短褲＋白運動鞋＋黑斜背包", "why": "深色襯衫配白短褲，清爽有對比", "tags": {"top": ["襯衫", "黑"], "outer": null, "bottom": ["短褲", "白"], "shoes": ["運動鞋", "白"], "acc": ["包", "黑"]}}, {"img": 28435088, "band": "cold", "occ": "約會／外出", "items": "黑高領毛衣＋深藍長大衣＋黑長褲＋黑靴＋黑帽＋黑包", "why": "夜街長大衣配靴，氛圍感拉滿", "tags": {"top": ["毛衣", "黑"], "outer": ["大衣", "深藍"], "bottom": ["長褲", "黑"], "shoes": ["靴", "黑"], "acc": ["帽", "黑"]}}, {"img": 31720201, "band": "mild", "occ": "日常休閒", "items": "黑襯衫＋黑夾克＋深藍牛仔褲＋黑皮鞋＋黑後背包", "why": "首爾街頭全黑配牛仔褲，俐落耐看", "tags": {"top": ["襯衫", "黑"], "outer": ["夾克", "黑"], "bottom": ["牛仔褲", "深藍"], "shoes": ["皮鞋", "黑"], "acc": ["包", "黑"]}}, {"img": 8460449, "band": "mild", "occ": "約會／外出", "items": "黑針織上衣＋米白長褲＋白運動鞋＋銀色手錶", "why": "黑上衣配米白褲，約會乾淨有質感", "tags": {"top": ["針織衫", "黑"], "outer": null, "bottom": ["長褲", "米白"], "shoes": ["運動鞋", "白"], "acc": ["手錶", "灰"]}}, {"img": 5604529, "band": "mild", "occ": "日常休閒", "items": "白T恤＋咖啡夾克＋黑牛仔褲＋黑運動鞋", "why": "咖啡夾克配黑牛仔褲，春秋剛好", "tags": {"top": ["T恤", "白"], "outer": ["夾克", "咖啡"], "bottom": ["牛仔褲", "黑"], "shoes": ["運動鞋", "黑"], "acc": null}}, {"img": 8460429, "band": "mild", "occ": "約會／外出", "items": "黑襯衫＋白長褲＋白運動鞋＋手錶", "why": "黑白對比簡潔，約會不出錯", "tags": {"top": ["襯衫", "黑"], "outer": null, "bottom": ["長褲", "白"], "shoes": ["運動鞋", "白"], "acc": ["手錶", "灰"]}}, {"img": 8460708, "band": "cold", "occ": "上班通勤", "items": "黑高領毛衣＋黑長大衣＋黑西裝褲＋咖啡皮鞋", "why": "全黑大衣配咖啡皮鞋，沉穩有氣場", "tags": {"top": ["毛衣", "黑"], "outer": ["大衣", "黑"], "bottom": ["西裝褲", "黑"], "shoes": ["皮鞋", "咖啡"], "acc": null}}, {"img": 9895709, "band": "cold", "occ": "約會／外出", "items": "黑高領毛衣＋咖啡大衣＋黑長褲＋白運動鞋", "why": "咖啡大衣配白鞋，正式中帶輕鬆", "tags": {"top": ["毛衣", "黑"], "outer": ["大衣", "咖啡"], "bottom": ["長褲", "黑"], "shoes": ["運動鞋", "白"], "acc": null}}, {"img": 4083790, "band": "mild", "occ": "日常休閒", "items": "黑連帽上衣＋黑長褲＋黑運動鞋＋灰包", "why": "全黑街頭風，墨鏡加分", "tags": {"top": ["毛衣", "黑"], "outer": null, "bottom": ["長褲", "黑"], "shoes": ["運動鞋", "黑"], "acc": ["包", "灰"]}}, {"img": 5747713, "band": "mild", "occ": "上班通勤", "items": "白襯衫＋牛仔藍牛仔褲＋深藍運動鞋", "why": "白襯衫配藍色運動鞋，通勤清爽", "tags": {"top": ["襯衫", "白"], "outer": null, "bottom": ["牛仔褲", "牛仔藍"], "shoes": ["運動鞋", "深藍"], "acc": null}}, {"img": 3092557, "band": "warm", "occ": "日常休閒", "items": "白T恤＋酒紅短褲＋白運動鞋", "why": "酒紅短褲是全身亮點，夏日有型", "tags": {"top": ["T恤", "白"], "outer": null, "bottom": ["短褲", "酒紅"], "shoes": ["運動鞋", "白"], "acc": null}}, {"img": 15994966, "band": "mild", "occ": "上班通勤", "items": "深藍Polo衫＋灰西裝外套＋灰西裝褲＋白運動鞋＋手錶", "why": "灰西裝配白鞋，正式又不拘謹", "tags": {"top": ["Polo衫", "深藍"], "outer": ["西裝外套", "灰"], "bottom": ["西裝褲", "灰"], "shoes": ["運動鞋", "白"], "acc": ["手錶", "灰"]}}, {"img": 6181434, "band": "mild", "occ": "日常休閒", "items": "白T恤＋灰牛仔外套＋米白長褲＋黑運動鞋", "why": "白T外搭丹寧，日常耐看好搭", "tags": {"top": ["T恤", "白"], "outer": ["牛仔外套", "灰"], "bottom": ["長褲", "米白"], "shoes": ["運動鞋", "黑"], "acc": null}}, {"img": 3760610, "band": "warm", "occ": "日常休閒", "items": "灰T恤＋黑牛仔褲＋黑運動鞋", "why": "灰T配黑牛仔褲，基本款不出錯", "tags": {"top": ["T恤", "灰"], "outer": null, "bottom": ["牛仔褲", "黑"], "shoes": ["運動鞋", "黑"], "acc": null}}, {"img": 34082634, "band": "cold", "occ": "日常休閒", "items": "黑T恤＋墨綠長大衣＋黑長褲＋黑皮鞋", "why": "墨綠長大衣擋風，低調有質感", "tags": {"top": ["T恤", "黑"], "outer": ["大衣", "墨綠"], "bottom": ["長褲", "黑"], "shoes": ["皮鞋", "黑"], "acc": null}}, {"img": 26857746, "band": "cold", "occ": "約會／外出", "items": "米白針織上衣＋駝色長大衣＋灰長褲＋白運動鞋＋手錶", "why": "駝色大衣配白鞋，韓系氛圍感", "tags": {"top": ["針織衫", "米白"], "outer": ["大衣", "駝色"], "bottom": ["長褲", "灰"], "shoes": ["運動鞋", "白"], "acc": ["手錶", "灰"]}}, {"img": 7496001, "band": "mild", "occ": "約會／外出", "items": "白襯衫＋深藍長大衣＋白長褲＋白運動鞋", "why": "深藍大衣配全白下身，清爽亮眼", "tags": {"top": ["襯衫", "白"], "outer": ["大衣", "深藍"], "bottom": ["長褲", "白"], "shoes": ["運動鞋", "白"], "acc": null}}, {"img": 12304015, "band": "mild", "occ": "日常休閒", "items": "黑T恤＋淺藍牛仔外套＋淺藍牛仔褲＋白運動鞋", "why": "淺色丹寧成套，春日街頭感", "tags": {"top": ["T恤", "黑"], "outer": ["牛仔外套", "淺藍"], "bottom": ["牛仔褲", "淺藍"], "shoes": ["運動鞋", "白"], "acc": null}}, {"img": 17570081, "band": "warm", "occ": "日常休閒", "items": "卡其T恤＋黑短褲＋白運動鞋＋白帽", "why": "卡其T配黑短褲，夏日街頭風", "tags": {"top": ["T恤", "卡其"], "outer": null, "bottom": ["短褲", "黑"], "shoes": ["運動鞋", "白"], "acc": ["帽", "白"]}}, {"img": 17292984, "band": "mild", "occ": "約會／外出", "items": "米白針織毛衣＋咖啡長褲＋黑皮鞋", "why": "米色毛衣配咖啡褲，溫柔好親近", "tags": {"top": ["毛衣", "米白"], "outer": null, "bottom": ["長褲", "咖啡"], "shoes": ["皮鞋", "黑"], "acc": null}}, {"img": 8250136, "band": "mild", "occ": "上班通勤", "items": "黑高領毛衣＋灰西裝外套＋灰西裝褲＋手錶", "why": "灰西裝配高領，手錶細節清楚", "tags": {"top": ["毛衣", "黑"], "outer": ["西裝外套", "灰"], "bottom": ["西裝褲", "灰"], "shoes": null, "acc": ["手錶", "灰"]}}, {"img": 10509533, "band": "mild", "occ": "約會／外出", "items": "淺藍針織衫＋牛仔藍牛仔褲", "why": "淺藍針織配牛仔褲，清新出片", "tags": {"top": ["針織衫", "淺藍"], "outer": null, "bottom": ["牛仔褲", "牛仔藍"], "shoes": null, "acc": null}}, {"img": 14363369, "band": "cold", "occ": "日常休閒", "items": "灰T恤＋黑夾克＋牛仔藍牛仔褲＋黑靴＋紅圍巾", "why": "雪地紅圍巾是亮點，保暖又亮眼", "tags": {"top": ["T恤", "灰"], "outer": ["夾克", "黑"], "bottom": ["牛仔褲", "牛仔藍"], "shoes": ["靴", "黑"], "acc": ["圍巾", "紅"]}}, {"img": 34982832, "band": "cold", "occ": "約會／外出", "items": "白T恤＋黑大衣＋白長褲＋白運動鞋＋圖案圍巾", "why": "雪景黑大衣配圍巾，冬日氛圍感", "tags": {"top": ["T恤", "白"], "outer": ["大衣", "黑"], "bottom": ["長褲", "白"], "shoes": ["運動鞋", "白"], "acc": ["圍巾", "咖啡"]}}, {"img": 12702233, "band": "cold", "occ": "約會／外出", "items": "黑高領毛衣＋灰長大衣＋黑長褲＋白運動鞋", "why": "圖案長大衣有記憶點，街拍感十足", "tags": {"top": ["毛衣", "黑"], "outer": ["大衣", "灰"], "bottom": ["長褲", "黑"], "shoes": ["運動鞋", "白"], "acc": null}}, {"img": 19963771, "band": "cold", "occ": "日常休閒", "items": "灰毛衣＋咖啡長大衣＋黑帽＋黑後背包", "why": "棕色長大衣配帽子後背包，冬夜有型", "tags": {"top": ["毛衣", "灰"], "outer": ["大衣", "咖啡"], "bottom": null, "shoes": null, "acc": ["帽", "黑"]}}], "f": [{"band": "warm", "occ": "日常休閒", "img": 36416950, "items": "藍條紋襯衫＋黑背心＋白長裙＋黑帽", "why": "條紋襯衫配白裙，清爽有層次", "tags": {"acc": ["帽", "黑"], "bottom": ["長裙", "白"], "outer": null, "shoes": ["涼鞋", "白"], "top": ["襯衫", "淺藍"]}}, {"band": "warm", "occ": "日常休閒", "img": 34586553, "items": "白襯衫＋白寬褲＋小包", "why": "全白韓系休閒，寬褲涼快", "tags": {"acc": ["包", "米白"], "bottom": ["寬褲", "白"], "outer": null, "shoes": ["運動鞋", "黑"], "top": ["襯衫", "白"]}}, {"band": "warm", "occ": "約會／外出", "img": 25473737, "items": "淺藍針織上衣＋墨綠蛋糕長裙", "why": "淺藍配墨綠裙，約會清新出片", "tags": {"acc": ["包", "灰"], "bottom": ["長裙", "墨綠"], "outer": null, "shoes": ["涼鞋", "白"], "top": ["針織衫", "淺藍"]}}, {"band": "warm", "occ": "約會／外出", "img": 5592368, "items": "酒紅上衣＋米白披肩＋白長裙", "why": "酒紅配白裙，泰式外出氛圍", "tags": {"acc": null, "bottom": ["長裙", "白"], "outer": ["風衣", "米白"], "shoes": ["涼鞋", "白"], "top": ["針織衫", "酒紅"]}}, {"band": "mild", "occ": "日常休閒", "img": 8456538, "items": "粉紅上衣＋牛仔外套＋牛仔褲＋橘包", "why": "丹寧配橘包，北京街拍活力感", "tags": {"acc": ["包", "橘"], "bottom": ["牛仔褲", "深藍"], "outer": ["牛仔外套", "牛仔藍"], "shoes": ["運動鞋", "粉紅"], "top": ["針織衫", "粉紅"]}}, {"band": "mild", "occ": "上班通勤", "img": 26728093, "items": "黑西裝外套＋黑西裝褲＋白鞋", "why": "全黑西裝韓系通勤，俐落有氣場", "tags": {"acc": null, "bottom": ["西裝褲", "黑"], "outer": ["西裝外套", "黑"], "shoes": ["高跟鞋", "白"], "top": ["襯衫", "黑"]}}, {"band": "mild", "occ": "約會／外出", "img": 6316074, "items": "白針織上衣＋黑百褶裙＋黑靴", "why": "東京街頭黑白配，約會酷甜", "tags": {"acc": null, "bottom": ["百褶裙", "黑"], "outer": null, "shoes": ["靴", "黑"], "top": ["針織衫", "白"]}}, {"band": "mild", "occ": "約會／外出", "img": 31107388, "items": "灰洋裝＋黑夾克＋黑鞋", "why": "洋裝外搭夾克，甜酷約會感", "tags": {"acc": null, "bottom": ["長裙", "灰"], "outer": ["夾克", "黑"], "shoes": ["運動鞋", "黑"], "top": ["洋裝", "灰"]}}, {"band": "rain", "occ": "日常休閒", "img": 28773252, "items": "深藍上衣＋咖啡長大衣＋深藍長褲＋透明雨傘", "why": "雨天長大衣撐傘，優雅不怕濕", "tags": {"acc": ["雨傘", "白"], "bottom": ["長褲", "深藍"], "outer": ["大衣", "咖啡"], "shoes": ["皮鞋", "黑"], "top": ["毛衣", "深藍"]}}, {"band": "warm", "occ": "約會／外出", "img": 24850948, "items": "白露肩洋裝", "why": "白洋裝清爽，夏日約會出片", "tags": {"top": ["洋裝", "白"], "outer": null, "bottom": ["短裙", "白"], "shoes": null, "acc": null}}, {"band": "warm", "occ": "約會／外出", "img": 13706414, "items": "米白細肩帶洋裝", "why": "米白洋裝溫柔，笑容有親和力", "tags": {"top": ["洋裝", "米白"], "outer": null, "bottom": ["長裙", "米白"], "shoes": null, "acc": null}}, {"band": "warm", "occ": "日常休閒", "img": 32502780, "items": "黑T恤＋牛仔短褲＋咖啡靴", "why": "曼谷夜街黑T配短褲，俐落有型", "tags": {"top": ["T恤", "黑"], "outer": null, "bottom": ["短褲", "牛仔藍"], "shoes": ["靴", "咖啡"], "acc": null}}, {"band": "warm", "occ": "約會／外出", "img": 5511506, "items": "白洋裝＋卡其草帽", "why": "白洋裝配草帽，春夏氛圍感強", "tags": {"top": ["洋裝", "白"], "outer": null, "bottom": ["長裙", "白"], "shoes": null, "acc": ["帽", "卡其"]}}, {"band": "warm", "occ": "日常休閒", "img": 24362261, "items": "黑無袖上衣＋黑牛仔褲", "why": "全黑俐落，黑上衣配牛仔褲經典", "tags": {"top": ["背心", "黑"], "outer": null, "bottom": ["牛仔褲", "黑"], "shoes": null, "acc": null}}, {"band": "warm", "occ": "上班通勤", "img": 12836129, "items": "白襯衫＋淺藍牛仔褲", "why": "白襯衫配淺色牛仔褲，乾淨清爽", "tags": {"top": ["襯衫", "白"], "outer": null, "bottom": ["牛仔褲", "淺藍"], "shoes": null, "acc": null}}, {"band": "warm", "occ": "日常休閒", "img": 27593345, "items": "卡其洋裝＋白襯衫外搭＋黑包", "why": "洋裝外搭襯衫，街頭層次感", "tags": {"top": ["洋裝", "卡其"], "outer": ["襯衫", "白"], "bottom": ["長裙", "卡其"], "shoes": null, "acc": ["包", "黑"]}}, {"band": "mild", "occ": "日常休閒", "img": 29563257, "items": "紅長袖上衣＋淺藍牛仔褲", "why": "紅上衣配牛仔褲，亮眼不浮誇", "tags": {"top": ["針織衫", "紅"], "outer": null, "bottom": ["牛仔褲", "淺藍"], "shoes": null, "acc": null}}, {"band": "mild", "occ": "日常休閒", "img": 7870603, "items": "紅針織毛衣＋淺藍牛仔褲", "why": "紅毛衣材質看得見，秋日暖感", "tags": {"top": ["毛衣", "紅"], "outer": null, "bottom": ["牛仔褲", "淺藍"], "shoes": null, "acc": null}}, {"band": "mild", "occ": "日常休閒", "img": 29180811, "items": "黑高領＋墨綠風衣＋黑長褲", "why": "墨綠長風衣俐落，街拍感十足", "tags": {"top": ["毛衣", "黑"], "outer": ["風衣", "墨綠"], "bottom": ["長褲", "黑"], "shoes": null, "acc": null}}, {"band": "mild", "occ": "約會／外出", "img": 29267530, "items": "墨綠外套＋咖啡圍巾", "why": "墨綠外套配圍巾，溫暖好親近", "tags": {"top": ["毛衣", "黑"], "outer": ["風衣", "墨綠"], "bottom": null, "shoes": null, "acc": ["圍巾", "咖啡"]}}, {"band": "mild", "occ": "日常休閒", "img": 9637850, "items": "淺粉紅針織上衣＋黑長褲", "why": "粉紅配黑，柔和又不甜膩", "tags": {"top": ["針織衫", "粉紅"], "outer": null, "bottom": ["長褲", "黑"], "shoes": null, "acc": null}}, {"band": "mild", "occ": "上班通勤", "img": 20074269, "items": "黑高領＋卡其風衣＋黑短裙＋黑包", "why": "風衣配短裙，通勤俐落有型", "tags": {"top": ["毛衣", "黑"], "outer": ["風衣", "卡其"], "bottom": ["短裙", "黑"], "shoes": null, "acc": ["包", "黑"]}}, {"band": "mild", "occ": "上班通勤", "img": 7682077, "items": "白T恤＋米白風衣＋灰長褲＋灰包", "why": "米白風衣乾淨，通勤不出錯", "tags": {"top": ["T恤", "白"], "outer": ["風衣", "米白"], "bottom": ["長褲", "灰"], "shoes": null, "acc": ["包", "灰"]}}, {"band": "mild", "occ": "日常休閒", "img": 2967324, "items": "白T恤＋牛仔外套＋深藍牛仔褲", "why": "丹寧外套配白T，日常耐看", "tags": {"top": ["T恤", "白"], "outer": ["牛仔外套", "牛仔藍"], "bottom": ["牛仔褲", "深藍"], "shoes": null, "acc": null}}, {"band": "mild", "occ": "日常休閒", "img": 19238451, "items": "黑短版上衣＋淺藍牛仔外套＋灰牛仔褲", "why": "黑上衣外搭丹寧，酷感街頭風", "tags": {"top": ["背心", "黑"], "outer": ["牛仔外套", "淺藍"], "bottom": ["牛仔褲", "灰"], "shoes": null, "acc": null}}, {"band": "cold", "occ": "上班通勤", "img": 8360771, "items": "黑高領＋黑長大衣＋黑長褲＋黑皮鞋", "why": "全黑長大衣，冬日氣場拉滿", "tags": {"top": ["毛衣", "黑"], "outer": ["大衣", "黑"], "bottom": ["長褲", "黑"], "shoes": ["皮鞋", "黑"], "acc": null}}, {"band": "cold", "occ": "約會／外出", "img": 20478046, "items": "黑上衣＋米白毛領大衣", "why": "米白大衣配毛領，韓系冬日感", "tags": {"top": ["毛衣", "黑"], "outer": ["大衣", "米白"], "bottom": null, "shoes": null, "acc": null}}, {"band": "cold", "occ": "上班通勤", "img": 8360777, "items": "黑高領毛衣＋黑大衣", "why": "黑大衣沉穩，臉孔清楚有質感", "tags": {"top": ["毛衣", "黑"], "outer": ["大衣", "黑"], "bottom": null, "shoes": null, "acc": null}}, {"band": "cold", "occ": "約會／外出", "img": 34578241, "items": "白毛毛外套＋黑長褲＋透明雨傘", "why": "東京夜街白外套，冬夜亮眼", "tags": {"top": ["針織衫", "白"], "outer": ["夾克", "白"], "bottom": ["長褲", "黑"], "shoes": null, "acc": ["雨傘", "白"]}}, {"img": 35099219, "band": "warm", "occ": "日常休閒", "items": "白襯衫＋粉紅條紋長裙＋米白肩背包", "why": "白襯衫配粉裙，街拍自然", "tags": {"top": ["襯衫", "白"], "outer": null, "bottom": ["長裙", "粉紅"], "shoes": null, "acc": ["包", "米白"]}}, {"img": 18883320, "band": "mild", "occ": "約會／外出", "items": "米白襯衫＋粉紅傘裙＋酒紅高跟鞋", "why": "米白襯衫配粉裙全身入鏡，鞋子清楚", "tags": {"top": ["襯衫", "米白"], "outer": null, "bottom": ["長裙", "粉紅"], "shoes": ["高跟鞋", "酒紅"], "acc": null}}, {"img": 39168697, "band": "warm", "occ": "上班通勤", "items": "米白無袖上衣＋灰短裙＋黑高跟鞋", "why": "全身照腿部與高跟鞋完整，通勤俐落", "tags": {"top": ["背心", "米白"], "outer": null, "bottom": ["短裙", "灰"], "shoes": ["高跟鞋", "黑"], "acc": null}}, {"img": 10104015, "band": "warm", "occ": "日常休閒", "items": "白短版上衣＋淺藍牛仔褲＋黑高跟涼鞋＋米白包", "why": "白上衣配淺藍牛仔褲，鞋包都看得到", "tags": {"top": ["T恤", "白"], "outer": null, "bottom": ["牛仔褲", "淺藍"], "shoes": ["涼鞋", "黑"], "acc": ["包", "米白"]}}, {"img": 17894633, "band": "warm", "occ": "約會／外出", "items": "黑洋裝＋米白高跟鞋", "why": "黑洋裝全身街拍，高跟鞋清楚", "tags": {"top": ["洋裝", "黑"], "outer": null, "bottom": ["短裙", "黑"], "shoes": ["高跟鞋", "米白"], "acc": null}}, {"img": 19255683, "band": "mild", "occ": "上班通勤", "items": "米白襯衫＋黑西裝外套＋黑短裙＋白運動鞋", "why": "襯衫西裝外套配運動鞋，通勤又不拘謹", "tags": {"top": ["襯衫", "米白"], "outer": ["西裝外套", "黑"], "bottom": ["短裙", "黑"], "shoes": ["運動鞋", "白"], "acc": null}}, {"img": 15240414, "band": "warm", "occ": "日常休閒", "items": "駝色背心＋粉紅格紋百褶裙＋白涼鞋", "why": "粉格紋百褶裙全身照，夏日清新", "tags": {"top": ["背心", "駝色"], "outer": null, "bottom": ["百褶裙", "粉紅"], "shoes": ["涼鞋", "白"], "acc": null}}, {"img": 4614895, "band": "warm", "occ": "約會／外出", "items": "黃碎花長洋裝＋米白涼鞋", "why": "海邊黃洋裝全身，夏日約會出片", "tags": {"top": ["洋裝", "黃"], "outer": null, "bottom": ["長裙", "黃"], "shoes": ["涼鞋", "米白"], "acc": null}}, {"img": 19135051, "band": "warm", "occ": "約會／外出", "items": "米白蕾絲上衣＋紅長裙＋駝色涼鞋", "why": "白上衣配紅長裙亮眼，鞋子看得到", "tags": {"top": ["背心", "米白"], "outer": null, "bottom": ["長裙", "紅"], "shoes": ["涼鞋", "駝色"], "acc": null}}, {"img": 19238448, "band": "mild", "occ": "日常休閒", "items": "黑上衣＋牛仔外套＋灰寬版牛仔褲＋灰運動鞋", "why": "丹寧成套全身照，運動鞋清楚", "tags": {"top": ["背心", "黑"], "outer": ["牛仔外套", "牛仔藍"], "bottom": ["牛仔褲", "灰"], "shoes": ["運動鞋", "灰"], "acc": null}}, {"img": 19238454, "band": "mild", "occ": "日常休閒", "items": "黑短版上衣＋牛仔外套＋灰牛仔褲＋白運動鞋", "why": "黑上衣外搭牛仔外套，街頭俐落", "tags": {"top": ["背心", "黑"], "outer": ["牛仔外套", "牛仔藍"], "bottom": ["牛仔褲", "灰"], "shoes": ["運動鞋", "白"], "acc": null}}, {"img": 16943679, "band": "mild", "occ": "日常休閒", "items": "灰條紋T恤＋淺藍牛仔外套＋淺藍牛仔褲＋黑運動鞋", "why": "淺藍丹寧成套，笑容自然鞋子入鏡", "tags": {"top": ["T恤", "灰"], "outer": ["牛仔外套", "淺藍"], "bottom": ["牛仔褲", "淺藍"], "shoes": ["運動鞋", "黑"], "acc": null}}, {"img": 10341414, "band": "mild", "occ": "上班通勤", "items": "駝色圖案襯衫＋米白寬褲＋駝色高跟鞋＋米白包", "why": "寬褲配高跟鞋全身，包包也清楚", "tags": {"top": ["襯衫", "駝色"], "outer": null, "bottom": ["寬褲", "米白"], "shoes": ["高跟鞋", "駝色"], "acc": ["包", "米白"]}}, {"img": 9480000, "band": "warm", "occ": "日常休閒", "items": "白短版T恤＋米白寬褲＋白運動鞋", "why": "全白寬褲配運動鞋，清爽全身照", "tags": {"top": ["T恤", "白"], "outer": null, "bottom": ["寬褲", "米白"], "shoes": ["運動鞋", "白"], "acc": null}}, {"img": 36425423, "band": "mild", "occ": "上班通勤", "items": "白襯衫＋黑寬褲＋黑高跟鞋＋咖啡包", "why": "白襯衫配黑寬褲，通勤氣場足", "tags": {"top": ["襯衫", "白"], "outer": null, "bottom": ["寬褲", "黑"], "shoes": ["高跟鞋", "黑"], "acc": ["包", "咖啡"]}}, {"img": 14813704, "band": "warm", "occ": "日常休閒", "items": "粉紅T恤＋白寬褲＋白運動鞋＋黑帽", "why": "粉紅上衣全身配運動鞋與帽子", "tags": {"top": ["T恤", "粉紅"], "outer": null, "bottom": ["寬褲", "白"], "shoes": ["運動鞋", "白"], "acc": ["帽", "黑"]}}, {"img": 12836128, "band": "mild", "occ": "日常休閒", "items": "白襯衫＋淺藍牛仔褲＋白運動鞋", "why": "白襯衫牛仔褲運動鞋，基本款全身照", "tags": {"top": ["襯衫", "白"], "outer": null, "bottom": ["牛仔褲", "淺藍"], "shoes": ["運動鞋", "白"], "acc": null}}, {"img": 31667491, "band": "mild", "occ": "日常休閒", "items": "米白針織上衣＋淺藍破洞牛仔褲＋灰運動鞋", "why": "米白上衣配牛仔褲，鞋子完整入鏡", "tags": {"top": ["針織衫", "米白"], "outer": null, "bottom": ["牛仔褲", "淺藍"], "shoes": ["運動鞋", "灰"], "acc": null}}, {"img": 35182180, "band": "mild", "occ": "上班通勤", "items": "米白針織上衣＋淺藍牛仔褲＋黑高跟鞋＋白包", "why": "針織上衣配牛仔褲高跟鞋，包包清楚", "tags": {"top": ["針織衫", "米白"], "outer": null, "bottom": ["牛仔褲", "淺藍"], "shoes": ["高跟鞋", "黑"], "acc": ["包", "白"]}}, {"img": 10503464, "band": "warm", "occ": "日常休閒", "items": "白T恤＋白長褲＋白運動鞋", "why": "全白全身照，運動鞋看得很清楚", "tags": {"top": ["T恤", "白"], "outer": null, "bottom": ["長褲", "白"], "shoes": ["運動鞋", "白"], "acc": null}}, {"img": 16243971, "band": "mild", "occ": "約會／外出", "items": "紅針織上衣＋深藍牛仔長裙＋白包", "why": "紅上衣配牛仔裙，亮眼有型", "tags": {"top": ["針織衫", "紅"], "outer": null, "bottom": ["長裙", "深藍"], "shoes": null, "acc": ["包", "白"]}}, {"img": 6277877, "band": "warm", "occ": "約會／外出", "items": "紅短版上衣＋淺藍牛仔外套＋紅短裙＋黑包", "why": "紅色套裝外搭淺藍牛仔外套，記憶點強", "tags": {"top": ["背心", "紅"], "outer": ["牛仔外套", "淺藍"], "bottom": ["短裙", "紅"], "shoes": null, "acc": ["包", "黑"]}}, {"img": 19238455, "band": "mild", "occ": "日常休閒", "items": "黑上衣＋牛仔外套＋灰牛仔褲＋白運動鞋", "why": "丹寧全身照，鞋子清楚", "tags": {"top": ["背心", "黑"], "outer": ["牛仔外套", "牛仔藍"], "bottom": ["牛仔褲", "灰"], "shoes": ["運動鞋", "白"], "acc": null}}, {"img": 7682071, "band": "mild", "occ": "上班通勤", "items": "白T恤＋米白風衣＋卡其寬褲＋黑皮鞋＋黑包", "why": "米白風衣配寬褲全身，鞋包完整", "tags": {"top": ["T恤", "白"], "outer": ["風衣", "米白"], "bottom": ["寬褲", "卡其"], "shoes": ["皮鞋", "黑"], "acc": ["包", "黑"]}}, {"img": 7682078, "band": "mild", "occ": "上班通勤", "items": "米白上衣＋米白風衣＋卡其寬褲＋黑靴＋黑包", "why": "風衣寬褲黑靴，秋冬通勤範本", "tags": {"top": ["針織衫", "米白"], "outer": ["風衣", "米白"], "bottom": ["寬褲", "卡其"], "shoes": ["靴", "黑"], "acc": ["包", "黑"]}}, {"img": 37414272, "band": "mild", "occ": "約會／外出", "items": "白露肩針織上衣＋黑長裙＋黑高跟鞋", "why": "白上衣配黑長裙高跟鞋，全身優雅", "tags": {"top": ["針織衫", "白"], "outer": null, "bottom": ["長裙", "黑"], "shoes": ["高跟鞋", "黑"], "acc": null}}, {"img": 28002814, "band": "warm", "occ": "上班通勤", "items": "米白襯衫＋黑長裙＋咖啡高跟鞋", "why": "米白襯衫配黑長裙，鞋子看得到", "tags": {"top": ["襯衫", "米白"], "outer": null, "bottom": ["長裙", "黑"], "shoes": ["高跟鞋", "咖啡"], "acc": null}}, {"img": 35182318, "band": "mild", "occ": "日常休閒", "items": "黑針織上衣＋牛仔藍長裙＋黑高跟鞋", "why": "黑上衣配牛仔長裙高跟鞋，全身照", "tags": {"top": ["針織衫", "黑"], "outer": null, "bottom": ["長裙", "牛仔藍"], "shoes": ["高跟鞋", "黑"], "acc": null}}, {"img": 6145313, "band": "warm", "occ": "約會／外出", "items": "白短版背心＋粉紅寬褲＋白運動鞋＋駝色帽", "why": "粉紅寬褲配白上衣運動鞋，帽子清楚", "tags": {"top": ["背心", "白"], "outer": null, "bottom": ["寬褲", "粉紅"], "shoes": ["運動鞋", "白"], "acc": ["帽", "駝色"]}}, {"img": 15209099, "band": "cold", "occ": "日常休閒", "items": "白上衣＋咖啡風衣＋咖啡圍巾＋駝色帽＋咖啡包", "why": "圍巾帽子包包全清楚，冬日氛圍強", "tags": {"top": ["毛衣", "白"], "outer": ["風衣", "咖啡"], "bottom": null, "shoes": null, "acc": ["圍巾", "咖啡"]}}, {"img": 29284326, "band": "cold", "occ": "日常休閒", "items": "黑高領毛衣＋墨綠風衣", "why": "墨綠風衣街拍，低調有質感", "tags": {"top": ["毛衣", "黑"], "outer": ["風衣", "墨綠"], "bottom": null, "shoes": null, "acc": null}}, {"img": 17894668, "band": "mild", "occ": "上班通勤", "items": "黑洋裝＋墨綠西裝外套", "why": "墨綠外套配黑洋裝，臉孔清楚有氣場", "tags": {"top": ["洋裝", "黑"], "outer": ["西裝外套", "墨綠"], "bottom": ["短裙", "黑"], "shoes": null, "acc": null}}, {"img": 36586215, "band": "warm", "occ": "約會／外出", "items": "粉紅洋裝＋米白肩背包", "why": "粉紅洋裝配米白包，笑容親和", "tags": {"top": ["洋裝", "粉紅"], "outer": null, "bottom": ["短裙", "粉紅"], "shoes": null, "acc": ["包", "米白"]}}]};
/* 搭配器單品目錄（Pexels 實體照片）：每件標顏色/材質/適用季節，季節依日期自動切換選項。
   舊單品排在前面索引不變，收藏相容；新款式往後加。s: sp春 su夏 au秋 wi冬 */
var FS_ITEMS={
 m:{
    top:[{n:'白色T恤',c:'白',hex:'#f7f7f4',img:9775828,s:'sp su au',mat:'棉'},
         {n:'淺藍針織衫',c:'淺藍',hex:'#6fa8c8',img:35145461,s:'sp au',mat:'針織'},
         {n:'米色針織毛衣',c:'米白',hex:'#d8c3a5',img:10965038,s:'sp au wi',mat:'羊毛混紡'},
         {n:'深藍Polo衫',c:'深藍',hex:'#27436e',img:15994966,s:'sp su au',mat:'棉'},
         {n:'米白短袖襯衫',c:'米白',hex:'#efe6d8',img:17251267,s:'sp su',mat:'棉麻'},
         {n:'灰色Polo衫',c:'灰',hex:'#9aa1ab',img:27384490,s:'sp su',mat:'棉'},
         {n:'酒紅襯衫',c:'酒紅',hex:'#7e2a3a',img:31862091,s:'sp au wi',mat:'棉'},
         {n:'白色襯衫',c:'白',hex:'#f7f7f4',img:5747713,s:'sp su au',mat:'棉'},
         {n:'橘色T恤',c:'橘',hex:'#ef8354',img:7066825,s:'su',mat:'棉'},
         {n:'黑色高領毛衣',c:'黑',hex:'#23262b',img:9895712,s:'au wi',mat:'羊毛'},
         {n:'墨綠Polo衫',c:'墨綠',hex:'#2e5e4e',img:32222723,s:'su au',mat:'棉'},
         {n:'粉紅襯衫',c:'粉紅',hex:'#f2b8c6',img:8460436,s:'sp su',mat:'棉'},
         {n:'灰色毛衣',c:'灰',hex:'#9aa1ab',img:19963771,s:'au wi',mat:'羊毛混紡'},
         {n:'深藍毛衣',c:'深藍',hex:'#27436e',img:8460720,s:'au wi',mat:'羊毛'},
         {n:'黑色T恤',c:'黑',hex:'#23262b',img:12303976,s:'sp su au',mat:'棉'},
         {n:'灰色T恤',c:'灰',hex:'#9aa1ab',img:3760610,s:'sp su',mat:'棉'},
         {n:'卡其T恤',c:'卡其',hex:'#b8a27e',img:17570081,s:'su',mat:'棉'},
         {n:'紅色T恤',c:'酒紅',hex:'#b23a3a',img:9461463,s:'sp su',mat:'棉'},
         {n:'黑色襯衫',c:'黑',hex:'#23262b',img:32222713,s:'sp su au',mat:'棉'},
         {n:'咖啡格紋襯衫',c:'咖啡',hex:'#6b4a35',img:9583920,s:'sp au',mat:'法蘭絨'},
         {n:'米白針織上衣',c:'米白',hex:'#ece1cf',img:26857746,s:'sp au wi',mat:'針織'},
         {n:'淺藍針織上衣',c:'淺藍',hex:'#a8c8e8',img:10509533,s:'sp au',mat:'針織'},
         {n:'黑色針織上衣',c:'黑',hex:'#23262b',img:8460449,s:'sp au wi',mat:'針織'},
         {n:'墨綠毛衣',c:'墨綠',hex:'#2e5e4e',img:30886736,s:'au wi',mat:'羊毛混紡'}],
    outer:[{n:'不穿外套',c:'',hex:'#888888',none:1,s:'sp su au wi',mat:''},
         {n:'駝色大衣',c:'駝色',hex:'#b98a5a',img:3205996,s:'au wi',mat:'羊毛混紡'},
         {n:'咖啡長大衣',c:'咖啡',hex:'#6b4a35',img:9895709,s:'au wi',mat:'羊毛'},
         {n:'淺藍牛仔外套',c:'牛仔藍',hex:'#7fa8c9',img:1804675,s:'sp su au',mat:'牛仔'},
         {n:'灰色西裝外套',c:'灰',hex:'#8a8d92',img:8250132,s:'sp su au wi',mat:'羊毛混紡'},
         {n:'卡其夾克',c:'卡其',hex:'#b8a27e',img:8114358,s:'sp su au',mat:'棉'},
         {n:'黑色夾克',c:'黑',hex:'#23262b',img:31720201,s:'sp au wi',mat:'皮革感'},
         {n:'墨綠長大衣',c:'墨綠',hex:'#2e5e4e',img:6434157,s:'au wi',mat:'羊毛'},
         {n:'駝色風衣',c:'駝色',hex:'#c08a4e',img:37846985,s:'sp au',mat:'棉'},
         {n:'咖啡夾克',c:'咖啡',hex:'#6b4a35',img:5604529,s:'sp au',mat:'麂皮感'},
         {n:'深藍長大衣',c:'深藍',hex:'#27436e',img:29715857,s:'wi',mat:'羊毛'},
         {n:'米白襯衫外搭',c:'米白',hex:'#efe6d8',img:17251267,s:'sp su',mat:'棉麻'},
         {n:'黑色西裝外套',c:'黑',hex:'#23262b',img:8460436,s:'sp su au wi',mat:'羊毛混紡'},
         {n:'灰色長大衣',c:'灰',hex:'#9aa1ab',img:12702233,s:'au wi',mat:'羊毛混紡'},
         {n:'米白大衣',c:'米白',hex:'#ece1cf',img:37347065,s:'au wi',mat:'羊毛'},
         {n:'黑色長大衣',c:'黑',hex:'#23262b',img:8460708,s:'wi',mat:'羊毛'},
         {n:'黑色牛仔外套',c:'黑',hex:'#23262b',img:7066825,s:'sp au',mat:'牛仔'},
         {n:'灰色牛仔外套',c:'灰',hex:'#9aa1ab',img:6181434,s:'sp au',mat:'牛仔'},
         {n:'白色襯衫外搭',c:'白',hex:'#f7f7f4',img:5747713,s:'sp su',mat:'棉'},
         {n:'淺藍襯衫外搭',c:'淺藍',hex:'#a8c8e8',img:35145461,s:'sp su',mat:'棉'},
         {n:'黑色襯衫外搭',c:'黑',hex:'#23262b',img:32222713,s:'su',mat:'棉'},
         {n:'酒紅圖案襯衫外搭',c:'酒紅',hex:'#7e2a3a',img:7593962,s:'su',mat:'嫘縈'}],
    bottom:[{n:'深藍牛仔褲',c:'深藍',hex:'#2e3d55',img:1598507,s:'sp su au wi',mat:'牛仔'},
         {n:'黑色西裝褲',c:'黑',hex:'#23262b',img:9583920,s:'sp su au wi',mat:'羊毛混紡'},
         {n:'卡其褲',c:'卡其',hex:'#c2a878',img:18185503,s:'sp su au',mat:'棉'},
         {n:'米色短褲',c:'米白',hex:'#e3d5bd',img:28079582,s:'sp su',mat:'棉麻'},
         {n:'白色短褲',c:'白',hex:'#f7f7f4',img:32222713,s:'su',mat:'棉'},
         {n:'酒紅短褲',c:'酒紅',hex:'#7e2a3a',img:3092557,s:'su',mat:'棉'},
         {n:'灰色西裝褲',c:'灰',hex:'#9aa1ab',img:28446973,s:'sp au wi',mat:'羊毛混紡'},
         {n:'米白長褲',c:'米白',hex:'#ece1cf',img:8460429,s:'sp su au',mat:'棉'},
         {n:'淺藍牛仔褲',c:'淺藍',hex:'#a8c8e8',img:12303976,s:'sp su',mat:'牛仔'},
         {n:'黑色長褲',c:'黑',hex:'#23262b',img:9583920,s:'au wi',mat:'棉'},
         {n:'牛仔藍牛仔褲',c:'牛仔藍',hex:'#4a6fa5',img:5747713,s:'sp su au',mat:'牛仔'},
         {n:'咖啡長褲',c:'咖啡',hex:'#6b4a35',img:17292984,s:'sp au wi',mat:'燈芯絨'},
         {n:'黑短褲',c:'黑',hex:'#23262b',img:17570081,s:'su',mat:'棉'},
         {n:'灰長褲',c:'灰',hex:'#9aa1ab',img:26857746,s:'sp au wi',mat:'棉'},
         {n:'深藍長褲',c:'深藍',hex:'#27436e',img:9775828,s:'au wi',mat:'棉'},
         {n:'黑色牛仔褲',c:'黑',hex:'#23262b',img:3760610,s:'au wi',mat:'牛仔'}],
    shoes:[{n:'白紅運動鞋',c:'白',hex:'#f5f5f2',img:9537431,s:'sp su au wi',mat:'網布'},
         {n:'藍色運動鞋',c:'牛仔藍',hex:'#2f6fd0',img:5726925,s:'sp su au',mat:'網布'},
         {n:'深棕皮鞋',c:'咖啡',hex:'#4b2e20',img:31844639,s:'sp au wi',mat:'皮革'},
         {n:'黑色靴子',c:'黑',hex:'#23262b',img:28435088,s:'au wi',mat:'皮革'},
         {n:'白色運動鞋',c:'白',hex:'#f7f7f4',img:22042267,s:'sp su au wi',mat:'皮革'},
         {n:'咖啡涼鞋',c:'咖啡',hex:'#6b4a35',img:35181260,s:'su',mat:'皮革'},
         {n:'黑色運動鞋',c:'黑',hex:'#23262b',img:7066825,s:'sp au wi',mat:'網布'},
         {n:'咖啡皮鞋',c:'咖啡',hex:'#6b4a35',img:8460720,s:'sp au wi',mat:'皮革'},
         {n:'米白運動鞋',c:'米白',hex:'#ece1cf',img:8114358,s:'sp su au',mat:'麂皮'},
         {n:'灰色運動鞋',c:'灰',hex:'#9aa1ab',img:20562307,s:'sp su au',mat:'網布'},
         {n:'卡其運動鞋',c:'卡其',hex:'#b8a27e',img:28144503,s:'sp su au wi',mat:'麂皮'},
         {n:'深藍運動鞋',c:'深藍',hex:'#27436e',img:5747713,s:'sp su au wi',mat:'網布'}],
    acc:[{n:'不加配件',c:'',hex:'#888888',none:1,s:'sp su au wi',mat:''},
         {n:'黑色後背包',c:'黑',hex:'#23262b',img:9874706,s:'sp su au wi',mat:'尼龍'},
         {n:'棕色帽子',c:'咖啡',hex:'#7b4b2a',img:2851070,s:'sp su au',mat:'棉'},
         {n:'銀色手錶',c:'灰',hex:'#c0c4cc',img:28222843,s:'sp su au wi',mat:'金屬'},
         {n:'紅色圍巾',c:'酒紅',hex:'#b03030',img:31862091,s:'au wi',mat:'羊毛'},
         {n:'卡其帽',c:'卡其',hex:'#b8a27e',img:8626755,s:'sp su',mat:'棉'},
         {n:'黑色斜背包',c:'黑',hex:'#23262b',img:32222713,s:'sp su au wi',mat:'尼龍'},
         {n:'咖啡圍巾',c:'咖啡',hex:'#6b4a35',img:34982832,s:'wi',mat:'羊毛'},
         {n:'白色帽子',c:'白',hex:'#f7f7f4',img:17570081,s:'su',mat:'棉'},
         {n:'咖啡斜背包',c:'咖啡',hex:'#6b4a35',img:32222723,s:'sp su au',mat:'皮革'},
         {n:'灰色包',c:'灰',hex:'#9aa1ab',img:4083790,s:'sp au wi',mat:'尼龍'},
         {n:'黑色帽子',c:'黑',hex:'#23262b',img:28435088,s:'au wi',mat:'羊毛混紡'},
         {n:'咖啡後背包',c:'咖啡',hex:'#6b4a35',img:9461463,s:'sp su au',mat:'尼龍'},
         {n:'圖案圍巾',c:'咖啡',hex:'#8a6a4a',img:34982832,s:'au wi',mat:'羊毛'}]},
 f:{
    top:[{n:'米白襯衫',c:'米白',hex:'#efe6d8',img:12836129,s:'sp su au',mat:'棉'},
         {n:'紅色針織上衣',c:'酒紅',hex:'#b23a3a',img:29563257,s:'sp au wi',mat:'針織'},
         {n:'粉紅針織上衣',c:'粉紅',hex:'#e7548c',img:9637850,s:'sp au',mat:'針織'},
         {n:'黑色短版上衣',c:'黑',hex:'#23262b',img:24362261,s:'sp su',mat:'棉'},
         {n:'白色T恤',c:'白',hex:'#f7f7f4',img:9480000,s:'sp su',mat:'棉'},
         {n:'淺藍針織上衣',c:'淺藍',hex:'#a8c8e8',img:25473737,s:'sp su',mat:'針織'},
         {n:'白色洋裝',c:'白',hex:'#f7f7f4',img:24850948,s:'sp su',mat:'雪紡'},
         {n:'米白針織上衣',c:'米白',hex:'#ece1cf',img:31667491,s:'sp au wi',mat:'針織'},
         {n:'黑色高領毛衣',c:'黑',hex:'#23262b',img:8360777,s:'au wi',mat:'羊毛'},
         {n:'黃色洋裝',c:'黃',hex:'#f2c94c',img:4614895,s:'su',mat:'雪紡'},
         {n:'粉紅T恤',c:'粉紅',hex:'#f2b8c6',img:14813704,s:'sp su',mat:'棉'},
         {n:'白色毛衣',c:'白',hex:'#f7f7f4',img:15209099,s:'au wi',mat:'羊毛混紡'},
         {n:'白襯衫',c:'白',hex:'#f7f7f4',img:12836128,s:'sp su au',mat:'棉'},
         {n:'黑針織上衣',c:'黑',hex:'#23262b',img:35182318,s:'sp au wi',mat:'針織'},
         {n:'駝色背心',c:'駝色',hex:'#c08a4e',img:15240414,s:'su',mat:'針織'},
         {n:'米白蕾絲上衣',c:'米白',hex:'#ece1cf',img:19135051,s:'sp su',mat:'蕾絲'},
         {n:'灰條紋T恤',c:'灰',hex:'#9aa1ab',img:16943679,s:'sp su',mat:'棉'},
         {n:'粉紅洋裝',c:'粉紅',hex:'#f2b8c6',img:36586215,s:'sp su',mat:'緞面'},
         {n:'酒紅針織上衣',c:'酒紅',hex:'#7e2a3a',img:5592368,s:'au wi',mat:'針織'},
         {n:'紅色毛衣',c:'酒紅',hex:'#b23a3a',img:7870603,s:'au wi',mat:'羊毛'},
         {n:'黑色毛衣',c:'黑',hex:'#23262b',img:20478046,s:'au wi',mat:'羊毛混紡'}],
    outer:[{n:'不穿外套',c:'',hex:'#888888',none:1,s:'sp su au wi',mat:''},
         {n:'米色風衣',c:'米白',hex:'#e6ddcb',img:7682077,s:'sp su au',mat:'棉'},
         {n:'墨綠風衣',c:'墨綠',hex:'#4f7052',img:29180811,s:'sp au wi',mat:'棉'},
         {n:'淺藍牛仔外套',c:'淺藍',hex:'#a8c8e8',img:19238451,s:'sp su au',mat:'牛仔'},
         {n:'黑色皮風衣',c:'黑',hex:'#23262b',img:8360771,s:'au wi',mat:'皮革'},
         {n:'黑色西裝外套',c:'黑',hex:'#23262b',img:19255683,s:'sp au wi',mat:'羊毛混紡'},
         {n:'卡其風衣',c:'卡其',hex:'#b8a27e',img:20074269,s:'sp su au',mat:'棉'},
         {n:'白色毛毛外套',c:'白',hex:'#f7f7f4',img:34578241,s:'wi',mat:'人造毛皮'},
         {n:'咖啡風衣',c:'咖啡',hex:'#6b4a35',img:15209099,s:'au wi',mat:'棉'},
         {n:'黑色夾克',c:'黑',hex:'#23262b',img:31107388,s:'sp au',mat:'皮革感'},
         {n:'白色襯衫外搭',c:'白',hex:'#f7f7f4',img:27593345,s:'sp su',mat:'棉'},
         {n:'藍條紋襯衫外搭',c:'淺藍',hex:'#a8c8e8',img:36416950,s:'sp su',mat:'棉'},
         {n:'米白披肩',c:'米白',hex:'#ece1cf',img:5592368,s:'sp su au',mat:'針織'},
         {n:'牛仔藍牛仔外套',c:'牛仔藍',hex:'#4a6fa5',img:2967324,s:'sp au',mat:'牛仔'},
         {n:'墨綠西裝外套',c:'墨綠',hex:'#2e5e4e',img:17894668,s:'sp au wi',mat:'羊毛混紡'},
         {n:'米白大衣',c:'米白',hex:'#ece1cf',img:20478046,s:'au wi',mat:'羊毛'},
         {n:'黑色長大衣',c:'黑',hex:'#23262b',img:8360771,s:'wi',mat:'羊毛'},
         {n:'粉紅針織外搭',c:'粉紅',hex:'#f2b8c6',img:8456538,s:'sp su',mat:'針織'},
         {n:'白色針織外搭',c:'白',hex:'#f7f7f4',img:6316074,s:'sp su',mat:'針織'}],
    bottom:[{n:'藍色牛仔褲',c:'牛仔藍',hex:'#3a5f8a',img:6769365,s:'sp su au wi',mat:'牛仔'},
         {n:'黑色長裙',c:'黑',hex:'#23262b',img:14436102,s:'sp su au wi',mat:'雪紡'},
         {n:'米色寬褲',c:'米白',hex:'#e8dcc8',img:27081006,s:'sp su au',mat:'棉麻'},
         {n:'粉格紋百褶裙',c:'粉紅',hex:'#e8b8c8',img:18210697,s:'sp su',mat:'聚酯'},
         {n:'白色長裙',c:'白',hex:'#f7f7f4',img:5592368,s:'sp su',mat:'棉'},
         {n:'牛仔短褲',c:'牛仔藍',hex:'#4a6fa5',img:32502780,s:'su',mat:'牛仔'},
         {n:'黑色百褶裙',c:'黑',hex:'#23262b',img:6316074,s:'sp au wi',mat:'聚酯'},
         {n:'白色寬褲',c:'白',hex:'#f7f7f4',img:9480000,s:'sp su',mat:'棉麻'},
         {n:'粉紅寬褲',c:'粉紅',hex:'#f2b8c6',img:6145313,s:'sp su',mat:'棉'},
         {n:'黑色短裙',c:'黑',hex:'#23262b',img:20074269,s:'sp su au',mat:'棉'},
         {n:'卡其寬褲',c:'卡其',hex:'#b8a27e',img:7682078,s:'au wi',mat:'棉'},
         {n:'淺藍牛仔褲',c:'淺藍',hex:'#a8c8e8',img:12836128,s:'sp su',mat:'牛仔'},
         {n:'黑寬褲',c:'黑',hex:'#23262b',img:36425423,s:'sp au wi',mat:'西裝料'},
         {n:'墨綠長裙',c:'墨綠',hex:'#2e5e4e',img:25473737,s:'sp su au',mat:'雪紡'},
         {n:'紅長裙',c:'酒紅',hex:'#b23a3a',img:19135051,s:'sp su au',mat:'雪紡'},
         {n:'灰短裙',c:'灰',hex:'#9aa1ab',img:39168697,s:'sp su au',mat:'西裝料'},
         {n:'灰長褲',c:'灰',hex:'#9aa1ab',img:7682077,s:'au wi',mat:'西裝料'},
         {n:'深藍牛仔長裙',c:'深藍',hex:'#27436e',img:16243971,s:'au wi',mat:'牛仔'},
         {n:'黑長褲',c:'黑',hex:'#23262b',img:29180811,s:'au wi',mat:'棉'}],
    shoes:[{n:'米白高跟涼鞋',c:'米白',hex:'#ece1cf',img:28861498,s:'sp su',mat:'皮革'},
         {n:'紅色高跟鞋',c:'酒紅',hex:'#b02a30',img:3682290,s:'sp su au',mat:'漆皮'},
         {n:'白色運動鞋',c:'白',hex:'#f7f7f4',img:12836128,s:'sp su au wi',mat:'皮革'},
         {n:'粉色運動鞋',c:'粉紅',hex:'#e58bb1',img:8491718,s:'sp su',mat:'網布'},
         {n:'白色涼鞋',c:'白',hex:'#f7f7f4',img:15240414,s:'su',mat:'皮革'},
         {n:'黑色靴子',c:'黑',hex:'#23262b',img:6316074,s:'au wi',mat:'皮革'},
         {n:'米白高跟鞋',c:'米白',hex:'#ece1cf',img:17894633,s:'sp au',mat:'皮革'},
         {n:'黑色運動鞋',c:'黑',hex:'#23262b',img:19238448,s:'sp au wi',mat:'網布'},
         {n:'黑色高跟鞋',c:'黑',hex:'#23262b',img:39168697,s:'sp au wi',mat:'皮革'},
         {n:'駝色高跟鞋',c:'駝色',hex:'#c08a4e',img:10341414,s:'sp au',mat:'麂皮'},
         {n:'咖啡高跟鞋',c:'咖啡',hex:'#6b4a35',img:28002814,s:'sp au wi',mat:'皮革'},
         {n:'灰色運動鞋',c:'灰',hex:'#9aa1ab',img:31667491,s:'sp su au',mat:'網布'},
         {n:'酒紅高跟鞋',c:'酒紅',hex:'#7e2a3a',img:18883320,s:'sp au wi',mat:'緞面'},
         {n:'黑色高跟涼鞋',c:'黑',hex:'#23262b',img:10104015,s:'sp su',mat:'皮革'},
         {n:'駝色涼鞋',c:'駝色',hex:'#c08a4e',img:19135051,s:'su',mat:'皮革'},
         {n:'黑色皮鞋',c:'黑',hex:'#23262b',img:7682071,s:'au wi',mat:'皮革'},
         {n:'咖啡靴子',c:'咖啡',hex:'#6b4a35',img:32502780,s:'au wi',mat:'麂皮'}],
    acc:[{n:'不加配件',c:'',hex:'#888888',none:1,s:'sp su au wi',mat:''},
         {n:'米色肩背包',c:'米白',hex:'#e9e2d4',img:8396731,s:'sp su au wi',mat:'皮革'},
         {n:'金色耳環',c:'黃',hex:'#c9a227',img:3266700,s:'sp su au wi',mat:'金屬'},
         {n:'棕色帽子',c:'咖啡',hex:'#5a3d2a',img:7895530,s:'sp su au',mat:'棉'},
         {n:'咖啡圍巾',c:'咖啡',hex:'#6b4a35',img:15209099,s:'au wi',mat:'羊毛'},
         {n:'卡其草帽',c:'卡其',hex:'#d9c08a',img:5511506,s:'sp su',mat:'草編'},
         {n:'黑色帽子',c:'黑',hex:'#23262b',img:14813704,s:'sp su au wi',mat:'棉'},
         {n:'橘色包',c:'橘',hex:'#ef8354',img:8456538,s:'sp su au wi',mat:'皮革'},
         {n:'黑色包',c:'黑',hex:'#23262b',img:20074269,s:'sp au wi',mat:'皮革'},
         {n:'駝色帽子',c:'駝色',hex:'#c08a4e',img:6145313,s:'sp su wi',mat:'棉'},
         {n:'灰色包',c:'灰',hex:'#9aa1ab',img:25473737,s:'sp au wi',mat:'皮革'},
         {n:'白色包',c:'白',hex:'#f7f7f4',img:35182180,s:'sp su au',mat:'皮革'}]}};
var FS_SEASONS={
 spring:{key:'sp',label:'春季',months:'3–5月',trend:['粉紅','淺藍','米白']},
 summer:{key:'su',label:'夏季',months:'6–8月',trend:['白','淺藍','黃']},
 autumn:{key:'au',label:'秋季',months:'9–11月',trend:['咖啡','駝色','墨綠']},
 winter:{key:'wi',label:'冬季',months:'12–2月',trend:['酒紅','咖啡','黑']}};
function fsSeasonKey(d){
  if(FS.seasonForce&&FS_SEASONS[FS.seasonForce])return FS.seasonForce;
  var m=(d||new Date()).getMonth()+1;
  return m>=3&&m<=5?'spring':(m>=6&&m<=8?'summer':(m>=9&&m<=11?'autumn':'winter'));
}
function fsSeason(){return FS_SEASONS[fsSeasonKey()];}
function fsSeasonItems(gender,part){
  var k=fsSeason().key,out=[];
  FS_ITEMS[gender][part].forEach(function(it,i){
    if(it.none||(it.s&&it.s.split(' ').indexOf(k)>=0))out.push({it:it,i:i});
  });
  return out;
}
function fsEnsureSeasonSel(gender){
  var sel=FS.sel[gender];if(!sel)return;
  FS_PARTS.forEach(function(p){
    var part=p[0],it=FS_ITEMS[gender][part][sel[part]];
    if(it&&!it.none&&!(it.s&&it.s.split(' ').indexOf(fsSeason().key)>=0)){
      var opts=fsSeasonItems(gender,part).filter(function(o){return !o.it.none;});
      if(opts.length)sel[part]=opts[0].i;
      if(sel.col)delete sel.col[part];
    }
  });
}
/* 換色色票：選款式後可換顏色，示意圖/評分/真人比對用所選色，照片色不同會標示 */
var FS_SWATCH={
 cloth:[['黑','#23262b'],['白','#f7f7f4'],['米白','#ece1cf'],['灰','#9aa1ab'],['咖啡','#6b4a35'],
  ['駝色','#c08a4e'],['卡其','#b8a27e'],['酒紅','#7e2a3a'],['粉紅','#f2b8c6'],['橘','#ef8354'],
  ['黃','#f2c94c'],['淺藍','#a8c8e8'],['牛仔藍','#4a6fa5'],['深藍','#27436e'],['墨綠','#2e5e4e']],
 shoes:[['黑','#23262b'],['白','#f7f7f4'],['米白','#ece1cf'],['灰','#9aa1ab'],['咖啡','#6b4a35'],
  ['卡其','#b8a27e'],['酒紅','#7e2a3a'],['粉紅','#f2b8c6'],['橘','#ef8354'],['淺藍','#a8c8e8'],
  ['深藍','#27436e'],['墨綠','#2e5e4e']],
 acc:[['黑','#23262b'],['白','#f7f7f4'],['米白','#ece1cf'],['灰','#9aa1ab'],['咖啡','#6b4a35'],
  ['駝色','#c08a4e'],['酒紅','#7e2a3a'],['粉紅','#f2b8c6'],['黃','#c9a227'],['淺藍','#a8c8e8'],
  ['深藍','#27436e'],['墨綠','#2e5e4e']]};
function fsSwatchesFor(part){
  return FS_SWATCH[part==='shoes'?'shoes':(part==='acc'?'acc':'cloth')];
}
function fsColorHex(name){
  var all=FS_SWATCH.cloth.concat(FS_SWATCH.shoes,FS_SWATCH.acc);
  for(var i=0;i<all.length;i++)if(all[i][0]===name)return all[i][1];
  for(var j=0;j<FS_COLORS.length;j++)if(FS_COLORS[j].n===name)return FS_COLORS[j].hex;
  return null;
}
var FS_PARTS=[['top','上衣'],['outer','外套'],['bottom','下身'],['shoes','鞋子'],['acc','配件']];
function fsDefault(){return {top:0,outer:0,bottom:0,shoes:0,acc:0};}
var FS={gender:'m',sel:{m:null,f:null},favs:[],temp:null,rain:null,wxSrc:'season',avoidImg:null,lastMatch:null,seasonForce:null};
function fsDoy(d){d=d||new Date();var start=new Date(d.getFullYear(),0,0);
  return Math.floor((d-start)/86400000);}
function fsDateLabel(){var d=new Date();return (d.getMonth()+1)+'/'+d.getDate();}
function fsPalette(){return FS_PALETTES[fsDoy()%FS_PALETTES.length];}
function fsValidSel(g,sel){
  if(!sel||typeof sel!=='object')return false;
  return FS_PARTS.every(function(p){
    return Number.isInteger(sel[p[0]])&&sel[p[0]]>=0&&sel[p[0]]<FS_ITEMS[g][p[0]].length;});
}
function fsLoad(){
  try{var raw=localStorage.getItem('life-fashion-v3');
    if(!raw){var oldS=JSON.parse(localStorage.getItem('life-fashion-v2')||'null');
      if(oldS){['m','f'].forEach(function(g){if(oldS.sel&&oldS.sel[g]){oldS.sel[g].outer+=1;oldS.sel[g].acc+=1;}});
        (oldS.favs||[]).forEach(function(f){if(f.sel){f.sel.outer+=1;f.sel.acc+=1;}});
        raw=JSON.stringify(oldS);}}
    var s=JSON.parse(raw||'{}');
    if(s.gender)FS.gender=s.gender;
    if(s.sel)FS.sel=s.sel;
    if(s.favs)FS.favs=s.favs.filter(function(f){return fsValidSel(f.gender,f.sel);});
  }catch(e){}
  if(!fsValidSel('m',FS.sel.m))FS.sel.m=fsDefault();
  if(!fsValidSel('f',FS.sel.f))FS.sel.f=fsDefault();
  fsEnsureSeasonSel('m');fsEnsureSeasonSel('f');
}
function fsSave(){
  try{localStorage.setItem('life-fashion-v3',JSON.stringify(
    {gender:FS.gender,sel:FS.sel,favs:FS.favs}));}catch(e){}
}
function fsEsc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;');}
function fsItem(gender,part,sel){
  var it=FS_ITEMS[gender][part][sel[part]];
  var col=sel&&sel.col?sel.col[part]:null;
  if(it&&!it.none&&col&&col!==it.c&&fsColorHex(col)){
    var copy={};for(var k in it)copy[k]=it[k];
    copy.c=col;copy.hex=fsColorHex(col);copy.photoC=it.c;
    return copy;
  }
  return it;
}
function fsHsl(hex){
  var r=parseInt(hex.slice(1,3),16)/255,g=parseInt(hex.slice(3,5),16)/255,b=parseInt(hex.slice(5,7),16)/255;
  var mx=Math.max(r,g,b),mn=Math.min(r,g,b),l=(mx+mn)/2,h=0,s=0;
  if(mx!==mn){var d=mx-mn;s=l>0.5?d/(2-mx-mn):d/(mx+mn);
    if(mx===r)h=((g-b)/d+(g<b?6:0));else if(mx===g)h=(b-r)/d+2;else h=(r-g)/d+4;h*=60;}
  return {h:h,s:s,l:l};
}
function fsIsNeutral(hex){
  var hsl=fsHsl(hex);return hsl.s<0.18||hsl.l>0.9||hsl.l<0.16||(hsl.l>0.78&&hsl.s<0.45);
}
function fsScore(gender,sel){
  var cols=FS_PARTS.map(function(p){return fsItem(gender,p[0],sel);}).filter(function(it){return !it.none;}).map(function(it){return it.hex;});
  var neu=cols.filter(fsIsNeutral).length;
  var sat=cols.filter(function(c){return !fsIsNeutral(c);});
  var score=78,tips=[];
  if(neu>=2){score+=8;tips.push('中性色打底，整體穩重好搭');}
  if(sat.length===1){score+=8;tips.push('只有一個跳色重點，視線集中');}
  if(sat.length>=3){score-=10;tips.push('彩色單品偏多，建議留一個主角就好');}
  if(sat.length===0){score+=2;tips.push('全中性色很安全，加一個點綴色會更亮眼');}
  var uniq={};cols.forEach(function(c){uniq[c]=1;});
  if(Object.keys(uniq).length<=3){score+=4;tips.push('顏色種類少，看起來乾淨俐落');}
  var ls=cols.map(function(c){return fsHsl(c).l;});
  if(Math.max.apply(null,ls)-Math.min.apply(null,ls)>0.55){score+=4;tips.push('明暗對比夠，層次分明');}
  if(Math.max.apply(null,ls)<0.35){score-=5;tips.push('整體偏暗，鞋子或上衣換淺色提亮');}
  score=Math.max(55,Math.min(98,score));
  return {score:score,tips:tips.slice(0,3)};
}
function fsBand(){
  var t=FS.temp;
  if(t==null)return 'mild';
  if(t>26)return 'warm';if(t>=18)return 'mild';return 'cold';
}
function fsPickVariant(vars,seed){
  return vars[((seed%vars.length)+vars.length)%vars.length];
}
function fsLooks(gender){
 var band=fsBand(),rain=(FS.rain!=null&&FS.rain>=50);var pool=FS_LOOKS[gender].filter(function(x){return x.band===band;});
 if(!pool.length)pool=FS_LOOKS[gender];
 var occs=['日常休閒','上班通勤','約會／外出'],seed=fsDoy(),out=[];
 occs.forEach(function(occ,i){
  var vars=pool.filter(function(x){return x.occ===occ;});
  if(!vars.length)vars=pool;
  var v=vars[(seed+i)%vars.length];
  out.push({occ:occ,img:v.img,items:v.items,why:v.why,tags:v.tags});
 });
 if(rain){var rp=FS_LOOKS[gender].filter(function(x){return x.band==='rain';});
  if(rp.length){var rv=rp[seed%rp.length];out[0]={occ:'日常休閒',img:rv.img,items:rv.items,why:rv.why,tags:rv.tags,rain:true};}}
 return out;
}
function fsItemsText(gender,sel){
  return FS_PARTS.map(function(p){
    var it=fsItem(gender,p[0],sel);
    return it.n+(it.photoC?'（'+it.c+'）':'');
  }).join('＋');
}
function fsSwatches(colors,names,clickable){
  return '<div class="fs-swatches">'+colors.map(function(c,i){
    var label=['主色','輔色','點綴色'][i]||'顏色';
    var inner='<span class="chip" style="background:'+c+'"></span>'
      +'<span class="meta">'+label+' · '+fsEsc(names[i])+'<br><span class="hex">'+c+'</span></span>';
    return clickable
      ?'<button type="button" class="fs-sw" onclick="fsCopy(\\''+c+'\\',\\''+names[i]+'\\')" title="點色票複製色碼">'+inner+'</button>'
      :'<div class="fs-sw">'+inner+'</div>';
  }).join('')+'</div>';
}
function fsCopy(hex,name){
  function done(){var t=document.getElementById('fs-toast');
    if(t)t.textContent='已複製 '+(name?name+' ':'')+hex+'，可貼到購物搜尋或筆記找同色單品';}
  if(navigator.clipboard&&navigator.clipboard.writeText){
    navigator.clipboard.writeText(hex).then(done).catch(function(){fsCopyFallback(hex);done();});
  }else{fsCopyFallback(hex);done();}
}
function fsCopyFallback(hex){
  var ta=document.createElement('textarea');ta.value=hex;document.body.appendChild(ta);
  ta.select();try{document.execCommand('copy');}catch(e){}document.body.removeChild(ta);
}
function fsGender(g){FS.gender=g;FS.avoidImg=null;fsSave();fsRenderAll();}
function fsPick(part,idx){if(FS.sel[FS.gender][part]===idx)return;FS.avoidImg=FS.lastMatch?FS.lastMatch.model.img:null;FS.sel[FS.gender][part]=idx;fsSave();fsRenderMixer();}
function fsPickColor(part,name){
  var sel=FS.sel[FS.gender];
  if(!sel.col)sel.col={};
  if(sel.col[part]===name)return;
  FS.avoidImg=FS.lastMatch?FS.lastMatch.model.img:null;
  sel.col[part]=name;fsSave();fsRenderMixer();
}
function fsRenderLooks(){
  var box=document.getElementById('fs-looks');if(!box)return;
  var title=document.getElementById('fs-looks-title');
  if(title)title.textContent='今日穿搭 · '+fsDateLabel()+'，每天換一套';
  box.innerHTML=fsLooks(FS.gender).map(function(l){
    return '<div class="card"><div class="label">'+l.occ+'</div>'
      +fsImg(l.img,700,l.items,'fs-look-photo')
      +'<div class="fs-items">'+fsEsc(l.items)+'</div>'
      +'<div class="note">'+fsEsc(l.why)+'</div></div>';
  }).join('');
  var note=document.getElementById('fs-wx-note');
  if(note){
    var base=FS.wxSrc==='live'
      ?'依所在地區即時天氣（'+Math.round(FS.temp)+'°C、降雨機率 '+(FS.rain==null?'—':FS.rain+'%')+'）選照片厚薄，雨天日常改深色款。'
      :(FS.wxSrc==='server'
        ?'依每日重建天氣（'+Math.round(FS.temp)+'°C、降雨機率 '+(FS.rain==null?'—':FS.rain+'%')+'）選照片厚薄；允許定位後改所在地區即時值。'
        :'天氣資料暫缺，先依季節預設選照片；允許定位後自動改依即時天氣。');
    note.textContent=base;
  }
}
function fsPaletteLooks(p){
  var scored=fsModels(FS.gender).map(function(m){
    var score=0,roles=[],usedPart={};
    p.names.forEach(function(n,ri){
      var hit=null;
      FS_PARTS.forEach(function(pp){var t=m.tags&&m.tags[pp[0]];
        if(t&&t[1]===n&&!hit&&!usedPart[pp[0]])hit=[pp[0],pp[1]+t[0]];});
      if(hit){usedPart[hit[0]]=1;score+=3-ri*0.4;roles.push(['主色','輔色','點綴色'][ri]+'用在'+hit[1]);}
      else{
        var fam=null;
        FS_PARTS.forEach(function(pp){var t=m.tags&&m.tags[pp[0]];
          if(t&&FS_FAMILY[t[1]]&&FS_FAMILY[t[1]]===FS_FAMILY[n]&&!fam&&!usedPart[pp[0]])fam=[pp[0],pp[1]+t[0]+'（'+t[1]+'近似）'];});
        if(fam){usedPart[fam[0]]=1;score+=1.2;roles.push(['主色','輔色','點綴色'][ri]+'以'+fam[1]);}
      }
    });
    return {model:m,score:score,roles:roles};
  }).sort(function(a,b){return b.score-a.score;});
  var top=scored.slice(0,9),out=[],seed=fsDoy();
  for(var i=0;i<3&&top.length;i++){
    var idx=(seed+i*3)%top.length;
    out.push(top.splice(idx,1)[0]);
  }
  return out;
}
function fsRenderPalette(){
  var p=fsPalette(),looks=fsPaletteLooks(p);
  var name=document.getElementById('fs-pal-name');
  if(name)name.textContent=p.name+' · '+fsDateLabel();
  var desc=document.getElementById('fs-pal-desc');
  if(desc)desc.textContent=p.desc||'';
  var box=document.getElementById('fs-pal');
  if(box)box.innerHTML=fsSwatches(p.colors,p.names,true);
  var lb=document.getElementById('fs-pal-looks');
  if(lb)lb.innerHTML=looks.map(function(x,i){
    return '<div class="card"><div class="label">'+['日常配法','通勤配法','約會配法'][i]+'</div>'
      +fsImg(x.model.img,700,x.model.items,'fs-look-photo')
      +'<div class="fs-items">'+fsEsc(x.model.items)+'</div>'
      +'<div class="note">'+fsEsc(x.roles.length?x.roles.join('、'):'以這組配色的色調為主')+'</div></div>';
  }).join('');
  var ov=document.getElementById('fs-ov-sw');
  if(ov)ov.innerHTML=p.colors.map(function(c){return '<i style="background:'+c+'"></i>';}).join('');
  var ovp=document.getElementById('fs-ov-photo');
  if(ovp&&looks.length)ovp.innerHTML=fsImg(looks[0].model.img,500,p.name+'配色穿搭','fs-ov-photo');
  var ovn=document.getElementById('fs-ov-name');
  if(ovn)ovn.textContent=p.name+' · '+p.names.join('／')+' · '+fsDateLabel();
}
/* 模特兒穿搭照片庫：由今日穿搭各變體組成，亞洲模特兒，逐張有五部位款式/顏色標籤 */
function fsModels(gender){return FS_LOOKS[gender];}
var FS_FAMILY={'白':'中性','黑':'中性','灰':'中性','米白':'中性','卡其':'中性','駝色':'中性','咖啡':'中性',
 '深藍':'藍','牛仔藍':'藍','淺藍':'藍','墨綠':'綠','綠':'綠',
 '酒紅':'暖','紅':'暖','粉紅':'暖','橘':'暖','黃':'暖','紫':'紫'};
var FS_WEIGHT={top:30,bottom:25,outer:20,shoes:15,acc:10};
function fsStyleOf(item){
  if(item.n.indexOf('卡其褲')>=0)return '長褲';
  if(item.n.indexOf('短版上衣')>=0)return '背心';
  if(item.n.indexOf('皮風衣')>=0)return '皮風衣';
  if(item.n.indexOf('草帽')>=0)return '草帽';
  if(item.n.indexOf('短袖')>=0&&item.n.indexOf('襯衫')>=0)return '短袖襯衫';
  var keys=['西裝外套','牛仔外套','風衣','大衣','皮衣','夾克','針織','毛衣','襯衫','Polo','T恤','洋裝',
    '牛仔褲','西裝褲','寬褲','長褲','短褲','長裙','百褶裙','短裙','運動鞋','高跟','涼鞋','皮鞋','樂福鞋','長靴','靴','後背包','肩背包','包','帽','圍巾','手錶','耳環','雨傘'];
  for(var i=0;i<keys.length;i++)if(item.n.indexOf(keys[i])>=0)return keys[i];
  return '';
}
function fsPartScore(it,tag,part){
  var SYN=[['紅','酒紅','粉紅'],['白','米白'],['牛仔藍','淺藍','深藍'],['咖啡','駝色','卡其','米白'],['綠','墨綠'],['粉紅','紅']];
  function syn(a,b){return a===b||SYN.some(function(g){return g.indexOf(a)>=0&&g.indexOf(b)>=0;});}
  if(it.none)return tag?0.35:1;
  if(!tag)return part==='shoes'?0.08:0.12;
  var style=fsStyleOf(it),mStyle=tag[0],mColor=tag[1];
  var SSYN=[['風衣','大衣','皮風衣'],['背心','短版上衣','T恤'],['針織','針織衫','毛衣'],['長褲','卡其褲'],['包','肩背包','後背包'],['靴','長靴'],['短袖襯衫','襯衫'],['皮衣','夾克'],['草帽','帽']];
  var styleOk=style&&mStyle&&((mStyle.indexOf(style)>=0||style.indexOf(mStyle)>=0)
    ||SSYN.some(function(g){return g.indexOf(style)>=0&&g.indexOf(mStyle)>=0;}));
  if(mColor===it.c&&styleOk)return 1;
  if(syn(mColor,it.c)&&styleOk)return 0.9;
  if(mColor===it.c)return 0.65;
  if(syn(mColor,it.c))return 0.55;
  if(styleOk)return 0.4;
  if(FS_FAMILY[mColor]&&FS_FAMILY[mColor]===FS_FAMILY[it.c])return 0.3;
  return 0.1;
}
function fsModelMatch(gender,sel){
  var best=null;
  fsModels(gender).forEach(function(m){
    var score=0,matched=[],approx=[];
    FS_PARTS.forEach(function(pp){
      var part=pp[0],w=FS_WEIGHT[part],it=fsItem(gender,part,sel),tag=m.tags?m.tags[part]:null;
      var ps=fsPartScore(it,tag,part);
      score+=w*ps;
      if(ps>=0.85)matched.push(pp[1]+' '+it.n);
      else if(it.none)approx.push(pp[1]+' 照片有穿'+(tag?tag[1]+tag[0]:''));
      else if(!tag)approx.push(pp[1]+' 照片看不到（你選'+it.n+'）');
      else approx.push(pp[1]+' 照片是'+tag[1]+tag[0]+'（你選'+it.n+'）');
    });
    var close=Math.round(score);
    var pick=close+matched.length*2;
    if(FS.avoidImg&&m.img===FS.avoidImg)pick-=12;
    if(!best||pick>best.pick)best={model:m,close:close,pick:pick,matched:matched,approx:approx};
  });
  return best;
}
function fsAdoptModel(){
  var match=FS.lastMatch;if(!match)return;
  var sel={};
  FS_PARTS.forEach(function(pp){
    var part=pp[0],tag=match.model.tags?match.model.tags[part]:null,bestI=0,bestS=-1;
    fsSeasonItems(FS.gender,part).forEach(function(o){
      var sc=fsPartScore(o.it,tag,part);
      if(sc>bestS){bestS=sc;bestI=o.i;}
    });
    sel[part]=bestI;
  });
  FS.sel[FS.gender]=sel;FS.avoidImg=null;fsSave();fsRenderMixer();
  var t=document.getElementById('fs-toast');
  if(t)t.textContent='已換成模特兒這套的單品，可再微調';
}
/* 示意圖模特兒：亞洲臉孔插畫，五部位即時換成所選單品款式與顏色 */
function fsShade(hex,f){
  var r=parseInt(hex.slice(1,3),16),g=parseInt(hex.slice(3,5),16),b=parseInt(hex.slice(5,7),16);
  function c(v){return Math.max(0,Math.min(255,Math.round(v*f)));}
  return 'rgb('+c(r)+','+c(g)+','+c(b)+')';
}
function fsIllustration(gender,sel){
  var F=gender==='f';
  var top=fsItem(gender,'top',sel),outer=fsItem(gender,'outer',sel),
      bottom=fsItem(gender,'bottom',sel),shoes=fsItem(gender,'shoes',sel),acc=fsItem(gender,'acc',sel);
  var skin='#f3cda6',skinD='#dfae83',hair=F?'#3a2a22':'#2b211c';
  var sh=F?52:64, wa=F?30:38; /* 肩半寬 / 腰半寬 */
  var cx=160,shY=142,waY=268,hipY=302,ankY=522;
  var topStyle=fsStyleOf(top),outStyle=outer.none?'':fsStyleOf(outer),
      botStyle=fsStyleOf(bottom),shoeStyle=fsStyleOf(shoes),accStyle=acc.none?'':fsStyleOf(acc);
  var longSleeve=['襯衫','針織','毛衣'].indexOf(topStyle)>=0;
  var sleeveCol=outStyle?outer.hex:(longSleeve?top.hex:skin);
  var s='';
  s+='<svg viewBox="0 0 320 600" role="img" aria-label="示意圖模特兒" xmlns="http://www.w3.org/2000/svg">';
  s+='<defs><linearGradient id="fsbg" x1="0" y1="0" x2="0" y2="1">'
    +'<stop offset="0" stop-color="#f6ead9"/><stop offset="1" stop-color="#e8d9c4"/></linearGradient>'
    +'<pattern id="fsplaid" width="18" height="18" patternUnits="userSpaceOnUse">'
    +'<rect width="18" height="18" fill="'+bottom.hex+'"/>'
    +'<path d="M0 4H18M0 13H18M4 0V18M13 0V18" stroke="rgba(255,255,255,.75)" stroke-width="3"/>'
    +'<path d="M0 8H18M8 0V18" stroke="rgba(180,60,90,.45)" stroke-width="1.6"/></pattern></defs>';
  s+='<rect width="320" height="600" fill="url(#fsbg)"/>';
  s+='<path d="M52 600 V210 Q52 60 160 60 Q268 60 268 210 V600 Z" fill="rgba(255,255,255,.45)"/>';
  s+='<ellipse cx="160" cy="562" rx="96" ry="16" fill="rgba(90,60,30,.18)"/>';
  /* 後髮（女）：整片流線長髮，波浪髮尾收尖 */
  if(F)s+='<path d="M160 22 C118 22 104 58 106 104 C107 140 100 176 108 214 C112 236 104 252 116 262 C124 268 132 258 134 240 C136 214 132 190 134 160 L186 160 C188 190 184 214 186 240 C188 258 196 268 204 262 C216 252 208 236 212 214 C220 176 213 140 214 104 C216 58 202 22 160 22 Z" fill="'+hair+'"/>'
        +'<path d="M122 60 C114 110 118 170 124 226" stroke="rgba(255,220,190,.28)" stroke-width="5" fill="none" stroke-linecap="round"/>'
        +'<path d="M198 60 C206 110 202 170 196 226" stroke="rgba(255,220,190,.22)" stroke-width="5" fill="none" stroke-linecap="round"/>';
  /* 腿（皮膚底，褲/裙覆蓋） */
  var legW=F?17:20;
  [-1,1].forEach(function(d){
    var lx=cx+d*(F?26:30);
    s+='<path d="M'+(lx-legW)+' '+hipY+' L'+(lx-legW+3)+' '+ankY+' Q'+lx+' '+(ankY+8)+' '+(lx+legW-3)+' '+ankY
      +' L'+(lx+legW)+' '+hipY+' Z" fill="'+skin+'"/>';
  });
  /* 下身 */
  var botFill=bottom.n.indexOf('格紋')>=0?'url(#fsplaid)':bottom.hex,botD=fsShade(bottom.hex,0.78);
  if(botStyle==='百褶裙'||botStyle==='短裙'||botStyle==='長裙'){
    var hemY=botStyle==='長裙'?498:(botStyle==='百褶裙'?424:392);
    var flare=botStyle==='長裙'?74:66;
    s+='<path d="M'+(cx-wa-4)+' '+waY+' L'+(cx-flare)+' '+hemY+' Q'+cx+' '+(hemY+14)+' '+(cx+flare)+' '+hemY
      +' L'+(cx+wa+4)+' '+waY+' Q'+cx+' '+(waY+12)+' '+(cx-wa-4)+' '+waY+' Z" fill="'+botFill+'" stroke="'+botD+'" stroke-width="2"/>';
    if(botStyle==='百褶裙'){
      for(var i=-3;i<=3;i++){
        s+='<path d="M'+(cx+i*9)+' '+(waY+8)+' L'+(cx+i*19)+' '+(hemY-2)+'" stroke="'+botD+'" stroke-width="2" fill="none" opacity=".65"/>';
      }
    }else{
      s+='<path d="M'+(cx-30)+' '+(waY+16)+' Q'+(cx-44)+' '+((waY+hemY)/2)+' '+(cx-38)+' '+(hemY-6)+'" stroke="'+botD+'" stroke-width="2" fill="none" opacity=".5"/>'
        +'<path d="M'+(cx+30)+' '+(waY+16)+' Q'+(cx+44)+' '+((waY+hemY)/2)+' '+(cx+38)+' '+(hemY-6)+'" stroke="'+botD+'" stroke-width="2" fill="none" opacity=".5"/>';
    }
    s+='<rect x="'+(cx-wa-5)+'" y="'+(waY-6)+'" width="'+(2*wa+10)+'" height="13" rx="4" fill="'+botD+'"/>';
  }else{
    var wide=botStyle==='寬褲',shorts=botStyle==='短褲';
    var legBot=shorts?396:ankY+2,pw=wide?30:(F?21:24);
    [-1,1].forEach(function(d){
      var lx=cx+d*(F?26:30);
      s+='<path d="M'+(lx-pw)+' '+(waY-4)+' L'+(lx-pw+(wide?4:2))+' '+legBot+' L'+(lx+pw-(wide?4:2))+' '+legBot
        +' L'+(lx+pw)+' '+(waY-4)+' Z" fill="'+botFill+'" stroke="'+botD+'" stroke-width="2"/>';
      if(botStyle==='牛仔褲')
        s+='<path d="M'+(lx-pw+5)+' '+(waY+16)+' Q'+lx+' '+(waY+30)+' '+(lx+pw-5)+' '+(waY+16)+'" stroke="rgba(255,255,255,.55)" stroke-width="1.8" fill="none" stroke-dasharray="4 3"/>';
      if(botStyle==='西裝褲'||botStyle==='長褲')
        s+='<path d="M'+lx+' '+(waY+22)+' L'+lx+' '+(legBot-8)+'" stroke="'+botD+'" stroke-width="1.8" opacity=".6"/>';
    });
    s+='<path d="M'+(cx-wa-6)+' '+(waY-8)+' H'+(cx+wa+6)+' L'+(cx+wa+2)+' '+(waY+22)+' Q'+cx+' '+(waY+34)+' '+(cx-wa-2)+' '+(waY+22)+' Z" fill="'+botFill+'" stroke="'+botD+'" stroke-width="2"/>';
    s+='<rect x="'+(cx-wa-6)+'" y="'+(waY-10)+'" width="'+(2*wa+12)+'" height="12" rx="4" fill="'+botD+'"/>';
  }
  /* 鞋 */
  [-1,1].forEach(function(d){
    var fx=cx+d*(F?26:30);
    var toe=fx+d*30,heel=fx-d*16;
    if(shoeStyle==='靴'||shoeStyle==='長靴'){
      s+='<path d="M'+(fx-16)+' 438 L'+(fx-15)+' 536 L'+toe+' 536 Q'+(toe+d*5)+' 522 '+(fx+16)+' 514 L'+(fx+16)+' 438 Z" fill="'+shoes.hex+'" stroke="'+fsShade(shoes.hex,0.7)+'" stroke-width="2"/>'
        +'<rect x="'+(fx-17)+'" y="430" width="34" height="12" rx="4" fill="'+fsShade(shoes.hex,0.8)+'"/>'
        +'<rect x="'+Math.min(heel,toe)+'" y="534" width="48" height="9" rx="4" fill="'+fsShade(shoes.hex,0.6)+'"/>';
    }else if(shoeStyle==='高跟'||shoeStyle==='高跟鞋'){
      s+='<path d="M'+heel+' 512 Q'+(fx+d*4)+' 504 '+toe+' 530 Q'+(toe+d*4)+' 542 '+(toe-d*8)+' 542 L'+(fx-d*6)+' 542 L'+(heel+d*4)+' 556 L'+(heel-d*3)+' 556 L'+heel+' 532 Z" fill="'+shoes.hex+'" stroke="'+fsShade(shoes.hex,0.7)+'" stroke-width="2"/>';
    }else if(shoeStyle==='涼鞋'){
      s+='<rect x="'+Math.min(heel,toe)+'" y="540" width="48" height="10" rx="5" fill="'+shoes.hex+'" stroke="'+fsShade(shoes.hex,0.7)+'" stroke-width="2"/>'
        +'<path d="M'+(fx-13)+' 542 Q'+fx+' 518 '+(fx+d*19)+' 540" stroke="'+shoes.hex+'" stroke-width="7" fill="none"/>'
        +'<path d="M'+(fx-13)+' 542 Q'+(fx+d*4)+' 526 '+(fx+d*24)+' 540" stroke="'+fsShade(shoes.hex,0.85)+'" stroke-width="5" fill="none"/>'
        +'<rect x="'+(heel+(d>0?0:6))+'" y="550" width="10" height="12" fill="'+fsShade(shoes.hex,0.75)+'"/>';
    }else if(shoeStyle==='皮鞋'||shoeStyle==='樂福鞋'){
      s+='<path d="M'+heel+' 522 Q'+(fx+d*6)+' 510 '+toe+' 532 Q'+(toe+d*6)+' 546 '+(toe-d*10)+' 548 L'+heel+' 548 Z" fill="'+shoes.hex+'" stroke="'+fsShade(shoes.hex,0.65)+'" stroke-width="2"/>'
        +'<path d="M'+(fx-d*8)+' 524 Q'+fx+' 518 '+(fx+d*14)+' 528" stroke="rgba(255,255,255,.5)" stroke-width="3" fill="none"/>'
        +'<rect x="'+Math.min(heel,toe)+'" y="546" width="48" height="7" rx="3" fill="'+fsShade(shoes.hex,0.55)+'"/>';
    }else{ /* 運動鞋：側面輪廓，鞋頭圓弧、厚鞋底、鞋帶 */
      var soleY=548,topY=516;
      s+='<path d="M'+heel+' '+(topY+6)+' C'+(heel+d*2)+' '+topY+' '+(fx-d*10)+' '+(topY-2)+' '+(fx-d*2)+' '+(topY+4)
        +' C'+(fx+d*10)+' '+(topY+12)+' '+(toe-d*6)+' '+(topY+16)+' '+toe+' '+(topY+24)
        +' C'+(toe+d*3)+' '+(soleY-6)+' '+(toe-d*4)+' '+soleY+' '+(fx+d*8)+' '+soleY
        +' L'+heel+' '+soleY+' C'+(heel-d*3)+' '+(soleY-10)+' '+(heel-d*2)+' '+(topY+16)+' '+heel+' '+(topY+6)+' Z" fill="'+shoes.hex+'" stroke="'+fsShade(shoes.hex,0.7)+'" stroke-width="2"/>'
        +'<path d="M'+(heel-d*1)+' '+(soleY-2)+' L'+(toe+d*1)+' '+(soleY-2)+' L'+(toe+d*2)+' '+(soleY+8)+' Q'+fx+' '+(soleY+13)+' '+(heel-d*2)+' '+(soleY+8)+' Z" fill="#ffffff" stroke="#d8d2c8" stroke-width="1.6"/>'
        +'<path d="M'+(heel+d*4)+' '+(soleY+3)+' L'+(toe-d*2)+' '+(soleY+3)+'" stroke="'+fsShade(shoes.hex,0.85)+'" stroke-width="2.4"/>'
        +'<path d="M'+(fx-d*8)+' '+(topY+8)+' l'+(d*11)+' 5 M'+(fx-d*4)+' '+(topY+14)+' l'+(d*11)+' 5 M'+fx+' '+(topY+20)+' l'+(d*11)+' 5" stroke="rgba(255,255,255,.95)" stroke-width="3" stroke-linecap="round"/>'
        +'<path d="M'+heel+' '+(topY+8)+' C'+(heel+d*8)+' '+(topY+14)+' '+(heel+d*9)+' '+(soleY-12)+' '+(heel+d*7)+' '+soleY+'" stroke="'+fsShade(shoes.hex,0.75)+'" stroke-width="2" fill="none"/>'
        +'<ellipse cx="'+(fx-d*6)+'" cy="'+(topY+3)+'" rx="10" ry="4.5" fill="'+fsShade(shoes.hex,0.8)+'"/>'
        +'<path d="M'+(toe-d*14)+' '+(topY+20)+' C'+(toe-d*10)+' '+(soleY-8)+' '+(toe-d*12)+' '+(soleY-2)+' '+(toe-d*13)+' '+soleY+'" stroke="'+fsShade(shoes.hex,0.72)+'" stroke-width="1.8" fill="none"/>'
        +'<path d="M'+(heel-d*2)+' '+(soleY+8)+' Q'+fx+' '+(soleY+13)+' '+(toe+d*2)+' '+(soleY+8)+'" stroke="rgba(90,60,30,.35)" stroke-width="2" fill="none"/>';
    }
  });
  /* 手臂：上臂到手腕漸細的自然形狀，手掌帶手指線 */
  [-1,1].forEach(function(d){
    var sx=cx+d*sh,sy=shY+6,hx=cx+d*(sh+24),hy=350;
    var aw=F?13:15; /* 上臂半寬 */
    s+='<path d="M'+(sx-d*aw)+' '+sy+' C'+(cx+d*(sh+16))+' 200 '+(hx-d*8)+' 292 '+(hx-d*7)+' '+hy
      +' Q'+hx+' '+(hy+7)+' '+(hx+d*7)+' '+hy
      +' C'+(hx+d*9)+' 290 '+(cx+d*(sh+26))+' 196 '+(sx+d*aw)+' '+sy
      +' Q'+sx+' '+(sy-9)+' '+(sx-d*aw)+' '+sy+' Z" fill="'+sleeveCol+'" stroke="'+fsShade(sleeveCol==skin?skin:sleeveCol,0.82)+'" stroke-width="1.6"/>';
    if(!outStyle&&!longSleeve&&topStyle!=='背心'){
      s+='<path d="M'+(sx-d*(aw+3))+' '+(sy-2)+' C'+(cx+d*(sh+18))+' 168 '+(cx+d*(sh+20))+' 196 '+(cx+d*(sh+19))+' 218'
        +' L'+(cx+d*(sh+2))+' 224 C'+(cx+d*(sh+1))+' 192 '+(sx-d*6)+' 160 '+(sx-d*(aw+3))+' '+(sy-2)+' Z" fill="'+top.hex+'" stroke="'+fsShade(top.hex,0.8)+'" stroke-width="1.6"/>';
    }
    /* 手掌：橢圓+指縫線 */
    s+='<path d="M'+(hx-8)+' '+hy+' C'+(hx-10)+' '+(hy+14)+' '+(hx-6)+' '+(hy+26)+' '+hx+' '+(hy+27)
      +' C'+(hx+7)+' '+(hy+26)+' '+(hx+10)+' '+(hy+13)+' '+(hx+8)+' '+hy+' Q'+hx+' '+(hy-5)+' '+(hx-8)+' '+hy+' Z" fill="'+skin+'" stroke="'+skinD+'" stroke-width="1.4"/>'
      +'<path d="M'+(hx-4)+' '+(hy+14)+' v9 M'+hx+' '+(hy+15)+' v10 M'+(hx+4)+' '+(hy+14)+' v9" stroke="'+skinD+'" stroke-width="1.3" stroke-linecap="round"/>';
  });
  /* 上衣軀幹 */
  var topD=fsShade(top.hex,0.78);
  var torso='M'+(cx-sh)+' '+shY+' Q'+cx+' '+(shY-14)+' '+(cx+sh)+' '+shY
    +' L'+(cx+wa+4)+' '+waY+' L'+(cx+wa+6)+' '+(waY+16)+' L'+(cx-wa-6)+' '+(waY+16)+' L'+(cx-wa-4)+' '+waY+' Z';
  s+='<path d="'+torso+'" fill="'+top.hex+'" stroke="'+topD+'" stroke-width="2"/>'
    +'<path d="M'+(cx-sh+8)+' '+(shY+18)+' C'+(cx-wa-2)+' 200 '+(cx-wa)+' 238 '+(cx-wa+2)+' '+(waY+8)+'" stroke="'+topD+'" stroke-width="5" fill="none" opacity=".28" stroke-linecap="round"/>'
    +'<path d="M'+(cx+sh-8)+' '+(shY+18)+' C'+(cx+wa+2)+' 200 '+(cx+wa)+' 238 '+(cx+wa-2)+' '+(waY+8)+'" stroke="rgba(255,255,255,.30)" stroke-width="5" fill="none" stroke-linecap="round"/>';
  if(topStyle==='襯衫'||topStyle==='短袖襯衫'){
    s+='<path d="M'+(cx-20)+' '+(shY-6)+' L'+cx+' '+(shY+26)+' L'+(cx+20)+' '+(shY-6)+' L'+(cx+9)+' '+(shY-12)+' L'+cx+' '+(shY+8)+' L'+(cx-9)+' '+(shY-12)+' Z" fill="'+fsShade(top.hex,0.92)+'" stroke="'+topD+'" stroke-width="1.8"/>'
      +'<path d="M'+cx+' '+(shY+26)+' L'+cx+' '+(waY+14)+'" stroke="'+topD+'" stroke-width="2"/>';
    for(var by=shY+44;by<waY+8;by+=26)s+='<circle cx="'+cx+'" cy="'+by+'" r="2.6" fill="'+topD+'"/>';
    s+='<path d="M'+(cx-wa+2)+' '+(waY-58)+' h24 v20 h-24 Z" fill="none" stroke="'+topD+'" stroke-width="1.6" opacity=".7"/>';
  }else if(topStyle==='Polo'||topStyle==='Polo衫'){
    s+='<path d="M'+(cx-18)+' '+(shY-6)+' L'+cx+' '+(shY+20)+' L'+(cx+18)+' '+(shY-6)+' L'+(cx+8)+' '+(shY-12)+' L'+cx+' '+(shY+4)+' L'+(cx-8)+' '+(shY-12)+' Z" fill="'+topD+'"/>'
      +'<path d="M'+cx+' '+(shY+20)+' L'+cx+' '+(shY+52)+'" stroke="'+topD+'" stroke-width="2.4"/>';
  }else if(topStyle==='針織'||topStyle==='針織衫'||topStyle==='毛衣'){
    s+='<path d="M'+(cx-22)+' '+(shY-8)+' Q'+cx+' '+(shY+16)+' '+(cx+22)+' '+(shY-8)+' L'+(cx+22)+' '+(shY+2)+' Q'+cx+' '+(shY+26)+' '+(cx-22)+' '+(shY+2)+' Z" fill="'+topD+'"/>';
    for(var rx=cx-wa+6;rx<cx+wa;rx+=11)
      s+='<path d="M'+rx+' '+(shY+30)+' L'+rx+' '+(waY+10)+'" stroke="'+topD+'" stroke-width="1.4" opacity=".35"/>';
    s+='<rect x="'+(cx-wa-6)+'" y="'+(waY+2)+'" width="'+(2*wa+12)+'" height="13" fill="'+topD+'" opacity=".55"/>';
  }else if(topStyle==='背心'){
    s+='<path d="M'+(cx-24)+' '+(shY-8)+' Q'+cx+' '+(shY+22)+' '+(cx+24)+' '+(shY-8)+' L'+(cx+30)+' '+(shY+4)+' Q'+cx+' '+(shY+38)+' '+(cx-30)+' '+(shY+4)+' Z" fill="'+skin+'"/>';
  }else if(topStyle==='洋裝'){
    s+='<path d="M'+(cx-20)+' '+(shY-8)+' Q'+cx+' '+(shY+18)+' '+(cx+20)+' '+(shY-8)+' L'+(cx+20)+' '+(shY+2)+' Q'+cx+' '+(shY+28)+' '+(cx-20)+' '+(shY+2)+' Z" fill="'+topD+'"/>'
      +'<rect x="'+(cx-wa-6)+'" y="'+(waY-14)+'" width="'+(2*wa+12)+'" height="12" fill="'+topD+'" opacity=".8"/>'
      +'<circle cx="'+cx+'" cy="'+(waY-8)+'" r="5" fill="'+fsShade(top.hex,1.25)+'"/>';
  }else{ /* T恤等 */
    s+='<path d="M'+(cx-21)+' '+(shY-8)+' Q'+cx+' '+(shY+14)+' '+(cx+21)+' '+(shY-8)+' L'+(cx+21)+' '+(shY+1)+' Q'+cx+' '+(shY+23)+' '+(cx-21)+' '+(shY+1)+' Z" fill="'+topD+'"/>';
  }
  /* 外套（敞開兩片） */
  if(outStyle){
    var outD=fsShade(outer.hex,0.74);
    var len=(outStyle==='風衣'||outStyle==='皮風衣'||outStyle==='大衣')?472:(outStyle==='西裝外套'?368:338);
    [-1,1].forEach(function(d){
      var ox=cx+d*sh,ix=cx+d*23;
      s+='<path d="M'+ox+' '+(shY-4)+' Q'+cx+' '+(shY-18)+' '+ix+' '+(shY+6)
        +' L'+(cx+d*27)+' '+len+' Q'+(cx+d*(sh+8))+' '+(len+8)+' '+(cx+d*(sh+12))+' '+(len-16)
        +' L'+(cx+d*(sh+10))+' '+(shY+44)+' Z" fill="'+outer.hex+'" stroke="'+outD+'" stroke-width="2.2"/>';
      s+='<path d="M'+ix+' '+(shY+6)+' L'+(cx+d*40)+' '+(shY+58)+' L'+(cx+d*27)+' '+(shY+92)+' Z" fill="'+fsShade(outer.hex,0.88)+'" stroke="'+outD+'" stroke-width="1.6"/>';
      if(outStyle==='牛仔外套')
        s+='<path d="M'+(cx+d*30)+' '+(shY+110)+' h'+(d*22)+' v24 h'+(-d*22)+' Z" fill="none" stroke="rgba(255,255,255,.6)" stroke-width="1.8" stroke-dasharray="4 3"/>';
      else
        s+='<path d="M'+(cx+d*34)+' '+(len-64)+' h'+(d*24)+'" stroke="'+outD+'" stroke-width="3"/>';
    });
    if(outer.n.indexOf('皮')>=0){
      [-1,1].forEach(function(d){
        s+='<path d="M'+(cx+d*(sh-6))+' '+(shY+30)+' Q'+(cx+d*(sh+2))+' '+((shY+len)/2)+' '+(cx+d*(sh-2))+' '+(len-30)+'" stroke="rgba(255,255,255,.4)" stroke-width="7" fill="none" stroke-linecap="round"/>';
      });
    }
    if(outStyle==='風衣'||outStyle==='皮風衣'){
      s+='<rect x="'+(cx-sh-8)+'" y="'+(waY-4)+'" width="'+(2*sh+16)+'" height="15" fill="'+outD+'" opacity=".85"/>'
        +'<rect x="'+(cx-13)+'" y="'+(waY-6)+'" width="26" height="19" rx="3" fill="none" stroke="#d9c9a8" stroke-width="3"/>';
    }
    if(outStyle==='西裝外套'||outStyle==='大衣'){
      [-1,1].forEach(function(d){
        for(var bb=0;bb<2;bb++)s+='<circle cx="'+(cx+d*31)+'" cy="'+(waY+26+bb*30)+'" r="3.2" fill="'+outD+'"/>';
      });
    }
  }
  /* 配件（包/圍巾/手錶先，耳環/帽在頭後） */
  if(accStyle==='包'||accStyle==='肩背包'||accStyle==='後背包'){
    var accD=fsShade(acc.hex,0.72);
    if(accStyle==='後背包'){
      s+='<path d="M'+(cx-sh+8)+' '+(shY+6)+' L'+(cx-16)+' '+(waY-16)+' M'+(cx+sh-8)+' '+(shY+6)+' L'+(cx+16)+' '+(waY-16)+'" stroke="'+acc.hex+'" stroke-width="7"/>'
        +'<rect x="'+(cx+sh+6)+'" y="'+(shY+74)+'" width="28" height="74" rx="13" fill="'+acc.hex+'" stroke="'+accD+'" stroke-width="2"/>'
        +'<rect x="'+(cx+sh+12)+'" y="'+(shY+104)+'" width="16" height="26" rx="7" fill="'+accD+'" opacity=".65"/>';
    }else{
      s+='<path d="M'+(cx-sh+10)+' '+(shY+2)+' L'+(cx+sh+16)+' '+(waY+34)+'" stroke="'+accD+'" stroke-width="6"/>'
        +'<rect x="'+(cx+sh-6)+'" y="'+(waY+26)+'" width="52" height="42" rx="10" fill="'+acc.hex+'" stroke="'+accD+'" stroke-width="2"/>'
        +'<path d="M'+(cx+sh-6)+' '+(waY+44)+' h52" stroke="'+accD+'" stroke-width="2"/>';
    }
  }
  if(accStyle==='手錶'){
    s+='<rect x="'+(cx-sh-38)+'" y="330" width="24" height="13" rx="5" fill="'+acc.hex+'" stroke="'+fsShade(acc.hex,0.7)+'" stroke-width="1.6"/>'
      +'<circle cx="'+(cx-sh-26)+'" cy="336" r="8" fill="#f4f6f8" stroke="'+fsShade(acc.hex,0.65)+'" stroke-width="2.4"/>';
  }
  /* 脖子與頭 */
  s+='<rect x="'+(cx-13)+'" y="104" width="26" height="36" rx="9" fill="'+skinD+'"/>';
  if(accStyle==='圍巾'){
    var scD=fsShade(acc.hex,0.76);
    s+='<path d="M'+(cx-30)+' 126 Q'+cx+' 146 '+(cx+30)+' 126 L'+(cx+27)+' 152 Q'+cx+' 170 '+(cx-27)+' 152 Z" fill="'+acc.hex+'" stroke="'+scD+'" stroke-width="2"/>'
      +'<path d="M'+(cx+8)+' 152 L'+(cx+30)+' 152 L'+(cx+34)+' 232 L'+(cx+12)+' 232 Z" fill="'+acc.hex+'" stroke="'+scD+'" stroke-width="2"/>'
      +'<path d="M'+(cx+14)+' 232 v12 M'+(cx+23)+' 232 v12 M'+(cx+32)+' 232 v12" stroke="'+scD+'" stroke-width="2.4"/>';
  }
  s+='<ellipse cx="'+cx+'" cy="76" rx="'+(F?33:35)+'" ry="40" fill="'+skin+'"/>';
  /* 臉 */
  s+='<path d="M'+(cx-19)+' 69 Q'+(cx-12)+' 64 '+(cx-5)+' 69 M'+(cx+5)+' 69 Q'+(cx+12)+' 64 '+(cx+19)+' 69" stroke="#5a4034" stroke-width="2.4" fill="none" stroke-linecap="round"/>'
    +'<path d="M'+(cx-17)+' 79 Q'+(cx-12)+' 74 '+(cx-7)+' 79 M'+(cx+7)+' 79 Q'+(cx+12)+' 74 '+(cx+17)+' 79" stroke="#3a2a22" stroke-width="2.2" fill="none" stroke-linecap="round"/>'
    +'<ellipse cx="'+(cx-12)+'" cy="80" rx="3.2" ry="4.4" fill="#33241c"/>'
    +'<ellipse cx="'+(cx+12)+'" cy="80" rx="3.2" ry="4.4" fill="#33241c"/>'
    +'<circle cx="'+(cx-13)+'" cy="78" r="1.2" fill="#fff"/><circle cx="'+(cx+11)+'" cy="78" r="1.2" fill="#fff"/>'
    +'<path d="M'+cx+' 84 Q'+(cx+3)+' 93 '+(cx-1)+' 96 Q'+cx+' 98 '+(cx+3)+' 97" stroke="'+skinD+'" stroke-width="1.8" fill="none" stroke-linecap="round"/>'
    +'<path d="M'+(cx-8)+' 105 Q'+(cx-3)+' 101 '+cx+' 104 Q'+(cx+3)+' 101 '+(cx+8)+' 105 Q'+(cx+4)+' '+(F?112:110)+' '+cx+' '+(F?112:110)+' Q'+(cx-4)+' '+(F?112:110)+' '+(cx-8)+' 105 Z" fill="'+(F?'#cf7079':'#b57a63')+'"/>'
    +'<ellipse cx="'+cx+'" cy="120" rx="14" ry="5" fill="rgba(180,120,80,.20)"/>';
  if(F)s+='<ellipse cx="'+(cx-22)+'" cy="96" rx="7" ry="4" fill="rgba(240,150,150,.45)"/>'
        +'<ellipse cx="'+(cx+22)+'" cy="96" rx="7" ry="4" fill="rgba(240,150,150,.45)"/>';
  /* 頭髮 */
  if(F){
    /* 側分瀏海：髮流由右上往左下平滑掃過額頭 */
    s+='<path d="M'+(cx-37)+' 86 C'+(cx-42)+' 34 '+(cx-18)+' 16 '+cx+' 16 C'+(cx+24)+' 16 '+(cx+42)+' 34 '+(cx+37)+' 86'
      +' C'+(cx+34)+' 58 '+(cx+26)+' 44 '+(cx+10)+' 40 C'+(cx-8)+' 36 '+(cx-24)+' 44 '+(cx-31)+' 62 C'+(cx-34)+' 70 '+(cx-36)+' 78 '+(cx-37)+' 86 Z" fill="'+hair+'"/>'
      +'<path d="M'+(cx+26)+' 30 C'+(cx+6)+' 26 '+(cx-14)+' 34 '+(cx-27)+' 54" stroke="rgba(255,220,190,.35)" stroke-width="4" fill="none" stroke-linecap="round"/>'
      +'<path d="M'+(cx-37)+' 78 C'+(cx-38)+' 118 '+(cx-36)+' 150 '+(cx-30)+' 178 C'+(cx-27)+' 190 '+(cx-18)+' 188 '+(cx-19)+' 174 C'+(cx-23)+' 140 '+(cx-26)+' 108 '+(cx-27)+' 80 Z" fill="'+hair+'"/>'
      +'<path d="M'+(cx+37)+' 78 C'+(cx+38)+' 118 '+(cx+36)+' 150 '+(cx+30)+' 178 C'+(cx+27)+' 190 '+(cx+18)+' 188 '+(cx+19)+' 174 C'+(cx+23)+' 140 '+(cx+26)+' 108 '+(cx+27)+' 80 Z" fill="'+hair+'"/>'
      +'<path d="M'+(cx-32)+' 92 C'+(cx-32)+' 124 '+(cx-30)+' 148 '+(cx-26)+' 168" stroke="rgba(255,220,190,.28)" stroke-width="3" fill="none" stroke-linecap="round"/>'
      +'<path d="M'+(cx+32)+' 92 C'+(cx+32)+' 124 '+(cx+30)+' 148 '+(cx+26)+' 168" stroke="rgba(255,220,190,.28)" stroke-width="3" fill="none" stroke-linecap="round"/>';
  }else{
    s+='<path d="M'+(cx-37)+' 82 C'+(cx-42)+' 28 '+(cx-16)+' 14 '+cx+' 14 C'+(cx+22)+' 14 '+(cx+42)+' 28 '+(cx+37)+' 82'
      +' C'+(cx+34)+' 58 '+(cx+28)+' 46 '+(cx+14)+' 42 C'+(cx-4)+' 37 '+(cx-22)+' 42 '+(cx-29)+' 56 C'+(cx-33)+' 64 '+(cx-36)+' 73 '+(cx-37)+' 82 Z" fill="'+hair+'"/>'
      +'<path d="M'+(cx+24)+' 28 C'+(cx+4)+' 23 '+(cx-16)+' 30 '+(cx-27)+' 48" stroke="rgba(255,220,190,.30)" stroke-width="4" fill="none" stroke-linecap="round"/>';
  }
  if(accStyle==='耳環'){
    [-1,1].forEach(function(d){
      s+='<circle cx="'+(cx+d*35)+'" cy="102" r="4" fill="'+acc.hex+'"/>'
        +'<circle cx="'+(cx+d*35)+'" cy="116" r="7" fill="none" stroke="'+acc.hex+'" stroke-width="3.4"/>';
    });
  }
  if(accStyle==='帽'||accStyle==='草帽'){
    var hatD=fsShade(acc.hex,0.74),brim=accStyle==='草帽'?74:52;
    s+='<path d="M'+(cx-36)+' 52 Q'+(cx-34)+' 14 '+cx+' 12 Q'+(cx+34)+' 14 '+(cx+36)+' 52 Z" fill="'+acc.hex+'" stroke="'+hatD+'" stroke-width="2"/>'
      +'<ellipse cx="'+cx+'" cy="54" rx="'+brim+'" ry="'+(accStyle==='草帽'?13:10)+'" fill="'+acc.hex+'" stroke="'+hatD+'" stroke-width="2"/>'
      +'<path d="M'+(cx-35)+' 46 Q'+cx+' 56 '+(cx+35)+' 46" stroke="'+hatD+'" stroke-width="5" fill="none"/>';
    if(accStyle==='草帽')
      s+='<path d="M'+(cx-brim+8)+' 50 Q'+cx+' 64 '+(cx+brim-8)+' 50" stroke="'+hatD+'" stroke-width="1.6" fill="none" opacity=".6"/>';
  }
  s+='</svg>';
  return s;
}
function fsRenderMixer(){
  var sel=FS.sel[FS.gender];
  var prev=document.getElementById('fs-preview');
  var match=fsModelMatch(FS.gender,sel);
  FS.lastMatch=match;
  if(prev&&match){
    var strip=FS_PARTS.map(function(pp){
      var it=fsItem(FS.gender,pp[0],sel);
      if(it.none)return '<span class="fs-none-tile" style="width:44px;height:44px;border-radius:8px;border:1px solid var(--border);font-size:12px">'+pp[1]+'無</span>';
      return '<img src="https://images.pexels.com/photos/'+it.img+'/pexels-photo-'+it.img
        +'.jpeg?auto=compress&cs=tinysrgb&w=120" alt="'+fsEsc(it.n)+'" title="'+pp[1]+' · '
        +fsEsc(it.n)+'" loading="lazy" onerror="this.remove()">';
    }).join('');
    prev.innerHTML='<div class="label">示意圖預覽（你選的五件穿起來）</div>'
      +'<div class="fs-illus">'+fsIllustration(FS.gender,sel)+'</div>'
      +'<div class="fs-items">'+fsEsc(fsItemsText(FS.gender,sel))+'</div>'
      +'<div class="label" style="margin-top:14px">最接近的真人穿搭照</div>'
      +'<div class="fs-real-photo">'+fsImg(match.model.img,500,match.model.items||'模特兒穿搭','fs-model-photo')+'</div>'
      +'<div class="fs-items">模特兒穿著：'+fsEsc(match.model.items||'')+'</div>'
      +'<div class="label" style="margin-top:6px">與你的搭配接近度</div>'
      +'<div class="fs-score">'+match.close+'%</div>'
      +'<div class="fs-match">'
      +(match.matched.length?'對上：'+fsEsc(match.matched.join('、'))+'<br>':'')
      +(match.approx.length?'近似替代：'+fsEsc(match.approx.join('；')):'')
      +'</div>'
      +(match.close<70?'<div class="note">圖庫裡沒有跟這組完全一樣的穿搭，最接近的是這張。可以換一件單品，或直接套用模特兒這套：</div>'
        +'<button type="button" class="fs-btn" onclick="fsAdoptModel()">換成模特兒這套單品</button>':'')
      +'<div class="label">你選的單品</div><div class="fs-selstrip">'+strip+'</div>'
      +'<div class="note">上圖是示意圖，即時換成你選的五件單品款式與顏色；下圖是圖庫裡最接近的真人穿搭照，不是即時 AI 試穿。</div>';
  }
  var sc=fsScore(FS.gender,sel);
  var scoreEl=document.getElementById('fs-score');
  if(scoreEl)scoreEl.textContent=sc.score;
  var tips=document.getElementById('fs-tips');
  if(tips)tips.innerHTML=sc.tips.map(function(t){return '· '+fsEsc(t);}).join('<br>');
  var ctl=document.getElementById('fs-controls');
  if(ctl){
    var season=fsSeason();
    var seasonHead='<div class="fs-season"><b>'+season.label+'選項（'+season.months+'）</b>'
      +' · 當季流行色：'+season.trend.join('／')
      +'<div class="note">選項是預先準備的季節庫，依日期自動切換，不是即時抓時尚新聞。'
      +'先選款式，再點色票換顏色；標「流行色」的是當季流行色款式。</div></div>';
    ctl.innerHTML=seasonHead+FS_PARTS.map(function(p){
      var part=p[0],cur=fsItem(FS.gender,part,sel);
      var opts=fsSeasonItems(FS.gender,part);
      var inSeason=opts.some(function(o){return o.i===sel[part];});
      if(!inSeason)opts=opts.concat([{it:FS_ITEMS[FS.gender][part][sel[part]],i:sel[part],fav:1}]);
      var grid=opts.map(function(o){
        var it=o.it;
        var badge=o.fav?'收藏款（非當季）':(season.trend.indexOf(it.c)>=0?'流行色':'');
        return '<button type="button" class="fs-item'+(sel[part]===o.i?' on':'')
          +'" onclick="fsPick(\\''+part+'\\','+o.i+')" aria-label="'+fsEsc(it.n)+'">'
          +(it.none?'<span class="fs-none-tile">—</span>':fsImg(it.img,300,it.n,''))
          +'<span class="iname">'+fsEsc(it.n)+'<br><span class="fs-mat">'
          +(it.none?'':fsEsc(it.mat||'')+' · '+fsEsc(it.c))
          +(badge?'<br><span class="fs-badge">'+badge+'</span>':'')
          +'</span></span></button>';
      }).join('');
      var sw='';
      if(!cur.none){
        sw='<div class="fs-swrow"><span class="fs-swlabel">換顏色</span>'
          +fsSwatchesFor(part).map(function(c){
            return '<button type="button" class="fs-dot'+(cur.c===c[0]?' on':'')
              +'" style="background:'+c[1]+'" title="'+c[0]+'" aria-label="換成'+c[0]
              +'" onclick="fsPickColor(\\''+part+'\\',\\''+c[0]+'\\')"></button>';
          }).join('')
          +'<span class="fs-mat">'+fsEsc(cur.c)+'</span></div>'
          +(cur.photoC?'<div class="note">照片是'+fsEsc(cur.photoC)+'色，示意圖、評分與真人比對已換成'+fsEsc(cur.c)+'色。</div>':'');
      }
      return '<div class="fs-part" data-fs-part="'+p[1]+'"><div class="plabel">'+p[1]+' · '
        +fsEsc(cur.n)+(cur.none?'':'（'+fsEsc(cur.mat||'')+' · '+fsEsc(cur.c)+'）')+'</div>'
        +'<div class="fs-itemgrid">'+grid+'</div>'+sw+'</div>';
    }).join('');
  }
  fsRenderFavs();
}
function fsRenderFavs(){
  var box=document.getElementById('fs-favs');if(!box)return;
  if(!FS.favs.length){
    box.innerHTML='<div class="note">還沒有收藏。配好一套按「收藏這套」，存在這台裝置的瀏覽器裡，下次打開還在。</div>';
    return;
  }
  box.innerHTML=FS.favs.map(function(f,i){
    var thumbs=(f.modelImg?'<img src="https://images.pexels.com/photos/'+f.modelImg
      +'/pexels-photo-'+f.modelImg+'.jpeg?auto=compress&cs=tinysrgb&w=120" alt="模特兒穿搭" loading="lazy" onerror="this.remove()">':'')
      +FS_PARTS.map(function(p){
      var it=fsItem(f.gender,p[0],f.sel);
      if(it.none)return '<span class="fs-none-tile" style="width:44px;height:44px;border-radius:8px;border:1px solid var(--border);font-size:12px">'+p[1]+'無</span>';
      return '<img src="https://images.pexels.com/photos/'+it.img+'/pexels-photo-'+it.img
        +'.jpeg?auto=compress&cs=tinysrgb&w=120" alt="'+fsEsc(it.n)+'" loading="lazy" onerror="this.remove()">';
    }).join('');
    return '<div class="fs-fav"><span class="fs-favthumbs">'+thumbs+'</span>'
      +'<span style="flex:1;min-width:140px">'+(f.gender==='f'?'女裝':'男裝')+' · '
      +fsEsc(fsItemsText(f.gender,f.sel))+'<br><span class="muted">配色評分 '+f.score+(f.close!=null?' · 模特兒接近度 '+f.close+'%':'')+' · '+fsEsc(f.date)+'</span></span>'
      +'<button type="button" class="fs-btn" onclick="fsLoadFav('+i+')">穿這套</button>'
      +'<button type="button" class="fs-btn" onclick="fsDelFav('+i+')">刪除</button></div>';
  }).join('');
}
function fsSaveFav(){
  var sel=JSON.parse(JSON.stringify(FS.sel[FS.gender]));
  var match=FS.lastMatch||fsModelMatch(FS.gender,sel);
  FS.favs.unshift({gender:FS.gender,sel:sel,score:fsScore(FS.gender,sel).score,
    modelImg:match?match.model.img:null,close:match?match.close:null,
    date:new Date().toISOString().slice(0,10)});
  FS.favs=FS.favs.slice(0,20);fsSave();fsRenderFavs();
  var t=document.getElementById('fs-toast');if(t)t.textContent='已收藏，存在這台裝置的瀏覽器裡';
}
function fsLoadFav(i){
  var f=FS.favs[i];if(!f)return;
  FS.gender=f.gender;FS.avoidImg=null;
  FS.sel[f.gender]=JSON.parse(JSON.stringify(f.sel));
  fsSave();fsRenderAll();
}
function fsDelFav(i){FS.favs.splice(i,1);fsSave();fsRenderFavs();}
function fsRenderAll(){
  document.querySelectorAll('.fs-seg button').forEach(function(b){
    b.classList.toggle('on',b.dataset.g===FS.gender);});
  fsRenderPalette();fsRenderLooks();fsRenderMixer();
}
function fashionSetWeather(temp,rain){
  if(temp==null||isNaN(temp))return;
  FS.temp=temp;FS.rain=rain;FS.wxSrc='live';fsRenderLooks();
}
function initFashion(){
  try{var q=new URLSearchParams(location.search).get('season');
    if(q&&FS_SEASONS[q])FS.seasonForce=q;}catch(e){}
  fsLoad();
  var main=document.querySelector('.wx-main');
  var rainEl=document.querySelector('.wx-rain');
  var tm=main?main.textContent.match(/(-?\\d+(?:\\.\\d+)?)\\s*°C/):null;
  var rm=rainEl?rainEl.textContent.match(/(\\d+)\\s*%/):null;
  if(tm){FS.temp=parseFloat(tm[1]);FS.rain=rm?parseInt(rm[1],10):null;FS.wxSrc='server';}
  else{
    var seasonal=[16,17,20,24,27,29,30,30,28,25,21,18];
    FS.temp=seasonal[new Date().getMonth()];FS.rain=null;FS.wxSrc='season';
  }
  fsRenderAll();
}

/* ---- 薪資分頁：行業（主計總處）+ 公司（公開資訊觀測站）
   + 職類（勞動部職類別薪資調查）+ 年資階梯（主計總處年齡曲線縮放估算）+ 自身定位 ----
   個人薪資只存 localStorage（life-salary-own，年薪元），不上傳、不進公開頁面。 */
var SAL={ind:0,mode:'annual',sort:'avg',q:'',view:'industry',occ:'護理人員',occQ:'',years:'',cmpA:'2330',cmpB:'2454'};
var SAL_ALIAS={'護理師':'護理人員','護士':'護理人員','護理':'護理人員','藥師':'藥事人員(含藥師)',
 '醫檢師':'醫學及病理檢驗人員','檢驗師':'醫學及病理檢驗人員','放射師':'醫療設備控制技術員',
 '工程師':'電機、電子工程師','軟體工程師':'資訊及通訊專業人員(含系統分析、程式設計、資料庫及網路專業人員)',
 '程式設計師':'資訊及通訊專業人員(含系統分析、程式設計、資料庫及網路專業人員)',
 '業務員':'工商業銷售代表(含業務員)','業務':'工商業銷售代表(含業務員)',
 '行政人員':'辦公室綜合事務人員(含資料登錄、一般事務秘書)','行政':'辦公室綜合事務人員(含資料登錄、一般事務秘書)',
 '作業員':'組裝(現場)人員','店員':'商店銷售及展售人員(含門市店長)','門市人員':'商店銷售及展售人員(含門市店長)',
 '司機':'小客、貨車駕駛人員','看護':'健康照顧人員(含看護、月子照護)','保全':'建築物管理員、保全及警衛人員',
 '會計':'會計人員','廚師':'廚師(含廚房領班)','客服':'電話及網路客服人員'};
function salData(){return window.SALARY||null;}
function salEsc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
function salFmtAnnual(twd){ /* 年薪元 -> 萬 */
  if(twd==null||isNaN(twd))return '—';
  var w=twd/10000; return (w>=100?Math.round(w):Math.round(w*10)/10)+' 萬';
}
function salFmt(twd){ /* 依目前模式顯示 */
  if(twd==null||isNaN(twd))return '—';
  if(SAL.mode==='annual')return salFmtAnnual(twd);
  return 'NT$ '+Math.round(twd/12).toLocaleString('en-US');
}
function salOwnAnnual(){
  var v=parseFloat(localStorage.getItem('life-salary-own')||'');
  return (v&&v>0)?v:null;
}
function salScaledDeciles(ind){
  var d=salData(); if(!d)return [];
  var scale=ind.median_wan/d.overall_deciles_wan[4];
  return d.overall_deciles_wan.map(function(x){return x*scale*10000;});
}
function salPercentile(ind,annualTwd){
  /* 用整體十分位數形狀按行業中位數縮放後對數內插，估算百分位 */
  var dec=salScaledDeciles(ind); if(!dec.length||!annualTwd)return null;
  var pts=[[0,dec[0]*0.55]]; /* D0 近似下限 */
  dec.forEach(function(v,i){pts.push([(i+1)*10,v]);});
  pts.push([100,dec[8]*1.9]);
  if(annualTwd<=pts[0][1])return 1;
  for(var i=1;i<pts.length;i++){
    if(annualTwd<=pts[i][1]){
      var p0=pts[i-1],p1=pts[i];
      var t=(Math.log(annualTwd)-Math.log(p0[1]))/(Math.log(p1[1])-Math.log(p0[1]));
      return Math.max(1,Math.min(99,Math.round(p0[0]+t*(p1[0]-p0[0]))));
    }
  }
  return 99;
}
function salCompanies(ind){
  var d=salData(); if(!d)return [];
  var names=ind.mops; /* null=全部 */
  return d.companies.filter(function(c){
    if(names===null)return true;
    return names.indexOf(d.mops_industries[c[2]])>=0;
  });
}
function salOccList(){var d=salData();return (d&&d.occupations)||[];}
function salOcc(){
  var list=salOccList(); if(!list.length)return null;
  for(var i=0;i<list.length;i++)if(list[i][0]===SAL.occ)return list[i];
  return list[0];
}
function salOccPercentile(occ,annualTwd){
  /* 職類只有平均數：用整體平均/中位比推估職類中位，再以整體十分位形狀縮放估百分位 */
  var d=salData(); if(!d||!occ||!occ[3]||!annualTwd)return null;
  var overall=d.industries[0];
  var estMedianWan=occ[3]*overall.median_wan/overall.mean_wan;
  return salPercentile({median_wan:estMedianWan},annualTwd);
}
function salLadderSteps(occ){
  /* 年資階梯（估算）：主計總處年齡別中位數曲線形狀，縮放到本職類平均年薪。
     官方無職類別年資/職等薪資統計，年資約對應年齡組僅為代理。 */
  var d=salData(); if(!d||!occ||!occ[3]||!d.age_curve)return [];
  var overallMedian=d.industries[0].median_wan;
  var defs=[['新進（未滿1年）',0],['1-3年',1],['3-10年',2],['10-20年',3],['20年以上',4]];
  return defs.map(function(s){
    var age=d.age_curve[s[1]];
    return {name:s[0],age:age[0],annualWan:occ[3]*age[1]/overallMedian};
  });
}
function salMyStep(){
  var y=parseFloat(SAL.years);
  if(isNaN(y)||y<0)return -1;
  if(y<1)return 0; if(y<3)return 1; if(y<10)return 2; if(y<20)return 3; return 4;
}
function salRenderOcc(){
  var d=salData(); var box=document.getElementById('sal-body'); if(!d||!box)return;
  var occ=salOcc(); var own=salOwnAnnual();
  var unit=SAL.mode==='annual'?'年薪':'月薪';
  document.querySelectorAll('#sal-mode button').forEach(function(b){
    b.classList.toggle('on',b.dataset.m===SAL.mode);});
  var ownInput=document.getElementById('sal-own-input');
  if(ownInput&&document.activeElement!==ownInput){
    ownInput.value=own?(SAL.mode==='annual'?Math.round(own/10000*10)/10:Math.round(own/12)):'';
    ownInput.placeholder=SAL.mode==='annual'?'你的年薪（萬元）':'你的月薪（元，含獎金攤提）';
  }
  if(!occ){box.innerHTML='<div class="note">職類別薪資資料暫缺，下次重建會自動補上。</div>';salOverview();return;}
  var annualTwd=occ[3]?occ[3]*10000:null;
  var overall=d.industries[0];
  var html='<div class="grid">'
    +'<div class="card"><div class="label">'+salEsc(occ[0])+' 平均經常性月薪（固定月薪，不含年終獎金）</div>'
    +'<div class="sal-big">NT$ '+occ[2].toLocaleString('en-US')+'</div>'
    +'<div class="note">'+salEsc(d.occupation_label||'')+'</div></div>'
    +'<div class="card"><div class="label">'+salEsc(occ[0])+' 平均年薪（全年薪資所得，含獎金紅利）</div>'
    +'<div class="sal-big">'+(annualTwd?salFmt(annualTwd):'—')+'</div>'
    +'<div class="note">月薪模式為年薪÷12 攤提；與左邊經常性月薪口徑不同（年薪含獎金、且為前一年全年在職者），不要直接相減。</div></div>'
    +'<div class="card"><div class="label">受僱人數與整體對照</div>'
    +'<div class="sal-big">'+occ[1].toLocaleString('en-US')+' 人</div>'
    +'<div class="note">本職類平均年薪約為整體中位年薪（'+salFmtAnnual(overall.median_wan*10000)+'）的 '
    +(annualTwd?Math.round(annualTwd/(overall.median_wan*10000)*100):'—')+'%。平均被高薪拉高，不等於多數人薪資。</div></div>'
    +'</div>';
  if(occ[0]==='護理人員'){
    html+='<div class="note" style="margin-top:10px">護理師／護士都歸在「護理人員」職類。臨床進階 N1–N4 沒有官方薪資統計，'
      +'進階津貼各醫院自訂、金額差異大，頁面不列單一數字；下方年資階梯為年齡曲線縮放估算。</div>';
  }
  /* 年資階梯 */
  var steps=salLadderSteps(occ); var myStep=salMyStep();
  if(steps.length){
    var maxW=Math.max.apply(null,steps.map(function(s){return s.annualWan;}));
    html+='<div class="card" style="margin-top:12px"><div class="label">年資薪資階梯（估算：主計總處年齡別中位數曲線縮放到本職類平均年薪）</div>'
      +'<div class="sal-ladder">'
      +steps.map(function(s,i){
        var v=SAL.mode==='annual'?salFmtAnnual(s.annualWan*10000)
          :'NT$ '+Math.round(s.annualWan*10000/12).toLocaleString('en-US');
        return '<div class="sal-step'+(i===myStep?' me':'')+'"><span class="nm">'+s.name+'</span>'
          +'<span class="track"><span class="fill" style="display:block;width:'+Math.round(s.annualWan/maxW*100)+'%"></span></span>'
          +'<span class="vl">'+v+'</span></div>';
      }).join('')
      +'</div><div class="note">年資約對應年齡組：'+steps.map(function(s){return s.name+'≈'+s.age;}).join('、')
      +'（'+salEsc(d.age_label||'')+'）。官方沒有職類別年資或職等薪資統計，這是形狀縮放估算，不是該職類實測年資薪資。</div>';
    if(own&&myStep>=0){
      var mine=steps[myStep]; var vs=Math.round((own/(mine.annualWan*10000)-1)*100);
      var next=steps[myStep+1];
      html+='<div class="value" style="font-size:19px;margin-top:10px">你約落在「'+mine.name+'」階，'
        +'比同年資估算'+unit+(vs>=0?'高':'低')+' '+Math.abs(vs)+'%</div>'
        +(next?'<div class="note">下一階（'+next.name+'）估算'+unit+'約 '
          +(SAL.mode==='annual'?salFmtAnnual(next.annualWan*10000):'NT$ '+Math.round(next.annualWan*10000/12).toLocaleString('en-US'))
          +'，與你目前差 '+salFmt(Math.abs(next.annualWan*10000-own))+'。</div>'
          :'<div class="note">已是最高年資階。</div>');
    }else if(own){
      html+='<div class="note" style="margin-top:10px">再輸入你的年資（年），這裡會標你落在哪一階、比同年資估算高低多少。</div>';
    }
    html+='</div>';
  }
  /* 自身定位 */
  html+='<div class="card" style="margin-top:12px">';
  if(own&&annualTwd){
    var pct=salOccPercentile(occ,own);
    var vsAvg=Math.round((own/annualTwd-1)*100);
    html+='<div class="value" style="font-size:19px">你的'+unit+'約高於本職類 '+pct+'% 的受僱員工（估算）</div>'
      +'<div class="note">比本職類平均年薪 '+(vsAvg>=0?'高':'低')+' '+Math.abs(vsAvg)
      +'%。百分位為估算：職類只有平均數，頁面用整體平均/中位比推估職類中位，再以整體十分位形狀縮放內插。</div>';
  }else{
    html+='<div class="note">在上方輸入你的薪資（和年資），這裡會顯示你落在本職類第幾百分位、年資階梯位置。輸入只存在這台裝置的瀏覽器，不會上傳。</div>';
  }
  html+='</div>';
  /* 職類表（搜尋結果） */
  var q=SAL.occQ.trim();
  var list=salOccList().filter(function(o){
    if(!q)return true;
    if(o[0].indexOf(q)>=0)return true;
    return SAL_ALIAS[q]===o[0];
  });
  html+='<div class="section">全部職類（'+salOccList().length+' 類，依受僱人數排序，點列切換）</div>';
  if(!list.length){
    html+='<div class="card"><div class="note">找不到「'+salEsc(q)+'」這個職類。勞動部職類名稱較正式，可試：護理、工程師、業務、行政、作業員、店員、廚師、司機。</div></div>';
  }else{
    var rows=list.slice(0,60).map(function(o){
      return '<tr onclick="salOccPickIdx('+salOccList().indexOf(o)+')" style="cursor:pointer'
        +(o[0]===occ[0]?';font-weight:800':'')+'"><td>'+salEsc(o[0])+'</td>'
        +'<td>NT$ '+o[2].toLocaleString('en-US')+'</td>'
        +'<td>'+(o[3]?salFmt(o[3]*10000):'—')+'</td>'
        +'<td>'+o[1].toLocaleString('en-US')+'</td></tr>';
    }).join('');
    html+='<div class="tblwrap"><table><tr><th>職類</th><th>平均經常性月薪</th><th>平均'+unit+'</th><th>受僱人數</th></tr>'
      +rows+'</table></div>'
      +'<div class="note">共 '+list.length+' 類'+(list.length>60?'，顯示人數最多的 60 類，搜尋可縮小範圍':'')
      +'。來源：'+salEsc(d.occupation_source||'')+'</div>';
  }
  html+=salCmpHtml(unit);
  box.innerHTML=html;
  salOverview();
}
function salCmpCompany(code){
  var d=salData(); if(!d||!code)return null;
  for(var i=0;i<d.companies.length;i++)if(d.companies[i][0]===code)return d.companies[i];
  return null;
}
function salCmpPick(side,val){
  var m=String(val||'').match(/\\d{4,6}/); if(!m)return;
  if(side==='A')SAL.cmpA=m[0]; else SAL.cmpB=m[0];
  try{localStorage.setItem('life-salary-cmp',SAL.cmpA+','+SAL.cmpB);}catch(e){}
  salRender();
}
function salCmpHtml(unit){
  var d=salData(); if(!d)return '';
  var A=salCmpCompany(SAL.cmpA),B=salCmpCompany(SAL.cmpB);
  var opts=d.companies.map(function(c){
    return '<option value="'+c[0]+' '+salEsc(c[1])+'"></option>';}).join('');
  function inp(side,c){
    return '<input class="search" style="margin:0;flex:1 1 180px" list="sal-cmp-list" '
      +'placeholder="搜尋公司'+side+'（代號或名稱）" value="'+(c?c[0]+' '+salEsc(c[1]):'')+'" '
      +'onchange="salCmpPick(\\''+side+'\\',this.value)" aria-label="比較公司'+side+'">';
  }
  var html='<div class="section">兩家公司薪資比較</div>'
    +'<div class="sal-controls">'+inp('A',A)+inp('B',B)
    +'<datalist id="sal-cmp-list">'+opts+'</datalist></div>';
  if(!A||!B){
    return html+'<div class="card"><div class="note">選兩家公司（輸入代號或名稱後點選建議）並排比較平均/中位薪資、員工人數與年增率。</div></div>';
  }
  function diff(a,b){
    if(a==null||b==null||!b)return '—';
    var v=Math.round((a/b-1)*100);
    return '<span class="'+(v>=0?'pos':'neg')+'">'+(v>=0?'+':'')+v+'%</span>';
  }
  function row(label,va,vb,df){
    return '<tr><td><b>'+label+'</b></td><td>'+va+'</td><td>'+vb+'</td><td>'+df+'</td></tr>';
  }
  html+='<div class="tblwrap"><table><tr><th>項目</th>'
    +'<th>'+salEsc(A[1])+'（'+A[0]+'）</th><th>'+salEsc(B[1])+'（'+B[0]+'）</th><th>A 比 B</th></tr>'
    +row('所屬行業',salEsc(d.mops_industries[A[2]])+' · '+(A[3]?'上櫃':'上市'),
         salEsc(d.mops_industries[B[2]])+' · '+(B[3]?'上櫃':'上市'),'—')
    +row('非主管平均'+unit,salFmt(A[5]?A[5]*1000:null),salFmt(B[5]?B[5]*1000:null),diff(A[5],B[5]))
    +row('非主管中位數'+unit,salFmt(A[7]?A[7]*1000:null),salFmt(B[7]?B[7]*1000:null),diff(A[7],B[7]))
    +row('員工人數',(A[4]?A[4].toLocaleString('en-US'):'—'),(B[4]?B[4].toLocaleString('en-US'):'—'),diff(A[4],B[4]))
    +row('平均年增率',(A[6]==null?'—':(A[6]>=0?'+':'')+A[6]+'%'),
         (B[6]==null?'—':(B[6]>=0?'+':'')+B[6]+'%'),
         (A[6]==null||B[6]==null?'—':((A[6]-B[6]>=0?'+':'')+Math.round((A[6]-B[6])*10)/10+' 個百分點')))
    +'</table></div>'
    +'<div class="note">公開資訊觀測站 '+salEsc(d.company_label)+'，非主管全職員工、含獎金紅利；'
    +'月薪模式為年薪÷12 攤提。平均受高薪與人力結構影響，建議平均與中位數一起看。</div>';
  return html;
}
function salRender(){
  var d=salData(); var box=document.getElementById('sal-body'); if(!d||!box)return;
  if(SAL.view==='occupation'){salRenderOcc();return;}
  var ind=d.industries[SAL.ind]||d.industries[0];
  var own=salOwnAnnual();
  var medianTwd=ind.median_wan*10000, meanTwd=ind.mean_wan*10000;
  var dec=salScaledDeciles(ind);
  var unit=SAL.mode==='annual'?'年薪':'月薪（年薪÷12）';
  document.querySelectorAll('#sal-mode button').forEach(function(b){
    b.classList.toggle('on',b.dataset.m===SAL.mode);});
  var ownInput=document.getElementById('sal-own-input');
  if(ownInput&&document.activeElement!==ownInput){
    ownInput.value=own?(SAL.mode==='annual'?Math.round(own/10000*10)/10:Math.round(own/12)):'';
    ownInput.placeholder=SAL.mode==='annual'?'你的年薪（萬元）':'你的月薪（元，含獎金攤提）';
  }
  var html='';
  html+='<div class="grid">'
    +'<div class="card"><div class="label">行業中位數'+unit+'（一半人高於、一半人低於）</div>'
    +'<div class="sal-big">'+salFmt(medianTwd)+'</div>'
    +'<div class="note">'+salEsc(d.annual_label)+'</div></div>'
    +'<div class="card"><div class="label">行業平均數'+unit+'（被高薪拉高，僅供參考）</div>'
    +'<div class="sal-big">'+salFmt(meanTwd)+'</div>'
    +'<div class="note">平均比中位數高 '+Math.round((meanTwd/medianTwd-1)*100)+'%，看自己位置請以中位數為主</div></div>'
    +'<div class="card"><div class="label">每月經常性薪資中位數（固定月薪，不含獎金紅利）</div>'
    +'<div class="sal-big">NT$ '+ind.monthly_median.toLocaleString('en-US')+'</div>'
    +'<div class="note">'+salEsc(d.monthly_label)+'</div></div>'
    +'</div>';
  /* 分佈條 */
  var lo=dec[0]*0.55, hi=dec[8]*1.9;
  function pos(v){return Math.max(0,Math.min(100,(Math.log(v)-Math.log(lo))/(Math.log(hi)-Math.log(lo))*100));}
  html+='<div class="card" style="margin-top:12px"><div class="label">薪資分佈（估算：整體十分位數形狀按本行業中位數縮放）</div>'
    +'<div class="sal-bar">'
    +'<div class="sal-mark" style="left:'+pos(dec[0])+'%"><span>D1 '+salFmt(dec[0])+'</span></div>'
    +'<div class="sal-mark" style="left:'+pos(dec[4])+'%"><span>中位 '+salFmt(dec[4])+'</span></div>'
    +'<div class="sal-mark" style="left:'+pos(dec[8])+'%"><span>D9 '+salFmt(dec[8])+'</span></div>'
    +(own?'<div class="sal-me" style="left:'+pos(own)+'%"><span>你</span></div>':'')
    +'</div>'
    +'<div class="note">D1＝10% 的人低於此數；D9＝10% 的人高於此數。主計總處只公布整體十分位數，行業分佈為形狀縮放估算，不是官方行業十分位數。</div>';
  if(own){
    var pct=salPercentile(ind,own);
    var vsMed=Math.round((own/medianTwd-1)*100);
    var vsMean=Math.round((own/meanTwd-1)*100);
    var comps=salCompanies(ind).filter(function(c){return c[5];});
    var beat=comps.filter(function(c){return c[5]*1000<own;}).length;
    html+='<div class="value" style="font-size:19px;margin-top:10px">你的'+unit+'約高於本行業 '+pct+'% 的受僱員工（估算）</div>'
      +'<div class="note">比行業中位數 '+(vsMed>=0?'高':'低')+' '+Math.abs(vsMed)+'%，比平均數 '+(vsMean>=0?'高':'低')+' '+Math.abs(vsMean)+'%'
      +(comps.length?'；高於本行業 '+beat+' / '+comps.length+' 家上市櫃公司的非主管平均年薪（'+Math.round(beat/comps.length*100)+'%）':'')
      +'。</div>';
  }else{
    html+='<div class="note" style="margin-top:10px">在上方輸入你的薪資，這裡會顯示你落在本行業第幾百分位。輸入只存在這台裝置的瀏覽器，不會上傳。</div>';
  }
  html+='</div>';
  /* 公司表 */
  var comps=salCompanies(ind);
  var q=SAL.q.trim();
  var shown=comps.filter(function(c){return !q||c[0].indexOf(q)>=0||c[1].indexOf(q)>=0;});
  shown.sort(function(a,b){
    if(SAL.sort==='name')return a[0]<b[0]?-1:1;
    if(SAL.sort==='median')return (b[7]||0)-(a[7]||0);
    if(SAL.sort==='emp')return (b[4]||0)-(a[4]||0);
    return (b[5]||0)-(a[5]||0);
  });
  html+='<div class="section">本行業公司薪資（上市櫃非主管全職員工，'+salEsc(d.company_label)+'）</div>';
  if(ind.note)html+='<div class="note" style="margin-bottom:8px">'+salEsc(ind.note)+'</div>';
  if(!comps.length){
    html+='<div class="card"><div class="note">這個行業在上市櫃沒有對應產業分類，沒有公司層資料；行業層數據仍可參考。</div></div>';
  }else{
    html+='<div class="sal-controls"><input class="search" style="margin:0;flex:1 1 200px" id="sal-q" placeholder="搜尋公司代號或名稱" value="'+salEsc(SAL.q)+'" oninput="salSearch(this.value)">'
      +'<select id="sal-sort" onchange="salSort(this.value)" aria-label="排序">'
      +'<option value="avg"'+(SAL.sort==='avg'?' selected':'')+'>平均薪資高到低</option>'
      +'<option value="median"'+(SAL.sort==='median'?' selected':'')+'>中位數高到低</option>'
      +'<option value="emp"'+(SAL.sort==='emp'?' selected':'')+'>員工人數多到少</option>'
      +'<option value="name"'+(SAL.sort==='name'?' selected':'')+'>公司代號</option></select></div>';
    var rows=shown.slice(0,50).map(function(c){
      var yoy=c[6]==null?'—':(c[6]>=0?'+':'')+c[6]+'%';
      var cls=c[6]==null?'':(c[6]>=0?'pos':'neg');
      return '<tr><td><b>'+salEsc(c[1])+'</b><div class="muted">'+c[0]+' · '+salEsc(d.mops_industries[c[2]])+' · '+(c[3]?'上櫃':'上市')+'</div></td>'
        +'<td><b>'+salFmt(c[5]?c[5]*1000:null)+'</b><div class="muted '+cls+'">年增 '+yoy+'</div></td>'
        +'<td>'+salFmt(c[7]?c[7]*1000:null)+'</td>'
        +'<td>'+(c[4]?c[4].toLocaleString('en-US'):'—')+'</td></tr>';
    }).join('');
    html+='<div class="tblwrap"><table><tr><th>公司</th><th>非主管平均'+unit+'</th><th>非主管中位數'+unit+'</th><th>員工人數</th></tr>'
      +rows+'</table></div>'
      +'<div class="note">共 '+comps.length+' 家'+(q?'，搜尋符合 '+shown.length+' 家':'')+'，顯示前 '+Math.min(50,shown.length)+' 家。公司平均含獎金、紅利與員工酬勞，排除經理人與部分工時；月薪模式為年薪÷12 攤提，不是每月實領。</div>';
  }
  html+=salCmpHtml(unit);
  box.innerHTML=html;
  salOverview();
}
function salOverview(){
  var d=salData(); var v=document.getElementById('sal-ov-value');
  var n=document.getElementById('sal-ov-note'); if(!d||!v||!n)return;
  var own=salOwnAnnual();
  if(SAL.view==='occupation'){
    var occ=salOcc();
    if(occ){
      v.textContent='目前看：'+occ[0]+' 平均年薪 '+(occ[3]?salFmtAnnual(occ[3]*10000):'—');
      n.textContent=own?('你的年薪約高於本職類 '+salOccPercentile(occ,own)+'% 受僱員工（估算）；點進去可換產業／職類／公司')
        :'點進去可換產業／職類／公司，輸入你的薪資與年資看百分位';
      return;
    }
  }
  var ind=d.industries[SAL.ind]||d.industries[0];
  v.textContent='目前看：'+ind.name.replace(/（.*?）/g,'')+' 中位年薪 '+salFmtAnnual(ind.median_wan*10000);
  n.textContent=own?('你的年薪約高於本行業 '+salPercentile(ind,own)+'% 受僱員工（估算）；點進去可換產業／職類／公司')
    :'點進去可換產業／職類／公司，輸入你的薪資看百分位';
}
function salIndustry(i){SAL.ind=parseInt(i,10)||0;localStorage.setItem('life-salary-industry',String(SAL.ind));salRender();}
function salMode(m){SAL.mode=m;localStorage.setItem('life-salary-mode',m);salRender();}
function salSort(s){SAL.sort=s;salRender();}
function salSearch(q){SAL.q=q;var el=document.getElementById('sal-q');var pos=el?el.selectionStart:null;salRender();var el2=document.getElementById('sal-q');if(el2){el2.focus();if(pos!=null)try{el2.setSelectionRange(pos,pos);}catch(e){}}}
function salOwnChange(){
  var el=document.getElementById('sal-own-input'); if(!el)return;
  var v=parseFloat(el.value);
  if(!v||v<=0){localStorage.removeItem('life-salary-own');}
  else localStorage.setItem('life-salary-own',String(SAL.mode==='annual'?v*10000:v*12));
  salRender();
}
function salOwnClear(){localStorage.removeItem('life-salary-own');salRender();}
function salView(v){
  SAL.view=(v==='occupation')?'occupation':'industry';
  localStorage.setItem('life-salary-view',SAL.view);
  salSyncControls(); salRender();
}
function salSyncControls(){
  document.querySelectorAll('#sal-view button').forEach(function(b){
    b.classList.toggle('on',b.dataset.v===SAL.view);});
  var ind=document.getElementById('sal-industry');
  var occBox=document.getElementById('sal-occ-box');
  var yrs=document.getElementById('sal-years');
  if(ind)ind.style.display=SAL.view==='industry'?'':'none';
  if(occBox)occBox.style.display=SAL.view==='occupation'?'':'none';
  if(yrs)yrs.style.display=SAL.view==='occupation'?'':'none';
}
function salOccPick(name){
  SAL.occ=name; localStorage.setItem('life-salary-occ',name); salRender();
}
function salOccPickIdx(i){
  var o=salOccList()[i]; if(o)salOccPick(o[0]);
}
function salOccSearch(q){
  SAL.occQ=q;
  if(SAL_ALIAS[q]){SAL.occ=SAL_ALIAS[q];localStorage.setItem('life-salary-occ',SAL.occ);}
  var el=document.getElementById('sal-occ-q'); var pos=el?el.selectionStart:null;
  salRender();
  var el2=document.getElementById('sal-occ-q');
  if(el2){el2.focus();if(pos!=null)try{el2.setSelectionRange(pos,pos);}catch(e){}}
}
function salYearsChange(){
  var el=document.getElementById('sal-years'); if(!el)return;
  SAL.years=el.value;
  if(el.value==='')localStorage.removeItem('life-salary-years');
  else localStorage.setItem('life-salary-years',el.value);
  salRender();
}
function initSalary(){
  var d=salData(); var sel=document.getElementById('sal-industry'); if(!sel)return;
  if(!d||!d.industries||!d.industries.length){
    sel.innerHTML='<option>薪資資料暫缺</option>';
    var b=document.getElementById('sal-body');
    if(b)b.innerHTML='<div class="note">薪資資料暫缺，下次重建會自動補上。</div>';
    return;
  }
  SAL.ind=parseInt(localStorage.getItem('life-salary-industry')||'0',10)||0;
  if(SAL.ind<0||SAL.ind>=d.industries.length)SAL.ind=0;
  SAL.mode=localStorage.getItem('life-salary-mode')==='monthly'?'monthly':'annual';
  SAL.view=localStorage.getItem('life-salary-view')==='occupation'?'occupation':'industry';
  var savedOcc=localStorage.getItem('life-salary-occ');
  if(savedOcc&&salOccList().some(function(o){return o[0]===savedOcc;}))SAL.occ=savedOcc;
  SAL.years=localStorage.getItem('life-salary-years')||'';
  var savedCmp=(localStorage.getItem('life-salary-cmp')||'').split(',');
  if(savedCmp.length===2&&salCmpCompany(savedCmp[0])&&salCmpCompany(savedCmp[1])){
    SAL.cmpA=savedCmp[0];SAL.cmpB=savedCmp[1];}
  var yrs=document.getElementById('sal-years');
  if(yrs)yrs.value=SAL.years;
  sel.innerHTML=d.industries.map(function(ind,i){
    return '<option value="'+i+'"'+(i===SAL.ind?' selected':'')+'>'+salEsc(ind.name)+'</option>';
  }).join('');
  salSyncControls();
  salRender();
}

var I18N = {"en": {"交通": "Transport", "收合細項": "Hide details", "今日高低溫": "Today hi/lo", "體感": "Feels like", "濕度": "Humidity", "風速": "Wind", "未來12小時（氣溫 · 降雨機率）": "Next 12 hours (temp · rain chance)", "未來7天（高低溫 · 降雨機率）": "Next 7 days (hi/lo · rain chance)", "降雨": "Rain", "先顯示台北資料；允許定位後自動改所在地區即時值。": "Taipei shown first; allow location for live local values.", "逐時預報暫缺，定位成功後即時載入。": "Hourly forecast unavailable; loads live after location.", "每日預報暫缺，定位成功後即時載入。": "Daily forecast unavailable; loads live after location.", "生活總覽": "Life Overview", "總覽": "Overview", "錢與房": "Money & Housing", "出行": "Travel", "娛樂": "Entertainment", "民生用品": "Daily Goods", "今日提醒": "Today's reminders", "今日無特別提醒": "No special reminders today", "點看細項": "Details", "點看趨勢": "Trend", "點看比分": "Scores", "點看比價": "Compare", "天氣": "Weather", "所在地區": "Your area", "未來12小時降雨機率最高": "Max rain chance next 12h", "允許定位後自動改顯示所在地區氣溫與降雨機率；未定位先顯示台北": "Allow location to show local temperature and rain chance; Taipei shown until then", "美元匯率": "USD exchange rate", "日圓": "JPY", "歐元": "EUR", "對台幣": "vs TWD", "國際油價（西德州原油）": "Crude oil (WTI)", "布蘭特": "Brent", "國際金價": "Gold price", "盎司": "oz", "桶": "barrel", "換算約": "≈", "錢（參考）": "per qian (ref.)", "便宜機票": "Cheap flights", "目前查到最低": "Lowest found now", "比平常跌最兇": "Biggest drops vs usual", "今日籃球": "Basketball today", "場": "games", "開頁後每分鐘即時刷新比分；台灣職籃與其他運動也在娛樂分頁": "Scores refresh every minute; Taiwan basketball and other sports in Entertainment", "娛樂精選": "Entertainment picks", "電影": "Movies", "部": "titles", "演唱會": "Concerts", "電影只挑大作／高評價；演唱會先列熱門場次，歌手名單之後再給。": "Only big or top-rated movies; popular concerts first, singer list later.", "市場 / 超市 / 百貨分欄比": "Market / supermarket / department store", "同品項換算單位價，點進去看三欄比價表。": "Unit prices compared across three channels.", "匯率趨勢（近90日）": "FX trend (90 days)", "油價趨勢（近90日）": "Oil trend (90 days)", "金價趨勢（近90日）": "Gold trend (90 days)", "近90日高": "90-day high", "低": "low", "目前距高點": "From high", "距低點": "from low", "利率（房貸 / 定存 / 信貸）": "Rates (mortgage / deposit / credit)", "房價指數 / 水電價 / 台灣零售油價": "House prices / utilities / Taiwan fuel", "住宅價格指數": "House price index", "地區": "Area", "指數": "Index", "季增減（比上一季）": "QoQ", "年增減（比去年同季）": "YoY", "全國": "Nationwide", "臺北市": "Taipei", "新北市": "New Taipei", "桃園市": "Taoyuan", "臺中市": "Taichung", "臺南市": "Tainan", "高雄市": "Kaohsiung", "新竹地區": "Hsinchu area", "電價（住宅，非夏月）": "Electricity (residential, non-summer)", "水價（台水供水區）": "Water (Taiwan Water area)", "元/度": "NT$/kWh or m³", "台灣零售油價（95無鉛）": "Taiwan fuel (95 unleaded)", "元/公升": "NT$/L", "國道壅塞": "Freeway congestion", "即時路況暫時抓不到": "Live traffic temporarily unavailable", "官方即時路況": "Official live traffic", "搜尋想去的國家或城市": "Search destination country or city", "搜尋國家或城市，例如：日本、東京、越南、澳洲": "Search country/city, e.g. Japan, Tokyo, Vietnam", "價格待更新": "Price pending", "待更新": "Pending", "資料暫缺": "Data unavailable", "來源": "Source", "設定檔資料": "Config data", "資料日期": "Data date", "日期待更新": "Date pending", "籃球（主要）": "Basketball (main)", "台灣職籃": "Taiwan basketball", "其他運動（搜尋隊伍或賽事）": "Other sports (search team/event)", "搜尋其他運動，例如：MLB、英超、隊伍名": "Search other sports, e.g. MLB, EPL, team", "電影精選（只挑大作 / 評價最好）": "Movie picks (big / best-rated)", "演唱會（先列熱門場次）": "Concerts (popular first)", "上映": "Release", "售票/來源": "Tickets/source", "民生用品比價（單位價）": "Daily goods unit-price comparison", "搜尋品項或通路，例如：雞蛋、全聯、市場、百貨": "Search item/channel, e.g. eggs, supermarket", "品項": "Item", "傳統市場": "Traditional market", "超市": "Supermarket", "百貨超市": "Department-store supermarket", "雞蛋": "Eggs", "鮮奶": "Milk", "青菜": "Vegetables", "衛生紙": "Toilet paper", "白米": "Rice", "豬肉": "Pork", "雞肉": "Chicken", "食用油": "Cooking oil", "牛肉": "Beef", "蘋果": "Apples", "香蕉": "Bananas", "馬鈴薯": "Potatoes", "洋蔥": "Onions", "豆腐": "Tofu", "醬油": "Soy sauce", "洗髮精": "Shampoo", "牙膏": "Toothpaste", "咖啡": "Coffee", "每顆": "each", "每公升": "per liter", "每公斤": "per kg", "每抽": "per sheet", "查無此品項。目前清單還沒有這個品項，可以請 Muse 新增查證後加入；先換個關鍵字試試。": "Item not in catalog yet. Ask Muse to research and add it; try another keyword.", "頁面產生時間": "Generated", "刷新方式：GitHub 每天 07:10、08:23、20:54（台北）重建整頁；國際新聞快照約每 30 分鐘更新、頁面每 15 分鐘自動讀取；天氣（定位後）與 NBA 比分開頁後即時刷新。總覽卡片都可以點，跳到對應分頁細項。每個數字都標來源與日期，抓不到就顯示資料暫缺，不編數字。": "Refresh: rebuilt daily 07:10/08:23/20:54 Taipei; weather (after location) and NBA scores refresh live. Cards are clickable. Every number shows source and date.", "平常價累積中（": "Usual price building (", "/3日）": "/3 days)", "近30日 ": "Last 30 days · ", "日中位數": "-day median", "暫定基準": "Provisional baseline", "正式基準": "Formal baseline", "平常價基準怎麼算？": "How the usual-price baseline works", "台北出發來回含稅；平常價累積中，滿3日啟用暫定基準。": "Round-trip from Taipei, tax incl.; usual-price baseline building (provisional at 3 days)."}, "vi": {"交通": "Giao thông", "收合細項": "Thu gọn", "今日高低溫": "Cao/thấp hôm nay", "體感": "Cảm giác", "濕度": "Độ ẩm", "風速": "Gió", "未來12小時（氣溫 · 降雨機率）": "12 giờ tới (nhiệt độ · khả năng mưa)", "未來7天（高低溫 · 降雨機率）": "7 ngày tới (cao/thấp · khả năng mưa)", "降雨": "Mưa", "先顯示台北資料；允許定位後自動改所在地區即時值。": "Hiện Đài Bắc trước; cho phép vị trí để xem tại chỗ.", "逐時預報暫缺，定位成功後即時載入。": "Chưa có dự báo theo giờ; tải trực tiếp sau khi có vị trí.", "每日預報暫缺，定位成功後即時載入。": "Chưa có dự báo ngày; tải trực tiếp sau khi có vị trí.", "生活總覽": "Tổng quan cuộc sống", "總覽": "Tổng quan", "錢與房": "Tiền & Nhà", "出行": "Di chuyển", "娛樂": "Giải trí", "民生用品": "Hàng thiết yếu", "今日提醒": "Nhắc nhở hôm nay", "今日無特別提醒": "Hôm nay không có nhắc nhở đặc biệt", "點看細項": "Chi tiết", "點看趨勢": "Xu hướng", "點看比分": "Tỷ số", "點看比價": "So sánh giá", "天氣": "Thời tiết", "所在地區": "Khu vực của bạn", "未來12小時降雨機率最高": "Khả năng mưa cao nhất 12 giờ tới", "允許定位後自動改顯示所在地區氣溫與降雨機率；未定位先顯示台北": "Cho phép vị trí để xem nhiệt độ và khả năng mưa tại chỗ; chưa có vị trí thì hiện Đài Bắc", "美元匯率": "Tỷ giá USD", "日圓": "JPY", "歐元": "EUR", "對台幣": "so với TWD", "國際油價（西德州原油）": "Dầu thô (WTI)", "布蘭特": "Brent", "國際金價": "Giá vàng", "盎司": "oz", "桶": "thùng", "換算約": "≈", "錢（參考）": "mỗi chỉ (tham khảo)", "便宜機票": "Vé máy bay rẻ", "目前查到最低": "Thấp nhất hiện tìm thấy", "比平常跌最兇": "Giảm mạnh nhất so với thường", "今日籃球": "Bóng rổ hôm nay", "場": "trận", "開頁後每分鐘即時刷新比分；台灣職籃與其他運動也在娛樂分頁": "Tỷ số cập nhật mỗi phút; bóng rổ Đài Loan và môn khác ở Giải trí", "娛樂精選": "Giải trí chọn lọc", "電影": "Phim", "部": "phim", "演唱會": "Hòa nhạc", "電影只挑大作／高評價；演唱會先列熱門場次，歌手名單之後再給。": "Chỉ phim lớn/đánh giá cao; hòa nhạc phổ biến trước, danh sách ca sĩ sau.", "市場 / 超市 / 百貨分欄比": "Chợ / siêu thị / trung tâm thương mại", "同品項換算單位價，點進去看三欄比價表。": "So sánh giá đơn vị ba kênh.", "匯率趨勢（近90日）": "Xu hướng tỷ giá (90 ngày)", "油價趨勢（近90日）": "Xu hướng dầu (90 ngày)", "金價趨勢（近90日）": "Xu hướng vàng (90 ngày)", "近90日高": "Cao nhất 90 ngày", "低": "thấp", "目前距高點": "So với đỉnh", "距低點": "so với đáy", "利率（房貸 / 定存 / 信貸）": "Lãi suất (vay nhà / tiền gửi / tín dụng)", "房價指數 / 水電價 / 台灣零售油價": "Giá nhà / điện nước / xăng Đài Loan", "住宅價格指數": "Chỉ số giá nhà", "地區": "Khu vực", "指數": "Chỉ số", "季增減（比上一季）": "So với quý trước", "年增減（比去年同季）": "So với cùng kỳ năm trước", "全國": "Toàn quốc", "臺北市": "Đài Bắc", "新北市": "Tân Đài Bắc", "桃園市": "Đào Viên", "臺中市": "Đài Trung", "臺南市": "Đài Nam", "高雄市": "Cao Hùng", "新竹地區": "Khu vực Tân Trúc", "電價（住宅，非夏月）": "Điện (hộ gia đình, ngoài hè)", "水價（台水供水區）": "Nước (khu vực Taiwan Water)", "元/度": "NT$/đơn vị", "台灣零售油價（95無鉛）": "Xăng Đài Loan (95)", "元/公升": "NT$/lít", "國道壅塞": "Ùn tắc cao tốc", "即時路況暫時抓不到": "Chưa lấy được giao thông trực tiếp", "官方即時路況": "Giao thông chính thức", "搜尋想去的國家或城市": "Tìm quốc gia hoặc thành phố", "搜尋國家或城市，例如：日本、東京、越南、澳洲": "Tìm quốc gia/thành phố, vd Nhật Bản, Tokyo", "價格待更新": "Giá chờ cập nhật", "待更新": "Chờ cập nhật", "資料暫缺": "Thiếu dữ liệu", "來源": "Nguồn", "設定檔資料": "Dữ liệu cấu hình", "資料日期": "Ngày dữ liệu", "日期待更新": "Ngày chờ cập nhật", "籃球（主要）": "Bóng rổ (chính)", "台灣職籃": "Bóng rổ Đài Loan", "其他運動（搜尋隊伍或賽事）": "Môn khác (tìm đội/sự kiện)", "搜尋其他運動，例如：MLB、英超、隊伍名": "Tìm môn khác, vd MLB, Ngoại hạng Anh", "電影精選（只挑大作 / 評價最好）": "Phim chọn lọc (lớn/đánh giá cao)", "演唱會（先列熱門場次）": "Hòa nhạc (phổ biến trước)", "上映": "Khởi chiếu", "售票/來源": "Vé/nguồn", "民生用品比價（單位價）": "So sánh giá đơn vị hàng thiết yếu", "搜尋品項或通路，例如：雞蛋、全聯、市場、百貨": "Tìm mặt hàng/kênh, vd trứng, siêu thị", "品項": "Mặt hàng", "傳統市場": "Chợ truyền thống", "超市": "Siêu thị", "百貨超市": "Siêu thị trung tâm thương mại", "雞蛋": "Trứng", "鮮奶": "Sữa tươi", "青菜": "Rau", "衛生紙": "Giấy vệ sinh", "白米": "Gạo", "豬肉": "Thịt heo", "雞肉": "Thịt gà", "食用油": "Dầu ăn", "牛肉": "Thịt bò", "蘋果": "Táo", "香蕉": "Chuối", "馬鈴薯": "Khoai tây", "洋蔥": "Hành tây", "豆腐": "Đậu phụ", "醬油": "Nước tương", "洗髮精": "Dầu gội", "牙膏": "Kem đánh răng", "咖啡": "Cà phê", "每顆": "mỗi quả", "每公升": "mỗi lít", "每公斤": "mỗi kg", "每抽": "mỗi tờ", "查無此品項。目前清單還沒有這個品項，可以請 Muse 新增查證後加入；先換個關鍵字試試。": "Chưa có mặt hàng này. Hãy nhờ Muse tra cứu và thêm; thử từ khóa khác.", "頁面產生時間": "Tạo lúc", "刷新方式：GitHub 每天 07:10、08:23、20:54（台北）重建整頁；天氣（定位後）與 NBA 比分開頁後即時刷新。總覽卡片都可以點，跳到對應分頁細項。每個數字都標來源與日期，抓不到就顯示資料暫缺，不編數字。": "Cập nhật: dựng lại 07:10/08:23/20:54 giờ Đài Bắc; thời tiết và NBA cập nhật trực tiếp. Thẻ bấm được. Mọi số đều có nguồn và ngày.", "平常價累積中（": "Đang tích lũy giá thường (", "/3日）": "/3 ngày)", "近30日 ": "30 ngày qua · ", "日中位數": " ngày (trung vị)", "暫定基準": "Mốc tạm thời", "正式基準": "Mốc chính thức", "平常價基準怎麼算？": "Cách tính giá thường", "台北出發來回含稅；平常價累積中，滿3日啟用暫定基準。": "Khứ hồi từ Đài Bắc, gồm thuế; đang tích lũy giá thường (3 ngày dùng mốc tạm)."}, "th": {"交通": "การเดินทาง", "收合細項": "ซ่อนรายละเอียด", "今日高低溫": "สูงสุด/ต่ำสุดวันนี้", "體感": "รู้สึกเหมือน", "濕度": "ความชื้น", "風速": "ลม", "未來12小時（氣溫 · 降雨機率）": "12 ชม. ข้างหน้า (อุณหภูมิ · โอกาสฝน)", "未來7天（高低溫 · 降雨機率）": "7 วันข้างหน้า (สูงสุด/ต่ำสุด · โอกาสฝน)", "降雨": "ฝน", "先顯示台北資料；允許定位後自動改所在地區即時值。": "แสดงไทเปก่อน; อนุญาตตำแหน่งเพื่อดูข้อมูลพื้นที่สด", "逐時預報暫缺，定位成功後即時載入。": "ไม่มีพยากรณ์รายชั่วโมง; โหลดสดหลังระบุตำแหน่ง", "每日預報暫缺，定位成功後即時載入。": "ไม่มีพยากรณ์รายวัน; โหลดสดหลังระบุตำแหน่ง", "生活總覽": "ภาพรวมชีวิต", "總覽": "ภาพรวม", "錢與房": "เงินและที่อยู่อาศัย", "出行": "การเดินทาง", "娛樂": "บันเทิง", "民生用品": "สินค้าจำเป็น", "今日提醒": "แจ้งเตือนวันนี้", "今日無特別提醒": "วันนี้ไม่มีแจ้งเตือนพิเศษ", "點看細項": "รายละเอียด", "點看趨勢": "แนวโน้ม", "點看比分": "คะแนน", "點看比價": "เปรียบเทียบราคา", "天氣": "สภาพอากาศ", "所在地區": "พื้นที่ของคุณ", "未來12小時降雨機率最高": "โอกาสฝนสูงสุด 12 ชม. ข้างหน้า", "允許定位後自動改顯示所在地區氣溫與降雨機率；未定位先顯示台北": "อนุญาตตำแหน่งเพื่อดูอุณหภูมิและโอกาสฝนในพื้นที่; หากยังไม่มีจะแสดงไทเป", "美元匯率": "อัตราแลกเปลี่ยน USD", "日圓": "JPY", "歐元": "EUR", "對台幣": "เทียบ TWD", "國際油價（西德州原油）": "น้ำมันดิบ (WTI)", "布蘭特": "Brent", "國際金價": "ราคาทอง", "盎司": "ออนซ์", "桶": "บาร์เรล", "換算約": "≈", "錢（參考）": "ต่อเฉียน (อ้างอิง)", "便宜機票": "ตั๋วเครื่องบินราคาถูก", "目前查到最低": "ถูกสุดที่พบตอนนี้", "比平常跌最兇": "ลดลงมากสุดเทียบราคาปกติ", "今日籃球": "บาสเกตบอลวันนี้", "場": "เกม", "開頁後每分鐘即時刷新比分；台灣職籃與其他運動也在娛樂分頁": "คะแนนอัปเดตทุกนาที; บาสไต้หวันและกีฬาอื่นในบันเทิง", "娛樂精選": "บันเทิงแนะนำ", "電影": "ภาพยนตร์", "部": "เรื่อง", "演唱會": "คอนเสิร์ต", "電影只挑大作／高評價；演唱會先列熱門場次，歌手名單之後再給。": "เฉพาะหนังใหญ่/คะแนนสูง; คอนเสิร์ตยอดนิยมก่อน รายชื่อนักร้องทีหลัง", "市場 / 超市 / 百貨分欄比": "ตลาด / ซูเปอร์มาร์เก็ต / ห้างสรรพสินค้า", "同品項換算單位價，點進去看三欄比價表。": "เปรียบเทียบราคาต่อหน่วยสามช่องทาง", "匯率趨勢（近90日）": "แนวโน้มค่าเงิน (90 วัน)", "油價趨勢（近90日）": "แนวโน้มน้ำมัน (90 วัน)", "金價趨勢（近90日）": "แนวโน้มทอง (90 วัน)", "近90日高": "สูงสุด 90 วัน", "低": "ต่ำสุด", "目前距高點": "จากจุดสูงสุด", "距低點": "จากจุดต่ำสุด", "利率（房貸 / 定存 / 信貸）": "อัตราดอกเบี้ย (บ้าน/ฝาก/สินเชื่อ)", "房價指數 / 水電價 / 台灣零售油價": "ราคาบ้าน / ค่าสาธารณูปโภค / น้ำมันไต้หวัน", "住宅價格指數": "ดัชนีราคาบ้าน", "地區": "พื้นที่", "指數": "ดัชนี", "季增減（比上一季）": "เทียบไตรมาสก่อน", "年增減（比去年同季）": "เทียบปีก่อน", "全國": "ทั่วประเทศ", "臺北市": "ไทเป", "新北市": "นิวไทเป", "桃園市": "เถาหยวน", "臺中市": "ไถจง", "臺南市": "ไถหนาน", "高雄市": "เกาสง", "新竹地區": "พื้นที่ซินจู๋", "電價（住宅，非夏月）": "ค่าไฟ (บ้านพัก ไม่ใช่ฤดูร้อน)", "水價（台水供水區）": "ค่าน้ำ (เขต Taiwan Water)", "元/度": "NT$/หน่วย", "台灣零售油價（95無鉛）": "น้ำมันไต้หวัน (95)", "元/公升": "NT$/ลิตร", "國道壅塞": "รถติดทางด่วน", "即時路況暫時抓不到": "ดึงข้อมูลจราจรสดไม่ได้ชั่วคราว", "官方即時路況": "จราจรทางการ", "搜尋想去的國家或城市": "ค้นหาประเทศหรือเมือง", "搜尋國家或城市，例如：日本、東京、越南、澳洲": "ค้นหาประเทศ/เมือง เช่น ญี่ปุ่น โตเกียว", "價格待更新": "ราคารออัปเดต", "待更新": "รออัปเดต", "資料暫缺": "ไม่มีข้อมูล", "來源": "แหล่งที่มา", "設定檔資料": "ข้อมูลตั้งค่า", "資料日期": "วันที่ข้อมูล", "日期待更新": "วันที่รออัปเดต", "籃球（主要）": "บาสเกตบอล (หลัก)", "台灣職籃": "บาสเกตบอลไต้หวัน", "其他運動（搜尋隊伍或賽事）": "กีฬาอื่น (ค้นหาทีม/รายการ)", "搜尋其他運動，例如：MLB、英超、隊伍名": "ค้นหากีฬาอื่น เช่น MLB พรีเมียร์ลีก", "電影精選（只挑大作 / 評價最好）": "หนังแนะนำ (ใหญ่/คะแนนสูง)", "演唱會（先列熱門場次）": "คอนเสิร์ต (ยอดนิยมก่อน)", "上映": "เข้าฉาย", "售票/來源": "ตั๋ว/แหล่งที่มา", "民生用品比價（單位價）": "เปรียบเทียบราคาต่อหน่วยสินค้าจำเป็น", "搜尋品項或通路，例如：雞蛋、全聯、市場、百貨": "ค้นหาสินค้า/ช่องทาง เช่น ไข่ ซูเปอร์มาร์เก็ต", "品項": "สินค้า", "傳統市場": "ตลาดสด", "超市": "ซูเปอร์มาร์เก็ต", "百貨超市": "ซูเปอร์มาร์เก็ตในห้าง", "雞蛋": "ไข่", "鮮奶": "นมสด", "青菜": "ผัก", "衛生紙": "กระดาษชำระ", "白米": "ข้าวสาร", "豬肉": "หมู", "雞肉": "ไก่", "食用油": "น้ำมันพืช", "牛肉": "เนื้อวัว", "蘋果": "แอปเปิล", "香蕉": "กล้วย", "馬鈴薯": "มันฝรั่ง", "洋蔥": "หัวหอม", "豆腐": "เต้าหู้", "醬油": "ซีอิ๊ว", "洗髮精": "แชมพู", "牙膏": "ยาสีฟัน", "咖啡": "กาแฟ", "每顆": "ต่อฟอง/ลูก", "每公升": "ต่อลิตร", "每公斤": "ต่อกก.", "每抽": "ต่อแผ่น", "查無此品項。目前清單還沒有這個品項，可以請 Muse 新增查證後加入；先換個關鍵字試試。": "ยังไม่มีสินค้านี้ ให้ Muse ค้นและเพิ่ม หรือลองคำอื่น", "頁面產生時間": "สร้างเมื่อ", "刷新方式：GitHub 每天 07:10、08:23、20:54（台北）重建整頁；天氣（定位後）與 NBA 比分開頁後即時刷新。總覽卡片都可以點，跳到對應分頁細項。每個數字都標來源與日期，抓不到就顯示資料暫缺，不編數字。": "อัปเดต: สร้างใหม่ 07:10/08:23/20:54 เวลาไทเป; สภาพอากาศและ NBA อัปเดตสด การ์ดกดได้ ทุกตัวเลขมีแหล่งและวันที่", "平常價累積中（": "กำลังสะสมราคาปกติ (", "/3日）": "/3 วัน)", "近30日 ": "30 วันล่าสุด · ", "日中位數": " วัน (ค่ามัธยฐาน)", "暫定基準": "เกณฑ์ชั่วคราว", "正式基準": "เกณฑ์ทางการ", "平常價基準怎麼算？": "วิธีคำนวณราคาปกติ", "台北出發來回含稅；平常價累積中，滿3日啟用暫定基準。": "ไป-กลับจากไทเป รวมภาษี; กำลังสะสมราคาปกติ (ครบ 3 วันใช้เกณฑ์ชั่วคราว)"}, "es": {"交通": "Transporte", "收合細項": "Ocultar detalles", "今日高低溫": "Máx/mín hoy", "體感": "Sensación", "濕度": "Humedad", "風速": "Viento", "未來12小時（氣溫 · 降雨機率）": "Próximas 12 h (temp. · prob. lluvia)", "未來7天（高低溫 · 降雨機率）": "Próximos 7 días (máx/mín · prob. lluvia)", "降雨": "Lluvia", "先顯示台北資料；允許定位後自動改所在地區即時值。": "Primero Taipéi; permite ubicación para datos locales en vivo.", "逐時預報暫缺，定位成功後即時載入。": "Sin pronóstico por hora; carga en vivo tras ubicar.", "每日預報暫缺，定位成功後即時載入。": "Sin pronóstico diario; carga en vivo tras ubicar.", "生活總覽": "Resumen de vida", "總覽": "Resumen", "錢與房": "Dinero y vivienda", "出行": "Viajes", "娛樂": "Entretenimiento", "民生用品": "Productos diarios", "今日提醒": "Recordatorios de hoy", "今日無特別提醒": "Sin recordatorios especiales hoy", "點看細項": "Detalles", "點看趨勢": "Tendencia", "點看比分": "Marcadores", "點看比價": "Comparar precios", "天氣": "Clima", "所在地區": "Tu zona", "未來12小時降雨機率最高": "Prob. máx. de lluvia 12 h", "允許定位後自動改顯示所在地區氣溫與降雨機率；未定位先顯示台北": "Permite la ubicación para ver temperatura y lluvia local; mientras tanto, Taipéi", "美元匯率": "Tipo de cambio USD", "日圓": "JPY", "歐元": "EUR", "對台幣": "frente a TWD", "國際油價（西德州原油）": "Petróleo (WTI)", "布蘭特": "Brent", "國際金價": "Precio del oro", "盎司": "onza", "桶": "barril", "換算約": "≈", "錢（參考）": "por qian (ref.)", "便宜機票": "Vuelos baratos", "目前查到最低": "Más barato encontrado", "比平常跌最兇": "Mayores caídas vs habitual", "今日籃球": "Baloncesto hoy", "場": "partidos", "開頁後每分鐘即時刷新比分；台灣職籃與其他運動也在娛樂分頁": "Marcadores cada minuto; baloncesto de Taiwán y otros deportes en Entretenimiento", "娛樂精選": "Entretenimiento destacado", "電影": "Películas", "部": "títulos", "演唱會": "Conciertos", "電影只挑大作／高評價；演唱會先列熱門場次，歌手名單之後再給。": "Solo películas grandes o mejor valoradas; conciertos populares primero.", "市場 / 超市 / 百貨分欄比": "Mercado / supermercado / grandes almacenes", "同品項換算單位價，點進去看三欄比價表。": "Precios por unidad en tres canales.", "匯率趨勢（近90日）": "Tendencia FX (90 días)", "油價趨勢（近90日）": "Tendencia petróleo (90 días)", "金價趨勢（近90日）": "Tendencia oro (90 días)", "近90日高": "Máx. 90 días", "低": "mín.", "目前距高點": "Desde el máximo", "距低點": "desde el mínimo", "利率（房貸 / 定存 / 信貸）": "Tasas (hipoteca / depósito / crédito)", "房價指數 / 水電價 / 台灣零售油價": "Vivienda / servicios / combustible Taiwán", "住宅價格指數": "Índice de precios de vivienda", "地區": "Zona", "指數": "Índice", "季增減（比上一季）": "Trimestral", "年增減（比去年同季）": "Interanual", "全國": "Nacional", "臺北市": "Taipéi", "新北市": "Nuevo Taipéi", "桃園市": "Taoyuan", "臺中市": "Taichung", "臺南市": "Tainan", "高雄市": "Kaohsiung", "新竹地區": "Zona de Hsinchu", "電價（住宅，非夏月）": "Electricidad (residencial)", "水價（台水供水區）": "Agua (Taiwan Water)", "元/度": "NT$/unidad", "台灣零售油價（95無鉛）": "Combustible Taiwán (95)", "元/公升": "NT$/L", "國道壅塞": "Congestión en autopista", "即時路況暫時抓不到": "Tráfico en vivo no disponible", "官方即時路況": "Tráfico oficial", "搜尋想去的國家或城市": "Buscar país o ciudad", "搜尋國家或城市，例如：日本、東京、越南、澳洲": "Buscar país/ciudad, ej. Japón, Tokio", "價格待更新": "Precio pendiente", "待更新": "Pendiente", "資料暫缺": "Datos no disponibles", "來源": "Fuente", "設定檔資料": "Datos de configuración", "資料日期": "Fecha de datos", "日期待更新": "Fecha pendiente", "籃球（主要）": "Baloncesto (principal)", "台灣職籃": "Baloncesto de Taiwán", "其他運動（搜尋隊伍或賽事）": "Otros deportes (buscar)", "搜尋其他運動，例如：MLB、英超、隊伍名": "Buscar otros deportes, ej. MLB", "電影精選（只挑大作 / 評價最好）": "Películas (grandes/mejor valoradas)", "演唱會（先列熱門場次）": "Conciertos (populares primero)", "上映": "Estreno", "售票/來源": "Entradas/fuente", "民生用品比價（單位價）": "Comparación de precios por unidad", "搜尋品項或通路，例如：雞蛋、全聯、市場、百貨": "Buscar producto/canal, ej. huevos", "品項": "Producto", "傳統市場": "Mercado tradicional", "超市": "Supermercado", "百貨超市": "Supermercado de grandes almacenes", "雞蛋": "Huevos", "鮮奶": "Leche", "青菜": "Verduras", "衛生紙": "Papel higiénico", "白米": "Arroz", "豬肉": "Cerdo", "雞肉": "Pollo", "食用油": "Aceite de cocina", "牛肉": "Carne de res", "蘋果": "Manzanas", "香蕉": "Plátanos", "馬鈴薯": "Papas", "洋蔥": "Cebollas", "豆腐": "Tofu", "醬油": "Salsa de soja", "洗髮精": "Champú", "牙膏": "Pasta dental", "咖啡": "Café", "每顆": "cada uno", "每公升": "por litro", "每公斤": "por kg", "每抽": "por hoja", "查無此品項。目前清單還沒有這個品項，可以請 Muse 新增查證後加入；先換個關鍵字試試。": "Producto aún no catalogado. Pide a Muse que lo investigue y añada.", "頁面產生時間": "Generado", "刷新方式：GitHub 每天 07:10、08:23、20:54（台北）重建整頁；天氣（定位後）與 NBA 比分開頁後即時刷新。總覽卡片都可以點，跳到對應分頁細項。每個數字都標來源與日期，抓不到就顯示資料暫缺，不編數字。": "Actualización: reconstruido 07:10/08:23/20:54 Taipéi; clima y NBA en vivo. Tarjetas clicables.", "平常價累積中（": "Precio habitual en acumulación (", "/3日）": "/3 días)", "近30日 ": "Últimos 30 días · ", "日中位數": " días (mediana)", "暫定基準": "Base provisional", "正式基準": "Base formal", "平常價基準怎麼算？": "Cómo se calcula el precio habitual", "台北出發來回含稅；平常價累積中，滿3日啟用暫定基準。": "Ida y vuelta desde Taipéi, impuestos incl.; precio habitual en acumulación (provisional a los 3 días)."}, "de": {"交通": "Verkehr", "收合細項": "Details ausblenden", "今日高低溫": "Heute Hoch/Tief", "體感": "Gefühlt", "濕度": "Feuchte", "風速": "Wind", "未來12小時（氣溫 · 降雨機率）": "Nächste 12 Std. (Temp. · Regenwahrsch.)", "未來7天（高低溫 · 降雨機率）": "Nächste 7 Tage (Hoch/Tief · Regenwahrsch.)", "降雨": "Regen", "先顯示台北資料；允許定位後自動改所在地區即時值。": "Zuerst Taipeh; Standort erlauben für Live-Werte vor Ort.", "逐時預報暫缺，定位成功後即時載入。": "Stundenprognose fehlt; lädt live nach Standort.", "每日預報暫缺，定位成功後即時載入。": "Tagesprognose fehlt; lädt live nach Standort.", "生活總覽": "Lebensübersicht", "總覽": "Übersicht", "錢與房": "Geld & Wohnen", "出行": "Unterwegs", "娛樂": "Unterhaltung", "民生用品": "Alltagsgüter", "今日提醒": "Heutige Hinweise", "今日無特別提醒": "Heute keine besonderen Hinweise", "點看細項": "Details", "點看趨勢": "Trend", "點看比分": "Ergebnisse", "點看比價": "Preise vergleichen", "天氣": "Wetter", "所在地區": "Ihre Region", "未來12小時降雨機率最高": "Max. Regenwahrscheinlichkeit 12 Std.", "允許定位後自動改顯示所在地區氣溫與降雨機率；未定位先顯示台北": "Standort erlauben für lokale Temperatur und Regen; sonst Taipeh", "美元匯率": "USD-Wechselkurs", "日圓": "JPY", "歐元": "EUR", "對台幣": "gegen TWD", "國際油價（西德州原油）": "Rohöl (WTI)", "布蘭特": "Brent", "國際金價": "Goldpreis", "盎司": "Unze", "桶": "Barrel", "換算約": "≈", "錢（參考）": "pro Qian (Ref.)", "便宜機票": "Günstige Flüge", "目前查到最低": "Günstigster gefunden", "比平常跌最兇": "Größte Rückgänge", "今日籃球": "Basketball heute", "場": "Spiele", "開頁後每分鐘即時刷新比分；台灣職籃與其他運動也在娛樂分頁": "Ergebnisse minütlich; Taiwan-Basketball und andere Sportarten unter Unterhaltung", "娛樂精選": "Unterhaltungs-Highlights", "電影": "Filme", "部": "Titel", "演唱會": "Konzerte", "電影只挑大作／高評價；演唱會先列熱門場次，歌手名單之後再給。": "Nur große oder topbewertete Filme; beliebte Konzerte zuerst.", "市場 / 超市 / 百貨分欄比": "Markt / Supermarkt / Kaufhaus", "同品項換算單位價，點進去看三欄比價表。": "Stückpreise in drei Kanälen.", "匯率趨勢（近90日）": "Wechselkurstrend (90 Tage)", "油價趨勢（近90日）": "Öltrend (90 Tage)", "金價趨勢（近90日）": "Goldtrend (90 Tage)", "近90日高": "90-Tage-Hoch", "低": "Tief", "目前距高點": "Vom Hoch", "距低點": "vom Tief", "利率（房貸 / 定存 / 信貸）": "Zinsen (Hypothek / Einlage / Kredit)", "房價指數 / 水電價 / 台灣零售油價": "Hauspreise / Nebenkosten / Kraftstoff Taiwan", "住宅價格指數": "Hauspreisindex", "地區": "Region", "指數": "Index", "季增減（比上一季）": "Quartal", "年增減（比去年同季）": "Jahr", "全國": "Landesweit", "臺北市": "Taipeh", "新北市": "Neu-Taipeh", "桃園市": "Taoyuan", "臺中市": "Taichung", "臺南市": "Tainan", "高雄市": "Kaohsiung", "新竹地區": "Region Hsinchu", "電價（住宅，非夏月）": "Strom (Haushalt)", "水價（台水供水區）": "Wasser (Taiwan Water)", "元/度": "NT$/Einheit", "台灣零售油價（95無鉛）": "Kraftstoff Taiwan (95)", "元/公升": "NT$/L", "國道壅塞": "Autobahnstau", "即時路況暫時抓不到": "Live-Verkehr vorübergehend nicht verfügbar", "官方即時路況": "Offizieller Live-Verkehr", "搜尋想去的國家或城市": "Land oder Stadt suchen", "搜尋國家或城市，例如：日本、東京、越南、澳洲": "Land/Stadt suchen, z. B. Japan, Tokio", "價格待更新": "Preis ausstehend", "待更新": "Ausstehend", "資料暫缺": "Daten nicht verfügbar", "來源": "Quelle", "設定檔資料": "Konfigurationsdaten", "資料日期": "Datendatum", "日期待更新": "Datum ausstehend", "籃球（主要）": "Basketball (Haupt)", "台灣職籃": "Taiwan-Basketball", "其他運動（搜尋隊伍或賽事）": "Andere Sportarten (Suche)", "搜尋其他運動，例如：MLB、英超、隊伍名": "Andere Sportarten suchen, z. B. MLB", "電影精選（只挑大作 / 評價最好）": "Filmauswahl (groß/topbewertet)", "演唱會（先列熱門場次）": "Konzerte (beliebte zuerst)", "上映": "Start", "售票/來源": "Tickets/Quelle", "民生用品比價（單位價）": "Stückpreisvergleich", "搜尋品項或通路，例如：雞蛋、全聯、市場、百貨": "Artikel/Kanal suchen, z. B. Eier", "品項": "Artikel", "傳統市場": "Traditioneller Markt", "超市": "Supermarkt", "百貨超市": "Kaufhaus-Supermarkt", "雞蛋": "Eier", "鮮奶": "Milch", "青菜": "Gemüse", "衛生紙": "Toilettenpapier", "白米": "Reis", "豬肉": "Schweinefleisch", "雞肉": "Hähnchen", "食用油": "Speiseöl", "牛肉": "Rindfleisch", "蘋果": "Äpfel", "香蕉": "Bananen", "馬鈴薯": "Kartoffeln", "洋蔥": "Zwiebeln", "豆腐": "Tofu", "醬油": "Sojasauce", "洗髮精": "Shampoo", "牙膏": "Zahnpasta", "咖啡": "Kaffee", "每顆": "Stück", "每公升": "pro Liter", "每公斤": "pro kg", "每抽": "pro Blatt", "查無此品項。目前清單還沒有這個品項，可以請 Muse 新增查證後加入；先換個關鍵字試試。": "Artikel noch nicht im Katalog. Muse kann ihn recherchieren und hinzufügen.", "頁面產生時間": "Erstellt", "刷新方式：GitHub 每天 07:10、08:23、20:54（台北）重建整頁；天氣（定位後）與 NBA 比分開頁後即時刷新。總覽卡片都可以點，跳到對應分頁細項。每個數字都標來源與日期，抓不到就顯示資料暫缺，不編數字。": "Aktualisierung: täglich 07:10/08:23/20:54 Taipeh neu erstellt; Wetter und NBA live. Karten anklickbar.", "平常價累積中（": "Üblicher Preis wird gesammelt (", "/3日）": "/3 Tage)", "近30日 ": "Letzte 30 Tage · ", "日中位數": " Tage (Median)", "暫定基準": "Vorläufige Basis", "正式基準": "Formale Basis", "平常價基準怎麼算？": "So wird der übliche Preis berechnet", "台北出發來回含稅；平常價累積中，滿3日啟用暫定基準。": "Hin und zurück ab Taipeh, inkl. Steuern; üblicher Preis wird gesammelt (vorläufig ab 3 Tagen)."}};
/* 時尚標籤六語（穿搭單品/理由句為繁中，英文介面另有配色名英文） */
Object.assign(I18N.en,{"穿搭":"Outfits","今日推薦配色":"Today's palette","點看穿搭":"Outfits","今日穿搭建議":"Today's outfit ideas","日常休閒":"Casual","上班通勤":"Work commute","約會／外出":"Date / outing","男裝":"Men","女裝":"Women","配色靈感":"Color inspiration","主色":"Main","輔色":"Sub","點綴色":"Accent","自由搭配器":"Free outfit mixer","上衣":"Top","外套":"Outer","下身":"Bottom","鞋子":"Shoes","配件":"Accessory","收藏這套":"Save this outfit","我的收藏":"My saved outfits","配色評分":"Color score","依天氣給三套，男女可切換；點進去自己搭配。":"Three weather-based outfits, men/women switchable; tap to mix your own.","今日配色靈感":"Today's color inspiration","模特兒預覽":"Model preview","與你的搭配接近度":"Match with your outfit","你選的單品":"Your picks","示意圖預覽（你選的五件穿起來）":"Illustration preview (your 5 picks)","最接近的真人穿搭照":"Closest real outfit photo","搭配預覽":"Outfit preview"});
Object.assign(I18N.vi,{"穿搭":"Phối đồ","今日推薦配色":"Phối màu hôm nay","點看穿搭":"Xem trang phục","今日穿搭建議":"Gợi ý trang phục hôm nay","日常休閒":"Thường ngày","上班通勤":"Đi làm","約會／外出":"Hẹn hò / ra ngoài","男裝":"Nam","女裝":"Nữ","配色靈感":"Cảm hứng phối màu","主色":"Màu chính","輔色":"Màu phụ","點綴色":"Màu nhấn","自由搭配器":"Tự phối tự do","上衣":"Áo","外套":"Áo khoác","下身":"Quần/váy","鞋子":"Giày","配件":"Phụ kiện","收藏這套":"Lưu bộ này","我的收藏":"Bộ đã lưu","配色評分":"Điểm phối màu","依天氣給三套，男女可切換；點進去自己搭配。":"Ba bộ theo thời tiết, chuyển nam/nữ; chạm để tự phối.","今日配色靈感":"Phối màu hôm nay","模特兒預覽":"Xem người mẫu","與你的搭配接近度":"Độ giống bộ của bạn","你選的單品":"Món bạn chọn","示意圖預覽（你選的五件穿起來）":"Xem minh họa (5 món bạn chọn)","最接近的真人穿搭照":"Ảnh thật gần nhất","搭配預覽":"Xem bộ phối"});
Object.assign(I18N.th,{"穿搭":"การแต่งตัว","今日推薦配色":"โทนสีวันนี้","點看穿搭":"ดูชุด","今日穿搭建議":"ไอเดียแต่งตัววันนี้","日常休閒":"ลำลอง","上班通勤":"ไปทำงาน","約會／外出":"เดท / ออกไปข้างนอก","男裝":"ผู้ชาย","女裝":"ผู้หญิง","配色靈感":"ไอเดียโทนสี","主色":"สีหลัก","輔色":"สีรอง","點綴色":"สีเน้น","自由搭配器":"จัดชุดอิสระ","上衣":"เสื้อ","外套":"เสื้อคลุม","下身":"ท่อนล่าง","鞋子":"รองเท้า","配件":"เครื่องประดับ","收藏這套":"บันทึกชุดนี้","我的收藏":"ชุดที่บันทึก","配色評分":"คะแนนโทนสี","依天氣給三套，男女可切換；點進去自己搭配。":"สามชุดตามอากาศ สลับชาย/หญิง แตะเพื่อจัดเอง","今日配色靈感":"โทนสีวันนี้","模特兒預覽":"ดูนางแบบ","與你的搭配接近度":"ความใกล้เคียงกับชุดของคุณ","你選的單品":"ชิ้นที่คุณเลือก","示意圖預覽（你選的五件穿起來）":"ภาพตัวอย่าง (5 ชิ้นที่คุณเลือก)","最接近的真人穿搭照":"ภาพจริงที่ใกล้เคียงที่สุด","搭配預覽":"ดูตัวอย่างชุด"});
Object.assign(I18N.es,{"穿搭":"Atuendos","今日推薦配色":"Paleta de hoy","點看穿搭":"Ver conjuntos","今日穿搭建議":"Ideas de hoy","日常休閒":"Casual","上班通勤":"Trabajo","約會／外出":"Cita / salida","男裝":"Hombre","女裝":"Mujer","配色靈感":"Inspiración de color","主色":"Principal","輔色":"Secundario","點綴色":"Acento","自由搭配器":"Mezclador libre","上衣":"Parte superior","外套":"Abrigo","下身":"Parte inferior","鞋子":"Zapatos","配件":"Accesorio","收藏這套":"Guardar conjunto","我的收藏":"Mis conjuntos","配色評分":"Puntuación de color","依天氣給三套，男女可切換；點進去自己搭配。":"Tres conjuntos según el clima, hombre/mujer; toca para crear el tuyo.","今日配色靈感":"Inspiración de color de hoy","模特兒預覽":"Vista del modelo","與你的搭配接近度":"Parecido con tu conjunto","你選的單品":"Tus elecciones","示意圖預覽（你選的五件穿起來）":"Vista ilustrada (tus 5 prendas)","最接近的真人穿搭照":"Foto real más parecida","搭配預覽":"Vista del conjunto"});
Object.assign(I18N.de,{"穿搭":"Outfits","今日推薦配色":"Farbpalette heute","點看穿搭":"Outfits ansehen","今日穿搭建議":"Outfit-Ideen heute","日常休閒":"Lässig","上班通勤":"Arbeit","約會／外出":"Date / Ausgehen","男裝":"Herren","女裝":"Damen","配色靈感":"Farbinspiration","主色":"Hauptfarbe","輔色":"Nebenfarbe","點綴色":"Akzent","自由搭配器":"Freier Outfit-Mixer","上衣":"Oberteil","外套":"Jacke","下身":"Unterteil","鞋子":"Schuhe","配件":"Accessoire","收藏這套":"Outfit speichern","我的收藏":"Gespeicherte Outfits","配色評分":"Farbwertung","依天氣給三套，男女可切換；點進去自己搭配。":"Drei Outfits nach Wetter, Herren/Damen umschaltbar; tippen zum Selbermischen.","今日配色靈感":"Farbidee heute","模特兒預覽":"Modelvorschau","與你的搭配接近度":"Ähnlichkeit mit deinem Outfit","你選的單品":"Deine Auswahl","示意圖預覽（你選的五件穿起來）":"Illustrationsvorschau (deine 5 Teile)","最接近的真人穿搭照":"Ähnlichstes echtes Outfitfoto","搭配預覽":"Outfitvorschau"});

/* 時尚季節選項六語 */
Object.assign(I18N.en,{"春季":"Spring","夏季":"Summer","秋季":"Autumn","冬季":"Winter","選項":"options","當季流行色":"Season trend colors","流行色":"Trend","換顏色":"Recolor","收藏款（非當季）":"Saved (off-season)","選項是預先準備的季節庫，依日期自動切換，不是即時抓時尚新聞。":"Options come from a prepared seasonal library that switches by date, not live fashion news.","先選款式，再點色票換顏色；標「流行色」的是當季流行色款式。":"Pick a style, then tap a swatch to recolor; Trend marks this season's colors."});
Object.assign(I18N.vi,{"春季":"Mùa xuân","夏季":"Mùa hè","秋季":"Mùa thu","冬季":"Mùa đông","選項":"lựa chọn","當季流行色":"Màu xu hướng mùa","流行色":"Xu hướng","換顏色":"Đổi màu","收藏款（非當季）":"Đã lưu (trái mùa)","選項是預先準備的季節庫，依日期自動切換，不是即時抓時尚新聞。":"Lựa chọn từ thư viện theo mùa chuẩn bị sẵn, tự đổi theo ngày, không phải tin thời trang trực tiếp.","先選款式，再點色票換顏色；標「流行色」的是當季流行色款式。":"Chọn kiểu rồi chạm màu để đổi; Xu hướng là màu mùa này."});
Object.assign(I18N.th,{"春季":"ฤดูใบไม้ผลิ","夏季":"ฤดูร้อน","秋季":"ฤดูใบไม้ร่วง","冬季":"ฤดูหนาว","選項":"ตัวเลือก","當季流行色":"สีเทรนด์ประจำฤดู","流行色":"เทรนด์","換顏色":"เปลี่ยนสี","收藏款（非當季）":"ที่บันทึก (นอกฤดู)","選項是預先準備的季節庫，依日期自動切換，不是即時抓時尚新聞。":"ตัวเลือกมาจากคลังตามฤดูที่เตรียมไว้ สลับตามวันที่ ไม่ใช่ข่าวแฟชั่นสด","先選款式，再點色票換顏色；標「流行色」的是當季流行色款式。":"เลือกแบบแล้วแตะสีเพื่อเปลี่ยน เทรนด์คือสีประจำฤดูนี้"});
Object.assign(I18N.es,{"春季":"Primavera","夏季":"Verano","秋季":"Otoño","冬季":"Invierno","選項":"opciones","當季流行色":"Colores de tendencia","流行色":"Tendencia","換顏色":"Cambiar color","收藏款（非當季）":"Guardado (fuera de temporada)","選項是預先準備的季節庫，依日期自動切換，不是即時抓時尚新聞。":"Opciones de una biblioteca de temporada preparada que cambia por fecha, no noticias de moda en vivo.","先選款式，再點色票換顏色；標「流行色」的是當季流行色款式。":"Elige un estilo y toca un color; Tendencia marca los colores de la temporada."});
Object.assign(I18N.de,{"春季":"Frühling","夏季":"Sommer","秋季":"Herbst","冬季":"Winter","選項":"Optionen","當季流行色":"Trendfarben der Saison","流行色":"Trend","換顏色":"Farbe wechseln","收藏款（非當季）":"Gespeichert (außer Saison)","選項是預先準備的季節庫，依日期自動切換，不是即時抓時尚新聞。":"Optionen aus einer vorbereiteten Saisonbibliothek, die nach Datum wechselt, keine Live-Modenews.","先選款式，再點色票換顏色；標「流行色」的是當季流行色款式。":"Stil wählen, dann Farbe antippen; Trend markiert die Saisonfarben."});
Object.assign(I18N.en,{"追蹤中":"Tracked","目錄 · 未每日追蹤":"Catalog · not tracked daily","搜尋國家、城市或機場代碼，例如：紐西蘭、奧克蘭、AKL":"Search country, city or airport code, e.g. New Zealand, Auckland, AKL"});
Object.assign(I18N.vi,{"追蹤中":"Đang theo dõi","目錄 · 未每日追蹤":"Danh mục · không theo dõi hằng ngày","搜尋國家、城市或機場代碼，例如：紐西蘭、奧克蘭、AKL":"Tìm quốc gia, thành phố hoặc mã sân bay, vd New Zealand, Auckland, AKL"});
Object.assign(I18N.th,{"追蹤中":"ติดตามอยู่","目錄 · 未每日追蹤":"แคตตาล็อก · ไม่ติดตามรายวัน","搜尋國家、城市或機場代碼，例如：紐西蘭、奧克蘭、AKL":"ค้นหาประเทศ เมือง หรือรหัสสนามบิน เช่น นิวซีแลนด์ โอ๊คแลนด์ AKL"});
Object.assign(I18N.es,{"追蹤中":"En seguimiento","目錄 · 未每日追蹤":"Catálogo · sin seguimiento diario","搜尋國家、城市或機場代碼，例如：紐西蘭、奧克蘭、AKL":"Buscar país, ciudad o código, ej. Nueva Zelanda, Auckland, AKL"});
Object.assign(I18N.de,{"追蹤中":"Verfolgt","目錄 · 未每日追蹤":"Katalog · nicht täglich verfolgt","搜尋國家、城市或機場代碼，例如：紐西蘭、奧克蘭、AKL":"Land, Stadt oder Flughafencode suchen, z. B. Neuseeland, Auckland, AKL"});
/* 機票指定日期比價標籤六語（目的地/區間名原文，動態說明句為繁中） */
Object.assign(I18N.en,{"全年價格趨勢":"Full-year fare trend","收合全年趨勢":"Hide trend","旺季溢價":"Peak premium","指定出發區間":"Departure window","彈性日期最低（淡季參考）":"Flexible lowest (off-season ref.)","尚未查證該區間價格":"No verified fare for this window yet","自訂日期":"Custom dates","套用自訂日期":"Apply custom dates","存成常用區間":"Save window","同區間歷史中位數":"Same-window history median","去年同區間中位數":"Same window last year (median)","淡季參考（彈性最低）":"Off-season ref. (flexible lowest)","來回含稅":"Round-trip, tax incl.","Google Flights 查價":"Check on Google Flights","Skyscanner 查價":"Check on Skyscanner","便宜機票 · 指定區間比同區間歷史跌最多":"Flights · biggest drop vs same-window history","便宜機票 · 彈性日期最低（淡季參考）":"Flights · flexible lowest (off-season ref.)"});
Object.assign(I18N.vi,{"全年價格趨勢":"Xu hướng giá cả năm","收合全年趨勢":"Thu gọn","旺季溢價":"Chênh lệch cao điểm","指定出發區間":"Khoảng ngày đi","彈性日期最低（淡季參考）":"Thấp nhất linh hoạt (tham khảo thấp điểm)","尚未查證該區間價格":"Chưa có giá đã kiểm chứng cho khoảng này","自訂日期":"Ngày tự chọn","套用自訂日期":"Áp dụng ngày tự chọn","存成常用區間":"Lưu khoảng","同區間歷史中位數":"Trung vị lịch sử cùng khoảng","去年同區間中位數":"Cùng khoảng năm ngoái (trung vị)","淡季參考（彈性最低）":"Tham khảo thấp điểm","來回含稅":"Khứ hồi gồm thuế","Google Flights 查價":"Xem Google Flights","Skyscanner 查價":"Xem Skyscanner"});
Object.assign(I18N.th,{"全年價格趨勢":"แนวโน้มราคาทั้งปี","收合全年趨勢":"ย่อ","旺季溢價":"ส่วนต่างฤดูท่องเที่ยว","指定出發區間":"ช่วงวันเดินทาง","彈性日期最低（淡季參考）":"ถูกสุดแบบยืดหยุ่น (อ้างอิงนอกฤดู)","尚未查證該區間價格":"ยังไม่มีราคาที่ตรวจสอบสำหรับช่วงนี้","自訂日期":"วันที่กำหนดเอง","套用自訂日期":"ใช้วันที่กำหนดเอง","存成常用區間":"บันทึกช่วง","同區間歷史中位數":"ค่ามัธยฐานประวัติช่วงเดียวกัน","去年同區間中位數":"ช่วงเดียวกันปีก่อน (มัธยฐาน)","淡季參考（彈性最低）":"อ้างอิงนอกฤดู","來回含稅":"ไป-กลับรวมภาษี","Google Flights 查價":"เช็ก Google Flights","Skyscanner 查價":"เช็ก Skyscanner"});
Object.assign(I18N.es,{"全年價格趨勢":"Tendencia anual de precios","收合全年趨勢":"Ocultar","旺季溢價":"Prima de temporada alta","指定出發區間":"Ventana de salida","彈性日期最低（淡季參考）":"Mínimo flexible (ref. temporada baja)","尚未查證該區間價格":"Sin precio verificado para esta ventana","自訂日期":"Fechas personalizadas","套用自訂日期":"Aplicar fechas","存成常用區間":"Guardar ventana","同區間歷史中位數":"Mediana histórica de la ventana","去年同區間中位數":"Misma ventana año pasado (mediana)","淡季參考（彈性最低）":"Ref. temporada baja","來回含稅":"Ida y vuelta, impuestos incl.","Google Flights 查價":"Ver en Google Flights","Skyscanner 查價":"Ver en Skyscanner"});
Object.assign(I18N.de,{"全年價格趨勢":"Preistrend übers Jahr","收合全年趨勢":"Ausblenden","旺季溢價":"Hauptsaison-Aufschlag","指定出發區間":"Abreisefenster","彈性日期最低（淡季參考）":"Flexibles Minimum (Nebensaison-Ref.)","尚未查證該區間價格":"Noch kein geprüfter Preis für dieses Fenster","自訂日期":"Eigene Daten","套用自訂日期":"Daten übernehmen","存成常用區間":"Fenster speichern","同區間歷史中位數":"Median der Fensterhistorie","去年同區間中位數":"Gleiches Fenster Vorjahr (Median)","淡季參考（彈性最低）":"Nebensaison-Ref.","來回含稅":"Hin und zurück inkl. Steuern","Google Flights 查價":"Bei Google Flights prüfen","Skyscanner 查價":"Bei Skyscanner prüfen"});
/* 今日重點/薪資查詢/穿搭標籤六語 */
Object.assign(I18N.en,{"今日重點（變動較大的排前面）":"Today's highlights (biggest movers first)","薪資查詢":"Salary lookup","選行業":"Industry","穿搭":"Outfits"});
Object.assign(I18N.vi,{"今日重點（變動較大的排前面）":"Điểm nổi bật hôm nay (biến động lớn trước)","薪資查詢":"Tra cứu lương","選行業":"Ngành","穿搭":"Phối đồ"});
Object.assign(I18N.th,{"今日重點（變動較大的排前面）":"ไฮไลต์วันนี้ (เปลี่ยนแปลงมากก่อน)","薪資查詢":"ค้นหาเงินเดือน","選行業":"อุตสาหกรรม","穿搭":"การแต่งตัว"});
Object.assign(I18N.es,{"今日重點（變動較大的排前面）":"Destacados de hoy (mayores cambios primero)","薪資查詢":"Consulta salarial","選行業":"Sector","穿搭":"Atuendos"});
Object.assign(I18N.de,{"今日重點（變動較大的排前面）":"Highlights heute (größte Bewegungen zuerst)","薪資查詢":"Gehaltsabfrage","選行業":"Branche","穿搭":"Outfits"});
/* 國際新聞標籤六語（新聞標題/摘要原文不翻譯） */
Object.assign(I18N.en,{"國際新聞":"World News","點看新聞":"News","全部":"All","國際政治":"World politics","經濟":"Economy","科技":"Technology","氣候災害":"Climate & disasters","其他國際":"Other world","只收通訊社與公共媒體，點標題看原文。":"Wire services and public media only; tap a headline for the original.","來源與篩選原則":"Sources & selection principles"});
Object.assign(I18N.vi,{"國際新聞":"Tin quốc tế","點看新聞":"Xem tin","全部":"Tất cả","國際政治":"Chính trị quốc tế","經濟":"Kinh tế","科技":"Công nghệ","氣候災害":"Khí hậu & thiên tai","其他國際":"Quốc tế khác","只收通訊社與公共媒體，點標題看原文。":"Chỉ hãng thông tấn và truyền thông công cộng; chạm tiêu đề để xem gốc.","來源與篩選原則":"Nguồn & nguyên tắc chọn tin"});
Object.assign(I18N.th,{"國際新聞":"ข่าวโลก","點看新聞":"ดูข่าว","全部":"ทั้งหมด","國際政治":"การเมืองโลก","經濟":"เศรษฐกิจ","科技":"เทคโนโลยี","氣候災害":"สภาพอากาศและภัยพิบัติ","其他國際":"ข่าวโลกอื่น ๆ","只收通訊社與公共媒體，點標題看原文。":"เฉพาะสำนักข่าวและสื่อสาธารณะ แตะหัวข้อเพื่ออ่านต้นฉบับ","來源與篩選原則":"แหล่งข่าวและหลักการคัดเลือก"});
Object.assign(I18N.es,{"國際新聞":"Noticias mundiales","點看新聞":"Noticias","全部":"Todo","國際政治":"Política mundial","經濟":"Economía","科技":"Tecnología","氣候災害":"Clima y desastres","其他國際":"Otro mundo","只收通訊社與公共媒體，點標題看原文。":"Solo agencias y medios públicos; toca el titular para el original.","來源與篩選原則":"Fuentes y criterios de selección"});
Object.assign(I18N.de,{"國際新聞":"Weltnachrichten","點看新聞":"News","全部":"Alle","國際政治":"Weltpolitik","經濟":"Wirtschaft","科技":"Technologie","氣候災害":"Klima & Katastrophen","其他國際":"Sonstige Welt","只收通訊社與公共媒體，點標題看原文。":"Nur Nachrichtenagenturen und öffentlich-rechtliche Medien; Titel antippen fürs Original.","來源與篩選原則":"Quellen & Auswahlprinzipien"});
/* 薪資標籤六語（行業/公司名原文，動態結論句為繁中） */
Object.assign(I18N.en,{"薪資":"Salary","點看薪資":"Salary","年薪":"Annual","月薪":"Monthly","選擇行業":"Choose industry","清除":"Clear","口徑與限制":"Definitions & limits","依行業":"By industry","依職類":"By occupation","看我的位置":"My position","年資（年）":"Years of experience"});
Object.assign(I18N.vi,{"薪資":"Lương","點看薪資":"Xem lương","年薪":"Lương năm","月薪":"Lương tháng","選擇行業":"Chọn ngành","清除":"Xóa","口徑與限制":"Định nghĩa & giới hạn","依行業":"Theo ngành","依職類":"Theo nghề","看我的位置":"Vị trí của tôi","年資（年）":"Số năm kinh nghiệm"});
Object.assign(I18N.th,{"薪資":"เงินเดือน","點看薪資":"ดูเงินเดือน","年薪":"รายปี","月薪":"รายเดือน","選擇行業":"เลือกอุตสาหกรรม","清除":"ล้าง","口徑與限制":"นิยามและข้อจำกัด","依行業":"ตามอุตสาหกรรม","依職類":"ตามอาชีพ","看我的位置":"ตำแหน่งของฉัน","年資（年）":"ปีประสบการณ์"});
Object.assign(I18N.es,{"薪資":"Salarios","點看薪資":"Ver salarios","年薪":"Anual","月薪":"Mensual","選擇行業":"Elegir sector","清除":"Borrar","口徑與限制":"Definiciones y límites","依行業":"Por sector","依職類":"Por ocupación","看我的位置":"Mi posición","年資（年）":"Años de experiencia"});
Object.assign(I18N.de,{"薪資":"Gehalt","點看薪資":"Gehalt ansehen","年薪":"Jährlich","月薪":"Monatlich","選擇行業":"Branche wählen","清除":"Löschen","口徑與限制":"Definitionen & Grenzen","依行業":"Nach Branche","依職類":"Nach Beruf","看我的位置":"Meine Position","年資（年）":"Berufsjahre"});
Object.assign(I18N.en,{"淺色":"Light","深色":"Dark","跟隨系統":"Auto"});
Object.assign(I18N.vi,{"淺色":"Sáng","深色":"Tối","跟隨系統":"Theo hệ thống"});
Object.assign(I18N.th,{"淺色":"สว่าง","深色":"มืด","跟隨系統":"ตามระบบ"});
Object.assign(I18N.es,{"淺色":"Claro","深色":"Oscuro","跟隨系統":"Automático"});
Object.assign(I18N.de,{"淺色":"Hell","深色":"Dunkel","跟隨系統":"Automatisch"});
Object.assign(I18N.en,{"經濟":"Economy","房市":"Housing","今日重點（變動較大的排前面）":"Today's highlights (unusual first)","排序規則怎麼定？":"How sorting works","經濟指標":"Economic indicators","比特幣 / 天然氣 / 銅":"Bitcoin / Natural gas / Copper","水電價":"Utilities","房價指數（六都 + 新竹）":"House prices (6 metros + Hsinchu)","房貸利率":"Mortgage rate","租金 / 交易量 / 供給 / 預售屋":"Rent / volume / supply / presale","油價（國際原油趨勢 + 台灣零售油價）":"Oil (crude trend + Taiwan fuel)"});
Object.assign(I18N.vi,{"經濟":"Kinh tế","房市":"Bất động sản","今日重點（變動較大的排前面）":"Điểm nổi bật hôm nay","排序規則怎麼定？":"Cách sắp xếp","經濟指標":"Chỉ số kinh tế","比特幣 / 天然氣 / 銅":"Bitcoin / Khí đốt / Đồng","水電價":"Điện nước","房價指數（六都 + 新竹）":"Chỉ số giá nhà","房貸利率":"Lãi vay mua nhà","租金 / 交易量 / 供給 / 預售屋":"Thuê / giao dịch / nguồn cung","油價（國際原油趨勢 + 台灣零售油價）":"Dầu (thô + bán lẻ Đài Loan)"});
Object.assign(I18N.th,{"經濟":"เศรษฐกิจ","房市":"อสังหาริมทรัพย์","今日重點（變動較大的排前面）":"ไฮไลต์วันนี้","排序規則怎麼定？":"วิธีเรียงลำดับ","經濟指標":"ตัวชี้วัดเศรษฐกิจ","比特幣 / 天然氣 / 銅":"บิตคอยน์ / ก๊าซ / ทองแดง","水電價":"ค่าน้ำค่าไฟ","房價指數（六都 + 新竹）":"ดัชนีราคาบ้าน","房貸利率":"ดอกเบี้ยบ้าน","租金 / 交易量 / 供給 / 預售屋":"ค่าเช่า / ปริมาณ / อุปทาน","油價（國際原油趨勢 + 台灣零售油價）":"น้ำมัน (ดิบ + ขายปลีกไต้หวัน)"});
Object.assign(I18N.es,{"經濟":"Economía","房市":"Vivienda","今日重點（變動較大的排前面）":"Destacados de hoy","排序規則怎麼定？":"Cómo se ordena","經濟指標":"Indicadores económicos","比特幣 / 天然氣 / 銅":"Bitcoin / Gas natural / Cobre","水電價":"Servicios","房價指數（六都 + 新竹）":"Precios de vivienda","房貸利率":"Tasa hipotecaria","租金 / 交易量 / 供給 / 預售屋":"Alquiler / volumen / oferta","油價（國際原油趨勢 + 台灣零售油價）":"Petróleo (crudo + Taiwán)"});
Object.assign(I18N.de,{"經濟":"Wirtschaft","房市":"Immobilien","今日重點（變動較大的排前面）":"Highlights heute","排序規則怎麼定？":"Sortierregeln","經濟指標":"Wirtschaftsindikatoren","比特幣 / 天然氣 / 銅":"Bitcoin / Erdgas / Kupfer","水電價":"Nebenkosten","房價指數（六都 + 新竹）":"Hauspreise","房貸利率":"Hypothekenzins","租金 / 交易量 / 供給 / 預售屋":"Miete / Volumen / Angebot","油價（國際原油趨勢 + 台灣零售油價）":"Öl (Rohöl + Taiwan)"});
/* 經濟/房市趨勢圖標籤六語 */
Object.assign(I18N.en,{"與前期":"vs prev","去年同期":"vs year ago","期間高":"Period high","期間低":"low","虛線＝核心CPI（不含蔬果能源）":"Dashed = core CPI","每季理監事會後利率（階梯線，升半碼自次日生效）· 近16次會議":"Policy rate after each quarterly board meeting (last 16)","住宅價格指數（全國）":"House price index (nationwide)"});
Object.assign(I18N.vi,{"與前期":"so với kỳ trước","去年同期":"so với năm trước","期間高":"Cao nhất kỳ","期間低":"thấp nhất","虛線＝核心CPI（不含蔬果能源）":"Nét đứt = CPI lõi","住宅價格指數（全國）":"Chỉ số giá nhà (toàn quốc)"});
Object.assign(I18N.th,{"與前期":"เทียบงวดก่อน","去年同期":"เทียบปีก่อน","期間高":"สูงสุดในช่วง","期間低":"ต่ำสุด","虛線＝核心CPI（不含蔬果能源）":"เส้นประ = CPI หลัก","住宅價格指數（全國）":"ดัชนีราคาบ้าน (ทั่วประเทศ)"});
Object.assign(I18N.es,{"與前期":"vs anterior","去年同期":"vs año anterior","期間高":"Máx. del período","期間低":"mín.","虛線＝核心CPI（不含蔬果能源）":"Punteada = IPC subyacente","住宅價格指數（全國）":"Índice de precios de vivienda (nacional)"});
Object.assign(I18N.de,{"與前期":"ggü. Vorperiode","去年同期":"ggü. Vorjahr","期間高":"Periodenhoch","期間低":"Tief","虛線＝核心CPI（不含蔬果能源）":"Gestrichelt = Kerninflation","住宅價格指數（全國）":"Hauspreisindex (landesweit)"});
/* 天氣時間軸圖標籤六語 */
Object.assign(I18N.en,{"降雨機率":"Rain %","氣溫":"Temp.","最高降雨":"Max rain","（最高）":" (max)","高溫":"High","低溫":"Low","週一":"Mon","週二":"Tue","週三":"Wed","週四":"Thu","週五":"Fri","週六":"Sat","週日":"Sun"});
Object.assign(I18N.vi,{"降雨機率":"Mưa %","氣溫":"Nhiệt độ","最高降雨":"Mưa cao nhất","（最高）":" (cao nhất)","高溫":"Cao","低溫":"Thấp","週一":"T2","週二":"T3","週三":"T4","週四":"T5","週五":"T6","週六":"T7","週日":"CN"});
Object.assign(I18N.th,{"降雨機率":"ฝน %","氣溫":"อุณหภูมิ","最高降雨":"ฝนสูงสุด","（最高）":" (สูงสุด)","高溫":"สูงสุด","低溫":"ต่ำสุด","週一":"จ.","週二":"อ.","週三":"พ.","週四":"พฤ.","週五":"ศ.","週六":"ส.","週日":"อา."});
Object.assign(I18N.es,{"降雨機率":"Lluvia %","氣溫":"Temp.","最高降雨":"Lluvia máx.","（最高）":" (máx.)","高溫":"Máx.","低溫":"Mín.","週一":"lun","週二":"mar","週三":"mié","週四":"jue","週五":"vie","週六":"sáb","週日":"dom"});
Object.assign(I18N.de,{"降雨機率":"Regen %","氣溫":"Temp.","最高降雨":"Max. Regen","（最高）":" (max.)","高溫":"Hoch","低溫":"Tief","週一":"Mo","週二":"Di","週三":"Mi","週四":"Do","週五":"Fr","週六":"Sa","週日":"So"});
var LANG_TITLES = {zh:'生活總覽', en:'Life Overview', vi:'Tổng quan cuộc sống', th:'ภาพรวมชีวิต', es:'Resumen de vida', de:'Lebensübersicht'};
function applyLang(lang){
  localStorage.setItem('life-lang', lang);
  document.title = LANG_TITLES[lang] || LANG_TITLES.zh;
  document.documentElement.lang = lang==='zh' ? 'zh-Hant' : lang;
  var sel=document.getElementById('lang-sel'); if(sel) sel.value=lang;
  var dict = I18N[lang];
  if(!dict) return;
  var keys = Object.keys(dict).sort(function(a,b){return b.length-a.length;});
  function tr(text){
    var out=text;
    for(var i=0;i<keys.length;i++){ if(out.indexOf(keys[i])>=0) out=out.split(keys[i]).join(dict[keys[i]]); }
    return out;
  }
  var walker=document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  var nodes=[]; while(walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach(function(n){
    if(n.parentNode && (n.parentNode.tagName==='SCRIPT'||n.parentNode.tagName==='STYLE')) return;
    if(n._zh===undefined) n._zh=n.nodeValue;
    n.nodeValue = tr(n._zh);
  });
  document.querySelectorAll('input[placeholder]').forEach(function(el){
    if(el._zhph===undefined) el._zhph=el.placeholder;
    el.placeholder = tr(el._zhph);
  });
  if(window.renderNews) renderNews();
}
function setLang(lang){
  if(lang==='zh'){
    localStorage.setItem('life-lang','zh');
    document.title=LANG_TITLES.zh;
    var walker=document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    var nodes=[]; while(walker.nextNode()) nodes.push(walker.currentNode);
    nodes.forEach(function(n){ if(n._zh!==undefined) n.nodeValue=n._zh; });
    document.querySelectorAll('input[placeholder]').forEach(function(el){ if(el._zhph!==undefined) el.placeholder=el._zhph; });
    if(window.renderNews) renderNews();
    return;
  }
  applyLang(lang);
}

/* 深色模式：深/淺/跟隨系統，存 localStorage（與股票頁共用 site-theme） */
function setTheme(t){
  if(t!=='dark'&&t!=='light')t='auto';
  try{localStorage.setItem('site-theme',t);}catch(e){}
  if(t==='auto')document.documentElement.removeAttribute('data-theme');
  else document.documentElement.setAttribute('data-theme',t);
  document.querySelectorAll('.themeseg button').forEach(function(b){
    b.classList.toggle('on',b.getAttribute('data-theme-val')===t);});
}
function initTheme(){
  var t='auto'; try{t=localStorage.getItem('site-theme')||'auto';}catch(e){}
  setTheme(t);
}
function safeInit(name,fn){try{fn();}catch(e){if(window.console)console.error('[life] '+name+' init failed',e);}}
document.addEventListener('DOMContentLoaded',function(){
  safeInit('lang',function(){
    var savedLang=localStorage.getItem('life-lang')||'zh';
    if(savedLang!=='zh'&&I18N[savedLang]) applyLang(savedLang);
    else {var sel=document.getElementById('lang-sel'); if(sel) sel.value='zh';}
  });
  safeInit('theme',initTheme);
  safeInit('weather',initWeather);
  safeInit('nba',function(){liveNBA(); setInterval(liveNBA,60000);});
  safeInit('fashion',initFashion);
  safeInit('news',function(){renderNews(); refreshNews(); setInterval(refreshNews,900000);});
  safeInit('salary',initSalary);
  safeInit('flights',initFlights);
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
 "shirt": '<path d="M8 4L3 8l3 3 2-1v10h8V10l2 1 3-3-5-4a4 4 0 0 1-8 0z"/>',
 "news": '<rect x="3" y="5" width="15" height="14" rx="2"/><path d="M18 9h2a1 1 0 0 1 1 1v7a2 2 0 0 1-2 2"/><path d="M7 9h7M7 13h7M7 17h4"/>',
 "salary": '<rect x="3" y="6" width="18" height="13" rx="2"/><path d="M3 10h18M7 15h4"/>',
}
_ICON_COLORS = {"cloud":"#38bdf8","fx":"#16a34a","oil":"#b45309","gold":"#d97706",
 "plane":"#2563eb","ball":"#ea580c","film":"#9333ea","cart":"#db2777",
 "road":"#64748b","house":"#0f766e","percent":"#dc2626","ticket":"#7c3aed",
 "chart":"#2563eb","home":"#0891b2","bolt":"#eab308","shirt":"#c026d3","news":"#0e7490","salary":"#16a34a"}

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


def _wx_rnd(v):
    """與 JS Math.round 一致的四捨五入（含負數）。"""
    return int((v + 0.5) // 1)


def _wx_temp_scale(vals):
    lo, hi = min(vals) - 2, max(vals) + 2
    if hi - lo < 6:
        mid = (hi + lo) / 2
        lo, hi = mid - 3, mid + 3
    return lo, hi


def _wx_grid(L, R, T, B, thi, tlo):
    s = ""
    for p in (0, 25, 50, 75, 100):
        y = B - p / 100 * (B - T)
        s += (f'<line class="wx-grid{" dash" if p else ""}" x1="{L}" y1="{y:.1f}" '
              f'x2="{R}" y2="{y:.1f}"/>'
              f'<text class="wx-ax" x="{L - 4}" y="{y + 3:.1f}" '
              f'text-anchor="end">{p}%</text>')
    if thi is not None:
        s += (f'<text class="wx-ax" x="{R + 4}" y="{T + 3}">{_wx_rnd(thi)}°</text>'
              f'<text class="wx-ax" x="{R + 4}" y="{B + 3}">{_wx_rnd(tlo)}°</text>')
    return s


def _wx_legend(items):
    s, x = "", 30
    for kind, label in items:
        if kind == "bar":
            s += f'<rect class="wx-bar" x="{x:g}" y="5" width="11" height="8" rx="1.5"/>'
        else:
            s += f'<line class="{kind}" x1="{x:g}" y1="9" x2="{x + 14:g}" y2="9"/>'
        s += (f'<text class="wx-leg" x="{x + (14 if kind == "bar" else 17):g}" '
              f'y="13">{esc(label)}</text>')
        x += 17 + len(label) * 9.5 + 22
    return s


def _wx_hours_svg(hours):
    """未來12小時時間軸圖：降雨機率柱（左軸%）+ 氣溫折線（右軸°C）+ 摘要列。
    與 JS wxHoursHtml 產出一致。hours: [{time,temp_c,rain_prob}]"""
    pts = list(hours or [])[:12]
    tvals = [p["temp_c"] for p in pts if p.get("temp_c") is not None]
    pvals = [p["rain_prob"] for p in pts if p.get("rain_prob") is not None]
    if not pts or (not tvals and not pvals):
        return '<div class="wx-empty">逐時預報暫缺，定位成功後即時載入。</div>'
    L, R, T, B = 30, 286, 36, 166
    n = len(pts)
    slot = (R - L) / n
    bw = min(20, slot * 0.62)
    cx = lambda i: L + slot * (i + 0.5)
    tlo, thi = _wx_temp_scale(tvals) if tvals else (None, None)
    ty = lambda v: B - (v - tlo) / (thi - tlo) * (B - T)
    max_i, max_p = -1, None
    for i, p in enumerate(pts):
        if p.get("rain_prob") is not None and (max_p is None or p["rain_prob"] > max_p):
            max_p, max_i = p["rain_prob"], i
    s = ('<svg class="wx-chart" viewBox="0 0 320 188" role="img" '
         'aria-label="未來12小時降雨機率與氣溫時間軸圖">'
         + _wx_legend([("bar", "降雨機率"), ("wx-tline", "氣溫 °C")])
         + _wx_grid(L, R, T, B, thi, tlo))
    for i, p in enumerate(pts):
        if p.get("rain_prob") is None:
            continue
        h = p["rain_prob"] / 100 * (B - T)
        s += (f'<rect class="wx-bar{" max" if i == max_i and max_p > 0 else ""}" '
              f'x="{cx(i) - bw / 2:.1f}" y="{B - h:.1f}" width="{bw:.1f}" '
              f'height="{h:.1f}" rx="1.5"/>')
    if tvals:
        seg = []

        def flush():
            nonlocal s, seg
            if len(seg) > 1:
                s += f'<polyline class="wx-tline" points="{" ".join(seg)}"/>'
            seg = []

        for i, p in enumerate(pts):
            if p.get("temp_c") is None:
                flush()
                continue
            seg.append(f"{cx(i):.1f},{ty(p['temp_c']):.1f}")
        flush()
        for i, p in enumerate(pts):
            if p.get("temp_c") is not None:
                s += (f'<circle class="wx-tdot" cx="{cx(i):.1f}" '
                      f'cy="{ty(p["temp_c"]):.1f}" r="2.2"/>')
        hi_i = lo_i = -1
        for i, p in enumerate(pts):
            if p.get("temp_c") is None:
                continue
            if hi_i < 0 or p["temp_c"] > pts[hi_i]["temp_c"]:
                hi_i = i
            if lo_i < 0 or p["temp_c"] < pts[lo_i]["temp_c"]:
                lo_i = i

        def lab(i, dy):
            x = max(38, min(278, cx(i)))
            return (f'<text class="wx-tlab" x="{x:.1f}" '
                    f'y="{ty(pts[i]["temp_c"]) + dy:.1f}" text-anchor="middle">'
                    f'{_wx_rnd(pts[i]["temp_c"])}°</text>')

        s += lab(hi_i, -7)
        if lo_i != hi_i:
            s += lab(lo_i, 13)
    if max_p is not None and max_p > 0:
        ax = max(66, min(254, cx(max_i)))
        bar_top = B - max_p / 100 * (B - T)
        if bar_top > 32:
            s += (f'<line class="wx-annoline" x1="{cx(max_i):.1f}" y1="29" '
                  f'x2="{cx(max_i):.1f}" y2="{bar_top - 2:.1f}"/>')
        s += (f'<text class="wx-anno" x="{ax:.1f}" y="26" text-anchor="middle">'
              f'{esc(pts[max_i].get("time"))} 降雨 {esc(max_p)}%（最高）</text>')
    for i, p in enumerate(pts):
        s += (f'<line class="wx-grid" x1="{cx(i):.1f}" y1="{B}" '
              f'x2="{cx(i):.1f}" y2="{B + 4}"/>')
        if i % 2 == 0:
            s += (f'<text class="wx-xl" x="{cx(i):.1f}" y="182" '
                  f'text-anchor="middle">{esc(p.get("time"))}</text>')
    s += "</svg>"
    summ = []
    if max_p is not None:
        summ.append(f'最高降雨 <b>{esc(pts[max_i].get("time")) + " · " if max_p > 0 else ""}'
                    f'{esc(max_p)}%</b>')
    if tvals:
        summ.append(f'氣溫 <b>{_wx_rnd(min(tvals))}–{_wx_rnd(max(tvals))}°C</b>')
    if summ:
        s += f'<div class="wx-sum">{" · ".join(summ)}</div>'
    return s


def _wx_days_svg(days):
    """未來7天時間軸圖：降雨機率柱（左軸%）+ 高低溫帶狀區間（右軸°C）+ 摘要列。
    與 JS wxDaysHtml 產出一致。days: [{date,weather_text,hi_c,lo_c,rain_prob}]"""
    days = list(days or [])[:7]
    tvals = [v for d in days for v in (d.get("hi_c"), d.get("lo_c")) if v is not None]
    pvals = [d["rain_prob"] for d in days if d.get("rain_prob") is not None]
    if not days or (not tvals and not pvals):
        return '<div class="wx-empty">每日預報暫缺，定位成功後即時載入。</div>'
    L, R, T, B = 30, 286, 40, 162
    n = len(days)
    slot = (R - L) / n
    bw = min(20, slot * 0.62)
    cx = lambda i: L + slot * (i + 0.5)
    tlo, thi = _wx_temp_scale(tvals) if tvals else (None, None)
    ty = lambda v: B - (v - tlo) / (thi - tlo) * (B - T)
    max_i, max_p = -1, None
    for i, d in enumerate(days):
        if d.get("rain_prob") is not None and (max_p is None or d["rain_prob"] > max_p):
            max_p, max_i = d["rain_prob"], i
    s = ('<svg class="wx-chart" viewBox="0 0 320 196" role="img" '
         'aria-label="未來7天高低溫與降雨機率時間軸圖">'
         + _wx_legend([("bar", "降雨機率"), ("wx-hiline", "高溫"), ("wx-loline", "低溫")])
         + _wx_grid(L, R, T, B, thi, tlo))
    for i, d in enumerate(days):
        s += (f'<text class="wx-wtext" x="{cx(i):.1f}" y="30" text-anchor="middle">'
              f'{esc(d.get("weather_text", "—"))}</text>')
        if d.get("rain_prob") is not None:
            h = d["rain_prob"] / 100 * (B - T)
            s += (f'<rect class="wx-bar{" max" if i == max_i and max_p > 0 else ""}" '
                  f'x="{cx(i) - bw / 2:.1f}" y="{B - h:.1f}" width="{bw:.1f}" '
                  f'height="{h:.1f}" rx="1.5"/>')
    if tvals:
        run = []

        def flush_run():
            nonlocal s, run
            if len(run) > 1:
                hi_pts = [f"{cx(i):.1f},{ty(days[i]['hi_c']):.1f}" for i in run]
                lo_pts = [f"{cx(i):.1f},{ty(days[i]['lo_c']):.1f}"
                          for i in reversed(run)]
                s += (f'<polygon class="wx-band" '
                      f'points="{" ".join(hi_pts + lo_pts)}"/>')
            run = []

        for i, d in enumerate(days):
            if d.get("hi_c") is None or d.get("lo_c") is None:
                flush_run()
                continue
            run.append(i)
        flush_run()
        for key, cls in (("hi_c", "wx-hiline"), ("lo_c", "wx-loline")):
            seg = []

            def flush(seg=seg, cls=cls):
                nonlocal s
                if len(seg) > 1:
                    s += f'<polyline class="{cls}" points="{" ".join(seg)}"/>'
                seg.clear()

            for i, d in enumerate(days):
                if d.get(key) is None:
                    flush()
                    continue
                seg.append(f"{cx(i):.1f},{ty(d[key]):.1f}")
            flush()
        for i, d in enumerate(days):
            if d.get("hi_c") is not None:
                s += (f'<text class="wx-hilab" x="{cx(i):.1f}" '
                      f'y="{ty(d["hi_c"]) - 5:.1f}" text-anchor="middle">'
                      f'{_wx_rnd(d["hi_c"])}°</text>')
            if d.get("lo_c") is not None:
                s += (f'<text class="wx-lolab" x="{cx(i):.1f}" '
                      f'y="{ty(d["lo_c"]) + 12:.1f}" text-anchor="middle">'
                      f'{_wx_rnd(d["lo_c"])}°</text>')
    for i, d in enumerate(days):
        if d.get("rain_prob") is not None and d["rain_prob"] > 0:
            bar_top = B - d["rain_prob"] / 100 * (B - T)
            if d["rain_prob"] >= 18:
                s += (f'<text class="wx-rlab in" x="{cx(i):.1f}" y="{B - 4}" '
                      f'text-anchor="middle">{esc(d["rain_prob"])}%</text>')
            else:
                s += (f'<text class="wx-rlab" x="{cx(i):.1f}" y="{bar_top - 3:.1f}" '
                      f'text-anchor="middle">{esc(d["rain_prob"])}%</text>')
        try:
            dd = date.fromisoformat(str(d.get("date"))[:10])
            md = f"{dd.month}/{dd.day}"
            wd = "一二三四五六日"[dd.weekday()]
        except Exception:
            md, wd = esc(str(d.get("date", ""))[5:].replace("-", "/")), "—"
        s += (f'<text class="wx-xl" x="{cx(i):.1f}" y="176" '
              f'text-anchor="middle">{md}</text>'
              f'<text class="wx-xl" x="{cx(i):.1f}" y="190" '
              f'text-anchor="middle">週{wd}</text>')
    s += "</svg>"
    summ = []
    if tvals:
        summ.append(f'氣溫 <b>{_wx_rnd(min(tvals))}–{_wx_rnd(max(tvals))}°C</b>')
    if max_p is not None:
        md = ""
        if max_p > 0:
            try:
                dd = date.fromisoformat(str(days[max_i].get("date"))[:10])
                md = f"{dd.month}/{dd.day} · "
            except Exception:
                md = ""
        summ.append(f'最高降雨 <b>{md}{esc(max_p)}%</b>')
    if summ:
        s += f'<div class="wx-sum">{" · ".join(summ)}</div>'
    return s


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


def gf_url(city_en, depart=None, ret=None):
    q = f"Flights from Taipei to {city_en}"
    if depart:
        q += f" on {depart}"
    if ret:
        q += f" returning {ret}"
    import urllib.parse as _up
    return "https://www.google.com/travel/flights?q=" + _up.quote_plus(q)


def sky_url(code, depart=None, ret=None):
    c = str(code or "").lower()
    if depart and ret:
        f = lambda d: d.replace("-", "")[2:]
        return (f"https://www.skyscanner.com.tw/transport/flights/tpet/{c}/"
                f"{f(depart)}/{f(ret)}/?adultsv2=1&cabinclass=economy&rtn=1")
    return f"https://www.skyscanner.com.tw/transport/flights/tpet/{c}/"


def upcoming_windows(flights, today):
    out = []
    for w in flights.get("windows") or []:
        try:
            dep = date.fromisoformat(str(w.get("depart"))[:10])
        except Exception:
            continue
        if dep >= today:
            out.append(w)
    return sorted(out, key=lambda w: w["depart"])


def window_ranked(flights, dests, today):
    """指定區間比同區間歷史跌幅排名：[(drop_pct, dest, window), ...] 跌最多在前。
    只看未出發區間且已查證價格、基準已啟用者。"""
    wins = {w["id"]: w for w in upcoming_windows(flights, today)}
    out = []
    for d in dests:
        for wid, wp in (d.get("window_prices") or {}).items():
            if wid not in wins or not isinstance(wp, dict):
                continue
            st = (d.get("_win_stats") or {}).get(wid) or {}
            if st.get("drop_pct") is not None and wp.get("price_twd"):
                out.append((st["drop_pct"], d, wins[wid]))
    return sorted(out, key=lambda x: x[0])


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
    h = hi.get("hsinchu_private") or {}
    if h:
        trs += (f'<tr><td><b>新竹地區*</b></td><td><b>{esc(h.get("index"))}</b></td>'
                f'<td>{pct(h.get("qoq_pct"))}</td><td>{pct(h.get("yoy_pct"))}</td></tr>')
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
            f'<div class="foot">{esc(hi.get("note") or "")}'
            + (f'<br>*新竹地區為民間信義房價指數（{esc(h.get("period"))}，非內政部官方，'
               f'口徑與六都不同，僅供參考；最新 {esc(h.get("latest") or "")}）。'
               f'來源：<a href="{esc(h.get("source_url"))}" target="_blank" rel="noopener">信義房價指數</a>'
               if h else '')
            + '</div>')



def utilities_html(cfg):
    tier_items=[it for it in cfg.get("items",[]) if it.get("tiers")]
    other=[it for it in cfg.get("items",[]) if not it.get("tiers")]
    if not tier_items:
        return config_rows(cfg,"尚未設定")
    cards=[]
    for it in tier_items:
        chips="".join(f'<div class="tier"><div class="r">{esc(r)}</div><div class="p">{esc(v)}</div></div>' for r,v in it["tiers"])
        src=esc(it.get("source_name",""))
        if it.get("source_url"):
            src=f'<a href="{esc(it["source_url"])}" target="_blank" rel="noopener">{src}</a>'
        cards.append(f'<div class="card"><div class="label">{icon("bolt")}{esc(it.get("label"))}（元/度）</div>'
                     f'<div class="tiers">{chips}</div>'
                     f'<div class="note">{esc(it.get("note") or "")}</div>'
                     f'<div class="src">設定檔資料：{src} · {esc(it.get("date") or "")}</div></div>')
    html_out=f'<div class="utilgrid">{"".join(cards)}</div>'
    if other:
        sub=dict(cfg); sub["items"]=other
        html_out+=config_rows(sub,"")
    return html_out



def _period_label(k):
    k = str(k)
    if re.fullmatch(r"\d{4}-\d{2}", k):
        return k[2:4] + "/" + k[5:7]
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", k):
        return k[2:4] + "/" + k[5:7]
    return k


def ind_trend_svg(series, fmt="{:,.2f}", unit="", second=None, step=False):
    """經濟/房市指標近2-3年趨勢圖：面積+折線、軸標籤、懸停看值。
    series=[[period_key, value], ...]；second=第二序列（如核心CPI）虛線。"""
    pts_data = [(str(k), float(v)) for k, v in (series or [])
                if isinstance(v, (int, float))]
    if len(pts_data) < 2:
        return ""
    vals = [v for _, v in pts_data]
    if second:
        vals += [float(v) for _, v in second if isinstance(v, (int, float))]
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or (abs(hi) * 0.1 or 1)
    lo -= span * 0.12; hi += span * 0.18; span = hi - lo
    w, h, pl, pr, pt, pb = 320, 118, 34, 8, 14, 20
    iw, ih = w - pl - pr, h - pt - pb
    def X(i):
        return pl + i * iw / (len(pts_data) - 1)
    def Y(v):
        return pt + (hi - v) / span * ih
    def line(data, color, dash=""):
        pp = []
        for i, (k, v) in enumerate(data):
            if step and i:
                pp.append(f"{X(i):.1f},{Y(data[i-1][1]):.1f}")
            pp.append(f"{X(i):.1f},{Y(v):.1f}")
        return (f'<polyline points="{" ".join(pp)}" fill="none" stroke="{color}" '
                f'stroke-width="2" {dash}/>')
    area_pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, (k, v) in enumerate(pts_data))
    out = [f'<svg class="ind-chart" viewBox="0 0 {w} {h}" role="img" '
           f'aria-label="近3年趨勢圖">']
    for frac in (0, 0.5, 1):
        yv = lo + span * frac
        yy = Y(yv)
        out.append(f'<line x1="{pl}" y1="{yy:.1f}" x2="{w-pr}" y2="{yy:.1f}" '
                   f'stroke="var(--border)" stroke-dasharray="3 3"/>'
                   f'<text x="{pl-3}" y="{yy+3:.1f}" text-anchor="end">{fmt.format(yv)}</text>')
    out.append(f'<polygon points="{pl},{pt+ih} {area_pts} {w-pr},{pt+ih}" '
               f'fill="var(--accent)" opacity="0.13"/>')
    if second:
        sec = [(str(k), float(v)) for k, v in second if isinstance(v, (int, float))]
        # 第二序列與主序列同期間對齊（同長度時直接用索引）
        if len(sec) == len(pts_data):
            out.append(line(sec, "var(--muted)", 'stroke-dasharray="4 3"'))
    out.append(line(pts_data, "var(--accent)"))
    for i, (k, v) in enumerate(pts_data):
        out.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="5" fill="transparent">'
                   f'<title>{esc(k)}：{fmt.format(v)}{esc(unit)}</title></circle>')
    lk, lv = pts_data[-1]
    out.append(f'<circle cx="{X(len(pts_data)-1):.1f}" cy="{Y(lv):.1f}" r="3.5" fill="#d64545"/>'
               f'<text x="{w-pr}" y="{max(10, Y(lv)-6):.1f}" text-anchor="end" '
               f'style="fill:var(--text);font-weight:700">{fmt.format(lv)}{esc(unit)}</text>')
    for i in sorted({0, len(pts_data) // 2, len(pts_data) - 1}):
        anchor = "start" if i == 0 else "end" if i == len(pts_data) - 1 else "middle"
        out.append(f'<text x="{X(i):.1f}" y="{h-5}" text-anchor="{anchor}">'
                   f'{esc(_period_label(pts_data[i][0]))}</text>')
    out.append('</svg>')
    return "".join(out)


def ind_trend_note(series, fmt="{:,.2f}", unit="", per_year=12):
    """最新與前期/去年同期增減、期間高低。"""
    data = [(str(k), float(v)) for k, v in (series or [])
            if isinstance(v, (int, float))]
    if len(data) < 2:
        return ""
    lk, lv = data[-1]
    def diff(idx, label):
        if len(data) <= idx:
            return ""
        d = lv - data[-1 - idx][1]
        return f"{label} {format(d, '+' + fmt[2:-1])}" + esc(unit)
    parts = [f'近{len(data)}期趨勢（{esc(data[0][0])}～{esc(lk)}）']
    p1 = diff(1, "與前期")
    if p1:
        parts.append(p1)
    py = diff(per_year, "去年同期")
    if py:
        parts.append(py)
    hi = max(data, key=lambda x: x[1]); lo = min(data, key=lambda x: x[1])
    parts.append(f'期間高 {fmt.format(hi[1])}{esc(unit)}（{esc(hi[0])}）'
                 f' · 低 {fmt.format(lo[1])}{esc(unit)}（{esc(lo[0])}）')
    return '<div class="ind-trend">' + " · ".join(parts) + '</div>'


def render(data: dict, configs: dict, generated_at: str) -> str:
    fx, go, wx = data.get("fx"), data.get("gold_oil"), data.get("weather")
    nba, other = data.get("nba"), data.get("other_sports")
    hist = (data.get("history") or {}).get("series", {})
    hist_src = (data.get("history") or {}).get("source", "Yahoo Finance")
    hist_url = (data.get("history") or {}).get("source_url", "https://finance.yahoo.com")
    hist_time = (data.get("history") or {}).get("data_time")
    freeway = data.get("freeway")
    news = data.get("news") or {}
    cpc = data.get("cpc_oil") or {}
    _cpc95 = next((f["price"] for f in cpc.get("fuels", []) if f.get("key") == "95"), None)
    cpc95 = _cpc95
    cpc_wk = (cpc.get("weekly_change") or {}).get("95")
    _comm = data.get("commodities") or {}
    btc = _comm.get("btc")
    _econ_seed = configs.get("economy") or {}
    _econ_live = data.get("econ") or {}
    def _ind(key):
        """經濟/房市指標：即時抓到的值覆蓋種子並追加到歷史序列末端。"""
        base = dict(_econ_seed.get(key) or {})
        live = _econ_live.get(key) or {}
        if live.get("value") is not None:
            base["value"] = live["value"]
            if live.get("period"):
                base["period"] = live["period"]
            base["_live"] = True
            # 每日 fetcher 追加新值：period 解析成序列 key，比末點新就 append、同期間覆寫
            m = re.search(r"(\d{4})年(\d{1,2})月", str(live.get("period", "")))
            m2 = re.search(r"(\d{4}-\d{2}-\d{2})", str(live.get("period", "")))
            skey = (f"{m.group(1)}-{int(m.group(2)):02d}" if m
                    else m2.group(1) if m2 else None)
            series = [list(x) for x in (base.get("series") or [])]
            if skey and series:
                if skey > str(series[-1][0]):
                    series.append([skey, live["value"]])
                elif skey == str(series[-1][0]):
                    series[-1][1] = live["value"]
                base["series"] = series[-40:]
        return base
    flights = configs["flights"]
    dests = flights.get("destinations", [])
    try:
        _gen_d = date.fromisoformat(generated_at[:10])
    except Exception:
        _gen_d = date.today()
    ranked_win = window_ranked(flights, dests, _gen_d)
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
        reminders.append((f"台北未來12小時降雨機率最高 {wx['rain_prob_12h']}%，出門記得帶傘", "weather", "sec-weather"))
    if wx and wx.get("aqi") is not None and wx["aqi"] > 100:
        reminders.append((f"台北空氣品質 AQI {wx['aqi']}，敏感族群注意", "weather", "sec-weather"))
    for key, label, thr in (("usd", "美元匯率", 1.0), ("gold", "金價", 1.5), ("wti", "國際油價", 2.0)):
        ser = hist.get(key) or []
        if len(ser) >= 2 and ser[-2][1]:
            chg = (ser[-1][1] - ser[-2][1]) / ser[-2][1] * 100
            if abs(chg) >= thr:
                reminders.append((f"{label}單日{'大漲' if chg > 0 else '大跌'} {chg:+.1f}%", "econ", "sec-fx" if key == "usd" else ("sec-gold" if key == "gold" else "sec-oil")))
    if gen_date.weekday() in (5, 6):
        reminders.append(("中油油價每週一凌晨調整，週末留意下週漲跌公告", "econ", "sec-oil"))
    if ranked_win and ranked_win[0][0] <= -10:
        _drop0, d0, w0 = ranked_win[0]
        reminders.append((f"機票優惠：{w0['name']} {d0['country']} {d0['city']} 比同區間歷史低 {abs(_drop0):.0f}%", "transport", "sec-flights"))
    elif priced:
        d0 = priced[0]
        reminders.append((f"彈性日期最低機票（淡季參考）：{d0['country']} {d0['city']} NT$ {d0['current_price_twd']:,}", "transport", "sec-flights"))
    if freeway and freeway.get("slowest") and freeway["slowest"][0]["speed"] < 40:
        s0 = freeway["slowest"][0]
        reminders.append((f"國道壅塞：{s0['name']} 僅 {s0['speed']:.0f} km/h", "transport", "sec-freeway"))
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
                reminders.append((f"{label}資料已更新（{upd[:10]} 查證）", "econ" if cfg_name == "rates" else "housing", "sec-rates" if cfg_name == "rates" else "sec-house"))
        except Exception:
            pass
    if nba and nba["events"]:
        reminders.append((f"今日 NBA {len(nba['events'])} 場", "fun", "sec-nba"))
    reminders = reminders[:5]
    if reminders:
        alert_html = ('<b>今日提醒</b><ul class="rem-list">' + "".join(
            f'<li><span class="rem" onclick="goTab(\'{t}\',\'{a}\')">{esc(txt)}</span></li>'
            for txt, t, a in reminders) + '</ul>')
    else:
        alert_html = "<b>今日提醒</b><ul class=\"rem-list\"><li>今日無特別提醒</li></ul>"

    # ---- 天氣卡（總覽摘要 + 天氣分頁細項共用，class 供即時刷新；點卡原地展開細項）----
    # 細項先放每日重建的台北值，定位成功後 JS 用所在地區即時值覆寫同一批欄位。
    wx = wx or {}
    rain = wx.get("rain_prob_12h")

    def _fmt(v, suffix=""):
        return "—" if v is None else f"{v}{suffix}"

    hours_html = _wx_hours_svg(wx.get("hourly12"))
    days_html = _wx_days_svg(wx.get("daily7"))
    hilo = (f'{_fmt(wx.get("today_lo_c"), "°")} – {_fmt(wx.get("today_hi_c"), "°C")}')
    wx_detail = (
        '<div class="wx-detail">'
        '<div class="wx-meta">'
        f'<span>今日高低溫 <b class="wx-hilo">{esc(hilo)}</b></span>'
        f'<span>體感 <b class="wx-feels">{esc(_fmt(wx.get("feels_c"), "°C"))}</b></span>'
        f'<span>濕度 <b class="wx-hum">{esc(_fmt(wx.get("humidity"), "%"))}</b></span>'
        f'<span>風速 <b class="wx-wind">{esc(_fmt(wx.get("wind_kmh"), " km/h"))}</b></span>'
        f'<span>AQI <b class="wx-aqi">{esc(_fmt(wx.get("aqi")))}</b>'
        f' · PM2.5 <b class="wx-pm25">{esc(_fmt(wx.get("pm25")))}</b></span>'
        '</div>'
        '<div class="wx-h">未來12小時（氣溫 · 降雨機率）</div>'
        f'<div class="wx-hours">{hours_html}</div>'
        '<div class="wx-h">未來7天（高低溫 · 降雨機率）</div>'
        f'<div class="wx-days">{days_html}</div>'
        '<div class="wx-empty wx-detail-note">先顯示台北資料；允許定位後自動改所在地區即時值。</div>'
        '</div>')
    def make_wx_card(expanded=False):
        detail = wx_detail.replace('class="wx-detail"',
                                   'class="wx-detail on"' if expanded else 'class="wx-detail"', 1)
        if expanded:
            head = ('<div class="card click" role="button" aria-expanded="true" '
                    'onclick="toggleWx(this,event)">')
            more = '<span class="more">收合細項 ›</span>'
        else:
            head = ('<div class="card click" '
                    'onclick="goTab(\'weather\',\'sec-weather\')">')
            more = '<span class="more">點看細項 ›</span>'
        return (
            head
            + f'<div class="label">{icon("cloud")}天氣 · <span class="wx-place">台北</span>'
            + more + '</div>'
            + f'<div class="value wx-main">{esc(wx.get("weather_text", "—"))} '
            + f'{esc(_fmt(wx.get("temp_c"), "°C"))}</div>'
            + f'<div class="note">未來12小時降雨機率最高 <b class="wx-rain">'
            + f'{esc(str(rain) + "%" if rain is not None else "—")}</b>'
            + f' · AQI <span class="wx-aqi">{esc(_fmt(wx.get("aqi")))}</span><br>'
            + '<span class="wx-live">允許定位後自動改顯示所在地區氣溫與降雨機率；未定位先顯示台北</span></div>'
            + (detail if expanded else '')
            + f'{src_line(wx.get("source", "Open-Meteo"), wx.get("source_url", "https://open-meteo.com"), wx.get("data_time"))}</div>')

    wx_card = make_wx_card()                 # 總覽：點進天氣分頁
    wx_card_detail = make_wx_card(expanded=True)  # 天氣分頁：細項直接展開，可收合

    # ---- 總覽卡片（全部可點）----
    news_card = (
        '<div class="card click" onclick="goTab(\'news\',\'sec-news\')">'
        f'<div class="label">{icon("news")}國際新聞<span class="more">點看新聞 ›</span></div>'
        '<div id="news-ov"></div>'
        '<div class="note">只收通訊社與公共媒體，點標題看原文。</div></div>')
    cards = [wx_card, news_card]
    cards.append(
        '<div class="card click" onclick="goTab(\'salary\',\'sec-salary\')">'
        f'<div class="label">{icon("salary")}薪資查詢<span class="more">點看薪資 ›</span></div>'
        '<div class="value" style="font-size:18px" id="sal-ov-value">目前看：行業薪資中位數</div>'
        '<div class="note" id="sal-ov-note">點進去可換產業／職類／公司，輸入你的薪資看百分位</div></div>')
    if fx:
        cards.append(
            '<div class="card click" onclick="goTab(\'econ\',\'sec-fx\')">'
            f'<div class="label">{icon("fx")}美元匯率<span class="more">點看趨勢 ›</span></div>'
            f'<div class="value">{fx["usd_twd"]:.2f}</div>'
            f'{chart_svg(hist.get("usd"), height=40, spark=True)}'
            f'<div class="note">日圓 {fx["jpy_twd"]:.4f} · 歐元 {fx["eur_twd"]:.2f}（對台幣）<br>'
            f'{hi_lo_note(hist.get("usd"))}</div>'
            f'{src_line(fx["source"], fx["source_url"], fx.get("data_time"))}</div>')
    else:
        cards.append(missing_card("匯率", "ExchangeRate-API",
                                  "https://www.exchangerate-api.com", "econ", "sec-fx"))
    if go and go.get("wti_usd"):
        cards.append(
            '<div class="card click" onclick="goTab(\'econ\',\'sec-oil\')">'
            f'<div class="label">{icon("oil")}國際油價（西德州原油）<span class="more">點看趨勢 ›</span></div>'
            f'<div class="value">US$ {go["wti_usd"]:.2f} / 桶</div>'
            f'{chart_svg(hist.get("wti"), height=40, spark=True)}'
            f'<div class="note">布蘭特 US$ {go.get("brent_usd") or "—"}'
            + (f'<br>台灣95無鉛 NT$ {cpc95:.1f}/公升（本週 {cpc_wk:+.1f} 元）' if cpc95 else '')
            + '<br>'
            f'{hi_lo_note(hist.get("wti"))}</div>'
            f'{src_line(go["source"], go["source_url"], go.get("wti_time"))}</div>')
    else:
        cards.append(missing_card("國際油價", "Yahoo Finance",
                                  "https://finance.yahoo.com", "econ", "sec-oil"))
    if go and go.get("gold_usd_oz"):
        qian = go.get("gold_twd_per_qian")
        cards.append(
            '<div class="card click" onclick="goTab(\'econ\',\'sec-gold\')">'
            f'<div class="label">{icon("gold")}國際金價<span class="more">點看趨勢 ›</span></div>'
            f'<div class="value">US$ {go["gold_usd_oz"]:,.0f} / 盎司</div>'
            f'{chart_svg(hist.get("gold"), height=40, spark=True)}'
            '<div class="note">'
            + (f'換算約 NT$ {qian:,.0f} / 錢（參考）<br>' if qian else '')
            + f'{hi_lo_note(hist.get("gold"), "{:,.0f}")}</div>'
            f'{src_line(go["source"], go["source_url"], go.get("gold_time"))}</div>')
    else:
        cards.append(missing_card("國際金價", "Yahoo Finance",
                                  "https://finance.yahoo.com", "econ", "sec-gold"))
    if ranked_win:
        top = " · ".join(
            f'{esc(w["name"])} {esc(d["country"])} {esc(d["city"])} '
            f'<span class="down">{drop:.0f}%</span>'
            for drop, d, w in ranked_win[:3])
        cards.append(
            '<div class="card click" onclick="goTab(\'transport\',\'sec-flights\')">'
            f'<div class="label">{icon("plane")}便宜機票 · 指定區間比同區間歷史跌最多<span class="more">點看細項 ›</span></div>'
            f'<div class="value" style="font-size:17px">{top}</div>'
            '<div class="note">連假區間價格跟同區間歷次查價中位數比，不是跟平常價比。點進交通選區間。</div>'
            f'{src_line("data_life/flights.json 設定檔", None, flights.get("updated"), manual=True)}</div>')
    elif priced:
        top = " · ".join(f'{esc(d["country"])} {esc(d["city"])} NT$ {d["current_price_twd"]:,}' for d in priced[:3])
        cards.append(
            '<div class="card click" onclick="goTab(\'transport\',\'sec-flights\')">'
            f'<div class="label">{icon("plane")}便宜機票 · 彈性日期最低（淡季參考）<span class="more">點看細項 ›</span></div>'
            f'<div class="value" style="font-size:17px">{top}</div>'
            '<div class="note">台北出發來回含稅的彈性最低價；連假指定日期價格點進交通選區間看，同區間歷史累積滿3筆後改列跌幅排名。</div>'
            f'{src_line("data_life/flights.json 設定檔", None, flights.get("updated"), manual=True)}</div>')
    else:
        cards.append(
            '<div class="card click" onclick="goTab(\'transport\',\'sec-flights\')">'
            f'<div class="label">{icon("plane")}便宜機票<span class="more">點看細項 ›</span></div>'
            '<div class="value" style="font-size:18px">尚未查證價格</div>'
            f'<div class="note">追蹤 {len(dests)} 個目的地，點進交通搜尋國家並連到 Google Flights 查即時價。</div>'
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
    cards.append(
        '<div class="card click" onclick="goTab(\'fashion\',\'sec-fashion\')">'
        f'<div class="label">{icon("shirt")}穿搭 · 今日推薦配色<span class="more">點看穿搭 ›</span></div>'
        '<div id="fs-ov-photo"></div>'
        '<div class="ov-sw" id="fs-ov-sw"></div>'
        '<div class="value" style="font-size:18px" id="fs-ov-name">今日配色</div>'
        '<div class="note">今日穿搭每天換一套，亞洲模特兒、男女可切換；點進去自由搭配。</div></div>')
    goods = configs["goods"]
    cards.append(
        '<div class="card click" onclick="goTab(\'goods\',\'sec-goods\')">'
        f'<div class="label">{icon("cart")}民生用品<span class="more">點看比價 ›</span></div>'
        '<div class="value" style="font-size:18px">市場 / 超市 / 百貨分欄比</div>'
        '<div class="note">同品項換算單位價，點進去看三欄比價表。</div>'
        f'{src_line("data_life/goods.json 設定檔", None, goods.get("updated"), manual=True)}</div>')

    # ---- 經濟 / 房市總覽卡 ----
    _cpi = _ind("cpi"); _un = _ind("unemployment"); _rd = _ind("rediscount")
    cards.append(
        '<div class="card click" onclick="goTab(\'econ\',\'sec-econ-ind\')">'
        f'<div class="label">{icon("chart")}經濟指標<span class="more">點看細項 ›</span></div>'
        f'<div class="value" style="font-size:18px">CPI 年增 {_cpi.get("value","—")}% · 失業率 {_un.get("value","—")}%</div>'
        f'<div class="note">央行重貼現率 {_rd.get("value","—")}%'
        + (f' · 比特幣 US$ {btc["price"]:,.0f}（{btc.get("change_pct") or 0:+.1f}%）' if btc and btc.get("price") else '')
        + '<br>匯率、油金、利率、水電價也在經濟分頁。</div></div>')
    _hi_rows = ((configs["house_utilities"].get("house_index") or {}).get("rows") or [])
    _nat = next((r for r in _hi_rows if r.get("area") == "全國"), {})
    _tr = _ind("transfers"); _rent = _ind("rent_index")
    cards.append(
        '<div class="card click" onclick="goTab(\'housing\',\'sec-house\')">'
        f'<div class="label">{icon("house")}房市<span class="more">點看細項 ›</span></div>'
        f'<div class="value" style="font-size:18px">全國房價指數 {_nat.get("index","—")}（年 {_nat.get("yoy_pct",0):+.2f}%）</div>'
        f'<div class="note">買賣移轉 {_tr.get("value","—"):,} 棟（{_tr.get("period","")}）'
        f' · 房租指數年增 {_rent.get("yoy_pct","—")}%<br>六都+新竹、房貸利率、建照使照、預售屋在房市分頁。</div></div>')

    # ---- 今日重點排序：變動較大的卡排前面並標原因（門檻見總覽摺疊說明）----
    def _day_chg(key):
        ser = hist.get(key) or []
        if len(ser) >= 2 and ser[-2][1]:
            return (ser[-1][1] - ser[-2][1]) / ser[-2][1] * 100
        return None
    _anom = [(0, "")] * len(cards)  # 順序：天氣 新聞 薪資 匯率 油價 金價 機票 NBA 娛樂 時尚 民生 經濟 房市
    _wt = str(wx.get("weather_text") or "")
    if any(k in _wt for k in ("颱", "豪雨", "大雨", "雷雨")):
        _anom[0] = (95, f"今日重點：天氣警示（{_wt}）")
    elif rain is not None and rain >= 70:
        _anom[0] = (90, f"今日重點：未來12小時降雨機率最高 {rain}%")
    elif wx.get("aqi") is not None and wx["aqi"] > 100:
        _anom[0] = (70, f"今日重點：AQI {wx['aqi']} 空氣品質不佳")
    elif rain is not None and rain >= 50:
        _anom[0] = (55, f"今日重點：降雨機率最高 {rain}%，記得帶傘")
    _multi = max([int(it.get("multi") or 1) for it in (news.get("items") or [])] or [1])
    if _multi >= 3:
        _anom[1] = (80, f"今日重點：國際大事，多家媒體報導同一事件 ×{_multi}")
    _fxc = _day_chg("usd")
    if _fxc is not None and abs(_fxc) >= 0.5:
        _anom[3] = (75, f"今日重點：美元匯率單日 {_fxc:+.1f}%")
    if cpc_wk is not None and abs(cpc_wk) >= 1:
        _anom[4] = (85, f"今日重點：台灣油價本週 {'漲' if cpc_wk > 0 else '跌'} {abs(cpc_wk):.1f} 元")
    else:
        _oc = _day_chg("wti")
        if _oc is not None and abs(_oc) >= 2:
            _anom[4] = (75, f"今日重點：國際油價單日 {_oc:+.1f}%")
    _gc = _day_chg("gold")
    if _gc is not None and abs(_gc) >= 1.5:
        _anom[5] = (65, f"今日重點：金價單日 {_gc:+.1f}%")
    if ranked_win and ranked_win[0][0] <= -10:
        _anom[6] = (80, f"今日重點：機票指定區間比同區間歷史跌 {abs(ranked_win[0][0]):.0f}%")
    elif ranked_win and ranked_win[0][0] <= -5:
        _anom[6] = (50, f"今日重點：機票指定區間比同區間歷史跌 {abs(ranked_win[0][0]):.0f}%")
    if nba and any(str(e.get("state") or e.get("status") or "").lower() in ("in", "live", "inprogress")
                   for e in nba.get("events", [])):
        _anom[7] = (60, "今日重點：NBA 賽事進行中")
    if btc and btc.get("change_pct") is not None and abs(btc["change_pct"]) >= 5:
        _anom[11] = (70, f"今日重點：比特幣單日 {btc['change_pct']:+.1f}%")
    elif _cpi.get("value") is not None and _cpi["value"] >= 3:
        _anom[11] = (50, f"今日重點：CPI 年增 {_cpi['value']}% 偏高")
    _order = sorted(range(len(cards)), key=lambda i: -_anom[i][0])
    cards = [re.sub(r'^(<div[^>]*>)', r'\1<div class="anomaly">' + _anom[i][1] + '</div>', cards[i], count=1)
             if _anom[i][0] else cards[i] for i in _order]


    # ---- 經濟（匯率/油價/金價/商品/利率/經濟指標/水電價）----
    def ind_card(key, fmt="{:,.2f}"):
        d = _ind(key)
        if not d:
            return ""
        val = d.get("value")
        shown = (fmt.format(val) + esc(d.get("unit", ""))) if isinstance(val, (int, float)) else esc(val)
        src = esc(d.get("source_name", ""))
        if d.get("source_url"):
            src = f'<a href="{esc(d["source_url"])}" target="_blank" rel="noopener">{src}</a>'
        series = d.get("series") or []
        per_year = 4 if series and "Q" in str(series[-1][0]) else 12
        chart = ""
        if key == "rediscount" and d.get("meetings"):
            mser = [[m[0], m[1]] for m in d["meetings"]]
            chart = (ind_trend_svg(mser, fmt, d.get("unit", ""), step=True)
                     + '<div class="ind-trend">每季理監事會後利率（階梯線，'
                       '升半碼自次日生效）· 近16次會議</div>')
        elif series:
            chart = (ind_trend_svg(series, fmt, d.get("unit", ""),
                                   second=d.get("core_series"))
                     + ind_trend_note(series, fmt, d.get("unit", ""), per_year)
                     + ('<div class="ind-trend">虛線＝核心CPI（不含蔬果能源）</div>'
                        if d.get("core_series") else ''))
        return (f'<div class="card"><div class="label">{esc(d.get("label"))}</div>'
                f'<div class="value">{shown}</div>{chart}'
                f'<div class="note">{esc(d.get("period",""))} · {esc(d.get("note",""))}</div>'
                f'<div class="src">{"自動抓取" if d.get("_live") else "設定檔資料"}：{src} · {esc(d.get("date",""))}</div></div>')

    econ = [f'<div class="section" id="sec-fx">{icon("fx")}匯率趨勢（近90日）</div><div class="grid">']
    if fx:
        econ.append(trend_card("美元 / 台幣", f'{fx["usd_twd"]:.2f}',
                                hist.get("usd"), "{:,.2f}",
                                hist_src, hist_url, hist_time))
        econ.append(trend_card("日圓 / 台幣（1日圓）", f'{fx["jpy_twd"]:.4f}',
                                hist.get("jpy"), "{:,.4f}",
                                hist_src, hist_url, hist_time))
        econ.append(trend_card("歐元 / 台幣", f'{fx["eur_twd"]:.2f}',
                                hist.get("eur"), "{:,.2f}",
                                hist_src, hist_url, hist_time))
    else:
        econ.append(missing_card("匯率", "ExchangeRate-API",
                                  "https://www.exchangerate-api.com"))
    econ.append('</div><div class="foot">紅點＝近90日高點、綠點＝低點；'
                 '匯率為參考價，不是銀行買賣牌告價。</div>')
    econ.append(f'<div class="section" id="sec-oil">{icon("oil")}油價（國際原油趨勢 + 台灣零售油價）</div><div class="grid">')
    if go and go.get("wti_usd"):
        econ.append(trend_card("西德州原油 US$/桶", f'{go["wti_usd"]:.2f}',
                                hist.get("wti"), "{:,.2f}",
                                hist_src, hist_url, hist_time))
    if go and go.get("brent_usd"):
        econ.append(trend_card("布蘭特原油 US$/桶", f'{go["brent_usd"]:.2f}',
                                hist.get("brent"), "{:,.2f}",
                                hist_src, hist_url, hist_time))
    if not (go and (go.get("wti_usd") or go.get("brent_usd"))):
        econ.append(missing_card("國際油價", "Yahoo Finance", "https://finance.yahoo.com"))
    # 台灣零售油價四油品合併進油價區塊（中油官方 open data + 歷史週價）
    if cpc.get("fuels"):
        _wk = cpc.get("weekly_change") or {}
        _fuel_cells = "".join(
            f'<div class="tier"><div class="r">{esc(f["label"])}</div>'
            f'<div class="p">{f["price"]:.1f}</div>'
            f'<div class="r">本週 {(_wk.get(f["key"]) or 0):+.1f} 元</div></div>'
            for f in cpc["fuels"])
        _hist95 = (cpc.get("history") or {}).get("95") or []
        _next = ("下週牌價已公告（生效日 " + esc(cpc.get("effective")) + "）"
                 if cpc.get("next_announced")
                 else "下週調整尚未公告（中油週末公告、週一凌晨生效）；"
                      "目前政府減徵貨物稅＋中油吸收，公式試算失真，不做預估猜測")
        econ.append(
            '<div class="card"><div class="label">台灣零售油價（中油牌價，元/公升）</div>'
            f'<div class="tiers">{_fuel_cells}</div>'
            f'{chart_svg(_hist95)}'
            f'<div class="note">95無鉛近13週走勢（每週一生效價）；'
            f'本期生效日 {esc(cpc.get("effective"))}。{_next}。</div>'
            f'{src_line(cpc.get("source","台灣中油"), cpc.get("url"), cpc.get("effective"))}</div>')
    else:
        econ.append(missing_card("台灣零售油價", "台灣中油 open data", "https://www.cpc.com.tw/"))
    econ.append(f'</div><div class="section" id="sec-gold">{icon("gold")}金價趨勢（近90日）</div><div class="grid">')
    if go and go.get("gold_usd_oz"):
        qian = go.get("gold_twd_per_qian")
        econ.append(trend_card(
            "國際金價 US$/盎司", f'{go["gold_usd_oz"]:,.0f}',
            hist.get("gold"), "{:,.0f}", hist_src, hist_url, hist_time))
        if qian:
            econ.append(f'<div class="card"><div class="label">換算台幣（參考）</div>'
                         f'<div class="value">NT$ {qian:,.0f} / 錢</div>'
                         '<div class="note">以美元匯率換算，未含銀樓買賣價差與工錢。</div>'
                         f'{src_line(go["source"], go["source_url"], go.get("gold_time"))}</div>')
    else:
        econ.append(missing_card("國際金價", "Yahoo Finance", "https://finance.yahoo.com"))
    econ.append(f'</div><div class="section" id="sec-comm">{icon("chart")}比特幣 / 天然氣 / 銅</div><div class="grid">')
    for _k in ("btc", "ng", "hg"):
        _c = _comm.get(_k)
        if _c and _c.get("price"):
            _chg = _c.get("change_pct")
            econ.append(trend_card(
                f'{_c["label"]}（{_c["unit"]}）',
                f'{_c["price"]:,.2f}' + (f' <span class="{"pos" if (_chg or 0) > 0 else "neg"}">{_chg:+.1f}%</span>' if _chg is not None else ''),
                _c.get("series"), "{:,.2f}", "Yahoo Finance", "https://finance.yahoo.com", None))
        else:
            econ.append(missing_card({"btc": "比特幣", "ng": "天然氣", "hg": "銅"}[_k],
                                     "Yahoo Finance", "https://finance.yahoo.com"))
    econ.append(f'</div><div class="section" id="sec-rates">{icon("percent")}利率（房貸 / 定存 / 信貸）</div>')
    econ.append(config_rows(configs["rates"], "尚未設定"))
    econ.append(f'<div class="section" id="sec-econ-ind">{icon("chart")}經濟指標（通膨 / 失業 / 央行利率）</div><div class="grid">')
    econ.append(ind_card("cpi")); econ.append(ind_card("unemployment")); econ.append(ind_card("rediscount", "{:,.3f}"))
    econ.append('</div>')
    econ.append(f'<div class="section" id="sec-util">{icon("bolt")}水電價</div>')
    _hu = dict(configs["house_utilities"])
    _hu["items"] = [it for it in _hu.get("items", []) if "零售油價" not in str(it.get("label", ""))]
    econ.append(utilities_html(_hu))
    econ.append('<div class="foot">利率、水電價沒有免費即時 API：查證官方來源後填入設定檔，'
                 '標資料日期，依公告或每月更新。CPI／失業率每月、重貼現率每季，'
                 '程式每日嘗試抓官方最新值，抓不到用設定檔種子並標日期。</div>')

    # ---- 房市（房價指數/房貸利率/租金/移轉/建照使照/預售屋）----
    housing = [f'<div class="section" id="sec-house">{icon("house")}房價指數（六都 + 新竹）</div>']
    housing.append(house_index_html(configs["house_utilities"]))
    housing.append('<div class="grid">' + ind_card("house_price_index") + '</div>')
    housing.append(f'<div class="section" id="sec-mortgage">{icon("percent")}房貸利率</div>')
    _rates = configs["rates"]
    _mort = dict(_rates); _mort["items"] = [it for it in _rates.get("items", []) if "房貸" in str(it.get("label", ""))]
    housing.append(config_rows(_mort, "尚未設定"))
    housing.append(f'<div class="section" id="sec-house-ind">{icon("chart")}租金 / 交易量 / 供給 / 預售屋</div><div class="grid">')
    housing.append(ind_card("rent_index")); housing.append(ind_card("transfers", "{:,.0f}"))
    housing.append(ind_card("building_permits", "{:,.0f}")); housing.append(ind_card("use_permits", "{:,.0f}"))
    housing.append(ind_card("presale", "{:,.1f}"))
    housing.append('</div>')
    housing.append('<div class="foot">房價指數每季、租金指數與移轉棟數每月、建照/使照每月（落後約1–2月）、'
                   '預售屋中位單價每季由實價登錄自行彙總；都標期間與來源，不是即時數字。'
                   '移轉棟數看買氣、建照看未來供給、使照看完工交屋量。</div>')

    # ---- 天氣 / 交通（原出行拆成兩分頁，2026-12-24）----
    weather_panel = [f'<div class="section" id="sec-weather">{icon("cloud")}天氣（所在地區）</div>'
              '<div class="grid">', wx_card_detail, '</div>',
              '<div class="foot">允許瀏覽器定位後，這裡自動改顯示你所在地區的'
              '氣溫與未來12小時降雨機率（Open-Meteo，每10分鐘刷新）；'
              '拒絕定位或定位失敗就顯示台北。位置只在你的瀏覽器使用，不會上傳。</div>']
    transport = []
    fw = configs["freeway"]
    freeway_html = []  # 國道壅塞放交通分頁最下面（使用者 2026-12-24）
    freeway_html.append(f'<div class="section" id="sec-freeway">{icon("road")}國道壅塞</div>')
    if freeway and freeway.get("slowest"):
        rows = "".join(
            f'<div class="row"><div><b>{esc(s["name"])}</b></div>'
            f'<div class="right"><b class="{"warn" if s["speed"] < 60 else ""}">'
            f'{s["speed"]:.0f} km/h</b></div></div>'
            for s in freeway["slowest"])
        freeway_html.append(f'<div class="rows">{rows}</div>')
        freeway_html.append(src_line(freeway["source"], freeway["source_url"],
                               freeway.get("data_time")))
        freeway_html.append('<div class="foot">上面是目前最慢的路段（頁面產生當下）；'
                      '即時路況請點 <a href="https://1968.freeway.gov.tw" '
                      'target="_blank" rel="noopener">1968 官方即時路況</a>。</div>')
    else:
        freeway_html.append(
            '<div class="rows"><div class="row">'
            '<div><b>即時路況暫時抓不到</b>'
            f'<div class="muted">高公局開放資料連不上（最後嘗試 {esc(generated_at)}），'
            '每次重建會再試。出發前請看官方即時路況。</div></div>'
            f'<div class="right"><a class="btn" href="{esc(fw.get("source_url") or "https://1968.freeway.gov.tw")}" '
            'target="_blank" rel="noopener">1968 官方即時路況</a></div></div></div>')
        freeway_html.append(src_line(fw.get("source_name", "高速公路局 1968 即時路況"),
                               fw.get("source_url"), fw.get("updated"), manual=True))
        freeway_html.append('<iframe class="waze" loading="lazy" title="Waze 即時路況地圖" '
                      'src="https://embed.waze.com/iframe?zoom=9&lat=24.8&lon=121.0&ct=livemap"></iframe>'
                      '<div class="foot">上圖為 Waze 即時路況地圖（壅塞顏色與事件，僅供參考）；'
                      '國道官方路段速率需 TDX 金鑰，設定 GitHub Secrets 後會自動列最慢路段。</div>')
    transport.append(f'<div class="section" id="sec-flights">{icon("plane")}便宜機票 · 指定日期比價</div>')
    _cat = flights.get("catalog") or []
    _cat_countries = len({c[0] for c in _cat if c})
    _wins = upcoming_windows(flights, _gen_d)
    _win_opts = ['<option value="flex" selected>彈性日期最低（淡季參考）</option>']
    for _w in _wins:
        _win_opts.append(
            f'<option value="{esc(_w["id"])}">{esc(_w["name"])} · {_w["depart"]} ~ {_w["return"]}</option>')
    _win_opts.append('<option value="custom">自訂日期（下方選）</option>')
    transport.append(
        '<div class="flight-controls"><label for="flight-window">指定出發區間</label>'
        f'<select id="flight-window" onchange="setFlightWindow(this.value)" aria-label="指定出發區間">{"".join(_win_opts)}</select></div>'
        '<div class="flight-controls"><label for="flight-depart">自訂日期</label>'
        '<input type="date" id="flight-depart" aria-label="出發日期">'
        '<span class="muted">出發</span>'
        '<input type="date" id="flight-return" aria-label="回程日期">'
        '<span class="muted">回程</span>'
        '<button type="button" onclick="applyCustomFlight(false)">套用自訂日期</button>'
        '<button type="button" onclick="applyCustomFlight(true)">存成常用區間</button></div>'
        '<div class="flight-chips" id="flight-custom-chips"></div>'
        '<div class="foot" style="margin:0 0 10px" id="flight-win-note">目前看：彈性日期最低（淡季參考）。選上方連假區間，看指定日期的價格與同區間歷史比較。</div>')
    transport.append('<input class="search" id="flight-q" placeholder="搜尋國家、城市或機場代碼，例如：紐西蘭、奧克蘭、AKL" oninput="filterFlights()">')
    transport.append(
        f'<div class="foot" style="margin:0 0 10px">兩層分清：<b>追蹤中 {len(dests)} 個</b>有查證價格，'
        '依出發區間（連假/彈性最低）記錄查價歷史，跟同區間歷次中位數、去年同區間、淡季參考比；'
        '設了每日查價金鑰就每天依區間日期自動更新，沒設就用查證種子價並標查價日期。'
        f'<b>目錄可搜 {len(_cat)} 個城市／{_cat_countries} 國</b>未每日追蹤、不編價格，'
        '搜尋後點 Google Flights 或 Skyscanner 用所選區間日期即時查價。'
        '價格來源逐筆標在每列（Google Flights 查證價或 Skyscanner/KAYAK 種子價）；點「全年價格趨勢」看逐月旺淡季。'
        '<span id="flight-count"></span></div>')
    # 初始列（彈性最低）：JS 啟動後會依所選區間重繪同一份資料
    rows = []
    for d in sorted(dests, key=lambda x: x.get("current_price_twd") or 10**9):
        if d.get("current_price_twd"):
            _st = (d.get("_win_stats") or {}).get("flex") or {}
            price = f'<b>NT$ {d["current_price_twd"]:,}</b>'
            if _st.get("baseline") and _st.get("drop_pct") is not None:
                price += (f'<div class="muted">同區間歷史中位數 NT$ {_st["baseline"]:,} · '
                          f'<span class="{"down" if _st["drop_pct"] < 0 else "up"}">{_st["drop_pct"]:+.0f}%</span></div>')
            else:
                price += f'<div><span class="pill">同區間歷史累積中（{_st.get("count") or 0} 筆，滿3筆比中位數）</span></div>'
            if d.get("source_name"):
                src = esc(d["source_name"])
                if d.get("source_url"):
                    src = f'<a href="{esc(d["source_url"])}" target="_blank" rel="noopener">{src}</a>'
                _dates = (f'出發 {d["price_depart"]} ~ {d["price_return"]}'
                          if d.get("price_depart") and d.get("price_return")
                          else '彈性日期最低')
                price += (f'<div class="muted">{src} · 查價 {esc(d.get("price_date") or "")}'
                          f'<br>{_dates} · 來回含稅</div>')
        else:
            price = '<b>尚未查證價格</b><div class="muted">點右邊查即時價</div>'
        note = esc(d.get("travel_dates_note") or "台北出發來回 · 彈性日期")
        rows.append(f'<div class="row" data-search="{esc(d["country"])} {esc(d["city"])} {esc(d.get("city_en",""))} {esc(d.get("code",""))} {esc(d.get("aliases",""))}">'
                    f'<div><b>{esc(d["country"])} · {esc(d["city"])}'
                    + (f'（{esc(d["code"])}）' if d.get("code") else '')
                    + '</b> <span class="pill">追蹤中</span>'
                    + f'<div class="muted">{note}</div></div>'
                    f'<div class="right">{price}'
                    f'<div class="muted"><a href="{esc(gf_url(d.get("city_en") or d["city"]))}" target="_blank" rel="noopener">Google Flights 查價</a> · '
                    f'<a href="{esc(sky_url(d.get("code")))}" target="_blank" rel="noopener">Skyscanner 查價</a></div></div></div>')
    transport.append(f'<div class="rows" id="flight-list">{"".join(rows)}</div>')
    _tracked_keys = {(d.get("country"), d.get("city")) for d in dests}
    _cat_rows = []
    for c in _cat:
        if not c or len(c) < 4 or (c[0], c[1]) in _tracked_keys:
            continue
        _alias = c[4] if len(c) > 4 else ""
        _cat_rows.append(
            f'<div class="row" style="display:none" data-en="{esc(c[2])}" data-code="{esc(c[3])}" data-search="{esc(c[0])} {esc(c[1])} {esc(c[2])} {esc(c[3])} {esc(_alias)}">'
            f'<div><b>{esc(c[0])} · {esc(c[1])}（{esc(c[3])}）</b> <span class="pill">目錄 · 未每日追蹤</span>'
            f'<div class="muted">{esc(c[2])} · 台北出發來回，點右邊用所選區間日期即時查價</div></div>'
            f'<div class="right"><div class="muted"><a data-fl-gf href="{esc(gf_url(c[2]))}" target="_blank" rel="noopener">Google Flights 查價</a> · '
            f'<a data-fl-sky href="{esc(sky_url(c[3]))}" target="_blank" rel="noopener">Skyscanner 查價</a></div></div></div>')
    transport.append(f'<div class="rows" id="flight-catalog" style="display:none">{"".join(_cat_rows)}</div>')
    transport.append(
        '<div class="row" id="flight-none" style="display:none"><div>'
        '<b>目錄裡查不到這個目的地</b><div class="muted">換個關鍵字試試（中文國名／城市名、英文或機場代碼，'
        '例如：紐西蘭、奧克蘭、AKL），或直接用 Google Flights 查台北出發的即時票價。</div></div>'
        '<div class="right"><div class="muted"><a id="flight-none-link" href="https://www.google.com/travel/flights?q=Flights+from+Taipei" '
        'target="_blank" rel="noopener">Google Flights 查價</a></div></div></div>')
    transport.append(src_line("data_life/flights.json 設定檔", None, flights.get("updated"), manual=True))
    transport.append(
        '<details class="fold"><summary>指定日期比價怎麼算？來源與限制</summary>'
        '買機票是指定日期，所以改以「出發區間」為單位：預設連假區間（春節/清明/端午/中秋/國慶/跨年）'
        '依行政院人事行政總處行事曆推算出發與回程日（2027 已公告；2028 未公告，依農曆/節氣推算並標未公告，'
        '公告後可能差一天），另有紐西蘭 2027/4/2-4/11 專區。每個目的地每個區間記錄歷次查價，'
        '比較基準三個：同區間歷次查價中位數（滿3筆啟用跌幅，越接近出發通常越貴，中位數看得出現在算便宜還是貴）、'
        '去年同區間中位數（要累積滿一年才有）、淡季參考（彈性日期最低價，看連假比淡季貴多少）。'
        '舊的「平常價累積」已降為彈性最低的輔助（近90日中位數），總覽排名改指定區間比同區間歷史跌最多。<br>'
        '價格來源逐筆標：連假區間價與全年逐月趨勢是 Google Flights 指定日期查證價（1位成人來回含稅，'
        '最低價常是轉機，列內同時標直飛最低）；彈性最低（淡季參考）是 Skyscanner/KAYAK 人工查證種子價。'
        'Skyscanner/Google Flights 都沒有公開免費 API，Skyscanner 硬爬會被 captcha 擋下，'
        '所以不能每天自動抓全清單；每日自動查價用 Travelpayouts/Aviasales 免費金鑰（GitHub Secret），'
        '依區間日期抓近48小時搜尋快取最低價（非即時可訂價），沒設金鑰就用查證種子價並標日期，不假裝每日更新。'
        '「尚未查證該區間價格」就是該區間還沒有查證價，點連結用該日期即時查，不編數字。'
        '全年逐月趨勢是每月15日出發、22日回（7晚）的最低來回價抽樣，同一組日期比旺淡季趨勢，'
        '不是該月最低價，連假當週實際價以區間價為準；之後每日查價會輪替更新逐月點。'
        '自訂日期只產生查價連結並可存常用區間（存瀏覽器 localStorage），靜態頁不能即時抓價。'
        '訂票前請點 Google Flights 確認即時可訂價格與行李條件，廉航可能未含托運行李。<br>'
        '紀錄存在哪：查價歷史存在 GitHub Actions 的快取檔 cache/flight_history.json，'
        '不在 repo 裡、也不在你的電腦；快取若被 GitHub 清除，基準會重新累積（設定檔種子紀錄保留第一筆）。</details>')
    transport.extend(freeway_html)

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
        grows = "".join(
            f'<div class="row"><div><b>{esc(g.get("name"))}</b>'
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
        fun.append('<div class="foot">分數怎麼看：「爛番茄 42%」是影評評分，'
                   '指給好評的影評人比例；「觀眾 84-85%」是爛番茄觀眾評分，'
                   '指驗證觀眾中給好評的比例（不是平均分數）。'
                   '寫成 84-85% 是因為不同來源／查證時間看到的數字略有差異，'
                   '所以標範圍。影評低、觀眾高，代表影評人不愛但一般觀眾買單。</div>')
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
                  '<div class="foot" id="goods-none" style="display:none">查無此品項。目前清單還沒有這個品項，可以請 Muse 新增查證後加入；先換個關鍵字試試。</div>'
                  + src_line("data_life/goods.json 設定檔", None, goods.get("updated"), manual=True)
                  + '<div class="foot">為什麼不是即時價：台灣沒有官方即時超市比價 API，'
                    '上面是查證來源後填入的價格（每格標來源、查價日期與原始規格），'
                    '每週更新。同一品項換算單位價（每顆／每公升／每公斤／每抽），'
                    '傳統市場、超市、百貨超市分欄；特價、會員價、買一送一分開標。'
                    '查不到可靠價格的格子顯示待更新，不編數字。</div>')


    # ---- 國際新聞（白名單通訊社/公共媒體，news.json 快照即時刷新）----
    _src_names = "、".join(
        f'{esc(x["name"])}（{esc(x["kind"])}）'
        for x in (news.get("sources") or [])) or \
        "中央社 CNA、BBC 中文、BBC World、DW 德國之聲、UN News 聯合國新聞、NPR、PBS NewsHour、CBC News、Yonhap 韓聯社"
    _cat_btns = "".join(
        f'<button type="button" data-cat="{c}" onclick="newsFilter(\'{c}\')">{c}</button>'
        for c in ("全部", "國際政治", "經濟", "科技", "氣候災害", "其他國際"))
    news_panel = [
        f'<div class="section" id="sec-news">{icon("news")}國際新聞</div>',
        '<div class="foot" id="news-status" style="margin:0 0 4px"></div>',
        f'<div class="news-cats">{_cat_btns}</div>',
        '<div id="news-list"></div>',
        '<details class="fold"><summary>來源與篩選原則</summary>'
        f'<p>只收國際通訊社與公共媒體的官方新聞 feed：{_src_names}。'
        '不收政治傾向鮮明的媒體、內容農場、論壇、未具名爆料與純評論／社論；'
        '標題聳動（驚呆、震驚、必看等）與超過 48 小時的舊聞自動濾掉。'
        '同一事件多家媒體報導會合併並標「多家媒體報導」，可點各來源原文交叉比對。'
        '縮圖取自各來源 RSS 附圖；中央社與 DW 的 RSS 不附圖，改抓文章頁首圖補上，文章本身沒照片的顯示來源色塊。'
        '分類依關鍵字自動判斷。中文新聞（中央社、BBC 中文）排序提前，方便閱讀；'
        '英文標題保留原文不翻譯。</p>'
        '<p>限制：白名單＋多來源交叉能降低假新聞，但無法保證每則絕對正確；'
        '重要消息請點原文看完整報導。新聞快照約每 30 分鐘更新，頁面開著時每 15 分鐘自動讀取最新快照。</p>'
        '</details>',
    ]

    # ---- 薪資（行業：主計總處；公司：公開資訊觀測站；個人輸入只存瀏覽器）----
    sal_cfg = configs.get("salary") or {}
    salary_panel = [
        f'<div class="section" id="sec-salary">{icon("salary")}薪資查詢</div>',
        '<div class="foot" style="margin:0 0 10px">可依<b>行業</b>（下方下拉選單）、<b>職類</b>（搜尋護理師、工程師等）查詢，'
        '也能在下方比較兩家公司；畫面數字是目前選的行業／職類，換選單就換數字。</div>',
        '<div class="sal-controls">'
        '<span class="fs-seg" id="sal-view" role="group" aria-label="依行業或依職類">'
        '<button type="button" data-v="industry" onclick="salView(\'industry\')">依行業</button>'
        '<button type="button" data-v="occupation" onclick="salView(\'occupation\')">依職類</button></span>'
        '<label for="sal-industry" style="font-size:12px;color:var(--muted)">選行業</label>'
        '<select id="sal-industry" onchange="salIndustry(this.value)" aria-label="選擇行業"></select>'
        '<span id="sal-occ-box" style="display:none;flex:1 1 220px;min-width:0">'
        '<input class="search" style="margin:0;width:100%" id="sal-occ-q" '
        'placeholder="搜尋職類，例如：護理、工程師、業務、廚師" oninput="salOccSearch(this.value)"></span>'
        '<span class="fs-seg" id="sal-mode" role="group" aria-label="年薪月薪切換">'
        '<button type="button" data-m="annual" onclick="salMode(\'annual\')">年薪</button>'
        '<button type="button" data-m="monthly" onclick="salMode(\'monthly\')">月薪</button></span>'
        '<span class="sal-own"><input type="number" id="sal-own-input" min="0" step="any" '
        'placeholder="你的年薪（萬元）" onchange="salOwnChange()">'
        '<input type="number" id="sal-years" min="0" step="any" style="display:none;width:110px" '
        'placeholder="年資（年）" onchange="salYearsChange()">'
        '<button type="button" class="fs-btn" onclick="salOwnChange()">看我的位置</button>'
        '<button type="button" class="fs-btn" onclick="salOwnClear()">清除</button></span></div>',
        '<div class="note" style="margin-bottom:10px">你的薪資只存在這台裝置的瀏覽器（localStorage），'
        '不會上傳、不會出現在公開頁面。年薪含獎金、紅利、加班費；月薪模式為年薪÷12 攤提，'
        '另列經常性薪資中位數（固定月薪）對照，兩者口徑不同不要直接比。</div>',
        '<div id="sal-body"></div>',
        '<details class="fold"><summary>口徑與限制</summary>'
        f'<p>行業層：{esc(sal_cfg.get("annual_source"))}；'
        f'月薪中位數：{esc(sal_cfg.get("monthly_source"))}。'
        '對象為本國籍全時受僱員工（不含部分工時與產業移工、農林漁牧、政府機關與學校教師）。'
        '平均數被高薪者拉高，多數人低於平均，看自己位置請以中位數與百分位為主。'
        '百分位為估算：主計總處只公布整體十分位數（D1–D9），頁面把整體分佈形狀按行業中位數縮放後內插，'
        '不是官方行業十分位數，行業內部差距大時誤差較大。</p>'
        f'<p>公司層：{esc(sal_cfg.get("company_source"))}，{esc(sal_cfg.get("company_label"))}。'
        '排除經理人與部分工時，含獎金、紅利與員工酬勞，屬地主義（在台僱用員工）；'
        '未考量各公司生產基地、人力結構（如外籍員工比例），跨公司比較要留意。'
        '年度資料落後一年（每年 6 月底揭示前一年度），行業年薪中位數每年 11 月底公布前一年度。</p>'
        f'<p>職類層：{esc(sal_cfg.get("occupation_source"))}。'
        '對象為工業及服務業全時受僱員工（含外籍移工，不含雇主、自營作業者與部分工時）；'
        '月薪為調查年 7 月經常性薪資（本薪加固定津貼獎金，不含加班費與年終），'
        '年薪為前一年全年均在職者之全年薪資所得（含獎金紅利、不含加班費），兩者年份與口徑不同。'
        '職類只有平均數、沒有中位數，百分位與年資階梯都是估算：百分位用整體平均/中位比推估職類中位再縮放十分位形狀；'
        '年資階梯用主計總處年齡別中位數曲線形狀縮放到職類平均年薪，年資約對應年齡組只是代理。'
        '官方沒有職類別年資或職等（如護理 N1–N4、工程師職級）薪資統計，進階津貼與職級加給各公司自訂，頁面不編單一數字。</p>'
        f'<p>來源連結：<a href="{esc(sal_cfg.get("annual_url"))}" target="_blank" rel="noopener">主計總處年薪中位數新聞稿</a> · '
        f'<a href="{esc(sal_cfg.get("monthly_url"))}" target="_blank" rel="noopener">主計總處月薪統計</a> · '
        f'<a href="{esc(sal_cfg.get("company_url"))}" target="_blank" rel="noopener">公開資訊觀測站非主管薪資</a> · '
        f'<a href="{esc(sal_cfg.get("occupation_url"))}" target="_blank" rel="noopener">勞動部職類別薪資調查</a></p>'
        '</details>',
    ]

    # ---- 時尚（真人模特兒照片版：今日穿搭/每日配色/自由搭配器，照片來源 Pexels）----
    fashion = [
        f'<div class="section" id="sec-fashion">{icon("shirt")}穿搭</div>',
        '<div class="fs-seg" role="group" aria-label="男裝女裝切換">'
        '<button type="button" data-g="m" onclick="fsGender(\'m\')">男裝</button>'
        '<button type="button" data-g="f" onclick="fsGender(\'f\')">女裝</button></div>',
        f'<div class="section" id="fs-looks-title">{icon("shirt")}今日穿搭建議</div>',
        '<div class="foot" id="fs-wx-note" style="margin:0 0 10px"></div>',
        '<div class="fs-looks" id="fs-looks"></div>',
        f'<div class="section">{icon("shirt")}今日配色靈感 · <span id="fs-pal-name"></span></div>',
        '<div class="card"><div class="fs-pal-desc" id="fs-pal-desc"></div>'
        '<div id="fs-pal"></div>'
        '<div class="note">每天換一組配色，依這組配色推薦三套穿搭。點色票可複製色碼。</div>'
        '<div class="fs-toast" id="fs-toast"></div></div>',
        '<div class="fs-looks" id="fs-pal-looks"></div>',
        f'<div class="section" id="sec-mixer">{icon("shirt")}自由搭配器</div>',
        '<div class="fs-mixer">'
        '<div class="card fs-preview"><div class="label">搭配預覽</div><div id="fs-preview"></div>'
        '<div class="fs-toast" id="fs-mixer-toast"></div>'
        '<div class="label">配色評分</div><div class="fs-score" id="fs-score">—</div>'
        '<div class="note" id="fs-tips" style="text-align:left"></div>'
        '<div class="fs-actions" style="justify-content:center">'
        '<button type="button" class="fs-btn solid" onclick="fsSaveFav()">收藏這套</button></div></div>'
        '<div class="card" id="fs-controls"></div></div>',
        f'<div class="section">{icon("shirt")}我的收藏</div>',
        '<div class="card" id="fs-favs"></div>',
        '<div class="foot">照片來源：Pexels 免費圖庫（亞洲模特兒與實體單品，臉孔清楚露出），配色與款式僅供參考；'
        '今日穿搭與配色每天輪替，依頁面天氣選厚薄，雨天日常改深色款。'
        '自由搭配器選項依季節自動切換（春3–5月、夏6–8月、秋9–11月、冬12–2月），是預先準備的季節庫，不是即時抓時尚新聞；左邊示意圖即時換成所選款式與顏色，真人照是圖庫最接近的一張，不是即時 AI 試穿。'
        '收藏存在這台裝置的瀏覽器（localStorage），換裝置不會同步。</div>',
    ]

    tabs = [("overview", "總覽", "home"), ("news", "國際新聞", "news"),
            ("econ", "經濟", "fx"), ("housing", "房市", "house"),
            ("salary", "薪資", "salary"),
            ("weather", "天氣", "cloud"), ("transport", "交通", "road"),
            ("fun", "娛樂", "ball"), ("fashion", "穿搭", "shirt"),
            ("goods", "民生用品", "cart")]
    tab_html = "".join(
        f'<button class="tab{" on" if i == 0 else ""}" data-tab="{tid}" '
        f'onclick="showTab(\'{tid}\')">{icon(ic)}{name}</button>'
        for i, (tid, name, ic) in enumerate(tabs))
    panels = {
        "overview": ('<div class="section">' + icon("chart") + '今日重點（變動較大的排前面）</div>'
                     '<details class="fold"><summary>排序規則怎麼定？</summary>'
                     '<div class="note">卡片依「今天變動有多大」自動排序，變動較大的排前面、平常的沉下去，全部都還能點進分頁。'
                     '門檻：天氣警示或降雨機率≥70%（AQI&gt;100 次之）、國際大事多家媒體報導同一事件≥3家、'
                     '台灣油價本週漲跌≥1元或國際油價單日≥2%、美元匯率單日≥0.5%、金價單日≥1.5%、'
                     '比特幣單日≥5%、CPI年增≥3%、機票指定區間比同區間歷史跌≥10%、NBA賽事進行中。'
                     '沒有異常時維持原本順序。</div></details>'
                     f'<div class="grid">{"".join(cards)}</div>'),
        "news": "".join(news_panel),
        "econ": "".join(econ), "housing": "".join(housing),
        "salary": "".join(salary_panel),
        "weather": "".join(weather_panel),
        "transport": "".join(transport),
        "fun": "".join(fun), "fashion": "".join(fashion),
        "goods": goods_html,
    }
    news_json = json.dumps(news, ensure_ascii=False).replace("</", "<\\/")
    salary_json = json.dumps(sal_cfg, ensure_ascii=False).replace("</", "<\\/")
    _flights_embed = {
        "destinations": [{k: v for k, v in d.items()
                          if k not in ("google_flights_url",)} for d in dests],
        "windows": _wins,
        "updated": flights.get("updated"),
    }
    flights_json = json.dumps(_flights_embed, ensure_ascii=False).replace("</", "<\\/")
    panel_html = "".join(
        f'<section class="panel{" on" if i == 0 else ""}" id="panel-{tid}">{panels[tid]}</section>'
        for i, (tid, _, _ic) in enumerate(tabs))

    return f"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>生活總覽</title><style>{CSS}</style>
<script>try{{var _t=localStorage.getItem('site-theme');if(_t==='dark'||_t==='light')document.documentElement.setAttribute('data-theme',_t);}}catch(e){{}}</script></head>
<body><div class="wrap">
<div class="headrow"><h1>生活總覽</h1>
<div class="headctl"><span class="themeseg" role="group" aria-label="深色模式">
<button type="button" data-theme-val="light" onclick="setTheme('light')">淺色</button>
<button type="button" data-theme-val="dark" onclick="setTheme('dark')">深色</button>
<button type="button" data-theme-val="auto" onclick="setTheme('auto')">跟隨系統</button></span>
<select class="langsel" id="lang-sel" onchange="setLang(this.value)" aria-label="Language">
<option value="zh">繁體中文</option><option value="en">English</option>
<option value="vi">Tiếng Việt</option><option value="th">ไทย</option>
<option value="es">Español</option><option value="de">Deutsch</option></select></div></div>
<div class="sub">國際新聞、經濟、房市、薪資、天氣、交通、娛樂、穿搭、民生用品 · 頁面產生時間 {esc(generated_at)}（台北）<br>
刷新方式：GitHub 每天 07:10、08:23、20:54（台北）重建整頁；天氣（定位後）與 NBA 比分開頁後即時刷新。總覽卡片都可以點，跳到對應分頁細項。每個數字都標來源與日期，抓不到就顯示資料暫缺，不編數字。</div>
<div class="alert">{alert_html}</div>
<nav class="tabs">{tab_html}</nav>
{panel_html}
<div class="foot">自動抓取：匯率（ExchangeRate-API）、匯率/油價/金價近90日走勢（Yahoo Finance）、天氣/AQI（Open-Meteo，定位後改所在地區）、NBA 與其他運動比分（ESPN，開頁即時刷新）、國際新聞（通訊社/公共媒體 RSS 白名單）、薪資公司層（公開資訊觀測站，年度）、國道最慢路段（高公局 TISVCloud，抓不到改連 1968）。自動抓取另含：中油零售油價四油品與近13週歷史（中油 open data）、CPI/失業率（主計總處）、央行重貼現率、比特幣/天然氣/銅（Yahoo）。查證後填入設定檔：機票查價、利率、房價指數、租金指數、移轉棟數、建照/使照、預售屋中位單價、水電價、電影、演唱會、台灣職籃、民生用品價格、薪資行業層（data_life/*.json，標來源與日期）。</div>
</div><script>window.NEWS0={news_json};window.SALARY={salary_json};window.FLIGHTS={flights_json};</script><script>{JS}</script></body></html>
"""


def load_configs(base_dir: str) -> dict:
    configs = {}
    for name in ("flights", "rates", "house_utilities", "freeway",
                 "entertainment", "goods", "salary", "economy"):
        path = os.path.join(base_dir, "data_life", name + ".json")
        try:
            with open(path, encoding="utf-8") as f:
                configs[name] = json.load(f)
        except Exception:
            configs[name] = {}
    return configs

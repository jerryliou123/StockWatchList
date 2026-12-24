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
@media(prefers-color-scheme:dark){:root{--bg:#10141b;--surface:#1a212d;--text:#e8edf4;--muted:#9aa7b8;--border:#2c3646;--accent:#5b8cff;--on-accent:#0b1220}}
body{margin:0;background:var(--bg);color:var(--text);font-family:-apple-system,"PingFang TC","Microsoft JhengHei",sans-serif}
.wrap{max-width:1600px;margin:0 auto;padding:16px}
h1{font-size:24px;margin:0}.sub{color:var(--muted);font-size:13px;margin-top:4px;line-height:1.6}
.alert{border:1px solid var(--border);border-left:4px solid var(--accent);background:var(--surface);border-radius:12px;padding:11px 13px;font-size:14px;margin:14px 0;line-height:1.7}
.tabs{display:flex;gap:6px;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;position:sticky;top:0;background:var(--bg);padding:10px 0;z-index:5}
.tabs::-webkit-scrollbar{display:none}
.tab{flex:0 0 auto;white-space:nowrap;border:1px solid var(--border);background:var(--surface);color:var(--text);border-radius:999px;padding:8px 14px;font-size:14px;cursor:pointer}
@media(max-width:560px){.tab{padding:7px 10px;font-size:13px}}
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
.wx-hours{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}
@media(min-width:700px){.wx-hours{grid-template-columns:repeat(6,1fr)}}
.wx-hour{border:1px solid var(--border);border-radius:10px;padding:6px 2px;text-align:center;background:var(--bg)}
.wx-hour .t{font-size:11px;color:var(--muted)}
.wx-hour .v{font-size:14px;font-weight:700}
.wx-hour .r{font-size:11px;color:var(--accent)}
.wx-day{display:flex;justify-content:space-between;gap:8px;padding:6px 2px;border-top:1px solid var(--border);font-size:13px;flex-wrap:wrap}
.wx-day:first-child{border-top:none}
.wx-day .d{color:var(--muted);min-width:52px}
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
.fs-look-photo img,.fs-pal-photo img,.fs-ov-photo img,.fs-model-photo img{object-position:center top}
.fs-pal-photo{aspect-ratio:16/9}
.fs-ov-photo{aspect-ratio:16/8;margin:6px 0}
.fs-collage{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:10px}
.fs-collage .fs-photo{margin:0;aspect-ratio:1/1}
.fs-collage .fs-photo:first-child{grid-column:1/3;aspect-ratio:16/10}
.fs-collage .tag2{position:absolute;left:6px;bottom:6px;z-index:2;background:rgba(0,0,0,.55);color:#fff;border-radius:999px;padding:2px 9px;font-size:11px}
.fs-itemgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}
@media(max-width:560px){.fs-itemgrid{grid-template-columns:repeat(4,1fr)}}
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
.fs-model-photo{aspect-ratio:3/4}
.fs-pal-desc{font-size:13px;line-height:1.7;margin:4px 0 2px}
.fs-match{font-size:12px;line-height:1.7;text-align:left;margin:6px 0;overflow-wrap:break-word}
.fs-selstrip{display:flex;gap:4px;justify-content:center;margin:6px 0;flex-wrap:wrap}
.fs-selstrip img{width:44px;height:44px;object-fit:cover;border-radius:8px;border:1px solid var(--border)}
.fs-regions{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:10px 0 2px}
.fs-regions .rlabel{font-size:12px;color:var(--muted);font-weight:700}
.fs-regions button{border:1px solid var(--border);background:var(--surface);color:var(--text);border-radius:999px;padding:6px 12px;font-size:13px;cursor:pointer}
.fs-regions button.on{background:var(--accent);color:var(--on-accent);border-color:var(--accent);font-weight:700}
@keyframes fsFlash{0%,100%{box-shadow:0 0 0 0 rgba(0,0,0,0)}30%{box-shadow:0 0 0 4px var(--accent)}}
.fs-flash{animation:fsFlash 1.5s ease 2;border-radius:12px}
.ov-sw{display:flex;gap:6px;margin:8px 0 2px}
.ov-sw i{flex:1;height:26px;border-radius:8px;border:1px solid var(--border);display:block}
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
function toggleWx(el,ev){
  if(ev&&ev.target.closest&&ev.target.closest('a')) return;
  var d=el.querySelector('.wx-detail'); if(!d) return;
  var on=d.classList.toggle('on');
  el.setAttribute('aria-expanded',on?'true':'false');
  var m=el.querySelector('.more'); if(m) m.textContent=on?'收合細項 ›':'點看細項 ›';
}
function wxHoursHtml(times,temps,probs,nowH){
  var out=[],n=0;
  for(var i=0;i<times.length&&n<12;i++){
    if(times[i].slice(0,13)<nowH) continue;
    out.push('<div class="wx-hour"><div class="t">'+times[i].slice(11,16)+'</div>'
      +'<div class="v">'+(temps[i]==null?'—':Math.round(temps[i])+'°')+'</div>'
      +'<div class="r">'+(probs[i]==null?'—':probs[i]+'%')+'</div></div>');
    n++;
  }
  return out.join('');
}
function wxDaysHtml(daily){
  var out=[];
  for(var i=0;i<Math.min(7,(daily.time||[]).length);i++){
    var hi=daily.temperature_2m_max[i],lo=daily.temperature_2m_min[i];
    var rp=(daily.precipitation_probability_max||[])[i];
    out.push('<div class="wx-day"><span class="d">'+daily.time[i].slice(5).replace('-','/')+'</span>'
      +'<span>'+(WX_TEXT[daily.weather_code[i]]||'—')+'</span>'
      +'<span><b>'+(lo==null?'—':Math.round(lo)+'°')+' – '+(hi==null?'—':Math.round(hi)+'°')+'</b></span>'
      +'<span>降雨 '+(rp==null?'—':rp+'%')+'</span></div>');
  }
  return out.join('');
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

/* ---- 時尚：今日穿搭 / 每日配色 / 自己搭配器（真人模特兒照片，來源 Pexels 免費圖庫）---- */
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
 {name:'深藍海岸',desc:'深藍為主、白打底、橘色小面積點綴的清爽配法，適合春夏通勤與日常，照主60／輔30／點綴10比例穿。',en:'Navy Coast',colors:['#27436e','#f7f7f4','#ef8354'],names:['深藍','白','橘'],img:8703861},
 {name:'奶茶大地',desc:'駝色為主、米白打底、墨綠點綴的溫暖大地色配法，適合秋冬日常與約會，照主60／輔30／點綴10比例穿。',en:'Milky Earth',colors:['#c08a4e','#ece1cf','#2e5e4e'],names:['駝色','米白','墨綠'],img:11428513},
 {name:'黑白極簡',desc:'黑為主、白打底、紅色一點點提亮的俐落配法，適合上班與正式場合，照主60／輔30／點綴10比例穿。',en:'Mono Minimal',colors:['#23262b','#f7f7f4','#d64545'],names:['黑','白','紅'],img:4729306},
 {name:'櫻花粉灰',desc:'粉紅為主、灰色壓穩、白打底的柔和配法，適合春日約會與日常，照主60／輔30／點綴10比例穿。',en:'Sakura Grey',colors:['#f2b8c6','#9aa1ab','#f7f7f4'],names:['粉紅','灰','白'],img:28999165},
 {name:'森林晨光',desc:'墨綠為主、米白打底、黃色點綴的自然配法，適合秋冬外出與日常，照主60／輔30／點綴10比例穿。',en:'Forest Morning',colors:['#2e5e4e','#ece1cf','#f2c94c'],names:['墨綠','米白','黃'],img:8343192},
 {name:'酒紅夜幕',desc:'酒紅為主、黑壓色、米白提亮的沉穩配法，適合晚間約會與正式場合，照主60／輔30／點綴10比例穿。',en:'Wine Night',colors:['#7e2a3a','#23262b','#ece1cf'],names:['酒紅','黑','米白'],img:5233238},
 {name:'牛仔丹寧',desc:'牛仔藍為主、白打底、卡其點綴的休閒配法，適合日常與週末外出，照主60／輔30／點綴10比例穿。',en:'Denim Day',colors:['#4a6fa5','#f7f7f4','#b8a27e'],names:['牛仔藍','白','卡其'],img:19243446},
 {name:'薰衣草霧',desc:'紫為主、米白打底、淺藍點綴的柔霧配法，適合春日日常與約會，照主60／輔30／點綴10比例穿。',en:'Lavender Mist',colors:['#7c6aae','#ece1cf','#a8c8e8'],names:['紫','米白','淺藍'],img:31107388},
 {name:'焦糖咖啡',desc:'咖啡棕為主、米白打底、橘色小面積點綴的暖色配法，適合秋冬與約會，照主60／輔30／點綴10比例穿。',en:'Caramel Coffee',colors:['#6b4a35','#ece1cf','#ef8354'],names:['咖啡','米白','橘'],img:10837348},
 {name:'檸檬海鹽',desc:'黃為主、淺藍輔助、白打底的明亮配法，適合夏日日常與外出，照主60／輔30／點綴10比例穿。',en:'Lemon Sea Salt',colors:['#f2c94c','#a8c8e8','#f7f7f4'],names:['黃','淺藍','白'],img:33616980},
 {name:'橄欖軍裝',desc:'橄欖綠為主、黑壓色、米白提亮的工裝感配法，適合日常與戶外，照主60／輔30／點綴10比例穿。',en:'Olive Utility',colors:['#6b7250','#23262b','#ece1cf'],names:['橄欖綠','黑','米白'],img:9522561},
 {name:'莓果奶油',desc:'莓果紅為主、白打底、深藍點綴的甜而不膩配法，適合約會與日常，照主60／輔30／點綴10比例穿。',en:'Berry Cream',colors:['#a63d5c','#f7f7f4','#27436e'],names:['莓果紅','白','深藍'],img:8421167},
 {name:'霧藍清晨',desc:'淺藍為主、灰輔助、白打底的清爽配法，適合春夏通勤與日常，照主60／輔30／點綴10比例穿。',en:'Mist Blue',colors:['#a8c8e8','#9aa1ab','#f7f7f4'],names:['淺藍','灰','白'],img:17781171},
 {name:'落日橘棕',desc:'橘為主、咖啡壓穩、米白打底的暖陽配法，適合秋日外出與約會，照主60／輔30／點綴10比例穿。',en:'Sunset Brown',colors:['#ef8354','#6b4a35','#ece1cf'],names:['橘','咖啡','米白'],img:7624297}];
/* 今日穿搭真人照片（Pexels，臉孔清楚露出）：暖>26°C / 涼18-26°C / 冷<18°C，每格 2-3 變體依日期輪替，雨天日常改深色款；region 依拍攝地/風格分類 */
var FS_LOOKS={
 m:{
  warm:[
   {occ:'日常休閒',vars:[
    {img:32222712,region:'台灣',items:'深色襯衫＋白短褲＋白運動鞋＋斜背包',why:'西門町街拍，短褲配襯衫清爽有型',tags:{"top": ["襯衫", "黑"], "outer": null, "bottom": ["短褲", "白"], "shoes": ["運動鞋", "白"], "acc": ["包", "黑"]}},
    {img:31912525,region:'未標示',items:'白寬版T恤＋黑短褲＋黑鞋',why:'黑白基本款，夏天最不出錯',tags:{"top": ["T恤", "白"], "outer": null, "bottom": ["短褲", "黑"], "shoes": ["運動鞋", "黑"], "acc": null}}]},
   {occ:'上班通勤',vars:[
    {img:28938770,region:'未標示',items:'白襯衫＋黑西裝褲＋樂福鞋',why:'白襯衫黑褲最穩，袖口捲起更涼快。',tags:{"acc": ["包", "黑"], "bottom": ["西裝褲", "黑"], "outer": null, "shoes": ["樂福鞋", "黑"], "top": ["襯衫", "白"]}},
    {img:20337690,region:'未標示',items:'淺藍襯衫＋卡其長褲＋駝色樂福鞋',why:'淺藍配卡其，辦公室清爽專業',tags:{"top": ["襯衫", "淺藍"], "outer": null, "bottom": ["長褲", "卡其"], "shoes": ["樂福鞋", "駝色"], "acc": null}},
    {img:27852490,region:'歐洲',items:'白襯衫＋白長褲＋白運動鞋',why:'全白穿搭乾淨俐落，通勤不悶熱',tags:{"top": ["襯衫", "白"], "outer": null, "bottom": ["長褲", "白"], "shoes": ["運動鞋", "白"], "acc": null}}]},
   {occ:'約會／外出',vars:[
    {img:7433128,region:'未標示',items:'條紋短袖襯衫＋米色長褲＋黑皮鞋',why:'條紋有記憶點，米色下身清爽。',tags:{"acc": null, "bottom": ["長褲", "米白"], "outer": null, "shoes": ["皮鞋", "黑"], "top": ["襯衫", "米白"]}},
    {img:7164521,region:'越南',items:'黑襯衫＋白長褲＋黑樂福鞋',why:'黑白對比俐落，約會顯精神',tags:{"top": ["襯衫", "黑"], "outer": null, "bottom": ["長褲", "白"], "shoes": ["樂福鞋", "黑"], "acc": null}},
    {img:7593962,region:'泰國',items:'酒紅圖案襯衫＋白背心＋黑長褲',why:'圖案襯衫有記憶點，適合外出拍照',tags:{"top": ["襯衫", "酒紅"], "outer": null, "bottom": ["長褲", "黑"], "shoes": ["運動鞋", "黑"], "acc": null}}]}],
  mild:[
   {occ:'日常休閒',vars:[
    {img:914472,region:'韓國',items:'白T恤＋灰夾克＋牛仔褲＋白運動鞋',why:'韓系休閒層次，春秋剛好',tags:{"top": ["T恤", "白"], "outer": ["夾克", "灰"], "bottom": ["牛仔褲", "牛仔藍"], "shoes": ["運動鞋", "白"], "acc": null}},
    {img:28144503,region:'越南',items:'白T恤＋牛仔外套＋牛仔褲＋卡其鞋',why:'丹寧成套街頭感，日常耐看',tags:{"top": ["T恤", "白"], "outer": ["牛仔外套", "牛仔藍"], "bottom": ["牛仔褲", "牛仔藍"], "shoes": ["運動鞋", "卡其"], "acc": ["包", "黑"]}}]},
   {occ:'上班通勤',vars:[
    {img:9522561,region:'未標示',items:'灰格紋西裝外套＋白T＋黑褲＋白鞋',why:'西裝外套配白鞋，正式又不拘謹。',tags:{"acc": null, "bottom": ["長褲", "黑"], "outer": ["西裝外套", "灰"], "shoes": ["運動鞋", "白"], "top": ["T恤", "白"]}},
    {img:4964952,region:'美洲',items:'白襯衫＋黑西裝外套＋黑西裝褲＋黑皮鞋＋公事包',why:'紐約街頭西裝，通勤氣場足',tags:{"top": ["襯衫", "白"], "outer": ["西裝外套", "黑"], "bottom": ["西裝褲", "黑"], "shoes": ["皮鞋", "黑"], "acc": ["包", "黑"]}},
    {img:28446973,region:'大陸',items:'白T恤＋灰西裝外套＋灰西裝褲',why:'西裝內搭T恤，正式中帶輕鬆',tags:{"top": ["T恤", "白"], "outer": ["西裝外套", "灰"], "bottom": ["西裝褲", "灰"], "shoes": ["皮鞋", "黑"], "acc": null}}]},
   {occ:'約會／外出',vars:[
    {img:37679616,region:'未標示',items:'灰西裝外套＋白襯衫＋深色長褲＋白鞋',why:'灰白配色乾淨，街拍感十足。',tags:{"acc": ["包", "灰"], "bottom": ["長褲", "黑"], "outer": ["西裝外套", "灰"], "shoes": ["運動鞋", "白"], "top": ["襯衫", "白"]}},
    {img:30299388,region:'未標示',items:'灰高領毛衣＋咖啡長褲＋黑鞋',why:'秋日公園感，溫柔好親近',tags:{"top": ["毛衣", "灰"], "outer": null, "bottom": ["長褲", "咖啡"], "shoes": ["運動鞋", "黑"], "acc": null}},
    {img:10356408,region:'歐洲',items:'黑T恤＋米白西裝外套＋深藍牛仔褲＋白運動鞋＋黑帽',why:'休閒西裝混搭，約會不拘謹',tags:{"top": ["T恤", "黑"], "outer": ["西裝外套", "米白"], "bottom": ["牛仔褲", "深藍"], "shoes": ["運動鞋", "白"], "acc": ["帽", "黑"]}}]}],
  cold:[
   {occ:'日常休閒',vars:[
    {img:10837348,region:'未標示',items:'駝色長大衣＋深灰上衣＋牛仔褲＋針織帽',why:'長大衣擋風，牛仔褲耐穿好活動。',tags:{"acc": ["帽", "米白"], "bottom": ["牛仔褲", "牛仔藍"], "outer": ["大衣", "駝色"], "shoes": ["靴", "咖啡"], "top": ["毛衣", "灰"]}},
    {img:29715857,region:'大陸',items:'深藍長大衣＋黑長褲',why:'長大衣抗寒，古城街景有氛圍',tags:{"top": ["大衣", "深藍"], "outer": ["大衣", "深藍"], "bottom": ["長褲", "黑"], "shoes": ["靴", "黑"], "acc": null}},
    {img:15715765,region:'未標示',items:'灰針織上衣＋黑大衣＋卡其長褲＋咖啡靴',why:'雪地大衣配靴，保暖又俐落',tags:{"top": ["針織衫", "灰"], "outer": ["大衣", "黑"], "bottom": ["長褲", "卡其"], "shoes": ["靴", "咖啡"], "acc": null}}]},
   {occ:'上班通勤',vars:[
    {img:6207055,region:'歐洲',items:'駝色大衣＋灰長褲＋咖啡皮鞋',why:'駝色大衣是冬日通勤經典',tags:{"top": ["毛衣", "黑"], "outer": ["大衣", "駝色"], "bottom": ["長褲", "灰"], "shoes": ["皮鞋", "咖啡"], "acc": null}},
    {img:9895712,region:'日本',items:'黑高領毛衣＋咖啡大衣＋黑長褲',why:'高領加大衣，日系沉穩通勤',tags:{"top": ["毛衣", "黑"], "outer": ["大衣", "咖啡"], "bottom": ["長褲", "黑"], "shoes": ["皮鞋", "黑"], "acc": null}}]},
   {occ:'約會／外出',vars:[
    {img:5233238,region:'歐洲',items:'黑大衣＋紅圍巾＋手套',why:'紅圍巾是全黑穿搭的亮點。',tags:{"acc": ["圍巾", "紅"], "bottom": ["長褲", "黑"], "outer": ["大衣", "黑"], "shoes": ["皮鞋", "黑"], "top": ["毛衣", "黑"]}},
    {img:37347065,region:'韓國',items:'黑高領毛衣＋米白大衣＋黑長褲',why:'米白長大衣韓系氛圍感強',tags:{"top": ["毛衣", "黑"], "outer": ["大衣", "米白"], "bottom": ["長褲", "黑"], "shoes": ["皮鞋", "黑"], "acc": null}},
    {img:7252074,region:'未標示',items:'黑高領毛衣＋咖啡大衣＋黑長褲＋黑皮鞋＋黑包',why:'咖啡大衣配全黑，夜晚約會沉穩',tags:{"top": ["毛衣", "黑"], "outer": ["大衣", "咖啡"], "bottom": ["長褲", "黑"], "shoes": ["皮鞋", "黑"], "acc": ["包", "黑"]}}]}],
  rain:[
   {img:27646893,region:'未標示',items:'黑長大衣＋領帶＋黑長褲＋黑雨傘',why:'雨天長大衣撐傘，防潑又體面',tags:{"top": ["襯衫", "白"], "outer": ["大衣", "黑"], "bottom": ["長褲", "黑"], "shoes": ["皮鞋", "黑"], "acc": ["雨傘", "黑"]}}]},
 f:{
  warm:[
   {occ:'日常休閒',vars:[
    {img:36416950,region:'越南',items:'藍條紋襯衫＋黑背心＋白長裙＋黑帽',why:'條紋襯衫配白裙，清爽有層次',tags:{"acc": ["帽", "黑"], "bottom": ["長裙", "白"], "outer": null, "shoes": ["涼鞋", "白"], "top": ["襯衫", "淺藍"]}},
    {img:34586553,region:'韓國',items:'白襯衫＋白寬褲＋小包',why:'全白韓系休閒，寬褲涼快',tags:{"acc": ["包", "米白"], "bottom": ["寬褲", "白"], "outer": null, "shoes": ["運動鞋", "黑"], "top": ["襯衫", "白"]}}]},
   {occ:'上班通勤',vars:[
    {img:15221657,region:'未標示',items:'白襯衫＋灰西裝褲＋麂皮鞋',why:'白襯衫灰褲俐落，通勤不出錯。',tags:{"acc": null, "bottom": ["西裝褲", "灰"], "outer": null, "shoes": ["樂福鞋", "駝色"], "top": ["襯衫", "白"]}},
    {img:31556446,region:'未標示',items:'粉紅短袖上衣＋深藍長褲＋高跟鞋',why:'粉紅配深藍，通勤柔和專業',tags:{"acc": ["耳環", "黃"], "bottom": ["長褲", "深藍"], "outer": null, "shoes": ["高跟鞋", "米白"], "top": ["針織衫", "粉紅"]}},
    {img:8872783,region:'未標示',items:'灰格紋洋裝＋涼鞋',why:'一件式洋裝通勤最省事俐落',tags:{"acc": null, "bottom": ["長裙", "灰"], "outer": null, "shoes": ["涼鞋", "米白"], "top": ["洋裝", "灰"]}}]},
   {occ:'約會／外出',vars:[
    {img:25473737,region:'台灣',items:'淺藍針織上衣＋墨綠蛋糕長裙',why:'淺藍配墨綠裙，約會清新出片',tags:{"acc": ["包", "灰"], "bottom": ["長裙", "墨綠"], "outer": null, "shoes": ["涼鞋", "白"], "top": ["針織衫", "淺藍"]}},
    {img:5592368,region:'泰國',items:'酒紅上衣＋米白披肩＋白長裙',why:'酒紅配白裙，泰式外出氛圍',tags:{"acc": null, "bottom": ["長裙", "白"], "outer": ["風衣", "米白"], "shoes": ["涼鞋", "白"], "top": ["針織衫", "酒紅"]}}]}],
  mild:[
   {occ:'日常休閒',vars:[
    {img:8456538,region:'大陸',items:'粉紅上衣＋牛仔外套＋牛仔褲＋橘包',why:'丹寧配橘包，北京街拍活力感',tags:{"acc": ["包", "橘"], "bottom": ["牛仔褲", "深藍"], "outer": ["牛仔外套", "牛仔藍"], "shoes": ["運動鞋", "粉紅"], "top": ["針織衫", "粉紅"]}},
    {img:10057721,region:'未標示',items:'條紋上衣＋駝色風衣＋黑長褲',why:'風衣配條紋，秋日經典街拍',tags:{"acc": ["包", "米白"], "bottom": ["長褲", "黑"], "outer": ["風衣", "駝色"], "shoes": ["樂福鞋", "黑"], "top": ["針織衫", "白"]}},
    {img:17781171,region:'未標示',items:'白T恤＋淺藍牛仔褲＋白鞋',why:'白T配淺色牛仔褲，乾淨清爽',tags:{"acc": null, "bottom": ["牛仔褲", "淺藍"], "outer": null, "shoes": ["運動鞋", "白"], "top": ["T恤", "白"]}}]},
   {occ:'上班通勤',vars:[
    {img:26728093,region:'韓國',items:'黑西裝外套＋黑西裝褲＋白鞋',why:'全黑西裝韓系通勤，俐落有氣場',tags:{"acc": null, "bottom": ["西裝褲", "黑"], "outer": ["西裝外套", "黑"], "shoes": ["高跟鞋", "白"], "top": ["襯衫", "黑"]}},
    {img:5358105,region:'未標示',items:'深藍襯衫＋灰長大衣＋黑長褲',why:'長大衣通勤，咖啡在手很都會',tags:{"acc": ["包", "黑"], "bottom": ["長褲", "黑"], "outer": ["大衣", "灰"], "shoes": ["高跟鞋", "黑"], "top": ["襯衫", "深藍"]}},
    {img:8343192,region:'未標示',items:'墨綠風衣＋黑長褲',why:'墨綠風衣俐落，通勤有記憶點',tags:{"acc": null, "bottom": ["長褲", "黑"], "outer": ["風衣", "墨綠"], "shoes": ["高跟鞋", "黑"], "top": ["針織衫", "墨綠"]}}]},
   {occ:'約會／外出',vars:[
    {img:6316074,region:'日本',items:'白針織上衣＋黑百褶裙＋黑靴',why:'東京街頭黑白配，約會酷甜',tags:{"acc": null, "bottom": ["百褶裙", "黑"], "outer": null, "shoes": ["靴", "黑"], "top": ["針織衫", "白"]}},
    {img:11689875,region:'歐洲',items:'紫上衣＋橘黃長褲＋橘外套',why:'紫橘撞色大膽，巴黎街拍感',tags:{"acc": ["包", "黑"], "bottom": ["長褲", "橘"], "outer": ["夾克", "橘"], "shoes": ["高跟鞋", "黑"], "top": ["襯衫", "紫"]}},
    {img:31107388,region:'未標示',items:'灰洋裝＋黑夾克＋黑鞋',why:'洋裝外搭夾克，甜酷約會感',tags:{"acc": null, "bottom": ["長裙", "灰"], "outer": ["夾克", "黑"], "shoes": ["運動鞋", "黑"], "top": ["洋裝", "灰"]}}]}],
  cold:[
   {occ:'日常休閒',vars:[
    {img:9245677,region:'未標示',items:'米色風衣大衣＋白圍巾＋牛仔褲',why:'米色大衣溫柔，圍巾擋冷風。',tags:{"acc": ["圍巾", "白"], "bottom": ["牛仔褲", "牛仔藍"], "outer": ["風衣", "米白"], "shoes": ["運動鞋", "白"], "top": ["針織衫", "米白"]}},
    {img:6617690,region:'未標示',items:'米白長大衣＋黑長褲＋雪靴',why:'雪地長大衣，保暖又柔和',tags:{"acc": ["帽", "米白"], "bottom": ["長褲", "黑"], "outer": ["大衣", "米白"], "shoes": ["靴", "灰"], "top": ["毛衣", "黑"]}},
    {img:6092901,region:'未標示',items:'白羽絨外套＋牛仔褲＋咖啡靴＋酒紅帽',why:'羽絨配牛仔褲，冬日日常保暖',tags:{"acc": ["帽", "酒紅"], "bottom": ["牛仔褲", "深藍"], "outer": ["夾克", "白"], "shoes": ["靴", "咖啡"], "top": ["毛衣", "白"]}}]},
   {occ:'上班通勤',vars:[
    {img:3289166,region:'美洲',items:'白高領＋灰長大衣＋黑長褲＋黑靴',why:'紐約冬日通勤，灰大衣沉穩',tags:{"acc": ["圍巾", "灰"], "bottom": ["長褲", "黑"], "outer": ["大衣", "灰"], "shoes": ["靴", "黑"], "top": ["毛衣", "白"]}},
    {img:10041236,region:'未標示',items:'白襯衫＋灰格紋長大衣＋黑寬褲',why:'格紋大衣通勤，專業有質感',tags:{"acc": ["包", "黑"], "bottom": ["寬褲", "黑"], "outer": ["大衣", "灰"], "shoes": ["高跟鞋", "咖啡"], "top": ["襯衫", "白"]}}]},
   {occ:'約會／外出',vars:[
    {img:11428513,region:'歐洲',items:'駝色大衣＋棕色長裙感下身',why:'駝色系整套，秋冬氛圍拉滿。',tags:{"acc": null, "bottom": ["長裙", "咖啡"], "outer": ["大衣", "駝色"], "shoes": ["靴", "咖啡"], "top": ["毛衣", "駝色"]}},
    {img:1381551,region:'歐洲',items:'白上衣＋灰大衣＋黑長褲＋酒紅帽＋粉包',why:'灰大衣配酒紅帽，冬日約會亮點',tags:{"acc": ["帽", "酒紅"], "bottom": ["長褲", "黑"], "outer": ["大衣", "灰"], "shoes": ["長靴", "黑"], "top": ["毛衣", "白"]}},
    {img:19169251,region:'未標示',items:'黑洋裝＋駝色長大衣＋黑長靴',why:'長大衣配長靴，氣場拉滿',tags:{"acc": null, "bottom": ["長裙", "黑"], "outer": ["大衣", "駝色"], "shoes": ["長靴", "黑"], "top": ["洋裝", "黑"]}}]}],
  rain:[
   {img:2887766,region:'未標示',items:'黑大衣＋黑長褲＋長靴＋雨傘',why:'雨天黑大衣配長靴，不怕濺濕。',tags:{"acc": ["雨傘", "黑"], "bottom": ["長褲", "黑"], "outer": ["大衣", "黑"], "shoes": ["長靴", "黑"], "top": ["毛衣", "黑"]}},
   {img:28773252,region:'未標示',items:'深藍上衣＋咖啡長大衣＋深藍長褲＋透明雨傘',why:'雨天長大衣撐傘，優雅不怕濕',tags:{"acc": ["雨傘", "白"], "bottom": ["長褲", "深藍"], "outer": ["大衣", "咖啡"], "shoes": ["皮鞋", "黑"], "top": ["毛衣", "深藍"]}}]}
};
/* 搭配器實體單品照片（Pexels），每件標顏色供配色評分 */
var FS_ITEMS={
 m:{top:[{n:'白色T恤',c:'白',hex:'#f7f7f4',img:14967412},{n:'淺藍針織衫',c:'淺藍',hex:'#6fa8c8',img:8553909},
         {n:'米色針織毛衣',c:'米白',hex:'#d8c3a5',img:10965038},{n:'黑色Polo衫',c:'黑',hex:'#23262b',img:14197909}],
    outer:[{n:'駝色大衣',c:'駝色',hex:'#b98a5a',img:3205996},{n:'深棕長大衣',c:'咖啡',hex:'#4a3a30',img:11384822},
           {n:'淺藍牛仔外套',c:'牛仔藍',hex:'#7fa8c9',img:1804675},{n:'灰色西裝外套',c:'灰',hex:'#8a8d92',img:8250132}],
    bottom:[{n:'深藍牛仔褲',c:'深藍',hex:'#2e3d55',img:1598507},{n:'黑色西裝褲',c:'黑',hex:'#23262b',img:28938770},
            {n:'卡其褲',c:'卡其',hex:'#c2a878',img:18185503},{n:'米色短褲',c:'米白',hex:'#e3d5bd',img:28079582}],
    shoes:[{n:'白紅運動鞋',c:'白',hex:'#f5f5f2',img:9537431},{n:'藍色運動鞋',c:'牛仔藍',hex:'#2f6fd0',img:5726925},
           {n:'深棕皮鞋',c:'咖啡',hex:'#4b2e20',img:31844639},{n:'棕色麂皮靴',c:'駝色',hex:'#8a5a3b',img:30272904}],
    acc:[{n:'黑色後背包',c:'黑',hex:'#23262b',img:9874706},{n:'棕色帽子',c:'咖啡',hex:'#7b4b2a',img:2851070},
         {n:'銀色手錶',c:'灰',hex:'#c0c4cc',img:28222843},{n:'紅色圍巾',c:'酒紅',hex:'#b03030',img:5233238}]},
 f:{top:[{n:'米白襯衫',c:'米白',hex:'#efe6d8',img:11826336},{n:'紅色針織上衣',c:'酒紅',hex:'#b23a3a',img:8524419},
         {n:'粉紅針織上衣',c:'粉紅',hex:'#e7548c',img:41311513},{n:'黑色短版上衣',c:'黑',hex:'#23262b',img:23947043}],
    outer:[{n:'米色風衣',c:'米白',hex:'#e6ddcb',img:7736042},{n:'墨綠風衣',c:'墨綠',hex:'#4f7052',img:8343192},
           {n:'淺藍牛仔外套',c:'淺藍',hex:'#a8c8e8',img:6610144},{n:'黑色皮風衣',c:'黑',hex:'#23262b',img:20636637}],
    bottom:[{n:'藍色牛仔褲',c:'牛仔藍',hex:'#3a5f8a',img:6769365},{n:'黑色長裙',c:'黑',hex:'#23262b',img:14436102},
            {n:'米色寬褲',c:'米白',hex:'#e8dcc8',img:27081006},{n:'粉格紋百褶裙',c:'粉紅',hex:'#e8b8c8',img:18210697}],
    shoes:[{n:'米白高跟涼鞋',c:'米白',hex:'#ece1cf',img:28861498},{n:'紅色高跟鞋',c:'酒紅',hex:'#b02a30',img:3682290},
           {n:'深藍厚底涼鞋',c:'深藍',hex:'#24304a',img:26965814},{n:'粉色運動鞋',c:'粉紅',hex:'#e58bb1',img:8491718}],
    acc:[{n:'米色肩背包',c:'米白',hex:'#e9e2d4',img:8396731},{n:'金色耳環',c:'黃',hex:'#c9a227',img:3266700},
         {n:'棕色帽子',c:'咖啡',hex:'#5a3d2a',img:7895530},{n:'粉色圍巾',c:'粉紅',hex:'#e3a6b7',img:3566870}]}};
var FS_PARTS=[['top','上衣'],['outer','外套'],['bottom','下身'],['shoes','鞋子'],['acc','配件']];
function fsDefault(){return {top:0,outer:0,bottom:0,shoes:0,acc:0};}
var FS_REGIONS=['全部','台灣','大陸','越南','泰國','日本','韓國','歐洲','美洲'];
var FS={gender:'m',region:'全部',sel:{m:null,f:null},favs:[],temp:null,rain:null,wxSrc:'season',lookFallback:0};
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
  try{var s=JSON.parse(localStorage.getItem('life-fashion-v2')||'{}');
    if(s.gender)FS.gender=s.gender;
    if(s.region&&FS_REGIONS.indexOf(s.region)>=0)FS.region=s.region;
    if(s.sel)FS.sel=s.sel;
    if(s.favs)FS.favs=s.favs.filter(function(f){return fsValidSel(f.gender,f.sel);});
  }catch(e){}
  if(!fsValidSel('m',FS.sel.m))FS.sel.m=fsDefault();
  if(!fsValidSel('f',FS.sel.f))FS.sel.f=fsDefault();
}
function fsSave(){
  try{localStorage.setItem('life-fashion-v2',JSON.stringify(
    {gender:FS.gender,region:FS.region,sel:FS.sel,favs:FS.favs}));}catch(e){}
}
function fsEsc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;');}
function fsItem(gender,part,sel){return FS_ITEMS[gender][part][sel[part]];}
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
  var cols=FS_PARTS.map(function(p){return fsItem(gender,p[0],sel).hex;});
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
  var pool=vars;
  if(FS.region!=='全部'){
    var rp=vars.filter(function(v){return v.region===FS.region;});
    if(rp.length)pool=rp;else FS.lookFallback++;
  }
  return pool[((seed%pool.length)+pool.length)%pool.length];
}
function fsLooks(gender){
  var band=fsBand(),rain=(FS.rain!=null&&FS.rain>=50),doy=fsDoy();
  FS.lookFallback=0;
  var sets=FS_LOOKS[gender][band].map(function(g,i){
    var v=fsPickVariant(g.vars,doy+i);
    return {occ:g.occ,img:v.img,items:v.items,why:v.why,region:v.region||'未標示'};
  });
  if(rain){
    var rv=fsPickVariant(FS_LOOKS[gender].rain,doy);
    sets[0]={occ:'日常休閒',img:rv.img,items:rv.items,why:rv.why,region:rv.region||'未標示'};
  }
  return sets;
}
function fsItemsText(gender,sel){
  return FS_PARTS.map(function(p){return fsItem(gender,p[0],sel).n;}).join('＋');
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
function fsNearest(gender,part,hex){
  var target=fsHsl(hex),best=0,bestD=1e9;
  FS_ITEMS[gender][part].forEach(function(it,i){
    var h=fsHsl(it.hex);
    var dh=Math.min(Math.abs(h.h-target.h),360-Math.abs(h.h-target.h))/180;
    var d=dh*dh+(h.s-target.s)*(h.s-target.s)+(h.l-target.l)*(h.l-target.l)*2;
    if(d<bestD){bestD=d;best=i;}
  });
  return best;
}
function fsApplyPalette(){
  var p=fsPalette(),sel=FS.sel[FS.gender],before={};
  FS_PARTS.forEach(function(pp){before[pp[0]]=fsItem(FS.gender,pp[0],sel).n;});
  sel.outer=fsNearest(FS.gender,'outer',p.colors[0]);
  sel.bottom=fsNearest(FS.gender,'bottom',p.colors[0]);
  sel.top=fsNearest(FS.gender,'top',p.colors[1]);
  sel.acc=fsNearest(FS.gender,'acc',p.colors[2]);
  sel.shoes=fsNearest(FS.gender,'shoes',p.colors[2]);
  fsSave();fsRenderMixer();
  var changed=[],same=[];
  FS_PARTS.forEach(function(pp){
    var now=fsItem(FS.gender,pp[0],sel).n;
    if(now!==before[pp[0]])changed.push(pp[1]+'→'+now);else same.push(pp[1]+'已是'+now);
  });
  var msg='已套用「'+p.name+'」配色：'+(changed.length?changed.join('、'):'單品已是這組配色')
    +(same.length&&changed.length?'（'+same.join('、')+'）':'')+'。模特兒預覽已同步換圖。';
  ['fs-toast','fs-mixer-toast'].forEach(function(id){
    var t=document.getElementById(id);if(t)t.textContent=msg;});
  var el=document.getElementById('sec-mixer');
  if(el)el.scrollIntoView({behavior:'smooth',block:'start'});
  setTimeout(function(){
    document.querySelectorAll('[data-fs-part]').forEach(function(n){
      var part=n.getAttribute('data-fs-part');
      if(changed.some(function(c){return c.indexOf(part+'→')===0;})){
        n.classList.remove('fs-flash');void n.offsetWidth;n.classList.add('fs-flash');}
    });
    var prev=document.getElementById('fs-preview');
    if(prev){prev.classList.remove('fs-flash');void prev.offsetWidth;prev.classList.add('fs-flash');}
  },350);
}
function fsGender(g){FS.gender=g;fsSave();fsRenderAll();}
function fsRegion(r){FS.region=r;fsSave();fsRenderAll();}
function fsPick(part,idx){FS.sel[FS.gender][part]=idx;fsSave();fsRenderMixer();}
function fsRenderLooks(){
  var box=document.getElementById('fs-looks');if(!box)return;
  var title=document.getElementById('fs-looks-title');
  if(title)title.textContent='今日穿搭 · '+fsDateLabel()+'，每天換一套';
  box.innerHTML=fsLooks(FS.gender).map(function(l){
    return '<div class="card"><div class="label">'+l.occ
      +(l.region&&l.region!=='未標示'?' · '+fsEsc(l.region)+'風格':'')+'</div>'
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
    if(FS.region!=='全部'&&FS.lookFallback>0)
      base+='「'+FS.region+'」地區這個天氣檔的照片較少，部分套組已混入其他地區照片補齊。';
    note.textContent=base;
  }
}
function fsPalettePhoto(p){
  var best=null;
  fsModels(FS.gender).forEach(function(m){
    var cols=[];
    FS_PARTS.forEach(function(pp){var t=m.tags&&m.tags[pp[0]];if(t)cols.push(t[1]);});
    var score=0;
    p.names.forEach(function(n){if(cols.indexOf(n)>=0)score+=2;
      else if(cols.some(function(c){return FS_FAMILY[c]===FS_FAMILY[n];}))score+=1;});
    if(FS.region!=='全部'&&m.region===FS.region)score+=3;
    if(!best||score>best.score)best={img:m.img,score:score,region:m.region};
  });
  return best||{img:p.img,score:0,region:'未標示'};
}
function fsRenderPalette(){
  var p=fsPalette(),photoInfo=fsPalettePhoto(p);
  var name=document.getElementById('fs-pal-name');
  if(name)name.textContent=p.name+' · '+fsDateLabel();
  var desc=document.getElementById('fs-pal-desc');
  if(desc)desc.textContent=p.desc||'';
  var photo=document.getElementById('fs-pal-photo');
  if(photo)photo.innerHTML=fsImg(photoInfo.img,900,p.name+'配色穿搭','fs-pal-photo');
  var box=document.getElementById('fs-pal');
  if(box)box.innerHTML=fsSwatches(p.colors,p.names,true);
  var ov=document.getElementById('fs-ov-sw');
  if(ov)ov.innerHTML=p.colors.map(function(c){return '<i style="background:'+c+'"></i>';}).join('');
  var ovp=document.getElementById('fs-ov-photo');
  if(ovp)ovp.innerHTML=fsImg(photoInfo.img,500,p.name+'配色穿搭','fs-ov-photo');
  var ovn=document.getElementById('fs-ov-name');
  if(ovn)ovn.textContent=p.name+' · '+p.names.join('／')+' · '+fsDateLabel();
}
/* 模特兒穿搭照片庫：由今日穿搭各變體組成，逐張有五部位款式/顏色標籤與地區 */
function fsModels(gender){
  var out=[],seen={};
  ['warm','mild','cold'].forEach(function(band){
    FS_LOOKS[gender][band].forEach(function(g){
      g.vars.forEach(function(v){if(!seen[v.img]){seen[v.img]=1;out.push(v);}});
    });
  });
  FS_LOOKS[gender].rain.forEach(function(v){
    if(!seen[v.img]){seen[v.img]=1;out.push(v);}});
  return out;
}
var FS_FAMILY={'白':'中性','黑':'中性','灰':'中性','米白':'中性','卡其':'中性','駝色':'中性','咖啡':'中性',
 '深藍':'藍','牛仔藍':'藍','淺藍':'藍','墨綠':'綠','綠':'綠',
 '酒紅':'暖','紅':'暖','粉紅':'暖','橘':'暖','黃':'暖','紫':'紫'};
var FS_WEIGHT={top:25,outer:25,bottom:20,shoes:15,acc:15};
function fsStyleOf(item){
  var keys=['西裝外套','牛仔外套','風衣','大衣','夾克','針織','毛衣','襯衫','Polo','T恤','洋裝',
    '牛仔褲','西裝褲','寬褲','長褲','短褲','長裙','百褶裙','短裙','運動鞋','高跟','涼鞋','樂福鞋','長靴','靴','後背包','肩背包','包','帽','圍巾','手錶','耳環','雨傘'];
  for(var i=0;i<keys.length;i++)if(item.n.indexOf(keys[i])>=0)return keys[i];
  return '';
}
function fsModelMatch(gender,sel){
  var best=null;
  fsModels(gender).forEach(function(m){
    var score=0,matched=[],approx=[];
    FS_PARTS.forEach(function(pp){
      var part=pp[0],w=FS_WEIGHT[part],it=fsItem(gender,part,sel),tag=m.tags?m.tags[part]:null;
      if(!tag){score+=w*0.35;approx.push(pp[1]+'（照片未穿外套/配件，近似）');return;}
      var mStyle=tag[0],mColor=tag[1],style=fsStyleOf(it);
      var colorPts=0;
      if(mColor===it.c)colorPts=0.7;
      else if(FS_FAMILY[mColor]&&FS_FAMILY[mColor]===FS_FAMILY[it.c])colorPts=0.38;
      var stylePts=(style&&mStyle&&(mStyle.indexOf(style)>=0||style.indexOf(mStyle)>=0))?0.3:0;
      score+=w*(colorPts+stylePts);
      if(mColor===it.c)matched.push(pp[1]+' '+it.n);
      else approx.push(pp[1]+' 照片是'+mColor+mStyle+'（你選'+it.n+'）');
    });
    var close=Math.round(score);
    var pick=close+((FS.region!=='全部'&&m.region===FS.region)?60:0);
    if(!best||pick>best.pick)best={model:m,close:close,pick:pick,matched:matched,approx:approx};
  });
  return best;
}
function fsRenderMixer(){
  var sel=FS.sel[FS.gender];
  var prev=document.getElementById('fs-preview');
  var match=fsModelMatch(FS.gender,sel);
  FS.lastMatch=match;
  if(prev&&match){
    var strip=FS_PARTS.map(function(pp){
      var it=fsItem(FS.gender,pp[0],sel);
      return '<img src="https://images.pexels.com/photos/'+it.img+'/pexels-photo-'+it.img
        +'.jpeg?auto=compress&cs=tinysrgb&w=120" alt="'+fsEsc(it.n)+'" title="'+pp[1]+' · '
        +fsEsc(it.n)+'" loading="lazy" onerror="this.remove()">';
    }).join('');
    var regionNote=(FS.region!=='全部'&&match.model.region!==FS.region)
      ?'<div class="note">「'+FS.region+'」地區最接近的照片不足，這張是混入的其他地區穿搭。</div>':'';
    prev.innerHTML=fsImg(match.model.img,700,match.model.items||'模特兒穿搭','fs-model-photo')
      +'<div class="fs-items">模特兒穿著：'+fsEsc(match.model.items||'')+'</div>'
      +'<div class="label" style="margin-top:6px">與你的搭配接近度</div>'
      +'<div class="fs-score">'+match.close+'%</div>'
      +'<div class="fs-match">'
      +(match.matched.length?'對上：'+fsEsc(match.matched.join('、'))+'<br>':'')
      +(match.approx.length?'近似替代：'+fsEsc(match.approx.join('；')):'')
      +'</div>'+regionNote
      +'<div class="label">你選的單品</div><div class="fs-selstrip">'+strip+'</div>'
      +'<div class="note">左邊是圖庫裡與你所選單品與配色最接近的真人穿搭照，不是即時 AI 試穿；換右邊單品，模特兒照片會跟著換。</div>';
  }
  var sc=fsScore(FS.gender,sel);
  var scoreEl=document.getElementById('fs-score');
  if(scoreEl)scoreEl.textContent=sc.score;
  var tips=document.getElementById('fs-tips');
  if(tips)tips.innerHTML=sc.tips.map(function(t){return '· '+fsEsc(t);}).join('<br>');
  var ctl=document.getElementById('fs-controls');
  if(ctl){
    ctl.innerHTML=FS_PARTS.map(function(p){
      var part=p[0];
      var opts=FS_ITEMS[FS.gender][part].map(function(it,i){
        return '<button type="button" class="fs-item'+(sel[part]===i?' on':'')
          +'" onclick="fsPick(\\''+part+'\\','+i+')" aria-label="'+fsEsc(it.n)+'">'
          +fsImg(it.img,300,it.n,'')
          +'<span class="iname">'+fsEsc(it.n)+'<br>'+fsEsc(it.c)+'</span></button>';
      }).join('');
      return '<div class="fs-part" data-fs-part="'+p[1]+'"><div class="plabel">'+p[1]+' · '
        +fsEsc(fsItem(FS.gender,part,sel).n)+'</div>'
        +'<div class="fs-itemgrid">'+opts+'</div></div>';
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
  FS.favs.unshift({gender:FS.gender,region:FS.region,sel:sel,score:fsScore(FS.gender,sel).score,
    modelImg:match?match.model.img:null,close:match?match.close:null,
    date:new Date().toISOString().slice(0,10)});
  FS.favs=FS.favs.slice(0,20);fsSave();fsRenderFavs();
  var t=document.getElementById('fs-toast');if(t)t.textContent='已收藏，存在這台裝置的瀏覽器裡';
}
function fsLoadFav(i){
  var f=FS.favs[i];if(!f)return;
  FS.gender=f.gender;if(f.region)FS.region=f.region;
  FS.sel[f.gender]=JSON.parse(JSON.stringify(f.sel));
  fsSave();fsRenderAll();
}
function fsDelFav(i){FS.favs.splice(i,1);fsSave();fsRenderFavs();}
function fsRenderAll(){
  document.querySelectorAll('.fs-seg button').forEach(function(b){
    b.classList.toggle('on',b.dataset.g===FS.gender);});
  document.querySelectorAll('.fs-regions button').forEach(function(b){
    b.classList.toggle('on',b.dataset.r===FS.region);});
  fsRenderPalette();fsRenderLooks();fsRenderMixer();
}
function fashionSetWeather(temp,rain){
  if(temp==null||isNaN(temp))return;
  FS.temp=temp;FS.rain=rain;FS.wxSrc='live';fsRenderLooks();
}
function initFashion(){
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

var I18N = {"en": {"交通": "Transport", "收合細項": "Hide details", "今日高低溫": "Today hi/lo", "體感": "Feels like", "濕度": "Humidity", "風速": "Wind", "未來12小時（氣溫 · 降雨機率）": "Next 12 hours (temp · rain chance)", "未來7天（高低溫 · 降雨機率）": "Next 7 days (hi/lo · rain chance)", "降雨": "Rain", "先顯示台北資料；允許定位後自動改所在地區即時值。": "Taipei shown first; allow location for live local values.", "逐時預報暫缺，定位成功後即時載入。": "Hourly forecast unavailable; loads live after location.", "每日預報暫缺，定位成功後即時載入。": "Daily forecast unavailable; loads live after location.", "生活總覽": "Life Overview", "總覽": "Overview", "錢與房": "Money & Housing", "出行": "Travel", "娛樂": "Entertainment", "民生用品": "Daily Goods", "今日提醒": "Today's reminders", "今日無特別提醒": "No special reminders today", "點看細項": "Details", "點看趨勢": "Trend", "點看比分": "Scores", "點看比價": "Compare", "天氣": "Weather", "所在地區": "Your area", "未來12小時降雨機率最高": "Max rain chance next 12h", "允許定位後自動改顯示所在地區氣溫與降雨機率；未定位先顯示台北": "Allow location to show local temperature and rain chance; Taipei shown until then", "美元匯率": "USD exchange rate", "日圓": "JPY", "歐元": "EUR", "對台幣": "vs TWD", "國際油價（西德州原油）": "Crude oil (WTI)", "布蘭特": "Brent", "國際金價": "Gold price", "盎司": "oz", "桶": "barrel", "換算約": "≈", "錢（參考）": "per qian (ref.)", "便宜機票": "Cheap flights", "目前查到最低": "Lowest found now", "比平常跌最兇": "Biggest drops vs usual", "今日籃球": "Basketball today", "場": "games", "開頁後每分鐘即時刷新比分；台灣職籃與其他運動也在娛樂分頁": "Scores refresh every minute; Taiwan basketball and other sports in Entertainment", "娛樂精選": "Entertainment picks", "電影": "Movies", "部": "titles", "演唱會": "Concerts", "電影只挑大作／高評價；演唱會先列熱門場次，歌手名單之後再給。": "Only big or top-rated movies; popular concerts first, singer list later.", "市場 / 超市 / 百貨分欄比": "Market / supermarket / department store", "同品項換算單位價，點進去看三欄比價表。": "Unit prices compared across three channels.", "匯率趨勢（近90日）": "FX trend (90 days)", "油價趨勢（近90日）": "Oil trend (90 days)", "金價趨勢（近90日）": "Gold trend (90 days)", "近90日高": "90-day high", "低": "low", "目前距高點": "From high", "距低點": "from low", "利率（房貸 / 定存 / 信貸）": "Rates (mortgage / deposit / credit)", "房價指數 / 水電價 / 台灣零售油價": "House prices / utilities / Taiwan fuel", "住宅價格指數": "House price index", "地區": "Area", "指數": "Index", "季增減（比上一季）": "QoQ", "年增減（比去年同季）": "YoY", "全國": "Nationwide", "臺北市": "Taipei", "新北市": "New Taipei", "桃園市": "Taoyuan", "臺中市": "Taichung", "臺南市": "Tainan", "高雄市": "Kaohsiung", "新竹地區": "Hsinchu area", "電價（住宅，非夏月）": "Electricity (residential, non-summer)", "水價（台水供水區）": "Water (Taiwan Water area)", "元/度": "NT$/kWh or m³", "台灣零售油價（95無鉛）": "Taiwan fuel (95 unleaded)", "元/公升": "NT$/L", "國道壅塞": "Freeway congestion", "即時路況暫時抓不到": "Live traffic temporarily unavailable", "官方即時路況": "Official live traffic", "搜尋想去的國家或城市": "Search destination country or city", "搜尋國家或城市，例如：日本、東京、越南、澳洲": "Search country/city, e.g. Japan, Tokyo, Vietnam", "價格待更新": "Price pending", "待更新": "Pending", "資料暫缺": "Data unavailable", "來源": "Source", "設定檔資料": "Config data", "資料日期": "Data date", "日期待更新": "Date pending", "籃球（主要）": "Basketball (main)", "台灣職籃": "Taiwan basketball", "其他運動（搜尋隊伍或賽事）": "Other sports (search team/event)", "搜尋其他運動，例如：MLB、英超、隊伍名": "Search other sports, e.g. MLB, EPL, team", "電影精選（只挑大作 / 評價最好）": "Movie picks (big / best-rated)", "演唱會（先列熱門場次）": "Concerts (popular first)", "上映": "Release", "售票/來源": "Tickets/source", "民生用品比價（單位價）": "Daily goods unit-price comparison", "搜尋品項或通路，例如：雞蛋、全聯、市場、百貨": "Search item/channel, e.g. eggs, supermarket", "品項": "Item", "傳統市場": "Traditional market", "超市": "Supermarket", "百貨超市": "Department-store supermarket", "雞蛋": "Eggs", "鮮奶": "Milk", "青菜": "Vegetables", "衛生紙": "Toilet paper", "白米": "Rice", "豬肉": "Pork", "雞肉": "Chicken", "食用油": "Cooking oil", "牛肉": "Beef", "蘋果": "Apples", "香蕉": "Bananas", "馬鈴薯": "Potatoes", "洋蔥": "Onions", "豆腐": "Tofu", "醬油": "Soy sauce", "洗髮精": "Shampoo", "牙膏": "Toothpaste", "咖啡": "Coffee", "每顆": "each", "每公升": "per liter", "每公斤": "per kg", "每抽": "per sheet", "查無此品項。目前清單還沒有這個品項，可以請 Muse 新增查證後加入；先換個關鍵字試試。": "Item not in catalog yet. Ask Muse to research and add it; try another keyword.", "頁面產生時間": "Generated", "刷新方式：GitHub 每天 07:10、08:23、20:54（台北）重建整頁；天氣（定位後）與 NBA 比分開頁後即時刷新。總覽卡片都可以點，跳到對應分頁細項。每個數字都標來源與日期，抓不到就顯示資料暫缺，不編數字。": "Refresh: rebuilt daily 07:10/08:23/20:54 Taipei; weather (after location) and NBA scores refresh live. Cards are clickable. Every number shows source and date.", "平常價累積中（": "Usual price building (", "/3日）": "/3 days)", "近30日 ": "Last 30 days · ", "日中位數": "-day median", "暫定基準": "Provisional baseline", "正式基準": "Formal baseline", "平常價基準怎麼算？": "How the usual-price baseline works", "台北出發來回含稅；平常價累積中，滿3日啟用暫定基準。": "Round-trip from Taipei, tax incl.; usual-price baseline building (provisional at 3 days)."}, "vi": {"交通": "Giao thông", "收合細項": "Thu gọn", "今日高低溫": "Cao/thấp hôm nay", "體感": "Cảm giác", "濕度": "Độ ẩm", "風速": "Gió", "未來12小時（氣溫 · 降雨機率）": "12 giờ tới (nhiệt độ · khả năng mưa)", "未來7天（高低溫 · 降雨機率）": "7 ngày tới (cao/thấp · khả năng mưa)", "降雨": "Mưa", "先顯示台北資料；允許定位後自動改所在地區即時值。": "Hiện Đài Bắc trước; cho phép vị trí để xem tại chỗ.", "逐時預報暫缺，定位成功後即時載入。": "Chưa có dự báo theo giờ; tải trực tiếp sau khi có vị trí.", "每日預報暫缺，定位成功後即時載入。": "Chưa có dự báo ngày; tải trực tiếp sau khi có vị trí.", "生活總覽": "Tổng quan cuộc sống", "總覽": "Tổng quan", "錢與房": "Tiền & Nhà", "出行": "Di chuyển", "娛樂": "Giải trí", "民生用品": "Hàng thiết yếu", "今日提醒": "Nhắc nhở hôm nay", "今日無特別提醒": "Hôm nay không có nhắc nhở đặc biệt", "點看細項": "Chi tiết", "點看趨勢": "Xu hướng", "點看比分": "Tỷ số", "點看比價": "So sánh giá", "天氣": "Thời tiết", "所在地區": "Khu vực của bạn", "未來12小時降雨機率最高": "Khả năng mưa cao nhất 12 giờ tới", "允許定位後自動改顯示所在地區氣溫與降雨機率；未定位先顯示台北": "Cho phép vị trí để xem nhiệt độ và khả năng mưa tại chỗ; chưa có vị trí thì hiện Đài Bắc", "美元匯率": "Tỷ giá USD", "日圓": "JPY", "歐元": "EUR", "對台幣": "so với TWD", "國際油價（西德州原油）": "Dầu thô (WTI)", "布蘭特": "Brent", "國際金價": "Giá vàng", "盎司": "oz", "桶": "thùng", "換算約": "≈", "錢（參考）": "mỗi chỉ (tham khảo)", "便宜機票": "Vé máy bay rẻ", "目前查到最低": "Thấp nhất hiện tìm thấy", "比平常跌最兇": "Giảm mạnh nhất so với thường", "今日籃球": "Bóng rổ hôm nay", "場": "trận", "開頁後每分鐘即時刷新比分；台灣職籃與其他運動也在娛樂分頁": "Tỷ số cập nhật mỗi phút; bóng rổ Đài Loan và môn khác ở Giải trí", "娛樂精選": "Giải trí chọn lọc", "電影": "Phim", "部": "phim", "演唱會": "Hòa nhạc", "電影只挑大作／高評價；演唱會先列熱門場次，歌手名單之後再給。": "Chỉ phim lớn/đánh giá cao; hòa nhạc phổ biến trước, danh sách ca sĩ sau.", "市場 / 超市 / 百貨分欄比": "Chợ / siêu thị / trung tâm thương mại", "同品項換算單位價，點進去看三欄比價表。": "So sánh giá đơn vị ba kênh.", "匯率趨勢（近90日）": "Xu hướng tỷ giá (90 ngày)", "油價趨勢（近90日）": "Xu hướng dầu (90 ngày)", "金價趨勢（近90日）": "Xu hướng vàng (90 ngày)", "近90日高": "Cao nhất 90 ngày", "低": "thấp", "目前距高點": "So với đỉnh", "距低點": "so với đáy", "利率（房貸 / 定存 / 信貸）": "Lãi suất (vay nhà / tiền gửi / tín dụng)", "房價指數 / 水電價 / 台灣零售油價": "Giá nhà / điện nước / xăng Đài Loan", "住宅價格指數": "Chỉ số giá nhà", "地區": "Khu vực", "指數": "Chỉ số", "季增減（比上一季）": "So với quý trước", "年增減（比去年同季）": "So với cùng kỳ năm trước", "全國": "Toàn quốc", "臺北市": "Đài Bắc", "新北市": "Tân Đài Bắc", "桃園市": "Đào Viên", "臺中市": "Đài Trung", "臺南市": "Đài Nam", "高雄市": "Cao Hùng", "新竹地區": "Khu vực Tân Trúc", "電價（住宅，非夏月）": "Điện (hộ gia đình, ngoài hè)", "水價（台水供水區）": "Nước (khu vực Taiwan Water)", "元/度": "NT$/đơn vị", "台灣零售油價（95無鉛）": "Xăng Đài Loan (95)", "元/公升": "NT$/lít", "國道壅塞": "Ùn tắc cao tốc", "即時路況暫時抓不到": "Chưa lấy được giao thông trực tiếp", "官方即時路況": "Giao thông chính thức", "搜尋想去的國家或城市": "Tìm quốc gia hoặc thành phố", "搜尋國家或城市，例如：日本、東京、越南、澳洲": "Tìm quốc gia/thành phố, vd Nhật Bản, Tokyo", "價格待更新": "Giá chờ cập nhật", "待更新": "Chờ cập nhật", "資料暫缺": "Thiếu dữ liệu", "來源": "Nguồn", "設定檔資料": "Dữ liệu cấu hình", "資料日期": "Ngày dữ liệu", "日期待更新": "Ngày chờ cập nhật", "籃球（主要）": "Bóng rổ (chính)", "台灣職籃": "Bóng rổ Đài Loan", "其他運動（搜尋隊伍或賽事）": "Môn khác (tìm đội/sự kiện)", "搜尋其他運動，例如：MLB、英超、隊伍名": "Tìm môn khác, vd MLB, Ngoại hạng Anh", "電影精選（只挑大作 / 評價最好）": "Phim chọn lọc (lớn/đánh giá cao)", "演唱會（先列熱門場次）": "Hòa nhạc (phổ biến trước)", "上映": "Khởi chiếu", "售票/來源": "Vé/nguồn", "民生用品比價（單位價）": "So sánh giá đơn vị hàng thiết yếu", "搜尋品項或通路，例如：雞蛋、全聯、市場、百貨": "Tìm mặt hàng/kênh, vd trứng, siêu thị", "品項": "Mặt hàng", "傳統市場": "Chợ truyền thống", "超市": "Siêu thị", "百貨超市": "Siêu thị trung tâm thương mại", "雞蛋": "Trứng", "鮮奶": "Sữa tươi", "青菜": "Rau", "衛生紙": "Giấy vệ sinh", "白米": "Gạo", "豬肉": "Thịt heo", "雞肉": "Thịt gà", "食用油": "Dầu ăn", "牛肉": "Thịt bò", "蘋果": "Táo", "香蕉": "Chuối", "馬鈴薯": "Khoai tây", "洋蔥": "Hành tây", "豆腐": "Đậu phụ", "醬油": "Nước tương", "洗髮精": "Dầu gội", "牙膏": "Kem đánh răng", "咖啡": "Cà phê", "每顆": "mỗi quả", "每公升": "mỗi lít", "每公斤": "mỗi kg", "每抽": "mỗi tờ", "查無此品項。目前清單還沒有這個品項，可以請 Muse 新增查證後加入；先換個關鍵字試試。": "Chưa có mặt hàng này. Hãy nhờ Muse tra cứu và thêm; thử từ khóa khác.", "頁面產生時間": "Tạo lúc", "刷新方式：GitHub 每天 07:10、08:23、20:54（台北）重建整頁；天氣（定位後）與 NBA 比分開頁後即時刷新。總覽卡片都可以點，跳到對應分頁細項。每個數字都標來源與日期，抓不到就顯示資料暫缺，不編數字。": "Cập nhật: dựng lại 07:10/08:23/20:54 giờ Đài Bắc; thời tiết và NBA cập nhật trực tiếp. Thẻ bấm được. Mọi số đều có nguồn và ngày.", "平常價累積中（": "Đang tích lũy giá thường (", "/3日）": "/3 ngày)", "近30日 ": "30 ngày qua · ", "日中位數": " ngày (trung vị)", "暫定基準": "Mốc tạm thời", "正式基準": "Mốc chính thức", "平常價基準怎麼算？": "Cách tính giá thường", "台北出發來回含稅；平常價累積中，滿3日啟用暫定基準。": "Khứ hồi từ Đài Bắc, gồm thuế; đang tích lũy giá thường (3 ngày dùng mốc tạm)."}, "th": {"交通": "การเดินทาง", "收合細項": "ซ่อนรายละเอียด", "今日高低溫": "สูงสุด/ต่ำสุดวันนี้", "體感": "รู้สึกเหมือน", "濕度": "ความชื้น", "風速": "ลม", "未來12小時（氣溫 · 降雨機率）": "12 ชม. ข้างหน้า (อุณหภูมิ · โอกาสฝน)", "未來7天（高低溫 · 降雨機率）": "7 วันข้างหน้า (สูงสุด/ต่ำสุด · โอกาสฝน)", "降雨": "ฝน", "先顯示台北資料；允許定位後自動改所在地區即時值。": "แสดงไทเปก่อน; อนุญาตตำแหน่งเพื่อดูข้อมูลพื้นที่สด", "逐時預報暫缺，定位成功後即時載入。": "ไม่มีพยากรณ์รายชั่วโมง; โหลดสดหลังระบุตำแหน่ง", "每日預報暫缺，定位成功後即時載入。": "ไม่มีพยากรณ์รายวัน; โหลดสดหลังระบุตำแหน่ง", "生活總覽": "ภาพรวมชีวิต", "總覽": "ภาพรวม", "錢與房": "เงินและที่อยู่อาศัย", "出行": "การเดินทาง", "娛樂": "บันเทิง", "民生用品": "สินค้าจำเป็น", "今日提醒": "แจ้งเตือนวันนี้", "今日無特別提醒": "วันนี้ไม่มีแจ้งเตือนพิเศษ", "點看細項": "รายละเอียด", "點看趨勢": "แนวโน้ม", "點看比分": "คะแนน", "點看比價": "เปรียบเทียบราคา", "天氣": "สภาพอากาศ", "所在地區": "พื้นที่ของคุณ", "未來12小時降雨機率最高": "โอกาสฝนสูงสุด 12 ชม. ข้างหน้า", "允許定位後自動改顯示所在地區氣溫與降雨機率；未定位先顯示台北": "อนุญาตตำแหน่งเพื่อดูอุณหภูมิและโอกาสฝนในพื้นที่; หากยังไม่มีจะแสดงไทเป", "美元匯率": "อัตราแลกเปลี่ยน USD", "日圓": "JPY", "歐元": "EUR", "對台幣": "เทียบ TWD", "國際油價（西德州原油）": "น้ำมันดิบ (WTI)", "布蘭特": "Brent", "國際金價": "ราคาทอง", "盎司": "ออนซ์", "桶": "บาร์เรล", "換算約": "≈", "錢（參考）": "ต่อเฉียน (อ้างอิง)", "便宜機票": "ตั๋วเครื่องบินราคาถูก", "目前查到最低": "ถูกสุดที่พบตอนนี้", "比平常跌最兇": "ลดลงมากสุดเทียบราคาปกติ", "今日籃球": "บาสเกตบอลวันนี้", "場": "เกม", "開頁後每分鐘即時刷新比分；台灣職籃與其他運動也在娛樂分頁": "คะแนนอัปเดตทุกนาที; บาสไต้หวันและกีฬาอื่นในบันเทิง", "娛樂精選": "บันเทิงแนะนำ", "電影": "ภาพยนตร์", "部": "เรื่อง", "演唱會": "คอนเสิร์ต", "電影只挑大作／高評價；演唱會先列熱門場次，歌手名單之後再給。": "เฉพาะหนังใหญ่/คะแนนสูง; คอนเสิร์ตยอดนิยมก่อน รายชื่อนักร้องทีหลัง", "市場 / 超市 / 百貨分欄比": "ตลาด / ซูเปอร์มาร์เก็ต / ห้างสรรพสินค้า", "同品項換算單位價，點進去看三欄比價表。": "เปรียบเทียบราคาต่อหน่วยสามช่องทาง", "匯率趨勢（近90日）": "แนวโน้มค่าเงิน (90 วัน)", "油價趨勢（近90日）": "แนวโน้มน้ำมัน (90 วัน)", "金價趨勢（近90日）": "แนวโน้มทอง (90 วัน)", "近90日高": "สูงสุด 90 วัน", "低": "ต่ำสุด", "目前距高點": "จากจุดสูงสุด", "距低點": "จากจุดต่ำสุด", "利率（房貸 / 定存 / 信貸）": "อัตราดอกเบี้ย (บ้าน/ฝาก/สินเชื่อ)", "房價指數 / 水電價 / 台灣零售油價": "ราคาบ้าน / ค่าสาธารณูปโภค / น้ำมันไต้หวัน", "住宅價格指數": "ดัชนีราคาบ้าน", "地區": "พื้นที่", "指數": "ดัชนี", "季增減（比上一季）": "เทียบไตรมาสก่อน", "年增減（比去年同季）": "เทียบปีก่อน", "全國": "ทั่วประเทศ", "臺北市": "ไทเป", "新北市": "นิวไทเป", "桃園市": "เถาหยวน", "臺中市": "ไถจง", "臺南市": "ไถหนาน", "高雄市": "เกาสง", "新竹地區": "พื้นที่ซินจู๋", "電價（住宅，非夏月）": "ค่าไฟ (บ้านพัก ไม่ใช่ฤดูร้อน)", "水價（台水供水區）": "ค่าน้ำ (เขต Taiwan Water)", "元/度": "NT$/หน่วย", "台灣零售油價（95無鉛）": "น้ำมันไต้หวัน (95)", "元/公升": "NT$/ลิตร", "國道壅塞": "รถติดทางด่วน", "即時路況暫時抓不到": "ดึงข้อมูลจราจรสดไม่ได้ชั่วคราว", "官方即時路況": "จราจรทางการ", "搜尋想去的國家或城市": "ค้นหาประเทศหรือเมือง", "搜尋國家或城市，例如：日本、東京、越南、澳洲": "ค้นหาประเทศ/เมือง เช่น ญี่ปุ่น โตเกียว", "價格待更新": "ราคารออัปเดต", "待更新": "รออัปเดต", "資料暫缺": "ไม่มีข้อมูล", "來源": "แหล่งที่มา", "設定檔資料": "ข้อมูลตั้งค่า", "資料日期": "วันที่ข้อมูล", "日期待更新": "วันที่รออัปเดต", "籃球（主要）": "บาสเกตบอล (หลัก)", "台灣職籃": "บาสเกตบอลไต้หวัน", "其他運動（搜尋隊伍或賽事）": "กีฬาอื่น (ค้นหาทีม/รายการ)", "搜尋其他運動，例如：MLB、英超、隊伍名": "ค้นหากีฬาอื่น เช่น MLB พรีเมียร์ลีก", "電影精選（只挑大作 / 評價最好）": "หนังแนะนำ (ใหญ่/คะแนนสูง)", "演唱會（先列熱門場次）": "คอนเสิร์ต (ยอดนิยมก่อน)", "上映": "เข้าฉาย", "售票/來源": "ตั๋ว/แหล่งที่มา", "民生用品比價（單位價）": "เปรียบเทียบราคาต่อหน่วยสินค้าจำเป็น", "搜尋品項或通路，例如：雞蛋、全聯、市場、百貨": "ค้นหาสินค้า/ช่องทาง เช่น ไข่ ซูเปอร์มาร์เก็ต", "品項": "สินค้า", "傳統市場": "ตลาดสด", "超市": "ซูเปอร์มาร์เก็ต", "百貨超市": "ซูเปอร์มาร์เก็ตในห้าง", "雞蛋": "ไข่", "鮮奶": "นมสด", "青菜": "ผัก", "衛生紙": "กระดาษชำระ", "白米": "ข้าวสาร", "豬肉": "หมู", "雞肉": "ไก่", "食用油": "น้ำมันพืช", "牛肉": "เนื้อวัว", "蘋果": "แอปเปิล", "香蕉": "กล้วย", "馬鈴薯": "มันฝรั่ง", "洋蔥": "หัวหอม", "豆腐": "เต้าหู้", "醬油": "ซีอิ๊ว", "洗髮精": "แชมพู", "牙膏": "ยาสีฟัน", "咖啡": "กาแฟ", "每顆": "ต่อฟอง/ลูก", "每公升": "ต่อลิตร", "每公斤": "ต่อกก.", "每抽": "ต่อแผ่น", "查無此品項。目前清單還沒有這個品項，可以請 Muse 新增查證後加入；先換個關鍵字試試。": "ยังไม่มีสินค้านี้ ให้ Muse ค้นและเพิ่ม หรือลองคำอื่น", "頁面產生時間": "สร้างเมื่อ", "刷新方式：GitHub 每天 07:10、08:23、20:54（台北）重建整頁；天氣（定位後）與 NBA 比分開頁後即時刷新。總覽卡片都可以點，跳到對應分頁細項。每個數字都標來源與日期，抓不到就顯示資料暫缺，不編數字。": "อัปเดต: สร้างใหม่ 07:10/08:23/20:54 เวลาไทเป; สภาพอากาศและ NBA อัปเดตสด การ์ดกดได้ ทุกตัวเลขมีแหล่งและวันที่", "平常價累積中（": "กำลังสะสมราคาปกติ (", "/3日）": "/3 วัน)", "近30日 ": "30 วันล่าสุด · ", "日中位數": " วัน (ค่ามัธยฐาน)", "暫定基準": "เกณฑ์ชั่วคราว", "正式基準": "เกณฑ์ทางการ", "平常價基準怎麼算？": "วิธีคำนวณราคาปกติ", "台北出發來回含稅；平常價累積中，滿3日啟用暫定基準。": "ไป-กลับจากไทเป รวมภาษี; กำลังสะสมราคาปกติ (ครบ 3 วันใช้เกณฑ์ชั่วคราว)"}, "es": {"交通": "Transporte", "收合細項": "Ocultar detalles", "今日高低溫": "Máx/mín hoy", "體感": "Sensación", "濕度": "Humedad", "風速": "Viento", "未來12小時（氣溫 · 降雨機率）": "Próximas 12 h (temp. · prob. lluvia)", "未來7天（高低溫 · 降雨機率）": "Próximos 7 días (máx/mín · prob. lluvia)", "降雨": "Lluvia", "先顯示台北資料；允許定位後自動改所在地區即時值。": "Primero Taipéi; permite ubicación para datos locales en vivo.", "逐時預報暫缺，定位成功後即時載入。": "Sin pronóstico por hora; carga en vivo tras ubicar.", "每日預報暫缺，定位成功後即時載入。": "Sin pronóstico diario; carga en vivo tras ubicar.", "生活總覽": "Resumen de vida", "總覽": "Resumen", "錢與房": "Dinero y vivienda", "出行": "Viajes", "娛樂": "Entretenimiento", "民生用品": "Productos diarios", "今日提醒": "Recordatorios de hoy", "今日無特別提醒": "Sin recordatorios especiales hoy", "點看細項": "Detalles", "點看趨勢": "Tendencia", "點看比分": "Marcadores", "點看比價": "Comparar precios", "天氣": "Clima", "所在地區": "Tu zona", "未來12小時降雨機率最高": "Prob. máx. de lluvia 12 h", "允許定位後自動改顯示所在地區氣溫與降雨機率；未定位先顯示台北": "Permite la ubicación para ver temperatura y lluvia local; mientras tanto, Taipéi", "美元匯率": "Tipo de cambio USD", "日圓": "JPY", "歐元": "EUR", "對台幣": "frente a TWD", "國際油價（西德州原油）": "Petróleo (WTI)", "布蘭特": "Brent", "國際金價": "Precio del oro", "盎司": "onza", "桶": "barril", "換算約": "≈", "錢（參考）": "por qian (ref.)", "便宜機票": "Vuelos baratos", "目前查到最低": "Más barato encontrado", "比平常跌最兇": "Mayores caídas vs habitual", "今日籃球": "Baloncesto hoy", "場": "partidos", "開頁後每分鐘即時刷新比分；台灣職籃與其他運動也在娛樂分頁": "Marcadores cada minuto; baloncesto de Taiwán y otros deportes en Entretenimiento", "娛樂精選": "Entretenimiento destacado", "電影": "Películas", "部": "títulos", "演唱會": "Conciertos", "電影只挑大作／高評價；演唱會先列熱門場次，歌手名單之後再給。": "Solo películas grandes o mejor valoradas; conciertos populares primero.", "市場 / 超市 / 百貨分欄比": "Mercado / supermercado / grandes almacenes", "同品項換算單位價，點進去看三欄比價表。": "Precios por unidad en tres canales.", "匯率趨勢（近90日）": "Tendencia FX (90 días)", "油價趨勢（近90日）": "Tendencia petróleo (90 días)", "金價趨勢（近90日）": "Tendencia oro (90 días)", "近90日高": "Máx. 90 días", "低": "mín.", "目前距高點": "Desde el máximo", "距低點": "desde el mínimo", "利率（房貸 / 定存 / 信貸）": "Tasas (hipoteca / depósito / crédito)", "房價指數 / 水電價 / 台灣零售油價": "Vivienda / servicios / combustible Taiwán", "住宅價格指數": "Índice de precios de vivienda", "地區": "Zona", "指數": "Índice", "季增減（比上一季）": "Trimestral", "年增減（比去年同季）": "Interanual", "全國": "Nacional", "臺北市": "Taipéi", "新北市": "Nuevo Taipéi", "桃園市": "Taoyuan", "臺中市": "Taichung", "臺南市": "Tainan", "高雄市": "Kaohsiung", "新竹地區": "Zona de Hsinchu", "電價（住宅，非夏月）": "Electricidad (residencial)", "水價（台水供水區）": "Agua (Taiwan Water)", "元/度": "NT$/unidad", "台灣零售油價（95無鉛）": "Combustible Taiwán (95)", "元/公升": "NT$/L", "國道壅塞": "Congestión en autopista", "即時路況暫時抓不到": "Tráfico en vivo no disponible", "官方即時路況": "Tráfico oficial", "搜尋想去的國家或城市": "Buscar país o ciudad", "搜尋國家或城市，例如：日本、東京、越南、澳洲": "Buscar país/ciudad, ej. Japón, Tokio", "價格待更新": "Precio pendiente", "待更新": "Pendiente", "資料暫缺": "Datos no disponibles", "來源": "Fuente", "設定檔資料": "Datos de configuración", "資料日期": "Fecha de datos", "日期待更新": "Fecha pendiente", "籃球（主要）": "Baloncesto (principal)", "台灣職籃": "Baloncesto de Taiwán", "其他運動（搜尋隊伍或賽事）": "Otros deportes (buscar)", "搜尋其他運動，例如：MLB、英超、隊伍名": "Buscar otros deportes, ej. MLB", "電影精選（只挑大作 / 評價最好）": "Películas (grandes/mejor valoradas)", "演唱會（先列熱門場次）": "Conciertos (populares primero)", "上映": "Estreno", "售票/來源": "Entradas/fuente", "民生用品比價（單位價）": "Comparación de precios por unidad", "搜尋品項或通路，例如：雞蛋、全聯、市場、百貨": "Buscar producto/canal, ej. huevos", "品項": "Producto", "傳統市場": "Mercado tradicional", "超市": "Supermercado", "百貨超市": "Supermercado de grandes almacenes", "雞蛋": "Huevos", "鮮奶": "Leche", "青菜": "Verduras", "衛生紙": "Papel higiénico", "白米": "Arroz", "豬肉": "Cerdo", "雞肉": "Pollo", "食用油": "Aceite de cocina", "牛肉": "Carne de res", "蘋果": "Manzanas", "香蕉": "Plátanos", "馬鈴薯": "Papas", "洋蔥": "Cebollas", "豆腐": "Tofu", "醬油": "Salsa de soja", "洗髮精": "Champú", "牙膏": "Pasta dental", "咖啡": "Café", "每顆": "cada uno", "每公升": "por litro", "每公斤": "por kg", "每抽": "por hoja", "查無此品項。目前清單還沒有這個品項，可以請 Muse 新增查證後加入；先換個關鍵字試試。": "Producto aún no catalogado. Pide a Muse que lo investigue y añada.", "頁面產生時間": "Generado", "刷新方式：GitHub 每天 07:10、08:23、20:54（台北）重建整頁；天氣（定位後）與 NBA 比分開頁後即時刷新。總覽卡片都可以點，跳到對應分頁細項。每個數字都標來源與日期，抓不到就顯示資料暫缺，不編數字。": "Actualización: reconstruido 07:10/08:23/20:54 Taipéi; clima y NBA en vivo. Tarjetas clicables.", "平常價累積中（": "Precio habitual en acumulación (", "/3日）": "/3 días)", "近30日 ": "Últimos 30 días · ", "日中位數": " días (mediana)", "暫定基準": "Base provisional", "正式基準": "Base formal", "平常價基準怎麼算？": "Cómo se calcula el precio habitual", "台北出發來回含稅；平常價累積中，滿3日啟用暫定基準。": "Ida y vuelta desde Taipéi, impuestos incl.; precio habitual en acumulación (provisional a los 3 días)."}, "de": {"交通": "Verkehr", "收合細項": "Details ausblenden", "今日高低溫": "Heute Hoch/Tief", "體感": "Gefühlt", "濕度": "Feuchte", "風速": "Wind", "未來12小時（氣溫 · 降雨機率）": "Nächste 12 Std. (Temp. · Regenwahrsch.)", "未來7天（高低溫 · 降雨機率）": "Nächste 7 Tage (Hoch/Tief · Regenwahrsch.)", "降雨": "Regen", "先顯示台北資料；允許定位後自動改所在地區即時值。": "Zuerst Taipeh; Standort erlauben für Live-Werte vor Ort.", "逐時預報暫缺，定位成功後即時載入。": "Stundenprognose fehlt; lädt live nach Standort.", "每日預報暫缺，定位成功後即時載入。": "Tagesprognose fehlt; lädt live nach Standort.", "生活總覽": "Lebensübersicht", "總覽": "Übersicht", "錢與房": "Geld & Wohnen", "出行": "Unterwegs", "娛樂": "Unterhaltung", "民生用品": "Alltagsgüter", "今日提醒": "Heutige Hinweise", "今日無特別提醒": "Heute keine besonderen Hinweise", "點看細項": "Details", "點看趨勢": "Trend", "點看比分": "Ergebnisse", "點看比價": "Preise vergleichen", "天氣": "Wetter", "所在地區": "Ihre Region", "未來12小時降雨機率最高": "Max. Regenwahrscheinlichkeit 12 Std.", "允許定位後自動改顯示所在地區氣溫與降雨機率；未定位先顯示台北": "Standort erlauben für lokale Temperatur und Regen; sonst Taipeh", "美元匯率": "USD-Wechselkurs", "日圓": "JPY", "歐元": "EUR", "對台幣": "gegen TWD", "國際油價（西德州原油）": "Rohöl (WTI)", "布蘭特": "Brent", "國際金價": "Goldpreis", "盎司": "Unze", "桶": "Barrel", "換算約": "≈", "錢（參考）": "pro Qian (Ref.)", "便宜機票": "Günstige Flüge", "目前查到最低": "Günstigster gefunden", "比平常跌最兇": "Größte Rückgänge", "今日籃球": "Basketball heute", "場": "Spiele", "開頁後每分鐘即時刷新比分；台灣職籃與其他運動也在娛樂分頁": "Ergebnisse minütlich; Taiwan-Basketball und andere Sportarten unter Unterhaltung", "娛樂精選": "Unterhaltungs-Highlights", "電影": "Filme", "部": "Titel", "演唱會": "Konzerte", "電影只挑大作／高評價；演唱會先列熱門場次，歌手名單之後再給。": "Nur große oder topbewertete Filme; beliebte Konzerte zuerst.", "市場 / 超市 / 百貨分欄比": "Markt / Supermarkt / Kaufhaus", "同品項換算單位價，點進去看三欄比價表。": "Stückpreise in drei Kanälen.", "匯率趨勢（近90日）": "Wechselkurstrend (90 Tage)", "油價趨勢（近90日）": "Öltrend (90 Tage)", "金價趨勢（近90日）": "Goldtrend (90 Tage)", "近90日高": "90-Tage-Hoch", "低": "Tief", "目前距高點": "Vom Hoch", "距低點": "vom Tief", "利率（房貸 / 定存 / 信貸）": "Zinsen (Hypothek / Einlage / Kredit)", "房價指數 / 水電價 / 台灣零售油價": "Hauspreise / Nebenkosten / Kraftstoff Taiwan", "住宅價格指數": "Hauspreisindex", "地區": "Region", "指數": "Index", "季增減（比上一季）": "Quartal", "年增減（比去年同季）": "Jahr", "全國": "Landesweit", "臺北市": "Taipeh", "新北市": "Neu-Taipeh", "桃園市": "Taoyuan", "臺中市": "Taichung", "臺南市": "Tainan", "高雄市": "Kaohsiung", "新竹地區": "Region Hsinchu", "電價（住宅，非夏月）": "Strom (Haushalt)", "水價（台水供水區）": "Wasser (Taiwan Water)", "元/度": "NT$/Einheit", "台灣零售油價（95無鉛）": "Kraftstoff Taiwan (95)", "元/公升": "NT$/L", "國道壅塞": "Autobahnstau", "即時路況暫時抓不到": "Live-Verkehr vorübergehend nicht verfügbar", "官方即時路況": "Offizieller Live-Verkehr", "搜尋想去的國家或城市": "Land oder Stadt suchen", "搜尋國家或城市，例如：日本、東京、越南、澳洲": "Land/Stadt suchen, z. B. Japan, Tokio", "價格待更新": "Preis ausstehend", "待更新": "Ausstehend", "資料暫缺": "Daten nicht verfügbar", "來源": "Quelle", "設定檔資料": "Konfigurationsdaten", "資料日期": "Datendatum", "日期待更新": "Datum ausstehend", "籃球（主要）": "Basketball (Haupt)", "台灣職籃": "Taiwan-Basketball", "其他運動（搜尋隊伍或賽事）": "Andere Sportarten (Suche)", "搜尋其他運動，例如：MLB、英超、隊伍名": "Andere Sportarten suchen, z. B. MLB", "電影精選（只挑大作 / 評價最好）": "Filmauswahl (groß/topbewertet)", "演唱會（先列熱門場次）": "Konzerte (beliebte zuerst)", "上映": "Start", "售票/來源": "Tickets/Quelle", "民生用品比價（單位價）": "Stückpreisvergleich", "搜尋品項或通路，例如：雞蛋、全聯、市場、百貨": "Artikel/Kanal suchen, z. B. Eier", "品項": "Artikel", "傳統市場": "Traditioneller Markt", "超市": "Supermarkt", "百貨超市": "Kaufhaus-Supermarkt", "雞蛋": "Eier", "鮮奶": "Milch", "青菜": "Gemüse", "衛生紙": "Toilettenpapier", "白米": "Reis", "豬肉": "Schweinefleisch", "雞肉": "Hähnchen", "食用油": "Speiseöl", "牛肉": "Rindfleisch", "蘋果": "Äpfel", "香蕉": "Bananen", "馬鈴薯": "Kartoffeln", "洋蔥": "Zwiebeln", "豆腐": "Tofu", "醬油": "Sojasauce", "洗髮精": "Shampoo", "牙膏": "Zahnpasta", "咖啡": "Kaffee", "每顆": "Stück", "每公升": "pro Liter", "每公斤": "pro kg", "每抽": "pro Blatt", "查無此品項。目前清單還沒有這個品項，可以請 Muse 新增查證後加入；先換個關鍵字試試。": "Artikel noch nicht im Katalog. Muse kann ihn recherchieren und hinzufügen.", "頁面產生時間": "Erstellt", "刷新方式：GitHub 每天 07:10、08:23、20:54（台北）重建整頁；天氣（定位後）與 NBA 比分開頁後即時刷新。總覽卡片都可以點，跳到對應分頁細項。每個數字都標來源與日期，抓不到就顯示資料暫缺，不編數字。": "Aktualisierung: täglich 07:10/08:23/20:54 Taipeh neu erstellt; Wetter und NBA live. Karten anklickbar.", "平常價累積中（": "Üblicher Preis wird gesammelt (", "/3日）": "/3 Tage)", "近30日 ": "Letzte 30 Tage · ", "日中位數": " Tage (Median)", "暫定基準": "Vorläufige Basis", "正式基準": "Formale Basis", "平常價基準怎麼算？": "So wird der übliche Preis berechnet", "台北出發來回含稅；平常價累積中，滿3日啟用暫定基準。": "Hin und zurück ab Taipeh, inkl. Steuern; üblicher Preis wird gesammelt (vorläufig ab 3 Tagen)."}};
/* 時尚標籤六語（穿搭單品/理由句為繁中，英文介面另有配色名英文） */
Object.assign(I18N.en,{"時尚":"Fashion","今日推薦配色":"Today's palette","點看穿搭":"Outfits","今日穿搭建議":"Today's outfit ideas","日常休閒":"Casual","上班通勤":"Work commute","約會／外出":"Date / outing","男裝":"Men","女裝":"Women","配色靈感":"Color inspiration","主色":"Main","輔色":"Sub","點綴色":"Accent","套用到搭配器":"Apply to mixer","自己搭配器":"Outfit mixer","上衣":"Top","外套":"Outer","下身":"Bottom","鞋子":"Shoes","配件":"Accessory","收藏這套":"Save this outfit","我的收藏":"My saved outfits","配色評分":"Color score","依天氣給三套，男女可切換；點進去自己搭配。":"Three weather-based outfits, men/women switchable; tap to mix your own.","模特兒地區":"Model region","全部":"All","台灣":"Taiwan","大陸":"Mainland China","越南":"Vietnam","泰國":"Thailand","日本":"Japan","韓國":"Korea","歐洲":"Europe","美洲":"Americas","今日配色靈感":"Today's color inspiration","模特兒預覽":"Model preview","與你的搭配接近度":"Match with your outfit","你選的單品":"Your picks"});
Object.assign(I18N.vi,{"時尚":"Thời trang","今日推薦配色":"Phối màu hôm nay","點看穿搭":"Xem trang phục","今日穿搭建議":"Gợi ý trang phục hôm nay","日常休閒":"Thường ngày","上班通勤":"Đi làm","約會／外出":"Hẹn hò / ra ngoài","男裝":"Nam","女裝":"Nữ","配色靈感":"Cảm hứng phối màu","主色":"Màu chính","輔色":"Màu phụ","點綴色":"Màu nhấn","套用到搭配器":"Áp dụng vào bộ phối","自己搭配器":"Tự phối đồ","上衣":"Áo","外套":"Áo khoác","下身":"Quần/váy","鞋子":"Giày","配件":"Phụ kiện","收藏這套":"Lưu bộ này","我的收藏":"Bộ đã lưu","配色評分":"Điểm phối màu","依天氣給三套，男女可切換；點進去自己搭配。":"Ba bộ theo thời tiết, chuyển nam/nữ; chạm để tự phối.","模特兒地區":"Khu vực người mẫu","全部":"Tất cả","台灣":"Đài Loan","大陸":"Trung Quốc đại lục","越南":"Việt Nam","泰國":"Thái Lan","日本":"Nhật Bản","韓國":"Hàn Quốc","歐洲":"Châu Âu","美洲":"Châu Mỹ","今日配色靈感":"Phối màu hôm nay","模特兒預覽":"Xem người mẫu","與你的搭配接近度":"Độ giống bộ của bạn","你選的單品":"Món bạn chọn"});
Object.assign(I18N.th,{"時尚":"แฟชั่น","今日推薦配色":"โทนสีวันนี้","點看穿搭":"ดูชุด","今日穿搭建議":"ไอเดียแต่งตัววันนี้","日常休閒":"ลำลอง","上班通勤":"ไปทำงาน","約會／外出":"เดท / ออกไปข้างนอก","男裝":"ผู้ชาย","女裝":"ผู้หญิง","配色靈感":"ไอเดียโทนสี","主色":"สีหลัก","輔色":"สีรอง","點綴色":"สีเน้น","套用到搭配器":"ใช้กับตัวจัดชุด","自己搭配器":"จัดชุดเอง","上衣":"เสื้อ","外套":"เสื้อคลุม","下身":"ท่อนล่าง","鞋子":"รองเท้า","配件":"เครื่องประดับ","收藏這套":"บันทึกชุดนี้","我的收藏":"ชุดที่บันทึก","配色評分":"คะแนนโทนสี","依天氣給三套，男女可切換；點進去自己搭配。":"สามชุดตามอากาศ สลับชาย/หญิง แตะเพื่อจัดเอง","模特兒地區":"ภูมิภาคนางแบบ","全部":"ทั้งหมด","台灣":"ไต้หวัน","大陸":"จีนแผ่นดินใหญ่","越南":"เวียดนาม","泰國":"ไทย","日本":"ญี่ปุ่น","韓國":"เกาหลี","歐洲":"ยุโรป","美洲":"อเมริกา","今日配色靈感":"โทนสีวันนี้","模特兒預覽":"ดูนางแบบ","與你的搭配接近度":"ความใกล้เคียงกับชุดของคุณ","你選的單品":"ชิ้นที่คุณเลือก"});
Object.assign(I18N.es,{"時尚":"Moda","今日推薦配色":"Paleta de hoy","點看穿搭":"Ver conjuntos","今日穿搭建議":"Ideas de hoy","日常休閒":"Casual","上班通勤":"Trabajo","約會／外出":"Cita / salida","男裝":"Hombre","女裝":"Mujer","配色靈感":"Inspiración de color","主色":"Principal","輔色":"Secundario","點綴色":"Acento","套用到搭配器":"Aplicar al mezclador","自己搭配器":"Mezclador de conjuntos","上衣":"Parte superior","外套":"Abrigo","下身":"Parte inferior","鞋子":"Zapatos","配件":"Accesorio","收藏這套":"Guardar conjunto","我的收藏":"Mis conjuntos","配色評分":"Puntuación de color","依天氣給三套，男女可切換；點進去自己搭配。":"Tres conjuntos según el clima, hombre/mujer; toca para crear el tuyo.","模特兒地區":"Región de modelos","全部":"Todo","台灣":"Taiwán","大陸":"China continental","越南":"Vietnam","泰國":"Tailandia","日本":"Japón","韓國":"Corea","歐洲":"Europa","美洲":"América","今日配色靈感":"Inspiración de color de hoy","模特兒預覽":"Vista del modelo","與你的搭配接近度":"Parecido con tu conjunto","你選的單品":"Tus elecciones"});
Object.assign(I18N.de,{"時尚":"Mode","今日推薦配色":"Farbpalette heute","點看穿搭":"Outfits ansehen","今日穿搭建議":"Outfit-Ideen heute","日常休閒":"Lässig","上班通勤":"Arbeit","約會／外出":"Date / Ausgehen","男裝":"Herren","女裝":"Damen","配色靈感":"Farbinspiration","主色":"Hauptfarbe","輔色":"Nebenfarbe","點綴色":"Akzent","套用到搭配器":"In Mixer übernehmen","自己搭配器":"Outfit-Mixer","上衣":"Oberteil","外套":"Jacke","下身":"Unterteil","鞋子":"Schuhe","配件":"Accessoire","收藏這套":"Outfit speichern","我的收藏":"Gespeicherte Outfits","配色評分":"Farbwertung","依天氣給三套，男女可切換；點進去自己搭配。":"Drei Outfits nach Wetter, Herren/Damen umschaltbar; tippen zum Selbermischen.","模特兒地區":"Modelregion","全部":"Alle","台灣":"Taiwan","大陸":"Festlandchina","越南":"Vietnam","泰國":"Thailand","日本":"Japan","韓國":"Korea","歐洲":"Europa","美洲":"Amerika","今日配色靈感":"Farbidee heute","模特兒預覽":"Modelvorschau","與你的搭配接近度":"Ähnlichkeit mit deinem Outfit","你選的單品":"Deine Auswahl"});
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
}
function setLang(lang){
  if(lang==='zh'){
    localStorage.setItem('life-lang','zh');
    document.title=LANG_TITLES.zh;
    var walker=document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    var nodes=[]; while(walker.nextNode()) nodes.push(walker.currentNode);
    nodes.forEach(function(n){ if(n._zh!==undefined) n.nodeValue=n._zh; });
    document.querySelectorAll('input[placeholder]').forEach(function(el){ if(el._zhph!==undefined) el.placeholder=el._zhph; });
    return;
  }
  applyLang(lang);
}

document.addEventListener('DOMContentLoaded',function(){
  var savedLang=localStorage.getItem('life-lang')||'zh'; if(savedLang!=='zh') applyLang(savedLang); else {var sel=document.getElementById('lang-sel'); if(sel) sel.value='zh';}
  initWeather(); liveNBA(); setInterval(liveNBA,60000); initFashion();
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
}
_ICON_COLORS = {"cloud":"#38bdf8","fx":"#16a34a","oil":"#b45309","gold":"#d97706",
 "plane":"#2563eb","ball":"#ea580c","film":"#9333ea","cart":"#db2777",
 "road":"#64748b","house":"#0f766e","percent":"#dc2626","ticket":"#7c3aed",
 "chart":"#2563eb","home":"#0891b2","bolt":"#eab308","shirt":"#c026d3"}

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
        reminders.append((f"台北未來12小時降雨機率最高 {wx['rain_prob_12h']}%，出門記得帶傘", "weather", "sec-weather"))
    if wx and wx.get("aqi") is not None and wx["aqi"] > 100:
        reminders.append((f"台北空氣品質 AQI {wx['aqi']}，敏感族群注意", "weather", "sec-weather"))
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
        reminders.append((f"機票優惠：{d0['country']} {d0['city']} 比平常價低 {abs(flight_drop(d0)):.0f}%", "transport", "sec-flights"))
    elif priced:
        d0 = priced[0]
        reminders.append((f"目前查到最低機票：{d0['country']} {d0['city']} NT$ {d0['current_price_twd']:,}", "transport", "sec-flights"))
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

    # ---- 天氣卡（總覽摘要 + 天氣分頁細項共用，class 供即時刷新；點卡原地展開細項）----
    # 細項先放每日重建的台北值，定位成功後 JS 用所在地區即時值覆寫同一批欄位。
    wx = wx or {}
    rain = wx.get("rain_prob_12h")

    def _fmt(v, suffix=""):
        return "—" if v is None else f"{v}{suffix}"

    hours_html = "".join(
        f'<div class="wx-hour"><div class="t">{esc(h.get("time"))}</div>'
        f'<div class="v">{esc(round(h["temp_c"])) if h.get("temp_c") is not None else "—"}°</div>'
        f'<div class="r">{esc(_fmt(h.get("rain_prob"), "%"))}</div></div>'
        for h in (wx.get("hourly12") or []))
    if not hours_html:
        hours_html = '<div class="wx-empty">逐時預報暫缺，定位成功後即時載入。</div>'
    days_html = "".join(
        f'<div class="wx-day"><span class="d">{esc(str(d.get("date", ""))[5:].replace("-", "/"))}</span>'
        f'<span>{esc(d.get("weather_text", "—"))}</span>'
        f'<span><b>{esc(round(d["lo_c"])) if d.get("lo_c") is not None else "—"}° – '
        f'{esc(round(d["hi_c"])) if d.get("hi_c") is not None else "—"}°</b></span>'
        f'<span>降雨 {esc(_fmt(d.get("rain_prob"), "%"))}</span></div>'
        for d in (wx.get("daily7") or []))
    if not days_html:
        days_html = '<div class="wx-empty">每日預報暫缺，定位成功後即時載入。</div>'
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
            '<div class="card click" onclick="goTab(\'transport\',\'sec-flights\')">'
            f'<div class="label">{icon("plane")}便宜機票 · 比平常跌最兇<span class="more">點看細項 ›</span></div>'
            f'<div class="value" style="font-size:18px">{top}</div>'
            '<div class="note">跟平常價比。點進交通搜尋想去的國家。</div>'
            f'{src_line("data_life/flights.json 設定檔", None, flights.get("updated"), manual=True)}</div>')
    elif priced:
        top = " · ".join(f'{esc(d["country"])} {esc(d["city"])} NT$ {d["current_price_twd"]:,}'
                         for d in priced[:3])
        cards.append(
            '<div class="card click" onclick="goTab(\'transport\',\'sec-flights\')">'
            f'<div class="label">{icon("plane")}便宜機票 · 目前查到最低<span class="more">點看細項 ›</span></div>'
            f'<div class="value" style="font-size:17px">{top}</div>'
            '<div class="note">台北出發來回含稅；平常價累積中，滿3日啟用暫定基準。</div>'
            f'{src_line("data_life/flights.json 設定檔", None, flights.get("updated"), manual=True)}</div>')
    else:
        cards.append(
            '<div class="card click" onclick="goTab(\'transport\',\'sec-flights\')">'
            f'<div class="label">{icon("plane")}便宜機票<span class="more">點看細項 ›</span></div>'
            '<div class="value" style="font-size:18px">價格資料待更新</div>'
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
        f'<div class="label">{icon("shirt")}時尚 · 今日推薦配色<span class="more">點看穿搭 ›</span></div>'
        '<div id="fs-ov-photo"></div>'
        '<div class="ov-sw" id="fs-ov-sw"></div>'
        '<div class="value" style="font-size:18px" id="fs-ov-name">今日配色</div>'
        '<div class="note">今日穿搭每天換一套，男女與模特兒地區可切換；點進去自己搭配。</div></div>')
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
    money.append(utilities_html(configs["house_utilities"]))
    money.append('<div class="foot">利率、房價指數、水電價沒有免費即時 API：'
                 '以下數字是查證官方來源後填入設定檔，標資料日期，'
                 '依公告或每月更新，不是即時跳動的數字。</div>')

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
    transport.append(f'<div class="section" id="sec-flights">{icon("plane")}便宜機票 · 搜尋想去的國家或城市</div>')
    transport.append('<input class="search" id="flight-q" placeholder="搜尋國家或城市，例如：日本、東京、越南、澳洲" oninput="filterRows(\'flight-q\',\'flight-list\')">')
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
    transport.append(f'<div class="foot" style="margin:0 0 10px">{sort_note}</div>')
    rows = []
    for d in dests_sorted:
        drop = flight_drop(d)
        if d.get("current_price_twd"):
            price = f'<b>NT$ {d["current_price_twd"]:,}</b>'
            if drop is not None:
                kind = d.get("_baseline_kind") or "平常價"
                cnt = d.get("_hist_count") or 0
                rng = d.get("_hist_range") or ""
                price += (f'<div class="muted">{kind} NT$ {d["usual_price_twd"]:,} · '
                          f'<span class="{"down" if drop < 0 else "up"}">{drop:.0f}%</span></div>'
                          f'<div class="muted">近30日 {cnt} 日中位數'
                          + (f'<br>{esc(rng)}' if rng else '') + '</div>')
            else:
                cnt = d.get("_hist_count") or 0
                rng = d.get("_hist_range") or ""
                # 手機短標籤：完整方法說明在下方摺疊區，不在每列重複長句
                rng_short = rng.split(' 至 ')[0] if rng and rng.split(' 至 ')[0] == rng.split(' 至 ')[-1] else rng
                price += (f'<div><span class="pill">平常價累積中（{cnt}/3日）</span></div>'
                          + (f'<div class="muted">{esc(rng_short)}</div>' if rng_short else ''))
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
    transport.append(f'<div class="rows" id="flight-list">{"".join(rows)}</div>')
    transport.append(src_line("data_life/flights.json 設定檔", None, flights.get("updated"), manual=True))
    transport.append('<details class="fold"><summary>平常價基準怎麼算？</summary>「平常價基準」怎麼來的：目前沒有免費的歷史票價資料庫，'
                  '所以不能跟去年同期或整年度比。做法是每個目的地每天記一筆查價'
                  '（同一天頁面重建多次，只留當天最後一筆），平常價 = 最近 30 天查價的中位數。'
                  '累積 3-13 個查價日叫「暫定基準」（先啟用跌幅排序，但樣本少、參考就好），'
                  '滿 14 個查價日叫「正式基準」；每列都標樣本天數與日期範圍。'
                  '排序依跌幅由大到小，最優惠排最上面；還沒有基準的目的地依目前查價由低到高排在後面。'
                  '機票也不是即時價：沒有免費即時票價 API，上面是查證來源後填入的查價（標來源與查價日期），'
                  '訂票前請點 Google Flights 確認即時可訂價格與行李條件，廉航可能未含托運行李。<br>紀錄存在哪：查價歷史存在 GitHub Actions 的快取檔 cache/flight_history.json，不在 repo 裡、也不在你的電腦；快取若被 GitHub 清除，基準會重新累積（設定檔裡的種子紀錄會保留至少第一筆）。</details>')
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

    # ---- 時尚（真人模特兒照片版：今日穿搭/每日配色/自己搭配器，照片來源 Pexels）----
    fashion = [
        f'<div class="section" id="sec-fashion">{icon("shirt")}時尚</div>',
        '<div class="fs-seg" role="group" aria-label="男裝女裝切換">'
        '<button type="button" data-g="m" onclick="fsGender(\'m\')">男裝</button>'
        '<button type="button" data-g="f" onclick="fsGender(\'f\')">女裝</button></div>',
        '<div class="fs-regions"><span class="rlabel">模特兒地區</span>'
        + "".join(f'<button type="button" data-r="{r}" onclick="fsRegion(\'{r}\')">{r}</button>'
                  for r in ("全部","台灣","大陸","越南","泰國","日本","韓國","歐洲","美洲"))
        + '</div>',
        f'<div class="section" id="fs-looks-title">{icon("shirt")}今日穿搭建議</div>',
        '<div class="foot" id="fs-wx-note" style="margin:0 0 10px"></div>',
        '<div class="fs-looks" id="fs-looks"></div>',
        f'<div class="section">{icon("shirt")}今日配色靈感 · <span id="fs-pal-name"></span></div>',
        '<div class="card"><div id="fs-pal-photo"></div>'
        '<div class="fs-pal-desc" id="fs-pal-desc"></div><div id="fs-pal"></div>'
        '<div class="note">每天換一組配色。點色票複製色碼；按「套用到搭配器」會換單品並捲到搭配器看模特兒穿著。</div>'
        '<div class="fs-actions"><button type="button" class="fs-btn solid" '
        'onclick="fsApplyPalette()">套用到搭配器</button></div>'
        '<div class="fs-toast" id="fs-toast"></div></div>',
        f'<div class="section" id="sec-mixer">{icon("shirt")}自己搭配器</div>',
        '<div class="fs-mixer">'
        '<div class="card fs-preview"><div class="label">模特兒預覽</div><div id="fs-preview"></div>'
        '<div class="fs-toast" id="fs-mixer-toast"></div>'
        '<div class="label">配色評分</div><div class="fs-score" id="fs-score">—</div>'
        '<div class="note" id="fs-tips" style="text-align:left"></div>'
        '<div class="fs-actions" style="justify-content:center">'
        '<button type="button" class="fs-btn solid" onclick="fsSaveFav()">收藏這套</button></div></div>'
        '<div class="card" id="fs-controls"></div></div>',
        f'<div class="section">{icon("shirt")}我的收藏</div>',
        '<div class="card" id="fs-favs"></div>',
        '<div class="foot">照片來源：Pexels 免費圖庫（真人模特兒與實體單品，臉孔清楚露出），配色與款式僅供參考；'
        '今日穿搭與配色每天輪替，依頁面天氣選厚薄，雨天日常改深色款。'
        '地區依照片拍攝地／風格分類，圖庫未標示模特兒國籍；某地區照片較少時會混入其他地區並在頁面明說。'
        '搭配器左邊是圖庫最接近所選單品與配色的真人穿搭照，不是即時 AI 試穿。'
        '收藏存在這台裝置的瀏覽器（localStorage），換裝置不會同步。</div>',
    ]

    tabs = [("overview", "總覽", "home"), ("money", "錢與房", "fx"),
            ("weather", "天氣", "cloud"), ("transport", "交通", "road"),
            ("fun", "娛樂", "ball"), ("fashion", "時尚", "shirt"),
            ("goods", "民生用品", "cart")]
    tab_html = "".join(
        f'<button class="tab{" on" if i == 0 else ""}" data-tab="{tid}" '
        f'onclick="showTab(\'{tid}\')">{icon(ic)}{name}</button>'
        for i, (tid, name, ic) in enumerate(tabs))
    panels = {
        "overview": f'<div class="grid">{"".join(cards)}</div>',
        "money": "".join(money), "weather": "".join(weather_panel),
        "transport": "".join(transport),
        "fun": "".join(fun), "fashion": "".join(fashion),
        "goods": goods_html,
    }
    panel_html = "".join(
        f'<section class="panel{" on" if i == 0 else ""}" id="panel-{tid}">{panels[tid]}</section>'
        for i, (tid, _, _ic) in enumerate(tabs))

    return f"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>生活總覽</title><style>{CSS}</style></head>
<body><div class="wrap">
<div class="headrow"><h1>生活總覽</h1>
<select class="langsel" id="lang-sel" onchange="setLang(this.value)" aria-label="Language">
<option value="zh">繁體中文</option><option value="en">English</option>
<option value="vi">Tiếng Việt</option><option value="th">ไทย</option>
<option value="es">Español</option><option value="de">Deutsch</option></select></div>
<div class="sub">匯率、油金、天氣、機票、籃球、電影、演唱會、時尚穿搭、民生用品 · 頁面產生時間 {esc(generated_at)}（台北）<br>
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

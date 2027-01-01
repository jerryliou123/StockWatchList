"""產生單檔 HTML 觀察清單頁（離線可開，無外部 CDN）。

版面（量身訂製 GUI）：搜尋框置頂、接著大盤狀態卡（含大盤小走勢圖）先看大盤；
台股與美股一致：題材輪動→趨勢股16檔（台美都有）→產業篩選（只篩下方清單）→A級候選、B級觀察、右下角依序。
今日題材輪動為 treemap 熱力圖（相近產業合併成大題材分區、每檔一格、大小依今日成交額、紅漲綠跌、大型權值股靠左靠上）；清單卡片帶迷你走勢線（近30日 sparkline）。
響應式：手機單欄、電腦多欄卡片牆；清單卡片精簡只留關鍵數字，點進詳情才看
公司介紹與完整指標；深淺色跟隨系統。介面六語切換（繁中預設、英/越/泰/西/德），
公司介紹繁中＋英文（其他語言顯示英文版）。盤中即時刷新（瀏覽器端每15秒抓免費公開報價、盤外自動停止、更新大盤/熱力圖/卡片現價並即時補今日K棒開高低收）、錨點導航快速跳區、近30日紙上紀錄預設摺疊（點開才渲染）、熱力圖可切今日/5日/20日漲跌、台股卡片帶外資買賣超小標。精簡卡片整卡可點；
詳情 K 線可縮放/平移，輔助畫線開關顏色與線對應；返回還原位置。
"""
import json

from watchlist.i18n import LANGS, NOTES, NOTES_COMMON, PHRASES, UI, translate_industry

CSS = """
:root{color-scheme:light dark;--bg:#f6f7f9;--card:#fff;--ink:#1a1d21;--muted:#666;--line:#e3e6ea;--tag:#eef1f5;--tagink:#444;--warnbg:#fff4e0;--warnline:#f0c36d;--warnink:#5c4300;--accent:#b45309}
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,'PingFang TC','Microsoft JhengHei',sans-serif;background:var(--bg);color:var(--ink)}
.wrap{max-width:1600px;margin:0 auto;padding:12px 20px 32px;width:100%;box-sizing:border-box}
h1{font-size:20px;margin:4px 0 2px}h2{font-size:18px;margin:24px 0 6px;padding-left:10px;border-left:5px solid var(--accent)}
h3{font-size:15px;margin:16px 0 4px}
.sub{color:var(--muted);font-size:13px}
.searchbar{position:sticky;top:0;z-index:20;background:var(--bg);padding:8px 0 6px}
.searchrow{display:flex;gap:8px;align-items:center}
.searchrow input{flex:1;min-width:0;padding:11px 12px;font-size:16px}
.langsel{flex:0 0 auto;padding:10px 8px;font-size:14px}
.hero{background:var(--card);border:1px solid var(--line);border-top:5px solid var(--accent);border-radius:14px;padding:14px 16px;margin:8px 0 10px}
.hero .market-note{font-size:16px;font-weight:700;margin:8px 0 2px}
.warn{background:var(--warnbg);color:var(--warnink);border:1px solid var(--warnline);border-radius:8px;padding:8px 10px;font-size:13px;margin:10px 0}
.idx{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:8px;margin-top:8px}
.idxcard{background:var(--bg);border-radius:10px;padding:10px 12px;cursor:pointer;border:1px solid var(--line)}
.idxcard .idxclose{font-size:22px;font-weight:800}
.idxspark{display:block;margin-top:4px}
.cards{display:grid;grid-template-columns:1fr;gap:8px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px;cursor:pointer}
.card:hover{border-color:var(--accent)}
.card.dual{border:2px solid #d32f2f}.badge{display:inline-block;background:#d32f2f;color:#fff;border-radius:6px;padding:1px 7px;font-size:12px;margin-left:6px}
.cardhead{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
.spark{flex:0 0 auto;text-align:right}
.spark .sparklab{display:block;font-size:10px;color:var(--muted)}
.tag{display:inline-block;background:var(--tag);border-radius:6px;padding:1px 7px;font-size:12px;margin:2px 2px 0 0;color:var(--tagink)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(96px,1fr));gap:6px;margin-top:8px;font-size:12px;color:var(--muted)}
.grid b{display:block;font-size:15px;color:var(--ink)}
.muted{color:var(--muted);font-size:12px}
.up{color:#d32f2f}.down{color:#1e8e3e}
input,select{padding:8px;border:1px solid var(--line);border-radius:8px;font-size:14px;background:var(--card);color:var(--ink)}
details{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px 12px;margin:10px 0;font-size:13px}
button{padding:6px 10px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink);cursor:pointer;font-size:13px}
button.off{opacity:.35}.sw{display:inline-block;width:12px;height:4px;vertical-align:middle;margin-right:5px;border-radius:2px}
canvas{width:100%;background:var(--card);border:1px solid var(--line);border-radius:10px;touch-action:none}
.hl{outline:3px solid #ffb300}
.statsline{font-size:1.15em;margin:10px 0 2px}
.anchornav{display:flex;gap:6px;overflow-x:auto;padding:6px 0 2px;scrollbar-width:none}
.anchornav::-webkit-scrollbar{display:none}
.anchornav button{flex:0 0 auto;border-radius:999px;padding:6px 14px;font-weight:600}
.anchornav button:active{background:var(--accent);color:#fff}
h2[id],section[id]{scroll-margin-top:118px}
.heatperiod{display:flex;gap:6px;align-items:center;margin:8px 0 2px;flex-wrap:wrap}
.heatperiod button{border-radius:999px;padding:5px 14px}
.heatperiod button.on{background:var(--accent);color:#fff;border-color:var(--accent);font-weight:700}
details.paperfold{padding:0;overflow:hidden}
details.paperfold>summary{cursor:pointer;padding:10px 12px;font-weight:700;font-size:15px;list-style:none}
details.paperfold>summary::-webkit-details-marker{display:none}
details.paperfold>summary::after{content:'▸';float:right;color:var(--muted)}
details.paperfold[open]>summary::after{content:'▾'}
details.paperfold .paperbody{padding:0 12px 12px}
.ftag{display:inline-block;border-radius:6px;padding:1px 7px;font-size:12px;margin:2px 2px 0 0;font-weight:700}
.ftag.buy{background:rgba(211,47,47,.14);color:#d32f2f}
.ftag.sell{background:rgba(30,142,62,.14);color:#1e8e3e}
.ftag.flat{background:var(--tag);color:var(--tagink)}
.livebar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;background:var(--tag);border:1px solid var(--line);border-radius:10px;padding:8px 10px;margin:10px 0;font-size:13px}
.livebar .dot{width:9px;height:9px;border-radius:50%;background:#999;display:inline-block}
.livebar .dot.on{background:#d32f2f;animation:livepulse 1.6s infinite}
@keyframes livepulse{0%,100%{opacity:1}50%{opacity:.35}}
.livebar button{padding:4px 12px;border-radius:999px}
.livebar button.on{background:var(--accent);color:#fff;border-color:var(--accent);font-weight:700}
.treemap{position:relative;width:100%;background:#101216;border:1px solid var(--line);border-radius:10px;overflow:hidden;margin:8px 0}
.tm-theme{position:absolute;overflow:hidden}
.tm-head{height:20px;line-height:20px;padding:0 6px;font-size:11px;font-weight:700;color:#fff;background:rgba(0,0,0,.62);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;cursor:pointer}
.tm-head:hover{background:rgba(0,0,0,.85);text-decoration:underline}
.tm-cell{position:absolute;border:1px solid rgba(0,0,0,.38);color:#fff;cursor:pointer;overflow:hidden;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;line-height:1.18;padding:1px}
.tm-cell:hover{box-shadow:inset 0 0 0 2px #fff;z-index:3}
.tm-code{font-weight:800;white-space:nowrap}
.tm-name{opacity:.92;white-space:nowrap;overflow:hidden;max-width:100%}
.tm-pct{font-weight:700;white-space:nowrap}
.kinfo{background:var(--tag);border:1px solid var(--line);border-radius:8px;padding:8px 10px;font-size:13px;margin:6px 0;line-height:1.6}
.chiptable{width:100%;border-collapse:collapse;font-size:12px;margin:6px 0}
.chiptable th,.chiptable td{padding:3px 4px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}
.chiptable th:first-child,.chiptable td:first-child{text-align:left}
.chiptable .tot td{font-weight:800;border-top:2px solid var(--line)}
.chipwrap{overflow-x:auto}
.detail-grid{display:grid;grid-template-columns:1fr;gap:14px;align-items:start}
.detail-side{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
@media(min-width:700px){.cards{grid-template-columns:repeat(2,1fr)}}
@media(min-width:900px){.detail-grid{grid-template-columns:minmax(0,1fr) 320px}}
@media(min-width:1100px){.cards{grid-template-columns:repeat(3,1fr)}}
@media(min-width:1500px){.cards{grid-template-columns:repeat(4,1fr)}}
@media(min-width:1900px){.cards{grid-template-columns:repeat(5,1fr)}}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#14161a;--card:#1e2126;--ink:#e8eaed;--muted:#9aa0a6;--line:#333;--tag:#2a2e35;--tagink:#ccc;--warnbg:#3a2f14;--warnline:#8a6d2f;--warnink:#f5d78a;--accent:#f59e0b}}
:root[data-theme=dark]{color-scheme:dark;--bg:#14161a;--card:#1e2126;--ink:#e8eaed;--muted:#9aa0a6;--line:#333;--tag:#2a2e35;--tagink:#ccc;--warnbg:#3a2f14;--warnline:#8a6d2f;--warnink:#f5d78a;--accent:#f59e0b}
:root[data-theme=light]{color-scheme:light}
.themesel{flex:0 0 auto;padding:10px 8px;font-size:14px;background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:8px}
/* 盤中走勢：切換分段鈕、指數卡數字列、價格閃爍、詳情分時面板 */
.sparkview{display:inline-flex;border:1px solid var(--line);border-radius:999px;overflow:hidden;background:var(--card)}
.sparkview button{border:0;border-radius:0;padding:4px 12px;background:transparent}
.sparkview button.on{background:var(--accent);color:#fff;font-weight:700}
.idxspark svg{width:100%;max-width:280px;height:auto;display:block}
.spark svg{display:block;margin-left:auto}
.idxnums{display:flex;flex-wrap:wrap;gap:2px 12px;font-size:12px;color:var(--muted);margin-top:4px;line-height:1.5}
.idxnums b{color:var(--ink);font-size:13px}
.flash-up{animation:flashUp .8s ease-out;border-radius:4px}
.flash-down{animation:flashDown .8s ease-out;border-radius:4px}
@keyframes flashUp{from{background:rgba(211,47,47,.38)}to{background:transparent}}
@keyframes flashDown{from{background:rgba(30,142,62,.38)}to{background:transparent}}
.intrapanel{background:var(--bg);border:1px solid var(--line);border-radius:10px;padding:8px 10px;margin:8px 0}
.intrapanel canvas{height:180px;touch-action:pan-y}
.intrahead{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:baseline}
.intranums{display:flex;flex-wrap:wrap;gap:2px 14px;font-size:13px;color:var(--muted);margin-top:6px;line-height:1.6}
.intranums b{color:var(--ink)}
.poolout{margin:6px 0 2px}
.poolout h3{margin:8px 0 4px;font-size:14px}
.poolout .porow{display:flex;gap:8px;align-items:center;flex-wrap:wrap;width:100%;text-align:left;padding:8px 10px;margin:4px 0;background:var(--card)}
.poolout .porow b{font-size:15px}
.poolout .porow .grow{flex:1}
body.searching #secMarket,body.searching #mainSections,body.searching #methodBox{display:none}
"""

JS = r"""
const D=window.DATA;
function setSiteTheme(t){if(t!=='dark'&&t!=='light')t='auto';try{localStorage.setItem('site-theme',t);}catch(e){}
 if(t==='auto')document.documentElement.removeAttribute('data-theme');else document.documentElement.setAttribute('data-theme',t);
 var el=document.getElementById('themesel');if(el)el.value=t;}
try{setSiteTheme(localStorage.getItem('site-theme')||'auto');}catch(e){}let view={start:0,end:0};let toggles={support:true,resistance:true,supply:true,trend:true,fib:true,ema9:true};
const COLORS={support:'#3b6fe0',resistance:'#f08c1e',supply:'#a855f7',trend:'#0ea8c7',fib:'#93a5bc',ema9:'#888'};
// ---- 多語：繁中預設；公司介紹繁中+英文（其他語言顯示英文） ----
let LANG=localStorage.getItem('wl-lang')||'zh-Hant';
if(!window.I18N.langs.includes(LANG))LANG='zh-Hant';
function t(k){const e=window.I18N.ui[k];return e?(LANG in e?e[LANG]:(e['zh-Hant']||k)):k}
function note(k){ // 說明段落：zh 用 payload 原文，其他語言用翻譯
  if(LANG==='zh-Hant')return null;
  const m=window.I18N.notes[D.market]||{},c=window.I18N.notes_common||{};
  const e=m[k]||c[k];return e?(e[LANG]||e.en||null):null;
}
function trDyn(s){ // 狀態/原因等動態字串逐段翻譯
  if(!s||LANG==='zh-Hant')return s||'';
  let out=String(s);
  for(const [zh,tr] of window.I18N.phrases){const v=tr[LANG]||tr.en;if(v)out=out.split(zh).join(v)}
  return out;
}
function indOf(s){const st=D.stocks[s.code]||{};return LANG==='zh-Hant'?(s.industry||st.industry):(s.industry_en||st.industry_en||s.industry||st.industry)}
function descOf(s){const st=D.stocks[s.code]||{};return LANG==='zh-Hant'?(s.desc||st.desc):(s.desc_en||st.desc_en||s.desc||st.desc)}
function fmt(x,d=2){return x==null||isNaN(x)?'—':Number(x).toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d})}
function pct(x){return x==null||isNaN(x)?'—':(x>=0?'+':'')+x.toFixed(2)+'%'}
function cls(x){return x>=0?'up':'down'}
// ---- 迷你走勢線 sparkline（近30日收盤） ----
// 線色/填色依「當日漲跌」gainPct：正紅、負綠、0 或無資料中性灰，
// 與卡片當日漲跌紅綠字一致（2026-12-24 使用者要求；舊版依30日首尾，
// 當日漲但30日跌時綠線配紅字看起來矛盾）。下方「近30日 ±x%」標籤
// 文字仍依30日漲跌本身上色，兩者不同色屬正常（一個看當日、一個看30日）。
function sparkSVG(pts,w,h,gainPct){
  if(!pts||pts.length<2)return '';
  const mn=Math.min(...pts),mx=Math.max(...pts),rg=(mx-mn)||1;
  const col=(gainPct==null||isNaN(gainPct)||gainPct===0)?'#8a94a0'
    :(gainPct>0?'#d32f2f':'#1e8e3e');
  const xy=pts.map((p,i)=>[(i/(pts.length-1)*w).toFixed(1),(h-2-(p-mn)/rg*(h-4)).toFixed(1)]);
  const line=xy.map(p=>p.join(',')).join(' ');
  const area=`0,${h} ${line} ${w},${h}`;
  const chg=(pts[pts.length-1]/pts[0]-1)*100;
  return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true">`
    +`<polygon points="${area}" fill="${col}" opacity="0.12"/>`
    +`<polyline points="${line}" fill="none" stroke="${col}" stroke-width="1.6"/>`
    +`<circle cx="${xy[xy.length-1][0]}" cy="${xy[xy.length-1][1]}" r="2" fill="${col}"/></svg>`
    +`<span class="sparklab">${t('last30')} <span class="${cls(chg)}">${pct(chg)}</span></span>`;
}
// ---- 盤中分時序列（快照 series + 直連報價延伸）----
// 格式同快照契約：intraSeries[code]={d:'2026-12-24',p:[['09:35',123.45,123456],...]}
// 每點 [市場當地 HH:MM, 價格, 累計量或 null]，最多 100 點；快照約每5分鐘一點，非逐秒。
let intraSeries={};
let sparkView='auto';try{const v=localStorage.getItem('wl-sparkview');
  if(['auto','intra','d30'].includes(v))sparkView=v}catch(e){}
const flashMap={},lastLivePrice={},liveQuoteInfo={};
let liveDirectSupplement=false,liveDirectAt=0,liveSnapStaleWarn=false;
function marketNowHM(){
  const tz=D.market==='tw'?'Asia/Taipei':'America/New_York';
  const parts=new Intl.DateTimeFormat('en-US',{timeZone:tz,hour:'2-digit',
    minute:'2-digit',hour12:false}).formatToParts(new Date());
  const g=k=>(parts.find(x=>x.type===k)||{}).value;
  return String(+g('hour')%24).padStart(2,'0')+':'+g('minute');
}
function quoteHM(q){
  const m=q&&q.time?String(q.time).match(/(\d{1,2}):(\d{2})/):null;
  return m?String(+m[1]%24).padStart(2,'0')+':'+m[2]:marketNowHM();
}
function fixedSessionWin(){return D.market==='tw'?[540,810]:[570,960]}
function seriesPts(code){
  // 一律濾掉交易時段外的點（台股13:33、美股盤前02:21 等雜點曾污染
  // 走勢尾點與更新/收盤時間標示，2026-12-29）；TXF 日夜盤不濾。
  // 回補序列帶 s/e（含提早收盤）優先，否則市場固定時段。
  const sr=intraSeries[code];
  if(!sr||!Array.isArray(sr.p))return [];
  let pts=sr.p.filter(pt=>Array.isArray(pt)&&pt[1]>0&&/^\d{2}:\d{2}$/.test(pt[0]||''));
  if(code!=='TXF'){
    const win=(sr.s&&sr.e)?[hmMin(sr.s),hmMin(sr.e)]:fixedSessionWin();
    pts=pts.filter(pt=>hmMin(pt[0])>=win[0]&&hmMin(pt[0])<=win[1]);
  }
  return pts;
}
function storeSeries(series){
  // 快照 series 合併：新日期整批換；同日以時間合併，保留直連已延伸的較新點，
  // 避免舊快照把線圖截短。太舊被判 null 的快照也先存，收盤後顯示最後交易日走勢。
  if(!series||typeof series!=='object')return;
  for(const [code,sr] of Object.entries(series)){
    if(!sr||!sr.d||!Array.isArray(sr.p))continue;
    // 入庫先濾時段外雜點（舊快照的 13:33/02:21 不再進來污染尾點）
    const win=code==='TXF'?null:((sr.s&&sr.e)?[hmMin(sr.s),hmMin(sr.e)]
      :fixedSessionWin());
    const clean=pts=>pts.filter(pt=>Array.isArray(pt)
      &&/^\d{2}:\d{2}$/.test(pt[0]||'')&&pt[1]>0
      &&(!win||(hmMin(pt[0])>=win[0]&&hmMin(pt[0])<=win[1])));
    const inPts=clean(sr.p);
    const cur=intraSeries[code];
    if(!cur||sr.d>cur.d){intraSeries[code]={d:sr.d,s:sr.s,e:sr.e,p:inPts.slice(-100)};continue}
    if(sr.d<cur.d)continue;
    const byTime={};
    for(const pt of inPts)byTime[pt[0]]=pt;
    const inLast=inPts.length?inPts[inPts.length-1][0]:'';
    for(const pt of clean(cur.p))if(!byTime[pt[0]]||pt[0]>inLast)byTime[pt[0]]=pt;
    intraSeries[code]={d:sr.d,s:sr.s||cur.s,e:sr.e||cur.e,
      p:Object.values(byTime).sort((a,b)=>a[0]<b[0]?-1:1).slice(-100)};
  }
}
function appendIntra(code,q){
  // 直連/快照報價延伸線圖：同日同分鐘覆寫、換日重置、時間倒退的點不收；
  // 非 TXF 時段外時間（盤前/盤後）不收、不重置換日
  if(!q||!(q.price>0))return;
  const date=q.date||marketToday(),hm=quoteHM(q);
  if(code!=='TXF'){
    const cur=intraSeries[code];
    const win=(cur&&cur.d===date&&cur.s&&cur.e)?[hmMin(cur.s),hmMin(cur.e)]
      :fixedSessionWin();
    if(hmMin(hm)<win[0]||hmMin(hm)>win[1])return;
  }
  let sr=intraSeries[code];
  if(sr&&sr.d>date)return;
  if(!sr||sr.d<date){sr={d:date,p:[]};intraSeries[code]=sr}
  const vol=q.volume>0?q.volume:null;
  const last=sr.p[sr.p.length-1];
  if(last&&last[0]===hm)sr.p[sr.p.length-1]=[hm,q.price,vol!=null?vol:last[2]];
  else if(last&&hm<last[0])return;
  else sr.p.push([hm,q.price,vol]);
  if(sr.p.length>100)sr.p=sr.p.slice(-100);
}
function hmMin(hm){return (+hm.slice(0,2))*60+(+hm.slice(3,5))}
function minHM(m){return String(Math.floor(m/60)).padStart(2,'0')+':'
  +String(m%60).padStart(2,'0')}
// 交易時段窗（分鐘）：回補序列帶 s/e（含提早收盤）優先；台指期日夜盤
// 時段不一，用點本身範圍；其餘用市場固定時段。橫軸固定整個時段，
// 未走完留白，不把少數點拉滿整寬連成斜直線。
function sessionWindow(code){
  const sr=intraSeries[code];
  if(sr&&sr.s&&sr.e)return [hmMin(sr.s),hmMin(sr.e)];
  if(code==='TXF'){
    const pts=seriesPts(code);
    if(pts.length>1)return [hmMin(pts[0][0]),hmMin(pts[pts.length-1][0])];
    return null;
  }
  return fixedSessionWin();
}
function seriesClosed(code){
  // 該序列的交易日「時段是否已結束」：日期已過、或已過收盤時間
  // （含提早收盤 e）。注意這只看時鐘，不代表走勢完整——快照停更時
  // 最後一點可能停在 12:38，不能把 12:38 標成收盤時間；完整度
  // 另看 seriesComplete，標示用 lastPointLabel 分開講。
  const sr=intraSeries[code];if(!sr)return false;
  if(sr.d<marketToday())return true;
  if(sr.d>marketToday())return false;
  const win=sessionWindow(code);
  return !!(win&&hmMin(marketNowHM())>=win[1]);
}
function seriesComplete(code){
  // 走勢是否走到接近收盤：最後一點在收盤前 5 分鐘內（含提早收盤 e）。
  // TXF 日夜盤無固定收盤窗，視為完整、不標不完整。
  if(code==='TXF')return true;
  const win=sessionWindow(code),pts=seriesPts(code);
  if(!win||!pts.length)return false;
  return hmMin(pts[pts.length-1][0])>=win[1]-5;
}
function lastPointLabel(code){
  // 尾點時間的標籤：盤中=更新時間；已收盤且走勢完整=收盤時間；
  // 已收盤但走勢不完整（快照停更）=最後一點，不誤標收盤時間。
  if(!seriesClosed(code))return t('live_updated');
  return seriesComplete(code)?t('close_time'):t('last_point');
}
function sparkMode(code){
  // auto 定案（2026-12-25 使用者確認）：盤中看盤中走勢隨快照跳動；
  // 收盤後先停在當天盤中走勢標「已收盤」，看到當天收盤結果；
  // 每日重建完成（正式資料日期更新到該交易日）才切回近30日。
  // 手動切換隨時可用。重建未到時停在收盤結果，不退回舊收盤。
  if(sparkView!=='auto')return sparkView;
  const sr=intraSeries[code];
  if(sr&&D.data_date&&sr.d>D.data_date)return 'intra';
  if(marketOpenNow()&&!seriesClosed(code))return 'intra';
  return 'd30';
}
function setSparkView(v){
  if(!['auto','intra','d30'].includes(v))return;
  sparkView=v;try{localStorage.setItem('wl-sparkview',v)}catch(e){}
  updateSparkViewButtons();renderIndices();renderList();
  if(currentTheme&&document.getElementById('theme').style.display!=='none')
    showTheme(currentTheme,true);
}
function updateSparkViewButtons(){
  for(const v of ['auto','intra','d30']){
    const b=document.getElementById('sv-'+v);if(!b)continue;
    b.textContent=t(v==='auto'?'spark_auto':v==='intra'?'spark_intra':'spark_d30');
    b.className=sparkView===v?'on':'';
  }
}
function flashCls(code){
  const f=flashMap[code];
  return f&&Date.now()-f.at<900?' flash-'+f.dir:'';
}
function intraPrev(code,pts){
  const info=liveQuoteInfo[code];
  if(info&&info.prev>0)return info.prev;
  const pv=livePrevClose(code);
  return pv>0?pv:(pts&&pts.length?pts[0][1]:null);
}
function intraSegments(pts){
  // 相鄰點缺口 >20 分鐘就斷線，不跨缺口拉斜直線假裝走勢
  const segs=[];let cur=[];
  for(const pt of pts){
    if(cur.length&&hmMin(pt[0])-hmMin(cur[cur.length-1][0])>20){
      segs.push(cur);cur=[];
    }
    cur.push(pt);
  }
  if(cur.length)segs.push(cur);
  return segs;
}
function intraSVG(code,w,h,idxLabel){
  const sr=intraSeries[code];
  const win=sessionWindow(code);
  const pts=seriesPts(code); // 已濾時段外雜點
  if(!pts.length)return null;
  // 點數不足 5 點不畫線（2 點連線就是斜直線，看起來像走勢其實不是）：
  // 改畫點＋標最後一點時間；已收盤明說點數不足，不假裝完整走勢
  if(pts.length<5){
    const prev0=intraPrev(code,pts),last0=pts[pts.length-1];
    const col0=!prev0||last0[1]===prev0?'#8a94a0'
      :(last0[1]>prev0?'#d32f2f':'#1e8e3e');
    const prices0=pts.map(pt=>pt[1]);
    let mn0=Math.min(...prices0),mx0=Math.max(...prices0);
    if(prev0){mn0=Math.min(mn0,prev0);mx0=Math.max(mx0,prev0)}
    const pad0=(mx0-mn0)*0.15||mx0*0.001||1;mn0-=pad0;mx0+=pad0;
    const t00=win?win[0]:hmMin(pts[0][0]);
    const t10=win?win[1]:Math.max(t00+1,hmMin(last0[0]));
    const X0=pt=>(hmMin(pt[0])-t00)/Math.max(1,t10-t00)*w;
    const Y0=p=>h-3-(p-mn0)/(mx0-mn0)*(h-6);
    const dots=pts.map(pt=>`<circle cx="${X0(pt).toFixed(1)}" cy="${Y0(pt[1]).toFixed(1)}" r="2.2" fill="${col0}"/>`).join('');
    const lab=seriesClosed(code)
      ?t('intra_sparse_closed')+' '+sr.d.slice(5)
      :t('intra_accumulating');
    return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true">`
      +(prev0?`<line x1="0" y1="${Y0(prev0).toFixed(1)}" x2="${w}" y2="${Y0(prev0).toFixed(1)}" stroke="#8a94a0" stroke-width="1" stroke-dasharray="4,3"/>`:'')
      +dots+'</svg>'
      +`<span class="sparklab">${lab}｜${t('last_point')} ${last0[0]}</span>`;
  }
  const prev=intraPrev(code,pts);
  const prices=pts.map(pt=>pt[1]);
  let mn=Math.min(...prices),mx=Math.max(...prices);
  if(prev){mn=Math.min(mn,prev);mx=Math.max(mx,prev)}
  const pad=(mx-mn)*0.08||mx*0.001||1;mn-=pad;mx+=pad;
  const lastP=prices[prices.length-1];
  const col=!prev||lastP===prev?'#8a94a0':(lastP>prev?'#d32f2f':'#1e8e3e');
  const axisH=w>=150?10:0,plotH=h-axisH;
  const t0=win?win[0]:hmMin(pts[0][0]),t1=win?win[1]:hmMin(pts[pts.length-1][0]);
  const X=pt=>((hmMin(pt[0])-t0)/Math.max(1,t1-t0)*w).toFixed(1);
  const Y=p=>(plotH-2-(p-mn)/(mx-mn)*(plotH-4)).toFixed(1);
  const segs=intraSegments(pts);
  let shapes='';
  for(const seg of segs){
    if(seg.length<2){
      shapes+=`<circle cx="${X(seg[0])}" cy="${Y(seg[0][1])}" r="1.8" fill="${col}"/>`;
      continue;
    }
    const line=seg.map(pt=>X(pt)+','+Y(pt[1])).join(' ');
    shapes+=`<polygon points="${X(seg[0])},${plotH} ${line} ${X(seg[seg.length-1])},${plotH}" fill="${col}" opacity="0.12"/>`
      +`<polyline points="${line}" fill="none" stroke="${col}" stroke-width="1.6"/>`;
  }
  const lastPt=pts[pts.length-1],lastT=lastPt[0];
  const pctVs=prev?(lastP/prev-1)*100:null;
  const closed=seriesClosed(code);
  // 已收盤但最後一點沒走到收盤（快照停更）：標走勢不完整＋最後一點
  // 時間，不能只寫「已收盤 12-29 12:38」讓人以為 12:38 是收盤
  const dateLab=closed
    ?(seriesComplete(code)?t('intra_closed')+' '+sr.d.slice(5)
      :t('close_incomplete')+' '+sr.d.slice(5)+'｜'+t('last_point'))
    :(sr.d===marketToday()?(idxLabel?t('intra_today'):t('heat_today'))
      :sr.d.slice(5));
  const pulse=!closed&&marketOpenNow()&&sr.d===marketToday()
    ?`<circle cx="${X(lastPt)}" cy="${Y(lastP)}" r="3" fill="none" stroke="${col}">`
      +`<animate attributeName="r" values="3;8;3" dur="1.6s" repeatCount="indefinite"/>`
      +`<animate attributeName="opacity" values="0.8;0;0.8" dur="1.6s" repeatCount="indefinite"/></circle>`:'';
  const axis=axisH&&win
    ?`<text x="0" y="${h-1}" font-size="8" fill="#8a94a0">${minHM(win[0])}</text>`
      +`<text x="${w/2}" y="${h-1}" font-size="8" fill="#8a94a0" text-anchor="middle">${minHM(Math.round((win[0]+win[1])/2))}</text>`
      +`<text x="${w}" y="${h-1}" font-size="8" fill="#8a94a0" text-anchor="end">${minHM(win[1])}</text>`:'';
  return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true">`
    +(prev?`<line x1="0" y1="${Y(prev)}" x2="${w}" y2="${Y(prev)}" stroke="#8a94a0" stroke-width="1" stroke-dasharray="4,3"/>`:'')
    +shapes+pulse
    +`<circle cx="${X(lastPt)}" cy="${Y(lastP)}" r="2.4" fill="${col}"/>`
    +axis+'</svg>'
    +`<span class="sparklab">${dateLab} ${lastT}`
    +(pctVs!=null?` <span class="${cls(pctVs)}">${pct(pctVs)}</span>`:'')+'</span>';
}
function cardSpark(code){
  const s=D.stocks[code];
  if(sparkMode(code)==='intra'){
    const svg=intraSVG(code,96,28);
    if(svg)return `<div class="spark">${svg}</div>`;
    // 無分時點：先顯示30日圖；已收盤標點數不足、盤中標累積中
    const base=s&&s.spark?sparkSVG(s.spark,96,28,s.gain_pct):'';
    const lab=seriesClosed(code)?t('intra_sparse_closed')
      :t('intra_accumulating');
    return `<div class="spark">${base}<span class="sparklab">${lab}</span></div>`;
  }
  return s&&s.spark?`<div class="spark">${sparkSVG(s.spark,96,28,s.gain_pct)}</div>`:'';
}
// 台股外資買賣超小標（證交所/櫃買官方，張）；美股無此資料不顯示
function foreignTag(code){
  const f=(D.stocks[code]||{}).foreign;if(!f||f.net_lots==null)return '';
  const lots=Math.abs(f.net_lots).toLocaleString('en-US');
  const kind=f.net_lots>0?'buy':f.net_lots<0?'sell':'flat';
  const label=f.net_lots>0?t('foreign_buy'):f.net_lots<0?t('foreign_sell'):t('foreign_flat');
  const streak=f.streak>=2?'｜'+t('foreign_streak').replace('{n}',f.streak):'';
  const net5=f.net5_lots!=null?'｜'+t('foreign_5d')+' '+(f.net5_lots>=0?'+':'')+f.net5_lots.toLocaleString('en-US')+' '+t('foreign_lots'):'';
  return `<span class="ftag ${kind}" title="${t('foreign_asof')} ${f.date}">${label} ${lots} ${t('foreign_lots')}${streak}${net5}</span>`;
}
function cardHTML(s,kind){
  // 清單卡片精簡：只留關鍵數字與標籤；公司介紹與完整指標點進詳情再看
  const dual=s.dual?`<span class="badge">${t('dual_badge')}</span>`:'';
  let body='';
  if(kind==='rev'&&!s.qualifies&&!s.held_back){
    // 分數最高未列入：已被防追高/觸發檢查擋下，不是右下角正式清單。
    // 不顯示參考進場/止損，避免高檔股看起來像可進場（2026-12-24 6416 誤會）。
    body=`<div class="grid">
      <div>${t('close')}<b class="${flashCls(s.code).trim()}">${fmt(s.close)}</b></div><div>${t('score')}<b>${s.score.toFixed(0)}</b></div>
      <div>${t('status')}<b>${t('excluded_not_formal')}</b></div></div>`
      +(s.exclusion?`<div class="warn">${t('not_included')}：${trDyn(s.exclusion)}</div>`:'');
  }else if(kind==='rev'){
    body=`<div class="grid">
      <div>${t('close')}<b class="${flashCls(s.code).trim()}">${fmt(s.close)}</b></div><div>${t('score')}<b>${s.score.toFixed(0)}</b></div>
      <div>${t('ref_entry')}<b>${fmt(s.entry)}</b></div><div>${t('stop')}<b>${fmt(s.stop)}</b></div>
      <div>${t('status')}<b>${trDyn(s.status)}</b></div></div>`
      +(s.exclusion?`<div class="muted">${t('not_included')}：${trDyn(s.exclusion)}</div>`:'');
  }else if(kind==='revpaper'){
    body=`<div class="grid">
      <div>${t('signal_date')}<b>${s.signal_date}</b></div><div>${t('score')}<b>${s.score.toFixed(0)}</b></div>
      <div>${s.entry_price?t('paper_entry'):t('ref_entry_short')}<b>${fmt(s.entry_price||s.entry_ref)}</b></div>
      <div>${t('take_profit')}<b>${fmt(s.target)}</b></div>
      <div>${t('stop_loss')}<b>${fmt(s.stop)}</b></div>
      <div>${t('status')}<b>${trDyn(s.status_zh)}</b></div></div>`;
  }else if(kind==='cand'||kind==='candpaper'){
    // 放棄門檻＝進場前判斷（隔日開盤高於此價不進場）；止盈/止損＝進場後出場價，分開列
    body=`<div class="grid">
      <div>${t('signal_close')}<b>${fmt(s.close)}</b></div><div>${t('indicator_score')}<b>${s.indicator_score}</b></div>
      <div>${t('abandon')}<b>${fmt(s.abandon)}</b></div>
      <div>${t('take_profit')}<b>${fmt(s.tp)}</b></div>
      <div>${t('stop_loss')}<b>${fmt(s.sl)}</b></div>
      <div>${t('status')}<b>${trDyn(s.status_zh)}</b></div></div>`;
  }else{
    body=`<div class="grid"><div>${t('close')}<b class="${flashCls(s.code).trim()}">${fmt(s.close)}</b></div>
      <div>${t('gain')}<b class="${cls(s.gain_pct)}">${pct(s.gain_pct)}</b></div>
      <div>${t('trend_score')}<b>${s.trend_score}</b></div></div>`;
  }
  // 近30日紙上紀錄：標題已寫分級與策略，每卡不再重複「A級｜跳空>5%收黑｜歷史勝率…」；
  // B級有兩種來源，只留來源子類（不重複B級與勝率）以便區分。
  let grade='';
  if(s.grade&&kind==='candpaper'){
    if(s.grade==='B')grade=`<span class="tag">${trDyn((s.source_zh||'').split('｜').slice(1).join('｜'))}</span>`;
  }else if(s.grade){
    grade=`<span class="tag">${trDyn(s.source_zh)}｜${trDyn(s.hist_win)}</span>`;
  }
  return `<div class="card${s.dual?' dual':''}" id="card-${s.code}" onclick="openStock('${s.code}')">
    <div class="cardhead"><div><b>${s.code} ${s.name}</b>${dual}<br><span class="tag">${indOf(s)}</span>${grade}${foreignTag(s.code)}</div>${cardSpark(s.code)}</div>${body}</div>`;
}
function cardWall(items,kind,empty){
  return items.length?'<div class="cards">'+items.map(s=>cardHTML(s,kind)).join('')+'</div>'
    :'<p class="muted">'+empty+'</p>';
}
// 近30日紙上紀錄預設摺疊：點開才渲染卡片（首屏更快、版面更短）；展開狀態記住，搜尋時自動展開
const paperOpen={},paperData={};
function paperFold(key,title,noteHTML,items,kind,empty){
  paperData[key]={items,kind,empty};
  const q=(document.getElementById('q').value||'').trim();
  const open=paperOpen[key]||!!q;
  return `<details class="paperfold" data-paper="${key}"${open?' open':''} ontoggle="paperToggle(this)">`
    +`<summary>${title}（${items.length} ${t('paper_records_unit')}）<span class="muted"> ${t('paper_expand')}</span></summary>`
    +`<div class="paperbody">${noteHTML}<div class="papercontent">${open?cardWall(items,kind,empty):''}</div></div></details>`;
}
function paperToggle(el){
  const key=el.dataset.paper;paperOpen[key]=el.open;
  if(el.open){const d=paperData[key],box=el.querySelector('.papercontent');
    if(d&&box&&!box.innerHTML)box.innerHTML=cardWall(d.items,d.kind,d.empty)}
}
function renderList(){
  const q=(document.getElementById('q').value||'').toLowerCase();
  const ind=document.getElementById('ind').value;
  const themeOf={};(D.rotation||[]).forEach(r=>(r.members||[]).forEach(c=>themeOf[c]=r.industry));
  const match=s=>{const st=D.stocks[s.code]||{};return (!q||(s.code+' '+s.name+' '+s.industry+' '+(s.industry_en||st.industry_en||'')+' '+(st.desc||'')+' '+(st.desc_en||'')).toLowerCase().includes(q))&&(!ind||themeOf[s.code]===ind||(D.stocks[s.code]||{}).theme===ind||s.industry.includes(ind))};
  const rev=D.reversal.filter(match), cand=D.candidates.filter(match);
  const candB=(D.candidates_b||[]).filter(match);
  const formal=D.reversal.filter(s=>s.status==='符合條件').length;
  const shelved=D.reversal.filter(s=>s.held_back).length;
  const u=t('unit_stock');
  const stats=`<p class="statsline"><b>${t('stats_a')} ${D.candidates.length} ${u}｜${t('stats_b')} ${(D.candidates_b||[]).length} ${u}｜${t('stats_rev')} ${formal} ${u}｜${t('stats_shelved')} ${shelved} ${u}</b></p>`;
  document.getElementById('stats').innerHTML=stats;
  const formalList=rev.filter(s=>s.status==='符合條件');
  const shelvedList=rev.filter(s=>s.held_back);
  const topList=D.top_scores.filter(s=>!s.qualifies).filter(match);
  const revHTML=`<h3>${t('formal_h')}（${formalList.length} ${u}）${t('formal_suffix')}</h3>`
    +`<p class="muted">${t('formal_note')}</p>`
    +cardWall(formalList,'rev',t('empty_formal'))
    +`<h3>${t('shelved_h')}（${shelvedList.length} ${u}）${t('shelved_suffix')}</h3>`
    +`<p class="muted">${t('shelved_note')}</p>`
    +cardWall(shelvedList,'rev',t('empty_shelved'))
    +`<h3>${t('top_h')}（${topList.length} ${u}）</h3>`
    +`<p class="muted">${t('top_note')}</p>`
    +cardWall(topList,'rev',t('empty_none'))
    +paperFold('rev',t('rev_paper_h'),
      `<p class="muted">${t('rev_paper_note')}${LANG==='zh-Hant'?(D.reversal_paper_note||''):''} ${t('paper_retention_note')}</p>`,
      (D.recent_rev||[]).filter(match),'revpaper',t('empty_rev_paper'));
  document.getElementById('rev').innerHTML=revHTML;
  document.getElementById('cand').innerHTML=
    cardWall(cand,'cand',t('empty_a'))
    +paperFold('a',t('paper_a_h'),`<p class="muted">${t('paper_retention_note')}</p>`,
      (D.recent||[]).filter(match),'candpaper',t('empty_paper_a'));
  const bEl=document.getElementById('candb');
  if(bEl)bEl.innerHTML=cardWall(candB,'cand',t('empty_b'))
    +paperFold('b',t('paper_b_h'),`<p class="muted">${t('paper_retention_note')}</p>`,
      (D.recent_b||[]).filter(match),'candpaper',t('empty_paper_b'));
  // 趨勢股在產業篩選上方：只受搜尋框影響，不受產業下拉影響（下拉只篩下方清單）
  const matchTrend=s=>!q||(s.code+' '+s.name+' '+s.industry+' '+(s.industry_en||'')).toLowerCase().includes(q);
  if(D.trend16.length)document.getElementById('trend').innerHTML=cardWall(D.trend16.filter(matchTrend),'trend',t('empty_trend'));
  // 搜尋時只顯示搜尋結果區（池內＋池外），下方大盤/趨勢/A/B/右下角
  // 整段隱藏，避免篩選後留半張卡或孤兒數字列；清除搜尋即還原。
  document.body.classList.toggle('searching',!!q.trim());
  const inHits=q.trim()?searchPoolIn(q):[];
  const outHits=q.trim()?searchPoolOut(q):[];
  const hint=document.getElementById('qhint');
  if(hint)hint.textContent=q.trim()?('「'+q.trim()+'」· '+t('pool_in_tag')+' '+inHits.length+' '+u
    +(allRows().length?' · '+t('pool_out_tag')+' '+outHits.length+' '+u:'')):'';
  renderSearchResults(q,inHits,outHits);
}
// ---- 全部上市股票搜尋（台股2026-12-31、美股2027-01-01使用者要求）----
// D.all_tw/D.all_us 為每日重建嵌入的全市場普通股與ETF清單（權證/
// 特別股等已排除，見 watchlist/all_tw.py、all_us.py）。池內股票維持
// 完整詳情；池外結果列在搜尋框下方，點選即時抓報價與K線歷史
// （台股TradingView/CNBC+證交所/東方財富；美股CNBC即時、TradingView
// 備援，K線CNBC harmony日線）。池外無訊號/產業/籌碼，詳情明標
// 延遲與來源，抓不到誠實顯示、不編造。
function allList(){return (D.market==='tw'?D.all_tw:D.all_us)||null}
function allRows(){const a=allList();return (a&&a.rows)||[]}
function mktTag(mkt){
  if(D.market==='tw')return t(mkt==='O'?'otc_tag':'listed_tag');
  return {Q:'Nasdaq',N:'NYSE',A:'NYSE American',P:'NYSE Arca',
    Z:'Cboe BZX',V:'IEX',F:'TXSE',M:'MEMX'}[mkt]||mkt;
}
function poolOutNote(){return t(D.market==='tw'?'pool_out_note':'pool_out_note_us')}
// 池內搜尋（台美一致）：120池全部股票，含趨勢股與今天無訊號者。
// 舊版只篩 A/B/右下角卡片，2330/2454 這類趨勢股兩邊都找不到
// （2027-01-01 使用者截圖實證），故搜尋結果區獨立列池內符合檔。
function poolInStocks(){
  return Object.values(D.stocks).filter(s=>s&&!s.pool_out&&s.industry!=='指數');
}
function stockSearchTags(code){
  const tags=[];
  if((D.trend16||[]).some(s=>s.code===code))tags.push(t('nav_trend'));
  if((D.candidates||[]).some(s=>s.code===code))tags.push(t('stats_a'));
  if((D.candidates_b||[]).some(s=>s.code===code))tags.push(t('stats_b'));
  const rev=(D.reversal||[]).find(s=>s.code===code);
  if(rev&&rev.status==='符合條件')tags.push(t('stats_rev'));
  else if(rev&&rev.held_back)tags.push(t('stats_shelved'));
  if([...(D.recent||[]),...(D.recent_b||[]),...(D.recent_rev||[])]
      .some(s=>s.code===code))tags.push(t('tag_paper'));
  return tags;
}
function searchRank(code,name,extra,qq){
  const cl=String(code).toLowerCase(),nl=String(name||'').toLowerCase();
  if(cl===qq)return 0;
  if(cl.startsWith(qq))return 1;
  if(nl.startsWith(qq))return 2;
  if(nl.includes(qq))return 3;
  if(extra&&extra.toLowerCase().includes(qq))return 4;
  return null;
}
function searchPoolIn(q){
  const qq=q.trim().toLowerCase();if(!qq)return[];
  const hits=[];
  for(const s of poolInStocks()){
    const rank=searchRank(s.code,s.name,
      (s.industry||'')+' '+(s.industry_en||'')+' '+(s.desc||'')+' '+(s.desc_en||''),qq);
    if(rank!=null)hits.push({s,rank});
  }
  hits.sort((a,b)=>a.rank-b.rank||(a.s.code<b.s.code?-1:1));
  return hits;
}
function searchPoolOut(q){
  const rows=allRows();
  const qq=q.trim().toLowerCase();if(!rows.length||!qq)return[];
  const hits=[];
  for(const r of rows){
    const code=r[0],name=r[1];
    if(D.stocks[code]&&!D.stocks[code].pool_out)continue; // 池內列在上方區，不重複
    const rank=searchRank(code,name,'',qq);
    if(rank!=null&&rank<4)hits.push({r,rank});
  }
  hits.sort((a,b)=>a.rank-b.rank||(a.r[0]<b.r[0]?-1:1));
  return hits;
}
function renderSearchResults(q,inHits,outHits){
  const el=document.getElementById('searchResults');if(!el)return;
  if(!q.trim()){el.innerHTML='';return}
  const u=t('unit_stock');
  if(!inHits.length&&!outHits.length){
    el.innerHTML=`<p class="warn">${t('search_none')}</p>`;return;
  }
  let html='';
  if(inHits.length){
    const show=inHits.slice(0,30);
    html+=`<h3>${t('pool_in_h')}（${inHits.length} ${u}）</h3>`
      +show.map(({s})=>`<button class="porow" id="srow-${esc(s.code)}" onclick="openStock('${esc(s.code)}')">`
        +`<b>${esc(s.code)} ${esc(s.name)}</b>`
        +`<span class="tag">${t('pool_in_tag')}</span>`
        +`<span class="tag">${esc(indOf(s))}</span>`
        +stockSearchTags(s.code).map(x=>`<span class="tag">${esc(x)}</span>`).join('')
        +`<span class="grow"></span>`
        +`<span class="muted">${fmt(s.close)} <span class="${cls(s.gain_pct)}">${pct(s.gain_pct)}</span></span>`
        +`</button>`).join('')
      +(inHits.length>show.length?`<p class="muted">${inHits.length-show.length}…</p>`:'');
  }
  if(outHits.length){
    const show=outHits.slice(0,30);
    html+=`<h3>${t('pool_out_h')}（${outHits.length} ${u}）</h3>`
      +show.map(({r})=>`<button class="porow" id="srow-${esc(r[0])}" onclick="openPoolOut('${esc(r[0])}')">`
        +`<b>${esc(r[0])} ${esc(r[1])}</b>`
        +`<span class="tag">${t('pool_out_tag')}</span>`
        +`<span class="tag">${esc(mktTag(r[2]))}</span>`
        +(r[3]?`<span class="tag">${t('etf_tag')}</span>`:'')
        +`</button>`).join('')
      +(outHits.length>show.length?`<p class="muted">${outHits.length-show.length}…</p>`:'')
      +(allList()&&allList().date?`<p class="muted">${t('list_asof')} ${esc(allList().date)}</p>`:'');
  }
  el.innerHTML=html;
}
function poolOutRow(code){return allRows().find(r=>r[0]===code)||null}
async function fetchPoolOutQuote(code,mkt){
  if(D.market!=='tw'){
    // 美股池外：CNBC restQuote 即時為主（代號原格式，BRK.B 亦可，
    // 與池內直連同一來源）；失敗備援 TradingView scanner（可能延遲）。
    try{
      const raw=await fetchLiveCNBC([code]);
      const q=raw[code];
      if(q&&q.price>0)return {...q,source:'CNBC'};
    }catch(e){/* 落到備援 */}
    try{
      const raw=await fetchLiveTV([code]);
      const q=raw[code];
      if(q&&q.price>0)return {...q,source:'TradingView'};
    }catch(e){/* 無報價 */}
    return null;
  }
  // TradingView scanner 單檔（CORS反射origin、text/plain免preflight；
  // 上市延遲約15分、上櫃約即時）。失敗且上市時備援CNBC（延遲約20分）。
  const ticker=(mkt==='O'?'TPEX:':'TWSE:')+code;
  try{
    const ctl=new AbortController();const to=setTimeout(()=>ctl.abort(),12000);
    let j;
    try{
      const r=await fetch('https://scanner.tradingview.com/global/scan',
        {method:'POST',headers:{'Content-Type':'text/plain'},
         body:JSON.stringify({symbols:{tickers:[ticker],query:{types:[]}},
           columns:['name','close','open','high','low','volume','change','update_time']}),
         signal:ctl.signal,cache:'no-store'});
      if(!r.ok)throw new Error('HTTP '+r.status);
      j=await r.json();
    }finally{clearTimeout(to)}
    const d=((j.data||[])[0]||{}).d;
    if(d&&d[1]>0){
      let date=null,time=null;
      if(d[7]){const parts=new Intl.DateTimeFormat('en-US',{timeZone:'Asia/Taipei',
          year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',
          minute:'2-digit',hour12:false}).formatToParts(new Date(d[7]*1000));
        const g=k=>(parts.find(x=>x.type===k)||{}).value;
        date=g('year')+'-'+g('month')+'-'+g('day');
        time=String(+g('hour')%24).padStart(2,'0')+':'+g('minute')}
      return {price:d[1],prev:(d[6]!=null&&d[6]>-100)?d[1]/(1+d[6]/100):null,
        open:d[2]>0?d[2]:null,high:d[3]>0?d[3]:null,low:d[4]>0?d[4]:null,
        volume:d[5]>0?d[5]:null,date,time,source:'TradingView'};
    }
  }catch(e){/* 落到備援 */}
  if(mkt!=='O'){
    const raw=await fetchLiveCNBC([code+'-TW']);
    const q=raw[code+'-TW'];
    if(q&&q.price>0)return {...q,source:'CNBC'};
  }
  return null;
}
async function fetchPoolOutHistory(code,mkt){
  // 回傳 {rows:[[date,o,h,l,c,vol],...],source} 或 null。
  const clean=rows=>{
    const byDate={};
    for(const r of rows)if(r[0]&&r[4]>0)byDate[r[0]]=r;
    const out=Object.values(byDate).sort((a,b)=>a[0]<b[0]?-1:1);
    return out.length>=5?out.slice(-260):null;
  };
  if(D.market!=='tw'){
    // 美股池外：CNBC harmony 1Y 日線（還原價、CORS *，與台股上市
    // 同一端點；代號原格式 BRK.B）。抓不到誠實無K線，不編造。
    try{
      const ctl=new AbortController();const to=setTimeout(()=>ctl.abort(),15000);
      let j;
      try{
        const r=await fetch('https://ts-api.cnbc.com/harmony/app/charts/1Y.json?symbol='
          +encodeURIComponent(code),{signal:ctl.signal,cache:'no-store'});
        if(!r.ok)throw new Error('HTTP '+r.status);
        j=await r.json();
      }finally{clearTimeout(to)}
      const bars=((j||{}).barData||{}).priceBars||[];
      const rows=bars.map(b=>{
        const ms=+b.tradeTimeinMills;
        const date=ms?marketDateHM(ms).date:null;
        return [date,parseFloat(b.open),parseFloat(b.high),parseFloat(b.low),
          parseFloat(b.close),parseFloat(b.volume)||0];
      }).filter(r=>r[0]&&r[0]<=marketToday());
      const out=clean(rows);
      if(out)return {rows:out,source:'CNBC'};
    }catch(e){/* 無K線 */}
    return null;
  }
  if(mkt!=='O'){
    // 上市主來源 CNBC harmony 1Y 日線（還原價、CORS *，2026-12-31實測
    // 2002-TW/0050-TW可；上櫃代號回ERROR故上櫃不走這條）
    try{
      const ctl=new AbortController();const to=setTimeout(()=>ctl.abort(),15000);
      let j;
      try{
        const r=await fetch('https://ts-api.cnbc.com/harmony/app/charts/1Y.json?symbol='
          +encodeURIComponent(code+'-TW'),{signal:ctl.signal,cache:'no-store'});
        if(!r.ok)throw new Error('HTTP '+r.status);
        j=await r.json();
      }finally{clearTimeout(to)}
      const bars=((j||{}).barData||{}).priceBars||[];
      const rows=bars.map(b=>{
        const ms=+b.tradeTimeinMills;
        const date=ms?marketDateHM(ms).date:null;
        return [date,parseFloat(b.open),parseFloat(b.high),parseFloat(b.low),
          parseFloat(b.close),parseFloat(b.volume)||0];
      }).filter(r=>r[0]&&r[0]<=marketToday());
      const out=clean(rows);
      if(out)return {rows:out,source:'CNBC'};
    }catch(e){/* 落到證交所備援 */}
    // 備援：證交所 STOCK_DAY 月資料（ACAO *、未還原價，2026-12-31實測），
    // 近13個月平行抓，缺月跳過
    try{
      const months=[];const now=new Date();
      for(let i=12;i>=0;i--){
        const d=new Date(now.getFullYear(),now.getMonth()-i,1);
        months.push(d.getFullYear()+String(d.getMonth()+1).padStart(2,'0')+'01');
      }
      const parts=await Promise.all(months.map(async ym=>{
        try{
          const r=await fetch('https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY?date='
            +ym+'&stockNo='+encodeURIComponent(code)+'&response=json',{cache:'no-store'});
          if(!r.ok)return [];
          const j=await r.json();
          return (j.data||[]).map(row=>{
            const dm=String(row[0]).match(/(\d+)\/(\d+)\/(\d+)/);
            if(!dm)return null;
            const date=(+dm[1]+1911)+'-'+dm[2]+'-'+dm[3];
            const num=v=>parseFloat(String(v).replace(/,/g,''));
            return [date,num(row[3]),num(row[4]),num(row[5]),num(row[6]),num(row[1])||0];
          }).filter(Boolean);
        }catch(e){return []}
      }));
      const out=clean(parts.flat());
      if(out)return {rows:out,source:'TWSE'};
    }catch(e){/* 無K線 */}
    return null;
  }
  // 上櫃：東方財富日K（secid 178.代號、fqt=1還原價、ACAO反射origin，
  // 2026-12-31實測8069可；ut為其網頁公開token、可能輪替，失敗誠實無K線）
  try{
    const beg=new Date(Date.now()-730*86400000);
    const begS=beg.getFullYear()+String(beg.getMonth()+1).padStart(2,'0')
      +String(beg.getDate()).padStart(2,'0');
    const ctl=new AbortController();const to=setTimeout(()=>ctl.abort(),15000);
    let j;
    try{
      const r=await fetch('https://push2his.eastmoney.com/api/qt/stock/kline/get?secid=178.'
        +encodeURIComponent(code)
        +'&ut=fa5fd1943c7b386f172d6893dbfba10b&fields1=f1,f2,f3,f4,f5,f6'
        +'&fields2=f51,f52,f53,f54,f55,f56&klt=101&fqt=1&beg='+begS+'&end=20500101',
        {signal:ctl.signal,cache:'no-store'});
      if(!r.ok)throw new Error('HTTP '+r.status);
      j=await r.json();
    }finally{clearTimeout(to)}
    const lines=((j||{}).data||{}).klines||[];
    const rows=lines.map(line=>{
      const f=String(line).split(',');
      return [f[0],parseFloat(f[1]),parseFloat(f[3]),parseFloat(f[4]),
        parseFloat(f[2]),parseFloat(f[5])||0];
    });
    const out=clean(rows);
    if(out)return {rows:out,source:'Eastmoney'};
  }catch(e){/* 無K線 */}
  return null;
}
function buildPoolOutStock(row,quote,hist){
  // 合成與池內相同格式的 stock 物件，重用既有K線繪圖/縮放/均線；
  // 指標公式與 watchlist/indicators.py 一致（SMA/EMA9/KD(9,3,3)）。
  const [code,name,mkt,etf]=row;
  const bars=hist?hist.rows:[];
  const closes=bars.map(r=>r[4]);
  const sma=(vals,n)=>vals.map((_,i)=>i<n-1?null
    :vals.slice(i-n+1,i+1).reduce((a,b)=>a+b,0)/n);
  const ma5=sma(closes,5),ma10=sma(closes,10),ma20=sma(closes,20),ma60=sma(closes,60);
  let emaCur=null;const ema9=closes.map(v=>{emaCur=emaCur==null?v:0.2*v+0.8*emaCur;return emaCur});
  let kk=50,dd=50;const kd=bars.map((r,i)=>{
    if(i>0){const seg=bars.slice(Math.max(0,i-8),i+1);
      const hi=Math.max(...seg.map(x=>x[2])),lo=Math.min(...seg.map(x=>x[3]));
      const rsv=hi===lo?50:(r[4]-lo)/(hi-lo)*100;
      kk=kk*2/3+rsv/3;dd=dd*2/3+kk/3}
    return [Math.round(kk*10)/10,Math.round(dd*10)/10]});
  const r2=v=>v==null||isNaN(v)?null:Math.round(v*100)/100;
  const ohlc=bars.map((r,i)=>[r[0],r2(r[1]),r2(r[2]),r2(r[3]),r2(r[4]),
    Math.round(r[5]||0),r2(ema9[i]),r2(ma5[i]),r2(ma10[i]),r2(ma20[i]),
    r2(ma60[i]),kd[i][0],kd[i][1]]);
  const last=bars[bars.length-1],prevBar=bars[bars.length-2];
  // RSI14（Wilder，與 indicators.py 一致）
  let rsi14=null,up=null,dn=null;
  for(let i=1;i<closes.length;i++){
    const delta=closes[i]-closes[i-1];
    const u=Math.max(delta,0),d=Math.max(-delta,0);
    if(up==null){up=u;dn=d}else{up=up+(u-up)/14;dn=dn+(d-dn)/14}
    if(i>=14)rsi14=dn===0?100:100-100/(1+up/dn);
  }
  const close=quote&&quote.price>0?quote.price:(last?last[4]:null);
  const prev=quote&&quote.prev>0?quote.prev:(prevBar?prevBar[4]:null);
  return {code,name,pool_out:true,pool_mkt:mkt,pool_etf:!!etf,
    industry:mktTag(mkt)+(etf?'｜ETF':''),
    industry_en:(D.market==='tw'?(mkt==='O'?'OTC':'Listed'):mktTag(mkt))
      +(etf?' | ETF':''),
    desc:'',desc_en:'',
    yahoo:D.market==='tw'?code+(mkt==='O'?'.TWO':'.TW'):code.replace('.','-'),
    spark:closes.slice(-30),offset:0,ohlc,
    last_date:(quote&&quote.date)||(last?last[0]:null),
    close:close!=null?r2(close):null,
    gain_pct:(close&&prev)?Math.round((close/prev-1)*10000)/100:null,
    ema9:ema9.length?r2(ema9[ema9.length-1]):null,
    rsi14:rsi14!=null?Math.round(rsi14*10)/10:null,
    k:kd.length?kd[kd.length-1][0]:null,d:kd.length?kd[kd.length-1][1]:null,
    foreign:null,chips:null,
    aux:{support:null,resistance:null,supply:null,trend_up:null,
      trend_down:null,fib:null,structure:''},
    quote:quote||null,k_source:hist?hist.source:null};
}
function poolOutShell(row,inner){
  document.getElementById('list').style.display='none';
  document.getElementById('theme').style.display='none';
  const el=document.getElementById('detail');el.style.display='block';
  window.scrollTo(0,0);
  el.innerHTML=`<button onclick="back()">${t('back_list')}</button>`
    +`<h2>${esc(row[0])} ${esc(row[1])}</h2>`
    +`<span class="tag">${esc(mktTag(row[2]))}</span>`
    +(row[3]?`<span class="tag">${t('etf_tag')}</span>`:'')
    +`<div class="warn">${poolOutNote()}</div>`+inner;
}
async function openPoolOut(code){
  const row=poolOutRow(code);if(!row)return;
  detailFrom='list';
  sessionStorage.setItem('scrollY',window.scrollY);
  sessionStorage.setItem('lastCode',code);
  location.hash='stock='+encodeURIComponent(code);
  currentCode=code;
  const cached=D.stocks[code];
  if(cached&&cached.pool_out&&cached.ohlc&&cached.ohlc.length){
    showDetail(code);return;
  }
  poolOutShell(row,`<p class="muted">${t('pool_out_loading')}</p>`);
  let quote=null,hist=null;
  try{
    [quote,hist]=await Promise.all([
      fetchPoolOutQuote(code,row[2]).catch(()=>null),
      fetchPoolOutHistory(code,row[2]).catch(()=>null)]);
  }catch(e){/* 下方誠實顯示 */}
  if(currentCode!==code)return; // 使用者已離開，不覆寫畫面
  if(!quote&&!hist){
    poolOutShell(row,`<p class="warn">${t('pool_out_fail')}</p>`);
    return;
  }
  const st=buildPoolOutStock(row,quote,hist);
  D.stocks[code]=st;
  if(quote&&quote.price>0){
    liveQuoteInfo[code]={price:quote.price,prev:quote.prev,
      open:quote.open,high:quote.high,low:quote.low,
      time:quote.time,date:quote.date};
    appendIntra(code,quote);
  }
  showDetail(code);
}
// ---- 今日題材輪動 treemap 熱力圖（取代熱力色塊＋長條圖，只留一張圖） ----
// 依合併後大題材分區、每檔一格；格子大小依今日成交額（無市值資料以成交額代替，
// 平方根縮放避免單檔占滿）；紅漲綠跌、顏色深淺依漲跌幅（台美一致）。
// 題材區與區內個股都依資料端順序排版：大型權值股靠左靠上。
// 點股票格進個股詳情，點題材標題進題材股票頁。
function esc(x){return String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
let heatPeriod='today'; // 今日/5日/20日：格子大小不變，只換顏色與數字
const HEAT_SCALE={today:4,d5:8,d20:15};
function heatGain(m){return heatPeriod==='d5'?m.gain5_pct:heatPeriod==='d20'?m.gain20_pct:m.gain_pct}
function setHeatPeriod(p){heatPeriod=p;renderRotation()}
function cellColor(gain){
  // 中性灰 -> 紅（漲）/綠（跌），達該期間門檻最深（今日4%/5日8%/20日15%）
  const t=Math.min(1,Math.abs(gain||0)/(HEAT_SCALE[heatPeriod]||4));
  const base=[58,68,77], target=(gain||0)>=0?[211,47,47]:[24,128,58];
  const rgb=base.map((b,i)=>Math.round(b+(target[i]-b)*t));
  return `rgb(${rgb.join(',')})`;
}
function fmtAmount(a){
  if(!a||isNaN(a))return '';
  if(D.market==='tw')return (a/1e8).toFixed(a>=1e10?0:1)+'億';
  return a>=1e9?'$'+(a/1e9).toFixed(1)+'B':'$'+(a/1e6).toFixed(0)+'M';
}
// squarified treemap：items 需含 weight，回傳 [{item,x,y,w,h}]。
// 保留傳入順序排版（大型權值股已在資料端排最前，靠左靠上），格子面積仍依 weight。
function squarify(items,x,y,w,h){
  const out=[];const list=items.filter(i=>i.weight>0);
  const total=list.reduce((s,i)=>s+i.weight,0);
  if(!list.length||total<=0||w<=0||h<=0)return out;
  const scale=w*h/total;let cx=x,cy=y,cw=w,ch=h,row=[];
  const worst=(r,side)=>{const sum=r.reduce((s,i)=>s+i.weight*scale,0);
    return Math.max(...r.map(i=>{const a=i.weight*scale;
      return Math.max(side*side*a/(sum*sum),sum*sum/(side*side*a))}))};
  const layoutRow=()=>{
    const sum=row.reduce((s,i)=>s+i.weight*scale,0);
    if(cw>=ch){const rw=sum/ch;let ry=cy;
      for(const i of row){const rh=i.weight*scale/rw;out.push({item:i,x:cx,y:ry,w:rw,h:rh});ry+=rh}
      cx+=rw;cw-=rw;
    }else{const rh=sum/cw;let rx=cx;
      for(const i of row){const rw=i.weight*scale/rh;out.push({item:i,x:rx,y:cy,w:rw,h:rh});rx+=rw}
      cy+=rh;ch-=rh;}
    row=[];
  };
  for(const i of list){
    const side=Math.min(cw,ch);
    if(row.length&&worst([...row,i],side)>worst(row,side))layoutRow();
    row.push(i);
  }
  if(row.length)layoutRow();
  return out;
}
function renderRotation(){
  const el=document.getElementById('rotation');if(!el||!D.rotation||!D.rotation.length)return;
  const name=r=>LANG==='zh-Hant'?r.industry:(r.industry_en||r.industry);
  // 每檔權重：sqrt(今日成交額)，加下限避免小額股格子消失
  const allRows=D.rotation.flatMap(r=>r.member_rows||(r.members||[]).map(c=>{
    const st=D.stocks[c]||{};return{code:c,name:st.name||c,gain_pct:st.gain_pct,amount:0}}));
  const roots=allRows.map(m=>Math.sqrt(Math.max(0,m.amount||0))).filter(v=>v>0).sort((a,b)=>a-b);
  const median=roots.length?roots[Math.floor(roots.length/2)]:1;
  const floor=median*0.22;
  const themes=D.rotation.map(r=>{
    const members=(r.member_rows||(r.members||[]).map(c=>{
      const st=D.stocks[c]||{};return{code:c,name:st.name||c,gain_pct:st.gain_pct,amount:0}}))
      .map(m=>({...m,weight:Math.sqrt(Math.max(0,m.amount||0))+floor}));
    const gs=members.map(heatGain).filter(v=>v!=null);
    const avg=gs.length?gs.reduce((a,b)=>a+b,0)/gs.length:null;
    const up=gs.filter(v=>v>0).length;
    return{...r,members,avg,up,weight:members.reduce((s,m)=>s+m.weight,0)};
  }).filter(r=>r.members.length);
  const W=el.clientWidth||Math.min(1560,window.innerWidth-40);
  const H=W<640?1180:(W<1100?900:780);
  const themeRects=squarify(themes,0,0,W,H);
  const pbtn=(p,label)=>`<button class="${heatPeriod===p?'on':''}" onclick="setHeatPeriod('${p}')">${label}</button>`;
  let html=`<div class="heatperiod"><span class="muted">${t('heat_period_label')}</span>`
    +pbtn('today',t('heat_today'))+pbtn('d5',t('heat_5d'))+pbtn('d20',t('heat_20d'))+'</div>'
    +`<div class="treemap" style="height:${H}px">`;
  for(const tr of themeRects){
    const r=tr.item,headH=tr.h>42?20:16;
    html+=`<div class="tm-theme" style="left:${tr.x}px;top:${tr.y}px;width:${tr.w}px;height:${tr.h}px">`
      +`<div class="tm-head" style="height:${headH}px;line-height:${headH}px" `
      +`onclick="openTheme(decodeURIComponent('${encodeURIComponent(r.industry)}'))" `
      +`title="${esc(t('theme_click'))}">${esc(name(r))}${r.n===1?esc(t('one_stock')):''} `
      +`<span style="color:${(r.avg??0)>=0?'#ff8a80':'#69f0ae'}">${pct(r.avg)}</span> `
      +`${t('advancers')} ${r.up}/${r.n}</div>`;
    const cells=squarify(r.members,0,headH,tr.w,Math.max(0,tr.h-headH));
    for(const c of cells){
      const m={...c.item,gain_pct:heatGain(c.item)},big=c.w>=86&&c.h>=62,mid=c.w>=52&&c.h>=40,small=c.w>=34&&c.h>=26;
      const codeFs=big?Math.min(30,Math.max(16,c.w/4.6)):mid?14:small?10:8;
      const inner=big?`<span class="tm-code" style="font-size:${codeFs}px">${esc(m.code)}</span>`
          +`<span class="tm-name" style="font-size:12px">${esc(m.name)}</span>`
          +`<span class="tm-pct" style="font-size:14px">${pct(m.gain_pct)}</span>`
        :mid?`<span class="tm-code" style="font-size:${codeFs}px">${esc(m.code)}</span>`
          +`<span class="tm-pct" style="font-size:11px">${pct(m.gain_pct)}</span>`
        :small?`<span class="tm-pct" style="font-size:9px">${pct(m.gain_pct)}</span>`
        :`<span class="tm-pct" style="font-size:7px">${m.gain_pct==null?'':m.gain_pct.toFixed(0)}</span>`;
      html+=`<div class="tm-cell" style="left:${c.x}px;top:${c.y}px;width:${c.w}px;height:${c.h}px;background:${cellColor(m.gain_pct)}" `
        +`onclick="openStock('${esc(m.code)}')" `
        +`title="${esc(m.code)} ${esc(m.name)} ${pct(m.gain_pct)}${m.amount?'｜'+fmtAmount(m.amount):''}">${inner}</div>`;
    }
    html+='</div>';
  }
  html+='</div>';
  el.innerHTML=html;
}
let rotResizeTimer=null;
window.addEventListener('resize',()=>{clearTimeout(rotResizeTimer);
  rotResizeTimer=setTimeout(()=>{if(document.getElementById('list').style.display!=='none')renderRotation()},200)});
let currentTheme=null,detailFrom='list',currentCode=null,selectedK=null,chartGeom=null;
function openTheme(cat){
  sessionStorage.setItem('scrollY',window.scrollY);
  location.hash='theme='+encodeURIComponent(cat);showTheme(cat);
}
function showTheme(cat,keepScroll){
  currentTheme=cat;
  const rot=(D.rotation||[]).find(r=>r.industry===cat);
  let codes=rot&&rot.members?rot.members:Object.values(D.stocks)
    .filter(s=>s.industry!=='指數'&&(s.theme===cat||s.industry.split('｜')[0]===cat)).map(s=>s.code);
  const revMap={};[...D.reversal,...D.top_scores].forEach(s=>revMap[s.code]=s);
  const items=codes.map(c=>D.stocks[c]).filter(Boolean)
    .sort((a,b)=>(b.gain_pct??-999)-(a.gain_pct??-999));
  document.getElementById('list').style.display='none';
  document.getElementById('detail').style.display='none';
  const el=document.getElementById('theme');el.style.display='block';if(!keepScroll)window.scrollTo(0,0);
  const title=LANG==='zh-Hant'?cat:((rot&&rot.industry_en)||cat);
  const head=rot?`<p class="sub">${t('theme_avg')} <span class="${cls(rot.avg_pct)}"><b>${pct(rot.avg_pct)}</b></span>｜${t('advancers')} ${rot.up}/${rot.n}｜${t('data_date')} ${D.data_date}｜${t('theme_sorted')}</p>`:'';
  el.innerHTML=`<button onclick="backTheme()">${t('back_list')}</button>
    <h2>${title}（${items.length} ${t('unit_stock')}）</h2>${head}`
    +(items.length?'<div class="cards">'+items.map(s=>{const r=revMap[s.code];
      const st=r?`<div class="muted">${t('rev_score_status')} ${r.score.toFixed(0)}｜${t('status')}：${trDyn(r.status)}${r.exclusion&&!r.qualifies?'｜'+t('not_included')+'：'+trDyn(r.exclusion):''}</div>`:'';
      return `<div class="card" id="card-${s.code}" onclick="openStock('${s.code}','theme')">
      <div class="cardhead"><div><b>${s.code} ${s.name}</b><br><span class="tag">${indOf(s)}</span>${foreignTag(s.code)}</div>${cardSpark(s.code)}</div>
      <div class="grid"><div>${t('close')}<b class="${flashCls(s.code).trim()}">${fmt(s.close)}</b></div>
      <div>${t('today_gain')}<b class="${cls(s.gain_pct)}">${pct(s.gain_pct)}</b></div></div>${st}</div>`}).join('')
      +'</div>':'<p class="muted">'+t('theme_empty')+'</p>');
}
function backTheme(){
  location.hash='';currentTheme=null;
  document.getElementById('theme').style.display='none';
  document.getElementById('list').style.display='block';
  window.scrollTo(0,+sessionStorage.getItem('scrollY')||0);
}
function openStock(code,from){
  detailFrom=from||'list';
  if(detailFrom==='list')sessionStorage.setItem('scrollY',window.scrollY);
  sessionStorage.setItem('lastCode',code);
  location.hash='stock='+encodeURIComponent(code);showDetail(code);
}
function back(){
  document.getElementById('detail').style.display='none';currentCode=null;
  if(detailFrom==='theme'&&currentTheme){
    location.hash='theme='+encodeURIComponent(currentTheme);showTheme(currentTheme);
    const el=document.getElementById('card-'+sessionStorage.getItem('lastCode'));
    if(el){el.scrollIntoView({block:'center'});el.classList.add('hl');
      setTimeout(()=>el.classList.remove('hl'),1600)}
    return;
  }
  location.hash='';document.getElementById('list').style.display='block';
  const y=+sessionStorage.getItem('scrollY')||0;window.scrollTo(0,y);
  const code=sessionStorage.getItem('lastCode');
  const el=document.getElementById('srow-'+code)||document.getElementById('card-'+code);
  if(el){el.classList.add('hl');setTimeout(()=>el.classList.remove('hl'),1600)}
}

// 台股籌碼：三大法人10日＋融資10日＋集保大戶占比（官方資料，各標日期）
function chipsHTML(s){
  const c=s.chips;if(!c)return '';
  const num=v=>v==null?'—':(v>0?'+':'')+Number(v).toLocaleString('en-US');
  const cell=v=>`<td class="${v>0?'up':v<0?'down':''}">${num(v)}</td>`;
  let h=`<h3>${t('chips_h')}</h3>`;
  if(c.insti&&c.insti.length){
    const streakTxt=k=>{const st=(c.streaks||{})[k];if(!st||st[1]<2)return '';
      return '｜'+t(st[0]>0?'streak_buy':'streak_sell').replace('{n}',st[1])};
    h+=`<p class="muted">${t('insti_note')}（${c.insti[0][0]}～${c.insti[c.insti.length-1][0]}）`
      +`${t('foreign')}${streakTxt('foreign')}｜${t('trust')}${streakTxt('trust')}｜${t('dealer')}${streakTxt('dealer')}</p>`
      +`<div class="chipwrap"><table class="chiptable"><tr><th>${t('date')}</th><th>${t('foreign')}</th><th>${t('trust')}</th><th>${t('dealer')}</th><th>${t('insti_total')}</th></tr>`
      +[...c.insti].reverse().map(r=>`<tr><td>${r[0].slice(5)}</td>${cell(r[1])}${cell(r[2])}${cell(r[3])}${cell(r[4])}</tr>`).join('')
      +`<tr class="tot"><td>${t('insti_10d')}</td>${c.insti_total10.map(cell).join('')}</tr></table></div>`;
  }else h+=`<p class="muted">${t('insti_none')}</p>`;
  if(c.margin&&c.margin.length){
    const m=c.margin,last=m[m.length-1];
    h+=`<p><b>${t('margin_h')}</b> ${t('margin_bal')} <b>${Number(last[1]).toLocaleString('en-US')}</b> ${t('foreign_lots')}`
      +`（${last[0]}，${t('margin_chg')} <span class="${last[2]>0?'up':last[2]<0?'down':''}"><b>${num(last[2])}</b></span>`
      +(last[3]!=null?`｜${t('margin_use')} ${last[3]}%`:'')
      +(last[4]!=null?`｜${t('short_bal')} ${Number(last[4]).toLocaleString('en-US')} ${t('foreign_lots')}`:'')+`）</p>`
      +`<div class="chipwrap"><table class="chiptable"><tr><th>${t('date')}</th><th>${t('margin_bal')}</th><th>${t('margin_chg')}</th><th>${t('margin_use')}</th></tr>`
      +[...m].reverse().map(r=>`<tr><td>${r[0].slice(5)}</td><td>${Number(r[1]).toLocaleString('en-US')}</td>${cell(r[2])}<td>${r[3]==null?'—':r[3]+'%'}</td></tr>`).join('')
      +`</table></div><p class="muted">${t('margin_note')}</p>`;
  }else h+=`<p class="muted">${t('margin_none')}</p>`;
  if(c.tdcc){
    const d=c.tdcc,chg=v=>v==null?'':`（<span class="${v>0?'up':v<0?'down':''}">${v>0?'+':''}${v}</span>）`;
    h+=`<p><b>${t('tdcc_h')}</b>（${d.date}${d.prev_date?'，'+t('tdcc_prev')+' '+d.prev_date:''}）<br>`
      +`${t('big400')} <b>${d.big400}%</b>${chg(d.big400_chg)}｜${t('big1000')} <b>${d.big1000}%</b>${chg(d.big1000_chg)}<br>`
      +`${t('retail50')} <b>${d.retail50}%</b>｜${t('shareholders')} ${Number(d.people).toLocaleString('en-US')}</p>`;
  }else h+=`<p class="muted">${t('tdcc_none')}</p>`;
  if(c.clean){
    h+=`<p><b>${t('clean_h')}：${t('clean_'+c.clean.label)}</b>`
      +(c.clean.reasons.length?'（'+c.clean.reasons.map(r=>t('clean_r_'+r)).join('、')+'）':'')
      +`<br><span class="muted">${t('clean_note')}</span></p>`;
  }
  return h;
}
function showDetail(code){
  const s=D.stocks[code];if(!s)return;currentCode=code;
  document.getElementById('list').style.display='none';
  document.getElementById('theme').style.display='none';
  const el=document.getElementById('detail');el.style.display='block';window.scrollTo(0,0);
  const a=s.aux;let auxTxt=`<p><b>${t('structure')}：</b>${trDyn(a.structure)}</p>`;
  if(a.support)auxTxt+=`<p><span class="sw" style="background:${COLORS.support}"></span>${t('support')} ${fmt(a.support.price)}（${t('touches')} ${a.support.touches} ${t('times')}，${t('dist_now')} ${pct(a.support.dist_pct)}）</p>`;
  if(a.resistance)auxTxt+=`<p><span class="sw" style="background:${COLORS.resistance}"></span>${t('resistance')} ${fmt(a.resistance.price)}（${t('dist_now')} ${pct(a.resistance.dist_pct)}）</p>`;
  if(a.supply)auxTxt+=`<p><span class="sw" style="background:${COLORS.supply}"></span>${t('supply')} ${fmt(a.supply.low)}–${fmt(a.supply.high)}（${t('lower_dist')} ${pct(a.supply.dist_pct)}）</p>`;
  if(a.fib)auxTxt+=`<p><span class="sw" style="background:${COLORS.fib}"></span>Fib（${trDyn(a.fib.direction)}，${t('anchors')} ${fmt(a.fib.low)}–${fmt(a.fib.high)}）：`+
    Object.entries(a.fib.levels).map(([k,v])=>k+'% '+fmt(v)).join('｜')+'</p>';
  auxTxt+=`<p class="muted">${t('aux_disclaimer')}</p>`;
  const btn=(k,label)=>`<button id="tg-${k}" class="${toggles[k]?'':'off'}" onclick="toggle('${k}','${code}')" style="border-color:${COLORS[k]}"><span class="sw" style="background:${COLORS[k]}"></span>${label}</button>`;
  const poolBanner=s.pool_out?`<div class="warn">${poolOutNote()}</div>`:'';
  const poolSide=s.pool_out?`<p class="muted">${t('quote_source')}：${esc((s.quote&&s.quote.source)||'—')}`
    +((s.quote&&(s.quote.date||s.quote.time))?`｜${esc(s.quote.date||'')} ${esc(s.quote.time||'')}`:'')
    +`<br>${t('k_source')}：${esc(s.k_source||'—')}`
    +(s.ohlc.length&&s.ohlc.length<60?`<br>${t('ma_short_note')}`:'')+'</p>':'';
  const chartHTML=(s.pool_out&&!s.ohlc.length)
    ?`<p class="warn">${t('pool_out_no_k')}</p>`
    :`<div>${['1M','3M','6M','1Y','全部'].map(p=>`<button onclick="setRange('${p}','${code}')">${p==='全部'?t('all_range'):p}</button>`).join(' ')}
    <button onclick="setRange('全部','${code}')">${t('reset_view')}</button></div>
    <div style="margin:6px 0">${s.pool_out?btn('ema9','EMA9'):btn('support',t('support'))+btn('resistance',t('resistance'))+btn('supply',t('supply'))+btn('trend',t('trendline'))+btn('fib','Fib')+btn('ema9','EMA9')}</div>
    <canvas id="cv" height="520"></canvas>
    <div class="kinfo" id="kInfo"></div>
    <p class="muted">${t('k_click_hint')}</p>`;
  el.innerHTML=`<button onclick="back()">${detailFrom==='theme'?t('back_theme'):t('back_list')}</button>
    <h2>${s.code} ${s.name}</h2><span class="tag">${indOf(s)}</span>${poolBanner}
    <div class="detail-grid"><div>
    <div class="intrapanel"><div class="intrahead"><b id="intraTitle"></b><span class="muted" id="intraDateLab"></span></div>
    <canvas id="intraCv" height="180"></canvas>
    <div class="kinfo" id="intraInfo"></div>
    <div class="intranums" id="intraNums"></div>
    <p class="muted" id="intraNote" style="margin:4px 0 0"></p></div>
    ${chartHTML}
    </div><aside class="detail-side">
    ${s.pool_out?poolSide:`<h3>${t('company_what')}</h3><p>${descOf(s)||'—'}</p>`}
    <div class="grid">
      <div>${t('data_date')}<b id="ddDate">${s.last_date}</b></div><div>${t('close')}<b id="ddClose">${fmt(s.close)}</b></div>
      <div>${t('today_gain')}<b id="ddGain" class="${cls(s.gain_pct)}">${pct(s.gain_pct)}</b></div>
      <div>EMA9<b>${fmt(s.ema9)}</b></div><div>RSI14<b>${fmt(s.rsi14,1)}</b></div>
      <div>KD<b>${fmt(s.k,1)}/${fmt(s.d,1)}</b></div></div>
    ${s.pool_out?'':(foreignTag(code)?'<p>'+foreignTag(code)+` <span class="muted">${t('foreign_asof')} ${s.foreign.date}</span></p>`:'')
    +chipsHTML(s)+`<h3>${t('aux_read')}</h3>`+auxTxt}
    </aside></div>`;
  view={start:Math.max(0,s.ohlc.length-120),end:s.ohlc.length};
  selectedK=s.ohlc.length?s.ohlc.length-1:null;
  if(s.ohlc.length){draw(code);bindChart(code)}
  drawIntra(code);bindIntra(code);
  // 詳情分時稀疏時頁面端回填（CNBC 1D；節流/上限見 maybeBackfillCNBCIntra）
  if(typeof maybeBackfillCNBCIntra==='function')maybeBackfillCNBCIntra(code);
}
function toggle(k,code){toggles[k]=!toggles[k];document.getElementById('tg-'+k).classList.toggle('off',!toggles[k]);draw(code)}
function setRange(p,code){const n=D.stocks[code].ohlc.length;const m={'1M':22,'3M':66,'6M':132,'1Y':260,'全部':n}[p];
  view={start:Math.max(0,n-m),end:n};
  if(selectedK==null||selectedK<view.start||selectedK>=view.end)selectedK=view.end-1;
  draw(code)}
function fmtVol(v){
  if(v==null||isNaN(v)||v===0)return '—';
  if(v>=1e8)return (v/1e8).toFixed(2)+'億';
  if(v>=1e4)return (v/1e4).toFixed(1)+'萬';
  return Math.round(v).toLocaleString('en-US');
}
function selectKAt(code,clientX){
  if(!chartGeom)return;
  const cv=document.getElementById('cv');if(!cv)return;
  const rect=cv.getBoundingClientRect();
  const x=Math.max(0,Math.min(chartGeom.plotW,clientX-rect.left));
  const n=Math.max(1,chartGeom.end-chartGeom.start);
  const i=Math.round(x/Math.max(1,chartGeom.plotW)*(n-1));
  selectedK=Math.round(chartGeom.start)+Math.max(0,Math.min(n-1,i));draw(code);
}
function bindChart(code){
  const cv=document.getElementById('cv');if(!cv)return;
  const pointers=new Map();
  let drag=null,pinchDist=null,longTimer=null,scrubbing=false;
  window.__chartScrubbing=false;
  const clamp=()=>{const n=D.stocks[code].ohlc.length;
    let w=Math.round(view.end-view.start);
    w=Math.max(Math.min(15,n),Math.min(n,w));
    view.start=Math.max(0,Math.min(n-w,Math.round(view.start)));
    view.end=view.start+w};
  const clearLong=()=>{if(longTimer){clearTimeout(longTimer);longTimer=null}};
  const endScrub=()=>{scrubbing=false;window.__chartScrubbing=false;
    cv.style.outline='';cv.style.cursor=''};
  cv.oncontextmenu=e=>e.preventDefault();
  cv.onwheel=e=>{e.preventDefault();const w=view.end-view.start;
    const f=e.deltaY>0?1.15:0.87;const c=view.start+w/2;
    view.start=c-w*f/2;view.end=c+w*f/2;clamp();draw(code)};
  cv.onpointerdown=e=>{
    try{cv.setPointerCapture(e.pointerId)}catch(_){}
    pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
    if(pointers.size===2){clearLong();endScrub();drag=null;
      const pts=[...pointers.values()];
      pinchDist=Math.hypot(pts[0].x-pts[1].x,pts[0].y-pts[1].y);return}
    drag={id:e.pointerId,x:e.clientX,y:e.clientY,start:view.start,moved:false};
    if(e.pointerType!=='mouse'){
      clearLong();
      longTimer=setTimeout(()=>{longTimer=null;
        if(drag&&drag.id===e.pointerId&&!drag.moved&&pointers.size===1){
          scrubbing=true;window.__chartScrubbing=true;
          cv.style.outline='2px solid #f59e0b';cv.style.cursor='crosshair';
          selectKAt(code,e.clientX);
        }},250);
    }
  };
  cv.onpointermove=e=>{
    if(pointers.has(e.pointerId))pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
    if(pointers.size===2&&pinchDist){
      const pts=[...pointers.values()];
      const d=Math.hypot(pts[0].x-pts[1].x,pts[0].y-pts[1].y);
      if(d>0){const w=view.end-view.start;const f=pinchDist/d;
        const c=view.start+w/2;view.start=c-w*f/2;view.end=c+w*f/2;
        clamp();draw(code);pinchDist=d}
      return;
    }
    if(scrubbing){selectKAt(code,e.clientX);return}
    if(!drag){if(e.pointerType==='mouse'&&e.buttons===0)selectKAt(code,e.clientX);return}
    if(e.pointerId!==drag.id)return;
    if(Math.abs(e.clientX-drag.x)+Math.abs(e.clientY-drag.y)>8){
      if(!drag.moved)clearLong();
      drag.moved=true;
    }
    if(!drag.moved)return;
    const w=view.end-view.start;
    view.start=drag.start-(e.clientX-drag.x)/Math.max(1,cv.clientWidth)*w;
    view.end=view.start+w;clamp();draw(code);
  };
  const finish=e=>{
    const wasScrub=scrubbing;
    pointers.delete(e.pointerId);
    if(pointers.size<2)pinchDist=null;
    clearLong();endScrub();
    if(drag&&e.pointerId===drag.id){
      const wasDrag=drag.moved;drag=null;
      if(!wasDrag&&!wasScrub&&e.type==='pointerup')selectKAt(code,e.clientX);
    }
    // One finger remains after pinch: restart as fresh drag anchor, no jump.
    if(pointers.size===1){const [id,p]=[...pointers.entries()][0];
      drag={id,x:p.x,y:p.y,start:view.start,moved:true}}
  };
  cv.onpointerup=finish;
  cv.onpointercancel=finish;
  cv.onpointerleave=e=>{if(e.pointerType==='mouse'&&!pointers.size){clearLong();endScrub();drag=null}};
}
function draw(code){
  const s=D.stocks[code],cv=document.getElementById('cv');if(!cv)return;
  const dpr=window.devicePixelRatio||1;cv.width=cv.clientWidth*dpr;cv.height=520*dpr;
  const ctx=cv.getContext('2d');ctx.scale(dpr,dpr);
  const W=cv.clientWidth,H=520,padR=64,padB=22,volH=54,kdH=84,priceH=H-padB-volH-kdH;
  view.start=Math.round(view.start);view.end=Math.round(view.end);
  if(view.end<=view.start)view.end=Math.min(s.ohlc.length,view.start+1);
  const rows=s.ohlc.slice(view.start,view.end);if(!rows.length)return;
  chartGeom={start:view.start,end:view.end,plotW:W-padR};
  let hi=Math.max(...rows.map(r=>r[2])),lo=Math.min(...rows.map(r=>r[3]));
  if(!isFinite(hi)||!isFinite(lo)){hi=1;lo=0}
  const a=s.aux;
  if(toggles.supply&&a.supply){hi=Math.max(hi,a.supply.high)}
  const pad=(hi-lo)*0.06||1;hi+=pad;lo-=pad;
  const X=i=>i/(rows.length-1||1)*(W-padR),Y=p=>priceH-(p-lo)/(hi-lo)*priceH;
  ctx.font='11px sans-serif';
  // 供給區
  if(toggles.supply&&a.supply){ctx.fillStyle='rgba(168,85,247,.18)';
    ctx.fillRect(0,Y(a.supply.high),W-padR,Y(a.supply.low)-Y(a.supply.high));
    ctx.fillStyle=COLORS.supply;ctx.fillText(t('supply'),4,Y(a.supply.high)-3)}
  // Fib
  if(toggles.fib&&a.fib){ctx.strokeStyle=COLORS.fib;ctx.setLineDash([4,4]);
    for(const[k,v]of Object.entries(a.fib.levels)){if(v<lo||v>hi)continue;
      ctx.beginPath();ctx.moveTo(0,Y(v));ctx.lineTo(W-padR,Y(v));ctx.stroke();
      ctx.fillStyle=COLORS.fib;ctx.fillText('Fib '+k+'%',4,Y(v)-3)}ctx.setLineDash([])}
  // EMA9
  if(toggles.ema9){ctx.strokeStyle=COLORS.ema9;ctx.beginPath();let started=false;
    rows.forEach((r,i)=>{if(r[6]==null)return;const x=X(i),y=Y(r[6]);
      started?ctx.lineTo(x,y):ctx.moveTo(x,y);started=true});ctx.stroke()}
  // 均線 MA5/10/20/60（避開紅綠）
  const maCols=[[7,'#f59e0b','MA5'],[8,'#06b6d4','MA10'],[9,'#a855f7','MA20'],[10,'#64748b','MA60']];
  maCols.forEach(([idx,col,label])=>{ctx.strokeStyle=col;ctx.beginPath();let st=false;
    rows.forEach((r,i)=>{if(r[idx]==null||isNaN(r[idx]))return;const x=X(i),y=Y(r[idx]);
      st?ctx.lineTo(x,y):ctx.moveTo(x,y);st=true});ctx.stroke();
    ctx.fillStyle=col;ctx.fillText(label,4+maCols.findIndex(m=>m[0]===idx)*42,12)});
  // 趨勢線（aux index 為全長座標，ohlc 為尾段，offset=s.offset）
  if(toggles.trend){ctx.strokeStyle=COLORS.trend;ctx.lineWidth=1.6;
    for(const t of[a.trend_up,a.trend_down]){if(!t)continue;
      const x1=t.x1-s.offset,x2=t.x2-s.offset;
      const slope=(t.y2-t.y1)/Math.max(1,x2-x1);
      const xa=Math.max(view.start,x1),xb=view.end-1;
      ctx.beginPath();ctx.moveTo(X(xa-view.start),Y(t.y1+slope*(xa-x1)));
      ctx.lineTo(X(xb-view.start),Y(t.y1+slope*(xb-x1)));ctx.stroke()}ctx.lineWidth=1}
  // 支撐/壓力
  const hline=(p,color,label)=>{if(p==null||p<lo||p>hi)return;ctx.strokeStyle=color;
    ctx.beginPath();ctx.moveTo(0,Y(p));ctx.lineTo(W-padR,Y(p));ctx.stroke();
    ctx.fillStyle=color;ctx.fillText(label+' '+fmt(p),W-padR+4,Y(p)+4)};
  if(toggles.support&&a.support)hline(a.support.price,COLORS.support,t('support'));
  if(toggles.resistance&&a.resistance)hline(a.resistance.price,COLORS.resistance,t('resistance'));
  // K線（紅漲綠跌，台股慣例）+ 量
  const bw=Math.max(1,(W-padR)/rows.length*0.7);
  const vmax=Math.max(...rows.map(r=>r[5]))||1;
  rows.forEach((r,i)=>{const up=r[4]>=r[1];ctx.strokeStyle=ctx.fillStyle=up?'#d32f2f':'#1e8e3e';
    ctx.beginPath();ctx.moveTo(X(i),Y(r[2]));ctx.lineTo(X(i),Y(r[3]));ctx.stroke();
    const y1=Y(Math.max(r[1],r[4])),y2=Y(Math.min(r[1],r[4]));
    ctx.fillRect(X(i)-bw/2,y1,bw,Math.max(1,y2-y1));
    ctx.globalAlpha=.45;ctx.fillRect(X(i)-bw/2,H-padB-kdH-r[5]/vmax*volH,bw,r[5]/vmax*volH);ctx.globalAlpha=1});

  // KD 副圖（K/D 兩線、80/20 參考線、黃金/死亡交叉標記；與 K 線同時間軸）
  const kdTop=H-padB-kdH, KY=v=>kdTop+kdH-(Math.max(0,Math.min(100,v))/100)*kdH;
  ctx.strokeStyle='rgba(128,128,128,.35)';ctx.strokeRect(0,kdTop,W-padR,kdH);
  ctx.fillStyle='#888';ctx.fillText('KD',4,kdTop+12);
  for(const lv of [80,50,20]){ctx.strokeStyle=lv===50?'rgba(128,128,128,.25)':'rgba(240,140,30,.55)';
    ctx.setLineDash([4,4]);ctx.beginPath();ctx.moveTo(0,KY(lv));ctx.lineTo(W-padR,KY(lv));ctx.stroke();ctx.setLineDash([]);
    ctx.fillStyle='#888';ctx.fillText(String(lv),W-padR+4,KY(lv)+4)}
  const kdLine=(idx,col)=>{ctx.strokeStyle=col;ctx.lineWidth=1.5;ctx.beginPath();let st=false;
    rows.forEach((r,i)=>{if(r[idx]==null||isNaN(r[idx]))return;const x=X(i),y=KY(r[idx]);
      st?ctx.lineTo(x,y):ctx.moveTo(x,y);st=true});ctx.stroke();ctx.lineWidth=1;
    ctx.fillStyle=col;ctx.fillText(idx===11?'K':'D',20+(idx-11)*14,kdTop+12)};
  kdLine(11,'#3b6fe0');kdLine(12,'#f08c1e');
  // 交叉標記：K 上穿 D 紅點（黃金交叉）、下穿綠點（死亡交叉）
  rows.forEach((r,i)=>{if(i===0)return;const p=rows[i-1];
    if([r[11],r[12],p[11],p[12]].some(v=>v==null||isNaN(v)))return;
    const gold=p[11]<=p[12]&&r[11]>r[12],death=p[11]>=p[12]&&r[11]<r[12];
    if(!gold&&!death)return;
    ctx.fillStyle=gold?'#d32f2f':'#1e8e3e';ctx.beginPath();
    ctx.arc(X(i),KY((r[11]+r[12])/2),3.2,0,7);ctx.fill()});
  // 軸標籤
  ctx.fillStyle='#888';
  for(let g=0;g<=4;g++){const p=lo+(hi-lo)*g/4;ctx.fillText(fmt(p),W-padR+4,Y(p)+4)}
  ctx.fillText(rows[0][0],2,H-6);ctx.fillText(rows[rows.length-1][0],W-padR-70,H-6);
  // 點選 K 棒：十字線標示 + 下方資訊列顯示當日開高低收與成交量
  if(selectedK!=null&&s.ohlc[Math.round(selectedK)]){
    selectedK=Math.round(selectedK);
    const r=s.ohlc[selectedK],x=X(Math.max(0,Math.min(rows.length-1,selectedK-view.start)));
    if(selectedK>=view.start&&selectedK<view.end){
      ctx.strokeStyle='#f59e0b';ctx.lineWidth=1.4;ctx.setLineDash([5,4]);
      ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,H-padB);ctx.stroke();ctx.setLineDash([]);
      ctx.strokeRect(x-bw/2-2,Y(r[2])-2,bw+4,Y(r[3])-Y(r[2])+4);ctx.lineWidth=1;
    }
    const prev=selectedK>0?s.ohlc[selectedK-1][4]:null;
    const chg=prev?(r[4]/prev-1)*100:null;
    const info=document.getElementById('kInfo');
    if(info)info.innerHTML=`<b>${r[0]}</b>｜${t('open')} <b>${fmt(r[1])}</b>｜${t('high')} <b>${fmt(r[2])}</b>｜${t('low')} <b>${fmt(r[3])}</b>｜${t('close')} <b>${fmt(r[4])}</b>`
      +(chg!=null?` <span class="${cls(chg)}"><b>${pct(chg)}</b></span>`:'')
      +`｜${t('volume')} <b>${fmtVol(r[5])}</b>`+(r[11]!=null?`｜KD <b>${fmt(r[11],1)}/${fmt(r[12],1)}</b>`:'');
  }
}
// ---- 詳情頁今日走勢（分時線/昨收虛線/量加權均價/量柱/十字線）----
let intraGeom=null;
function drawIntra(code,selIdx){
  const cv=document.getElementById('intraCv');if(!cv)return;
  const sr=intraSeries[code];
  const win=sessionWindow(code);
  const pts=seriesPts(code); // 已濾時段外雜點
  const isToday=!!(sr&&sr.d===marketToday());
  const closed=seriesClosed(code);
  const complete=seriesComplete(code);
  const setT=(id,txt)=>{const e=document.getElementById(id);if(e)e.textContent=txt};
  setT('intraTitle',closed?(complete?t('intra_closed'):t('close_incomplete'))
    +' '+t('intra_today'):t('intra_today'));
  setT('intraDateLab',sr?(closed?(complete?t('intra_closed')
      :t('close_incomplete'))+'（'+sr.d+'）'
    :isToday?sr.d:t('intra_last_day')+' '+sr.d):'');
  const dpr=window.devicePixelRatio||1,W=cv.clientWidth||600,H=180;
  cv.width=W*dpr;cv.height=H*dpr;
  const ctx=cv.getContext('2d');ctx.scale(dpr,dpr);
  const cs=getComputedStyle(document.documentElement);
  const ink=(cs.getPropertyValue('--ink')||'').trim()||'#888';
  const muted=(cs.getPropertyValue('--muted')||'').trim()||'#888';
  const lineCol=(cs.getPropertyValue('--line')||'').trim()||'#ccc';
  ctx.font='11px sans-serif';
  const info=document.getElementById('intraInfo'),nums=document.getElementById('intraNums');
  if(pts.length<5){
    // 點數不足不畫斜直線假裝走勢：畫點＋標最後一點時間；
    // 已收盤明說點數不足，盤中明說累積中
    intraGeom=null;
    const sparseLab=!pts.length?t('intra_no_data')
      :closed?t('intra_sparse_closed'):t('intra_sparse');
    if(pts.length&&win){
      const prev0=intraPrev(code,pts),last0=pts[pts.length-1];
      const prices0=pts.map(pt=>pt[1]);
      let mn0=Math.min(...prices0),mx0=Math.max(...prices0);
      if(prev0){mn0=Math.min(mn0,prev0);mx0=Math.max(mx0,prev0)}
      const pad0=(mx0-mn0)*0.15||mx0*0.001||1;mn0-=pad0;mx0+=pad0;
      const X0=pt=>(hmMin(pt[0])-win[0])/Math.max(1,win[1]-win[0])*(W-64);
      const Y0=p=>8+(mx0-p)/(mx0-mn0)*(H-44);
      if(prev0){ctx.strokeStyle=muted;ctx.setLineDash([5,4]);ctx.beginPath();
        ctx.moveTo(0,Y0(prev0));ctx.lineTo(W-64,Y0(prev0));ctx.stroke();
        ctx.setLineDash([])}
      ctx.strokeStyle=lineCol;ctx.strokeRect(0,0,W-64,H-36);
      const col0=!prev0||last0[1]===prev0?'#8a94a0'
        :(last0[1]>prev0?'#d32f2f':'#1e8e3e');
      ctx.fillStyle=col0;
      for(const pt of pts){ctx.beginPath();ctx.arc(X0(pt),Y0(pt[1]),3.5,0,7);ctx.fill()}
      ctx.fillStyle=muted;
      ctx.fillText(minHM(win[0]),2,H-5);
      ctx.fillText(minHM(win[1]),W-98,H-5);
      ctx.fillText(fmt(last0[1]),W-60,Y0(last0[1])+4);
      if(info)info.innerHTML=`<b>${sparseLab}</b>｜${t('last_point')} <b>${last0[0]}</b>`
        +`｜${t('live_price')} <b>${fmt(last0[1])}</b>`;
      if(nums)nums.innerHTML=`<span>${t('last_point')} <b>${last0[0]}</b></span>`
        +`<span>${t('live_price')} <b>${fmt(last0[1])}</b></span>`;
    }else{
      ctx.fillStyle=muted;ctx.textAlign='center';
      ctx.fillText(sparseLab,W/2,H/2);
      ctx.textAlign='left';
      if(info)info.textContent=sparseLab;
      if(nums)nums.innerHTML='';
    }
    setT('intraNote',t('intra_note'));
    return;
  }
  const prev=intraPrev(code,pts),q=liveQuoteInfo[code]||{};
  const prices=pts.map(pt=>pt[1]);
  const open=q.open>0?q.open:prices[0];
  const hi=Math.max(...prices,q.high>0?q.high:0);
  const lo=Math.min(...prices,q.low>0?q.low:Infinity);
  let mn=lo,mx=hi;
  if(prev){mn=Math.min(mn,prev);mx=Math.max(mx,prev)}
  const pad=(mx-mn)*0.08||mx*0.001||1;mn-=pad;mx+=pad;
  const padR=64,padB=18,volH=34,priceH=H-padB-volH;
  // 橫軸固定整個交易時段，未走完留白；缺口斷線不拉斜線
  const t0=win?win[0]:hmMin(pts[0][0]),t1=win?win[1]:hmMin(pts[pts.length-1][0]);
  const X=i=>(hmMin(pts[i][0])-t0)/Math.max(1,t1-t0)*(W-padR);
  const Y=p=>4+(mx-p)/(mx-mn)*(priceH-8);
  // 累計量差分 -> 量柱；量加權均價（無量不畫，註明於說明列）
  const diffs=[],vwap=[];let lastCum=null,cumPV=0,cumV=0,hasVol=false;
  pts.forEach((pt,i)=>{
    let dv=null;
    // 首個有量點不把累計量全算成單根量柱（回補點無量、快照點有累計量時
    // 會爆出一根假巨量）；之後才用累計差分
    if(pt[2]!=null){dv=lastCum==null?null:Math.max(0,pt[2]-lastCum);lastCum=pt[2]}
    diffs[i]=dv;
    if(dv>0){cumPV+=dv*pt[1];cumV+=dv;hasVol=true}
    vwap[i]=cumV>0?cumPV/cumV:null;
  });
  if(hasVol){
    const vmax=Math.max(...diffs.map(d=>d||0))||1;
    const bw=Math.max(1,(W-padR)*5/Math.max(1,t1-t0)*0.7);
    pts.forEach((pt,i)=>{if(!diffs[i])return;
      ctx.globalAlpha=.5;
      ctx.fillStyle=!prev||pt[1]>=prev?'#d32f2f':'#1e8e3e';
      const bh=diffs[i]/vmax*volH;
      ctx.fillRect(X(i)-bw/2,H-padB-bh,bw,bh);ctx.globalAlpha=1});
  }
  // 昨收虛線基準
  if(prev){
    ctx.strokeStyle=muted;ctx.setLineDash([5,4]);ctx.beginPath();
    ctx.moveTo(0,Y(prev));ctx.lineTo(W-padR,Y(prev));ctx.stroke();ctx.setLineDash([]);
  }
  const lastP=prices[prices.length-1];
  const col=!prev||lastP===prev?'#8a94a0':(lastP>prev?'#d32f2f':'#1e8e3e');
  const segIdx=[];let curSeg=[];
  pts.forEach((pt,i)=>{
    if(curSeg.length&&hmMin(pt[0])-hmMin(pts[curSeg[curSeg.length-1]][0])>20){
      segIdx.push(curSeg);curSeg=[];
    }
    curSeg.push(i);
  });
  if(curSeg.length)segIdx.push(curSeg);
  for(const seg of segIdx){
    if(seg.length<2)continue;
    ctx.beginPath();
    seg.forEach((i,k)=>{k?ctx.lineTo(X(i),Y(pts[i][1])):ctx.moveTo(X(i),Y(pts[i][1]))});
    ctx.lineTo(X(seg[seg.length-1]),priceH);ctx.lineTo(X(seg[0]),priceH);
    ctx.closePath();
    ctx.globalAlpha=.12;ctx.fillStyle=col;ctx.fill();ctx.globalAlpha=1;
    ctx.strokeStyle=col;ctx.lineWidth=1.8;ctx.beginPath();
    seg.forEach((i,k)=>{k?ctx.lineTo(X(i),Y(pts[i][1])):ctx.moveTo(X(i),Y(pts[i][1]))});
    ctx.stroke();ctx.lineWidth=1;
  }
  if(hasVol){
    ctx.strokeStyle='#f59e0b';ctx.lineWidth=1.4;ctx.beginPath();let started=false;
    vwap.forEach((v,i)=>{if(v==null)return;
      const gap=i>0&&hmMin(pts[i][0])-hmMin(pts[i-1][0])>20;
      (started&&!gap)?ctx.lineTo(X(i),Y(v)):ctx.moveTo(X(i),Y(v));started=true});
    ctx.stroke();ctx.lineWidth=1;
  }
  ctx.fillStyle=col;ctx.beginPath();
  ctx.arc(X(pts.length-1),Y(lastP),3,0,7);ctx.fill();
  // 軸標籤：高/昨收/低（右）、首末時間（下）
  ctx.fillStyle=muted;
  ctx.fillText(fmt(hi),W-padR+4,Y(hi)+4);
  if(prev)ctx.fillText(t('intra_prev_close')+' '+fmt(prev),W-padR+4,Y(prev)+4);
  ctx.fillText(fmt(lo),W-padR+4,Y(lo)+4);
  ctx.fillText(minHM(t0),2,H-5);
  const midT=minHM(Math.round((t0+t1)/2));
  ctx.fillText(midT,(W-padR)/2-14,H-5);
  ctx.fillText(minHM(t1),W-padR-34,H-5);
  ctx.strokeStyle=lineCol;ctx.strokeRect(0,0,W-padR,priceH);
  // 十字線（pointermove/tap 選點；未選時資訊列顯示最後一點）
  const sel=(selIdx!=null&&pts[selIdx])?selIdx:pts.length-1;
  if(selIdx!=null&&pts[selIdx]){
    ctx.strokeStyle='#f59e0b';ctx.setLineDash([5,4]);ctx.beginPath();
    ctx.moveTo(X(sel),0);ctx.lineTo(X(sel),H-padB);ctx.stroke();ctx.setLineDash([]);
    ctx.fillStyle='#f59e0b';ctx.beginPath();
    ctx.arc(X(sel),Y(pts[sel][1]),3.5,0,7);ctx.fill();
  }
  intraGeom={code,pts,plotW:W-padR,t0,t1};
  const sp=pts[sel],spPct=prev?(sp[1]/prev-1)*100:null;
  if(info)info.innerHTML=`<b>${sp[0]}</b>｜${t('live_price')} <b>${fmt(sp[1])}</b>`
    +(spPct!=null?` <span class="${cls(spPct)}"><b>${pct(spPct)}</b></span>`:'')
    +(sp[2]!=null?`｜${t('volume')} <b>${fmtVol(sp[2])}</b>`:'');
  const chgAmt=prev?lastP-prev:null,chgPct=prev?(lastP/prev-1)*100:null;
  const cumVol=[...pts].reverse().find(pt=>pt[2]!=null);
  if(nums)nums.innerHTML=
    `<span>${t('open')} <b>${fmt(open)}</b></span>`
    +`<span>${t('high')} <b>${fmt(hi)}</b></span>`
    +`<span>${t('low')} <b>${fmt(lo)}</b></span>`
    +`<span>${t('live_price')} <b class="${flashCls(code).trim()}">${fmt(lastP)}</b></span>`
    +(chgAmt!=null?`<span>${t('gain')} <b class="${cls(chgPct)}">${chgAmt>=0?'+':''}${fmt(chgAmt)} (${pct(chgPct)})</b></span>`:'')
    +(prev?`<span>${t('intra_prev_close')} <b>${fmt(prev)}</b></span>`:'')
    +(hasVol?`<span><span class="sw" style="background:#f59e0b"></span>${t('intra_vwap')} <b>${fmt(vwap[vwap.length-1])}</b></span>`:'')
    +(cumVol?`<span>${t('volume')} <b>${fmtVol(cumVol[2])}</b></span>`:'')
    +`<span>${lastPointLabel(code)} <b>${pts[pts.length-1][0]}</b></span>`
    +(closed&&!complete?`<span>${t('close_incomplete')}</span>`:'');
  setT('intraNote',t('intra_note')+(hasVol?'':' '+t('intra_no_volume')));
}
function bindIntra(code){
  const cv=document.getElementById('intraCv');if(!cv)return;
  const pick=e=>{
    if(!intraGeom||intraGeom.code!==code)return;
    const rect=cv.getBoundingClientRect();
    const x=Math.max(0,Math.min(intraGeom.plotW,e.clientX-rect.left));
    const mins=intraGeom.t0+x/Math.max(1,intraGeom.plotW)
      *(intraGeom.t1-intraGeom.t0);
    let i=0,best=1e9;
    intraGeom.pts.forEach((pt,k)=>{
      const d=Math.abs(hmMin(pt[0])-mins);if(d<best){best=d;i=k}});
    drawIntra(code,i);
  };
  cv.onpointermove=pick;cv.onpointerdown=pick;
  cv.onpointerleave=()=>drawIntra(code);
}
function indexSparkHTML(x){
  if(sparkMode(x.code)==='intra'){
    const svg=intraSVG(x.code,180,44,true);
    if(svg)return svg;
    const lab=seriesClosed(x.code)?t('intra_sparse_closed')
      :t('intra_accumulating');
    return sparkSVG(x.spark,180,36,x.gain_pct)
      +`<span class="sparklab">${lab}</span>`;
  }
  return sparkSVG(x.spark,180,36,x.gain_pct);
}
function indexNumsHTML(x){
  // 盤中模式圖下數字列：現價、漲跌額/幅、今日高/低、尾點時間（小字可換行）。
  // pts 已濾時段外雜點，upd 不會再是 13:33/02:21；已收盤但走勢
  // 不完整時尾點標「最後一點」不標「收盤時間」（12:38 實例）。
  if(sparkMode(x.code)!=='intra')return '';
  const pts=seriesPts(x.code),q=liveQuoteInfo[x.code]||{};
  if(!pts.length&&!q.price)return '';
  const prev=intraPrev(x.code,pts);
  // 現價用最新報價（收盤價），不用稀疏序列尾點價冒充現價
  // （櫃買尾點 12:38 的 299.43 vs 收盤 300.75，2026-12-29）
  const sr0=intraSeries[x.code];
  const lastP=(q.price>0&&(!sr0||!q.date||q.date>=sr0.d))?q.price
    :(pts.length?pts[pts.length-1][1]:q.price);
  const prices=pts.map(pt=>pt[1]);
  // 指數日線落後時 x.close 是舊日收盤，不可混進今日高/低；
  // 快照價套用後 last_date 已更新到序列日，才可計入
  const sr=intraSeries[x.code];
  const closeOk=x.close&&(!sr||!x.last_date||x.last_date>=sr.d);
  const hi=Math.max(...prices,q.high>0?q.high:0,closeOk?x.close:0);
  const lo=Math.min(...prices,q.low>0?q.low:Infinity,
    closeOk?x.close:Infinity);
  const chgAmt=prev?lastP-prev:null,chgPct=prev?(lastP/prev-1)*100:x.gain_pct;
  let upd=pts.length?pts[pts.length-1][0]:'';
  if(!upd&&q.time&&x.code!=='TXF'){
    const win=fixedSessionWin();
    if(hmMin(q.time)>=win[0]&&hmMin(q.time)<=win[1])upd=q.time;
  }else if(!upd&&q.time)upd=q.time;
  const incomplete=seriesClosed(x.code)&&!seriesComplete(x.code);
  return `<span class="idxnums">`
    +`<span>${t('live_price')} <b class="${flashCls(x.code).trim()}">${fmt(lastP)}</b></span>`
    +(chgAmt!=null?`<span>${t('gain')} <b class="${cls(chgPct)}">${chgAmt>=0?'+':''}${fmt(chgAmt)} (${pct(chgPct)})</b></span>`
      :`<span>${t('gain')} <b class="${cls(chgPct)}">${pct(chgPct)}</b></span>`)
    +(isFinite(hi)&&hi>0?`<span>${t('high')} <b>${fmt(hi)}</b></span>`:'')
    +(isFinite(lo)?`<span>${t('low')} <b>${fmt(lo)}</b></span>`:'')
    +(upd?`<span>${lastPointLabel(x.code)} <b>${upd}</b></span>`:'')
    +(incomplete?`<span>${t('close_incomplete')}</span>`:'')
    +'</span>';
}
function renderIndices(){
  const el=document.getElementById('idx');if(!el)return;
  el.innerHTML=D.indices.map(x=>{
    // 指數自身日線落後全域資料日期（CNBC 落後、補不到）要明標，
    // 不能讓舊收盤看起來像最新；快照套用後 last_date 更新即消失
    const stale=x.last_date&&D.data_date&&x.last_date<D.data_date
      ?`<span class="warn">⚠ ${t('idx_stale')} ${x.last_date}</span>`:'';
    return `<div class="idxcard" onclick="openStock('${x.code}')">
    <b>${LANG==='zh-Hant'?x.name:(x.name_en||x.name)}</b><br>
    <span class="idxclose${flashCls(x.code)}">${fmt(x.close)}</span>
    <span class="${cls(x.gain_pct)}"><b>${pct(x.gain_pct)}</b></span>
    ${stale}
    <span class="idxspark spark">${indexSparkHTML(x)}</span>
    ${indexNumsHTML(x)}
    <span class="muted">${trDyn(x.note)}｜${t('click_index')}</span></div>`}).join('');
}
function applyStatic(){
  document.documentElement.lang=LANG;
  document.getElementById('q').placeholder=t(allRows().length
    ?(D.market==='tw'?'search_ph_all':'search_ph_all_us'):'search_ph');
  const sel=document.getElementById('lang');if(sel)sel.value=LANG;
  const title=LANG==='zh-Hant'?D.title:(note('title_'+D.market)||D.title);
  document.title=title;
  const h1=document.getElementById('pageTitle');if(h1)h1.textContent=title;
  const sub=document.getElementById('pageSub');
  if(sub)sub.textContent=`${t('formal_data_date')} ${D.data_date}｜${t('generated')} ${D.generated_at}`;
  renderIndices();
  const mn=document.getElementById('marketNote');
  if(mn)mn.textContent=LANG==='zh-Hant'?D.market_note:(note(D.market_ok?'market_ok':'market_weak')||D.market_note);
  const warn=document.getElementById('warnBox');if(warn)warn.textContent=t('warn');
  const ind=document.getElementById('ind');
  if(ind){[...ind.options].forEach(o=>{o.textContent=o.value?(LANG==='zh-Hant'?o.value:(o.dataset.en||o.value)):t('all_industry')})}
  const set=(id,txt)=>{const e=document.getElementById(id);if(e&&txt!=null)e.textContent=txt};
  set('rotationTitle',t('rotation_title'));
  set('rotationNote',LANG==='zh-Hant'?D.rotation_note:(note('rotation_note')||D.rotation_note));
  set('heatHint',t('heat_hint'));
  set('gradeATitle',LANG==='zh-Hant'?D.grade_a_title:(note('grade_a_title')||D.grade_a_title));
  set('gradeANote',LANG==='zh-Hant'?D.candidate_note:(note('candidate_note')||D.candidate_note));
  set('gradeBTitle',LANG==='zh-Hant'?D.grade_b_title:(note('grade_b_title')||D.grade_b_title));
  set('gradeBNote',LANG==='zh-Hant'?D.grade_b_note:(note('grade_b_note')||D.grade_b_note));
  set('revTitle',t('rev_title'));
  set('trendTitle',t('trend_title'));
  set('trendNote',LANG==='zh-Hant'?(D.trend_note||''):(note('trend_note')||D.trend_note||''));
  set('abandonExplain',t('abandon_explain'));
  set('indLabel',t('industry_filter_label'));
  set('methodSummary',t('method_summary'));
  [['navMarket','nav_market'],['navHeat','nav_heat'],['navTrend','nav_trend'],
   ['navA','nav_a'],['navB','nav_b'],['navRev','nav_rev']]
   .forEach(([id,k])=>set(id,t(k)));
  set('methodNote',LANG==='zh-Hant'?D.method_note:(note('method_note')||D.method_note));
}
function setLang(l){
  LANG=l;localStorage.setItem('wl-lang',l);
  applyStatic();renderList();renderRotation();
  if(window.__liveLang)window.__liveLang();
  if(currentCode)showDetail(currentCode);
  else if(currentTheme&&document.getElementById('theme').style.display!=='none')showTheme(currentTheme);
}
function jumpTo(id){
  // 搜尋中下方區塊整段隱藏，點錨點先清搜尋還原再跳
  const q=document.getElementById('q');
  if(q&&q.value.trim()){q.value='';renderList()}
  const e=document.getElementById(id);
  if(e)e.scrollIntoView({behavior:'smooth',block:'start'})}
function routeHash(){
  const m=location.hash.match(/stock=([^&]+)/);
  if(m){const c=decodeURIComponent(m[1]);
    if(D.stocks[c])showDetail(c);
    else if(poolOutRow(c))openPoolOut(c);
    return}
  const t2=location.hash.match(/theme=([^&]+)/);
  if(t2){showTheme(decodeURIComponent(t2[1]));return}
}
window.addEventListener('hashchange',routeHash);

// ---- 盤中即時刷新（瀏覽器端，每15秒） ----
// 免費公開報價：美股 CNBC restQuote 批次直連（有 CORS、2026-12-23 實測
// 120/120 檔＋S&P/Nasdaq/SOX 全通；Yahoo spark 無 CORS、公開 proxy 當時
// allorigins 逾時/corsproxy 401/codetabs 521，故 Yahoo 只當備援）；
// 台股快照主來源證交所 MIS（伺服器端 fetch_quotes.py 抓，見快照段）；
// 瀏覽器直連備援才是 CNBC（上市股＋加權指數 .TWII，延遲約20分鐘；
// 上櫃 CNBC 無）。TWSE mis 無 CORS
// 標頭、瀏覽器直連被擋，公開 proxy 當時全滅（allorigins 522/corsproxy 401/
// codetabs 521），故 mis 只作平行直連嘗試（能通就用即時價、含上櫃），
// 不再逐一等 proxy 逾時拖慢刷新；合併時同日優先 mis、跨日優先較新日期。
// 更新大盤/熱力圖/卡片現價與漲跌，並用即時報價的開高低收量補上/更新今日K棒
// （頁面資料停在前一交易日時新增一根，詳情頁開著也會同步跳動；
// 均線/EMA9 以今日即時收盤重算）。訊號、紙上紀錄、
// 參考進場/止盈/止損維持收盤資料，不因盤中價改寫。盤外自動停止。
// 15秒抓不到就維持舊價、倒數後重試；連續失敗自動拉長間隔（30/60秒）避免被來源限流。
let liveOn=localStorage.getItem('wl-live')!=='0';
let liveTimer=null,liveTick=null,liveNextAt=null,liveBusy=false,liveState='waiting',liveAt=null,liveProxyIdx=0,liveFailStreak=0;
let liveSource='',liveErrKind='',liveSnapAt='',liveSnapAge=null,liveSnapDate='',liveSnapFull='';
let liveAppliedDate=null; // 已套用的最新報價日期（未宣告會讓 applyLive 丟 ReferenceError、盤中永遠顯示連不上，2026-12-24 修）
let liveTodayCount=0; // 本輪套到今日報價的檔數（覆蓋率低要觸發直連補價）
let baseLastDate=null; // 頁面原始逐檔 last_date（首次 applyLive 前擷取；套價後 last_date 會被改寫，不能拿改寫後的值判新舊）
const appliedDateByCode={}; // 逐檔已套用報價日期（防延遲來源倒退，取代全域 batch/liveApplied 門檻）
function liveErrClassify(e){const m=String((e&&e.message)||e||'');
  if(e&&e.name==='AbortError')return 'timeout';
  if(/HTTP 429/.test(m))return 'rate';
  if(/Failed to fetch|NetworkError|Load failed/i.test(m))return 'blocked';
  if(e&&(e.name==='ReferenceError'||e.name==='TypeError'))return 'error';
  return 'blocked'}
const LIVE_MS=15000;
const livePrev={}; // code -> 昨收（由收盤資料 close/gain 反推，首次固定）
function livePrevClose(code){
  if(livePrev[code]!=null)return livePrev[code];
  const st=D.stocks[code];if(!st||st.close==null||st.gain_pct==null)return null;
  livePrev[code]=st.close/(1+st.gain_pct/100);return livePrev[code];
}
function marketToday(){
  const tz=D.market==='tw'?'Asia/Taipei':'America/New_York';
  const parts=new Intl.DateTimeFormat('en-US',{timeZone:tz,year:'numeric',
    month:'2-digit',day:'2-digit'}).formatToParts(new Date());
  const g=k=>(parts.find(x=>x.type===k)||{}).value;
  return g('year')+'-'+g('month')+'-'+g('day');
}
// 即時補今日K棒：報價日期比最後一根新就新增一根，同日就更新那一根，
// 舊日期（來源延遲/盤外舊報價）不動，避免重複或倒退。
// 開高低優先用來源的今日開高低，並與本頁追蹤到的即時極值取聯集；
// 來源沒給開高低時（備援）用首次即時價當開盤、追蹤高低。
// EMA9/MA5/10/20/60 每次都以「前幾日收盤＋今日即時價」重算，不逐跳累積誤差。
function liveCandle(st,q){
  if(!st||!st.ohlc||!st.ohlc.length||!q||!(q.price>0))return false;
  const date=q.date||(marketOpenNow()?marketToday():null);
  if(!date)return false;
  const rows=st.ohlc,last=rows[rows.length-1];
  if(date<last[0])return false;
  const isNew=date>last[0];
  if(!st._liveOHLC||st._liveOHLC.date!==date)
    st._liveOHLC={date,open:q.open>0?q.open:q.price,high:q.price,low:q.price};
  const tr=st._liveOHLC;
  tr.high=Math.max(tr.high,q.price,q.high>0?q.high:0);
  tr.low=Math.min(tr.low,q.price,q.low>0?q.low:Infinity);
  const r2=v=>Math.round(v*100)/100;
  const open=q.open>0?q.open:tr.open;
  const high=Math.max(open,q.price,tr.high);
  const low=Math.min(open,q.price,tr.low);
  const base=isNew?rows:rows.slice(0,-1);
  const closes=base.map(r=>r[4]);
  const total=(st.offset||0)+base.length; // 含圖表尾段之前的歷史根數
  const ma=n=>{
    if(total+1<n)return NaN;
    const a=closes.slice(-(n-1));a.push(q.price);
    return r2(a.reduce((x,y)=>x+y,0)/a.length);
  };
  const prevEma=base.length?base[base.length-1][6]:null;
  const ema=(prevEma==null||isNaN(prevEma))?q.price:prevEma+0.2*(q.price-prevEma);
  // 指數原始量為0（如加權/SOX）時維持0，避免即時量把量柱比例打亂
  let vol=q.volume>0?q.volume:(isNew?0:last[5]);
  if(st.industry==='指數'&&!last[5])vol=0;
  // KD(9,3,3) 盤中重算：以近9日高低（含今日即時）算 RSV，沿用前一日 K/D 遞迴
  const seg=base.slice(-8);
  const hi9=Math.max(high,...seg.map(r=>r[2])),lo9=Math.min(low,...seg.map(r=>r[3]));
  const rsv=hi9===lo9?50:(q.price-lo9)/(hi9-lo9)*100;
  const pk=base.length&&base[base.length-1][11]!=null?base[base.length-1][11]:50;
  const pd=base.length&&base[base.length-1][12]!=null?base[base.length-1][12]:50;
  const kk=Math.round((pk*2/3+rsv/3)*10)/10;
  const dd=Math.round((pd*2/3+kk/3)*10)/10;
  const row=[date,r2(open),r2(high),r2(low),r2(q.price),Math.round(vol||0),
    r2(ema),ma(5),ma(10),ma(20),ma(60),kk,dd];
  if(isNew)rows.push(row);else rows[rows.length-1]=row;
  st.last_date=date;st._liveDate=date;
  if(st.spark&&st.spark.length){
    if(isNew){st.spark.push(r2(q.price));st.spark=st.spark.slice(-30)}
    else st.spark[st.spark.length-1]=r2(q.price);
  }
  return true;
}
function marketClock(){
  const tz=D.market==='tw'?'Asia/Taipei':'America/New_York';
  const parts=new Intl.DateTimeFormat('en-US',{timeZone:tz,weekday:'short',
    hour:'2-digit',minute:'2-digit',hour12:false}).formatToParts(new Date());
  const g=k=>(parts.find(x=>x.type===k)||{}).value;
  return {wd:g('weekday'),mins:(+g('hour')%24)*60+(+g('minute'))};
}
function marketOpenNow(){
  const {wd,mins}=marketClock();
  if(['Sat','Sun'].includes(wd))return false;
  if(D.market!=='tw')return mins>=570&&mins<=965;
  // 股票盤 09:00-13:35；台指期日盤 08:45 起、夜盤 15:00-05:00 也刷新
  if(mins>=525&&mins<=815)return true;
  if(mins>=900)return true;
  if(wd!=='Mon'&&mins<=300)return true;
  return false;
}
function stockOpenNow(){
  // 只算股票盤（台股 09:00-13:35、美股 09:30-16:05 ET），不含台指期夜盤。
  // 收盤後狀態列與直連補價用這個判：夜盤時段股票已收盤，畫面要停在
  // 當天收盤快照，不能因為台指期還在交易就顯示「盤中」或拿延遲直連
  // 價覆寫收盤價（2026-12-28 19:06 加權停在前一交易日 +2.06% 實例）。
  const {wd,mins}=marketClock();
  if(['Sat','Sun'].includes(wd))return false;
  return D.market==='tw'?(mins>=540&&mins<=815):(mins>=570&&mins<=965);
}
function mainQuoteDate(quotes){
  // 整批報價的主交易日：排除台指期（夜盤日期是次一交易日，
  // 2026-12-28 晚快照 123 檔 12/28、TXF 1 檔 12/29）後，取有
  // 至少 3 檔的最新日期；不足 3 檔才退回眾數（防單一未來日期
  // 雜訊）。不能只用眾數：開盤初期延遲來源多數還停昨收、今日
  // 報價是少數（2026-12-30 09:10 快照 93 檔 12/29、31 檔
  // 12/30），眾數會把主交易日判成昨天，標頭/過舊警告/回補
  // 全跟著錯判，今日價明明套上了卻看起來沒更新。
  const cnt={};
  for(const [code,q] of Object.entries(quotes||{}))
    if(code!=='TXF'&&q&&q.date)cnt[q.date]=(cnt[q.date]||0)+1;
  const dates=Object.keys(cnt).sort();
  for(let i=dates.length-1;i>=0;i--)
    if(cnt[dates[i]]>=3)return dates[i];
  let best=null;
  for(const d of dates)
    if(!best||cnt[d]>cnt[best]||(cnt[d]===cnt[best]&&d>best))best=d;
  return best;
}
const LIVE_PROXIES=[u=>u,
  u=>'https://api.allorigins.win/raw?url='+encodeURIComponent(u),
  u=>'https://corsproxy.io/?url='+encodeURIComponent(u),
  u=>'https://api.codetabs.com/v1/proxy?quest='+encodeURIComponent(u)];
async function liveFetchJSON(url){
  // 從上次成功的 proxy 開始試；全部失敗丟錯，呼叫端維持收盤資料並稍後重試
  let lastErr=null;
  for(let i=0;i<LIVE_PROXIES.length;i++){
    const idx=(liveProxyIdx+i)%LIVE_PROXIES.length;
    try{
      const ctl=new AbortController();const to=setTimeout(()=>ctl.abort(),12000);
      const r=await fetch(LIVE_PROXIES[idx](url),{signal:ctl.signal,cache:'no-store'});
      clearTimeout(to);
      if(!r.ok)throw new Error('HTTP '+r.status);
      const j=await r.json();liveProxyIdx=idx;return j;
    }catch(e){lastErr=e}
  }
  throw lastErr||new Error('live fetch failed');
}
async function fetchLiveCNBC(symbols){
  // CNBC restQuote：一次 40 檔、直連有 CORS（Access-Control-Allow-Origin: *）
  const out={};
  for(let i=0;i<symbols.length;i+=40){
    const chunk=symbols.slice(i,i+40);
    const ctl=new AbortController();const to=setTimeout(()=>ctl.abort(),12000);
    let j;
    try{
      const r=await fetch('https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols='
        +encodeURIComponent(chunk.join('|'))
        +'&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json',
        {signal:ctl.signal,cache:'no-store'});
      if(!r.ok)throw new Error('HTTP '+r.status);
      j=await r.json();
    }finally{clearTimeout(to)}
    const num=v=>{const n=parseFloat(String(v==null?'':v).replace(/,/g,''));return isFinite(n)?n:null};
    for(const q of (((j||{}).FormattedQuoteResult||{}).FormattedQuote||[])){
      const price=num(q.last),prev=num(q.previous_day_closing),vol=num(q.volume);
      if(q.symbol&&price!=null&&price>0)
        out[q.symbol]={price,prev:prev>0?prev:null,
          open:num(q.open),high:num(q.high),low:num(q.low),
          volume:vol>0?vol:null,
          date:q.last_time?String(q.last_time).slice(0,10):null,
          time:q.last_time?((String(q.last_time).match(/(\d{2}):(\d{2})/)||[]).slice(1).join(':')||null):null,
          amount:vol>0?price*vol:null};
    }
  }
  return out;
}
// ---- 頁面端分時回填（CNBC chart 1D）----
// 快照過舊改直連時，價格有跳但 series 從 1 點累積、<5 點只能畫點
// （2026-12-29 美股實例）。CNBC harmony 1D 實測有 CORS
// （Access-Control-Allow-Origin: *，指數/個股皆可；櫃買 .TWOII
// 回空、台指期無代碼，這兩者維持快照累積＋畫點標示）。Yahoo
// spark 無 CORS（實測無 ACAO 標頭），只能靠 proxy 當備援。
// 1D 是 1 分鐘棒、單檔約 70–330KB，故只回填稀疏者、指數與趨勢
// 股優先、每輪上限 40 檔、並行 4、同檔 10 分鐘內不重抓；其餘
// 個股在後續刷新輪次或點開詳情時補齊，不一次轟 120 檔。
const cnbcIntraAttempt={};
let cnbcIntraBusy=false;
function cnbcIntraSymbol(code){
  if(D.market==='tw'){
    const idx={'^TWII':'.TWII','^TW50':'.FTSETW50'};
    if(idx[code])return idx[code];
    const st=D.stocks[code];
    if(!st||st.industry==='指數')return null; // 櫃買/TXF 無 CNBC 1D
    return (st.yahoo||'').endsWith('.TWO')?null:code+'-TW'; // 上櫃查不到
  }
  const idx={'^GSPC':'.SPX','^IXIC':'.IXIC','^SOX':'.SOX'};
  return idx[code]||code;
}
function marketDateHM(ms){
  const tz=D.market==='tw'?'Asia/Taipei':'America/New_York';
  const parts=new Intl.DateTimeFormat('en-US',{timeZone:tz,year:'numeric',
    month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',
    hour12:false}).formatToParts(new Date(ms));
  const g=k=>(parts.find(x=>x.type===k)||{}).value;
  return {date:g('year')+'-'+g('month')+'-'+g('day'),
    hm:String(+g('hour')%24).padStart(2,'0')+':'+g('minute')};
}
function seriesSparse(code){
  const pts=seriesPts(code),win=fixedSessionWin();
  if(pts.length<5)return true;
  if(hmMin(pts[0][0])>win[0]+30)return true;
  return pts.some((pt,i)=>i>0&&hmMin(pt[0])-hmMin(pts[i-1][0])>20);
}
async function fetchCNBCIntra(code){
  const sym=cnbcIntraSymbol(code);
  if(!sym)return false;
  const ctl=new AbortController();const to=setTimeout(()=>ctl.abort(),12000);
  let j;
  try{
    const r=await fetch('https://ts-api.cnbc.com/harmony/app/charts/1D.json?symbol='
      +encodeURIComponent(sym),{signal:ctl.signal,cache:'no-store'});
    if(!r.ok)throw new Error('HTTP '+r.status);
    j=await r.json();
  }finally{clearTimeout(to)}
  const bars=((j||{}).barData||{}).priceBars||[];
  const win=fixedSessionWin(),today=marketToday();
  const byDate={};
  for(const b of bars){
    const ms=+b.tradeTimeinMills,close=parseFloat(b.close);
    if(!ms||!(close>0))continue;
    const {date,hm}=marketDateHM(ms);
    if(date>today)continue;
    const mins=hmMin(hm);
    if(mins<win[0]||mins>win[1])continue; // 只留正式時段，盤前/盤後不收
    (byDate[date]=byDate[date]||[]).push(
      {mins,close,vol:parseFloat(b.volume)||0});
  }
  const dates=Object.keys(byDate).sort();
  if(!dates.length)return false;
  const d=dates[dates.length-1];
  const cur=intraSeries[code];
  if(cur&&cur.d>d)return false; // 已有較新序列不倒退
  // 1 分鐘棒降採樣成 5 分鐘點（桶內最後收盤、量累加成累計量），
  // 與快照 series 契約一致；指數量=0 記 null 不畫假量柱
  const buckets={};
  for(const bar of byDate[d]){
    const key=Math.floor(bar.mins/5)*5;
    const bk=buckets[key]=buckets[key]||{close:bar.close,vol:0};
    bk.close=bar.close;bk.vol+=bar.vol;
  }
  let cum=0;
  const pts=Object.keys(buckets).map(Number).sort((a,b)=>a-b).map(key=>{
    cum+=buckets[key].vol;
    return [minHM(key),Math.round(buckets[key].close*100)/100,
      cum>0?Math.round(cum):null];
  });
  if(pts.length<2)return false;
  storeSeries({[code]:{d,s:minHM(win[0]),e:minHM(win[1]),p:pts}});
  return true;
}
async function maybeBackfillCNBCIntra(extraCode){
  // 稀疏才回填：指數→趨勢16→目前詳情→其餘個股，每輪上限 40 檔。
  // 觸發時機：快照/直連套價後（liveRefresh）與點開詳情時。
  if(cnbcIntraBusy)return;
  const today=marketToday();
  const want=code=>{
    if(!cnbcIntraSymbol(code))return false;
    const sr=intraSeries[code];
    if(sr&&sr.d!==today)return false; // 只補今日；舊日序列不動
    if(!sr&&!liveQuoteInfo[code])return false; // 尚無今日價不先抓
    if(!seriesSparse(code))return false;
    const last=cnbcIntraAttempt[code]||0;
    return Date.now()-last>=600000; // 同檔 10 分鐘節流（含失敗）
  };
  const prio=[...D.indices.map(x=>x.code),
    ...(D.trend16||[]).map(x=>x.code),
    ...(extraCode?[extraCode]:[]),
    ...(currentCode?[currentCode]:[]),
    ...Object.keys(D.stocks)];
  const queue=[...new Set(prio)].filter(want).slice(0,40);
  if(!queue.length)return;
  cnbcIntraBusy=true;
  let filled=0;
  try{
    for(let i=0;i<queue.length;i+=4){
      const chunk=queue.slice(i,i+4);
      const rs=await Promise.all(chunk.map(async code=>{
        cnbcIntraAttempt[code]=Date.now();
        try{return await fetchCNBCIntra(code)}catch(e){return false}
      }));
      filled+=rs.filter(Boolean).length;
    }
  }finally{cnbcIntraBusy=false}
  if(filled){
    renderIndices();renderList();
    if(currentCode&&document.getElementById('detail')
        &&document.getElementById('detail').style.display!=='none')
      drawIntra(currentCode);
  }
}

async function fetchLiveTV(codes){
  // TradingView scanner 備援（2026-12-24 實測：POST text/plain 簡單請求免 preflight、
  // 回 Access-Control-Allow-Origin 允許跨站；美股/台股含上櫃皆有開高低收量與
  // update_time；可能延遲，狀態列會標備援來源）。CNBC 被瀏覽器擋下時改走這條。
  const market=D.market==='tw'?'taiwan':'america';
  const tz=D.market==='tw'?'Asia/Taipei':'America/New_York';
  const out={};
  const put=(code,d)=>{
    const price=d[1];if(!(price>0))return;
    const chg=d[6];
    let date=null,time=null;
    if(d[7]){const parts=new Intl.DateTimeFormat('en-US',{timeZone:tz,year:'numeric',
      month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false})
      .formatToParts(new Date(d[7]*1000));
      const g=k=>(parts.find(x=>x.type===k)||{}).value;
      date=g('year')+'-'+g('month')+'-'+g('day');
      time=String(+g('hour')%24).padStart(2,'0')+':'+g('minute')}
    if(code==='TXF'){const nt=new Date(new Date().toLocaleString('en-US',{timeZone:'Asia/Taipei'}));
      if(nt.getHours()>=15){nt.setDate(nt.getDate()+1);
        while([0,6].includes(nt.getDay()))nt.setDate(nt.getDate()+1)}
      date=nt.getFullYear()+'-'+String(nt.getMonth()+1).padStart(2,'0')+'-'+String(nt.getDate()).padStart(2,'0')}
    out[code]={price,prev:(chg!=null&&chg>-100)?price/(1+chg/100):null,
      open:d[2]>0?d[2]:null,high:d[3]>0?d[3]:null,low:d[4]>0?d[4]:null,
      volume:d[5]>0?d[5]:null,date,time,amount:d[5]>0?price*d[5]:null};
  };
  const post=async payload=>{
    const ctl=new AbortController();const to=setTimeout(()=>ctl.abort(),12000);
    try{
      const r=await fetch('https://scanner.tradingview.com/'+(payload.symbols?'global':market)+'/scan',
        {method:'POST',headers:{'Content-Type':'text/plain'},
         body:JSON.stringify(payload),signal:ctl.signal,cache:'no-store'});
      if(!r.ok)throw new Error('HTTP '+r.status);
      return await r.json();
    }finally{clearTimeout(to)}
  };
  const cols=['name','close','open','high','low','volume','change','update_time'];
  if(D.market==='tw'){
    // 台股用交易所前綴 tickers（2026-12-29 實測 TWSE:/TPEX: 全回、ACAO 反射
    // origin；上市延遲15分、上櫃 streaming）。text/plain 簡單請求免 preflight。
    const tick=codes.map(c=>(((D.stocks[c]||{}).yahoo||'').endsWith('.TWO')
      ?'TPEX:':'TWSE:')+c);
    for(let i=0;i<tick.length;i+=60){
      const j=await post({symbols:{tickers:tick.slice(i,i+60),query:{types:[]}},
        columns:cols});
      for(const row of (j.data||[]))if(row.s)put(row.s.split(':')[1],row.d);
    }
  }else for(let i=0;i<codes.length;i+=60){
    const j=await post({filter:[{left:'name',operation:'in_range',
      right:codes.slice(i,i+60)}],columns:cols,range:[0,80]});
    for(const row of (j.data||[]))if(row.d&&row.d[0])put(row.d[0],row.d);
  }
  const idx=D.market==='tw'?{'^TWII':'TWSE:IX0001','^TW50':'FTSE:TW50','^TWOII':'TPEX:IX0043','TXF':'TAIFEX:TXF1!'}
    :{'^GSPC':'SP:SPX','^IXIC':'NASDAQ:IXIC','^SOX':'NASDAQ:SOX'};
  try{
    const j=await post({symbols:{tickers:Object.values(idx),query:{types:[]}},
      columns:cols});
    const rev={};for(const [c,t] of Object.entries(idx))rev[t]=c;
    for(const row of (j.data||[]))if(rev[row.s])put(rev[row.s],row.d);
  }catch(e){/* 指數抓不到不影響個股 */}
  return out;
}
async function fetchLiveEastmoneyTWII(){
  // 東方財富 push2：加權指數近即時（約數十秒）且 ACAO 反射 origin，
  // 2026-12-29 盤中實測與 MIS 同步；台股個股只有前一日資料，不用。
  // 編號子網域輪替（主機名常 502），ut 為其網頁公開 token、可能輪替。
  for(const sub of ['82','48','1','push2']){
    try{
      const ctl=new AbortController();const to=setTimeout(()=>ctl.abort(),6000);
      let j;
      try{
        const r=await fetch('https://'+sub+'.push2.eastmoney.com/api/qt/ulist.np/get'
          +'?ut=fa5fd1943c7b386f172d6893dbfba10b&fltt=2'
          +'&fields=f12,f13,f2,f3,f15,f16,f17,f18&secids=100.TWII',
          {signal:ctl.signal,cache:'no-store'});
        if(!r.ok)throw new Error('HTTP '+r.status);
        j=await r.json();
      }finally{clearTimeout(to)}
      const d=((j||{}).data||{}).diff;
      const row=Array.isArray(d)?d[0]:d&&d['0'];
      if(row&&row.f2>0&&row.f18>0)
        return {'^TWII':{price:row.f2,prev:row.f18,open:row.f17>0?row.f17:null,
          high:row.f15>0?row.f15:null,low:row.f16>0?row.f16:null,volume:null,
          date:marketToday(),time:null,amount:null}};
    }catch(e){/* 換子網域 */}
  }
  return {};
}
async function fetchLiveSnapshot(){
  // 同源快照優先（2026-12-24）：使用者瀏覽器/網路會擋跨域報價網域
  // （CNBC/TradingView 直連都失敗），改由 GitHub Actions 伺服器端約每5分鐘
  // 抓價寫成網站同源 quotes_{tw,us}.json，瀏覽器只讀自己網站的檔案。
  // 快照年齡 <=90 分鐘且檔數過半才用（GitHub 排程常延遲，20 分鐘門檻
  // 會讓快照明明在、卻被判太舊而掉回被擋的直連；年齡會標在狀態列）；
  // 例外：快照主報價日期比頁面收盤資料日期新（例如已收盤、每日
  // 重建還沒跑，頁面停在前一交易日）時不設年齡上限：那份就是最後
  // 交易日的收盤結果，再舊也要套上停在當天收盤，不能因快照產生
  // 時間久了就丟棄、退回更舊的頁面收盤（長假/排程延遲都一樣）。
  // 太舊/抓不到回 null，盤中改走直連來源。
  const ctl=new AbortController();const to=setTimeout(()=>ctl.abort(),8000);
  let j;
  try{
    const r=await fetch('quotes_'+D.market+'.json?t='+Date.now(),
      {signal:ctl.signal,cache:'no-store'});
    if(!r.ok)return null;
    j=await r.json();
  }catch(e){return null}finally{clearTimeout(to)}
  if(j)storeSeries(j.series);
  if(!j||!j.quotes||!j.generated_at_utc)return null;
  const ageMin=(Date.now()-Date.parse(j.generated_at_utc))/60000;
  const stocks=Object.values(D.stocks).filter(s=>s.industry!=='指數');
  const have=stocks.filter(s=>j.quotes[s.code]).length;
  const snapDate=mainQuoteDate(j.quotes)||'';
  const newerThanPage=snapDate&&D.data_date&&snapDate>D.data_date;
  const ageLimit=newerThanPage?Infinity:90;
  // 就算快照太舊不能套價，也要記下它的產生時間/年齡：狀態列才能正確
  // 診斷「快照停在何時（排程未產出新快照）」，而不是誤報瀏覽器擋來源
  // （2026-12-28 週一盤中快照停在週日、頁面卻顯示來源被擋的實例）。
  liveSnapFull=String(j.generated_at_taipei||'').slice(0,16);
  liveSnapAt=liveSnapFull.slice(11,16);
  liveSnapAge=Math.max(0,Math.round(ageMin));
  liveSnapDate=snapDate;
  if(!(ageMin>=-1&&ageMin<=ageLimit)||have<stocks.length/2)return null;
  return j.quotes;
}
async function fetchLiveTW(){
  const codes=Object.values(D.stocks).filter(s=>s.industry!=='指數');
  const listed=codes.filter(s=>!(s.yahoo||'').endsWith('.TWO'));
  const bySrc={};
  // CNBC 直連備援：上市股＋加權指數（直連有 CORS，延遲約20分鐘）
  const cnbcP=(async()=>{
    try{
      const raw=await fetchLiveCNBC([...listed.map(s=>s.code+'-TW'),'.TWII','.FTSETW50']);
      const o={};
      for(const s of listed){const q=raw[s.code+'-TW'];if(q)o[s.code]=q}
      if(raw['.TWII'])o['^TWII']=raw['.TWII'];
      if(raw['.FTSETW50'])o['^TW50']=raw['.FTSETW50'];
      bySrc.cnbc=o;
    }catch(e){bySrc.cnbc={}}
  })();
  // TWSE mis 平行直連嘗試（無 CORS 通常被瀏覽器擋、快速失敗不拖慢；
  // 若環境能通則即時價優先，且上櫃只有這條路）
  const misP=(async()=>{
    try{
      const ex=codes.map(s=>((s.yahoo||'').endsWith('.TWO')?'otc_':'tse_')+s.code+'.tw')
        .concat(['tse_t00.tw','tse_TW50.tw','otc_o00.tw']).join('|');
      const ctl=new AbortController();const to=setTimeout(()=>ctl.abort(),6000);
      let j;
      try{
        const r=await fetch('https://mis.twse.com.tw/stock/api/getStockInfo.jsp?ex_ch='
          +encodeURIComponent(ex)+'&json=1&delay=0',
          {signal:ctl.signal,cache:'no-store'});
        if(!r.ok)throw new Error('HTTP '+r.status);
        j=await r.json();
      }finally{clearTimeout(to)}
      const o={};
      for(const m of (j.msgArray||[])){
        const price=parseFloat(m.z),prev=parseFloat(m.y);
        const num=v=>{const n=parseFloat(v);return isFinite(n)&&n>0?n:null};
        const lots=parseFloat(m.v); // v=累計成交量（張）
        const code={'t00':'^TWII','TW50':'^TW50','o00':'^TWOII'}[m.c]||m.c;
        if(code&&isFinite(price)&&price>0)
          o[code]={price,prev:isFinite(prev)&&prev>0?prev:null,
            open:num(m.o),high:num(m.h),low:num(m.l),
            volume:isFinite(lots)&&lots>0?lots*1000:null,
            date:m.d&&m.d.length===8?m.d.slice(0,4)+'-'+m.d.slice(4,6)+'-'+m.d.slice(6,8):null,
            time:m.t&&/^\d{2}:\d{2}/.test(m.t)?m.t.slice(0,5):null,
            amount:isFinite(lots)?price*lots*1000:null};
      }
      bySrc.mis=o;
    }catch(e){bySrc.mis={}}
  })();
  const tvP=(async()=>{
    try{bySrc.tv=await fetchLiveTV(codes.map(s=>s.code))}
    catch(e){bySrc.tv={};bySrc.tvErr=e}
  })();
  const emP=(async()=>{
    try{bySrc.em=await fetchLiveEastmoneyTWII()}catch(e){bySrc.em={}}
  })();
  await Promise.all([cnbcP,misP,tvP,emP]);
  // 合併優先序：同日 mis（即時）> CNBC（延遲約20分）> TradingView 備援（含上櫃）；
  // 日期較新者優先，避免舊報價蓋掉新報價
  const out={};
  for(const src of ['tv','cnbc','em','mis'])
    for(const [code,q] of Object.entries(bySrc[src]||{})){
      const cur=out[code];
      if(!cur||!cur.date||(q.date&&q.date>=cur.date))out[code]=q;
    }
  // Yahoo 備援（無 CORS、靠公開 proxy，成功率低）：CNBC/TV 今日價不足
  // 半數時才試（例如快照停更且直連來源還停在昨收），補上櫃與上市。
  const todayStr=marketToday();
  const todayCount=Object.values(out).filter(q=>q.date&&q.date>=todayStr).length;
  if(todayCount<codes.length/2){
    try{
      const symOf=s=>s.yahoo||(s.code+'.TW');
      const symToCode={};for(const s of codes)symToCode[symOf(s)]=s.code;
      const raw=await fetchLiveYahoo(codes.map(symOf),symToCode);
      for(const s of codes){const q=raw[symOf(s)];
        if(q&&(!out[s.code]||(q.date&&(!out[s.code].date||q.date>out[s.code].date))))
          out[s.code]=q;}
    }catch(e){/* Yahoo 備援失敗不影響其他來源 */}
  }
  const nMis=Object.keys(bySrc.mis||{}).length,nCnbc=Object.keys(bySrc.cnbc||{}).length,
        nTv=Object.keys(bySrc.tv||{}).length;
  liveSource=nMis>=codes.length/2?'TWSE':(nCnbc>=codes.length/2?'CNBC'
    :(nTv?'backup':''));
  if(!Object.keys(out).length&&bySrc.tvErr)throw bySrc.tvErr;
  return out;
}
async function fetchLiveYahoo(symbols,symToCode){
  // Yahoo spark 無 CORS、靠公開 proxy（成功率低）；通的時候除了
  // 現價，也把 5 分鐘分時點存進 intraSeries 回填走勢（symToCode
  // 給 Yahoo 代號→頁面代號對照），不只取最後價格
  const out={};
  for(let i=0;i<symbols.length;i+=25){
    const chunk=symbols.slice(i,i+25);
    const j=await liveFetchJSON('https://query2.finance.yahoo.com/v7/finance/spark?symbols='
      +encodeURIComponent(chunk.join(','))+'&range=1d&interval=5m');
    for(const r of ((j.spark||{}).result||[])){
      const resp=(r.response||[])[0];if(!resp)continue;
      const meta=resp.meta||{};
      let price=meta.regularMarketPrice;
      if(price==null){const cl=(((resp.indicators||{}).quote||[])[0]||{}).close||[];
        for(let k=cl.length-1;k>=0;k--)if(cl[k]!=null){price=cl[k];break}}
      if(r.symbol&&price!=null&&price>0){
        const q0=(((resp.indicators||{}).quote||[])[0]||{});
        const vals=a=>(a||[]).filter(v=>v!=null&&v>0);
        const os=vals(q0.open),hs=vals(q0.high),ls=vals(q0.low),vs=vals(q0.volume);
        let date=null,time=null;
        if(meta.regularMarketTime){
          const tz=D.market==='tw'?'Asia/Taipei':'America/New_York';
          const parts=new Intl.DateTimeFormat('en-US',{timeZone:tz,year:'numeric',
            month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false})
            .formatToParts(new Date(meta.regularMarketTime*1000));
          const g=k=>(parts.find(x=>x.type===k)||{}).value;
          date=g('year')+'-'+g('month')+'-'+g('day');
          time=String(+g('hour')%24).padStart(2,'0')+':'+g('minute');
        }
        out[r.symbol]={price,prev:meta.chartPreviousClose||meta.previousClose||null,
          open:os.length?os[0]:null,high:hs.length?Math.max(...hs):null,
          low:ls.length?Math.min(...ls):null,
          volume:vs.length?vs.reduce((a,b)=>a+b,0):null,date,time,
          amount:vs.length?price*vs.reduce((a,b)=>a+b,0):null};
        // 分時點存入 intraSeries（只留正式時段、最新日期）
        const code=symToCode&&symToCode[r.symbol];
        if(code&&Array.isArray(resp.timestamp)){
          const win=fixedSessionWin(),byDate={};
          let cum=0;
          resp.timestamp.forEach((ts,i)=>{
            const close=(q0.close||[])[i];
            if(!(close>0))return;
            const dh=marketDateHM(ts*1000);
            if(hmMin(dh.hm)<win[0]||hmMin(dh.hm)>win[1])return;
            const v=(q0.volume||[])[i];
            cum+=v>0?v:0;
            (byDate[dh.date]=byDate[dh.date]||[]).push(
              [dh.hm,Math.round(close*100)/100,cum>0?Math.round(cum):null]);
          });
          const ds=Object.keys(byDate).sort();
          if(ds.length){
            const d=ds[ds.length-1];
            if(byDate[d].length>=2)
              storeSeries({[code]:{d,s:minHM(win[0]),e:minHM(win[1]),
                p:byDate[d]}});
          }
        }
      }
    }
  }
  return out;
}
const CNBC_INDEX={'^GSPC':'.SPX','^IXIC':'.IXIC','^SOX':'.SOX'};
async function fetchLiveUS(){
  const stocks=Object.values(D.stocks).filter(s=>s.industry!=='指數');
  const out={};let cnbcErr=null;
  // 主來源 CNBC 直連（代號與頁面相同，BRK.B 亦可；指數用 .SPX/.IXIC/.SOX）
  try{
    const raw=await fetchLiveCNBC([...stocks.map(s=>s.code),
      ...Object.values(CNBC_INDEX)]);
    for(const s of stocks){const q=raw[s.code];if(q)out[s.code]=q}
    for(const [code,sym] of Object.entries(CNBC_INDEX))
      if(raw[sym])out[code]=raw[sym];
  }catch(e){cnbcErr=e}
  const have=()=>stocks.filter(s=>out[s.code]).length;
  if(have()>=stocks.length/2){liveSource='CNBC';return out}
  // 備援一：TradingView scanner（瀏覽器可直連、含開高低收量，可能延遲）
  let tvErr=null;
  try{
    const raw=await fetchLiveTV(stocks.map(s=>s.code));
    for(const [code,q] of Object.entries(raw))if(!out[code])out[code]=q;
  }catch(e){tvErr=e}
  if(have()>=stocks.length/2){
    liveSource=have()&&Object.keys(out).length&&cnbcErr?'backup':'backup';
    return out;
  }
  // 備援二：Yahoo spark（無 CORS，靠公開 proxy，成功率低，只當最後手段）
  try{
    const syms=Object.values(D.stocks).map(s=>(s.yahoo||s.code).replace('.','-'));
    const symToCode={};
    for(const s of Object.values(D.stocks))
      symToCode[(s.yahoo||s.code).replace('.','-')]=s.code;
    const raw=await fetchLiveYahoo([...new Set(syms)],symToCode);
    for(const s of Object.values(D.stocks)){
      const q=raw[(s.yahoo||s.code).replace('.','-')];
      if(q&&!out[s.code])out[s.code]=q;
    }
  }catch(e){if(!have())throw tvErr||cnbcErr||e}
  if(have())liveSource='backup';
  return out;
}
function applyLive(quotes){
  let n=0;
  // 主交易日（眾數日期）只用來記 liveAppliedDate 標頭，不再當全域
  // 門檻：台指期夜盤日期是次一交易日（2026-12-28 實例），且落後
  // 指數的較新快照價不該被其他檔的日期擋掉。新舊改逐檔判斷。
  const batchDate=mainQuoteDate(quotes);
  if(!baseLastDate){
    baseLastDate={};
    for(const [code,st] of Object.entries(D.stocks))
      if(st&&st.last_date)baseLastDate[code]=st.last_date;
    for(const x of D.indices)
      if(x.last_date&&!baseLastDate[x.code])baseLastDate[x.code]=x.last_date;
  }
  // 股票盤中只接受今日報價：延遲來源開盤初期還回昨收時不覆寫、
  // 不算刷新成功，避免狀態列顯示已更新但價格其實沒跳。
  // 台指期夜盤（股票已收盤）不套這個限制，收盤快照照常套用。
  const openNow=stockOpenNow();
  const today=openNow?marketToday():null;
  // 逐檔以自身原始 last_date 判：報價日未新於該檔收盤資料日，
  // 頁面本體已是該日正式收盤，不得再套快照重算（CNBC 盤外 prev
  // 退化成 price 會把漲跌覆寫成 0%，2026-12-24 美股實例）。
  // 但指數日線落後全域 data_date 時（如台灣50停 12/28、全域
  // 12/29），快照 12/29 收盤價比它自身 last_date 新，必須套用，
  // 不能用全域 data_date 擋掉（2026-12-29 實例）。另以逐檔
  // appliedDateByCode 防延遲來源把已套用的日期倒退。
  const fresh=(q,code)=>{
    if(!q||!(q.price>0))return false;
    if(!q.date)return true;
    const base=baseLastDate[code]||D.data_date;
    if(base&&q.date<=base)return false;
    if(today&&q.date<today)return false;
    const applied=appliedDateByCode[code];
    if(applied&&q.date<applied)return false;
    return true;
  };
  // 無日期報價的防呆：盤外 prev==price 視為昨收欄位退化，改用頁面
  // 收盤資料反推的昨收，避免同樣算出 0%。有日期且新於該檔資料日
  // 者 prev==price 是真的平盤收盤（如 2330 收 2120、昨收 2120），
  // 必須照用，否則會用舊收盤反推、漲跌變回前一交易日的數字。
  // prev 缺失且報價日新於該檔資料日時，昨收基準是該檔最後收盤
  // （落後指數補上次一交易日收盤時即為精確昨收），不用更舊的反推值。
  const prevOf=(q,code)=>{
    if(q.prev&&!(q.prev===q.price&&!q.date&&!openNow))return q.prev;
    const st=D.stocks[code],base=baseLastDate[code];
    if(q.date&&base&&q.date>base&&st&&st.close>0
        &&(!appliedDateByCode[code]||appliedDateByCode[code]<=base)){
      if(livePrev[code]==null)livePrev[code]=st.close;
      return st.close;
    }
    return livePrevClose(code);
  };
  liveTodayCount=0;
  for(const code of new Set([...Object.keys(D.stocks),
      ...D.indices.map(x=>x.code)])){
    const q=quotes[code];if(!fresh(q,code))continue;
    if(today&&q.date===today)liveTodayCount++;
    const prevP=lastLivePrice[code];
    if(prevP!=null&&q.price!==prevP)
      flashMap[code]={dir:q.price>prevP?'up':'down',at:Date.now()};
    lastLivePrice[code]=q.price;
    const qDate=q.date||marketToday(),old=liveQuoteInfo[code];
    const sameDay=old&&old.date===qDate;
    liveQuoteInfo[code]={price:q.price,prev:prevOf(q,code),
      open:q.open>0?q.open:(sameDay?old.open:null)||q.price,
      high:Math.max(q.high>0?q.high:0,sameDay&&old.high?old.high:0,q.price),
      low:Math.min(q.low>0?q.low:Infinity,sameDay&&old.low?old.low:Infinity,q.price),
      time:quoteHM(q),date:qDate};
    if(q.date&&(!appliedDateByCode[code]
        ||q.date>appliedDateByCode[code]))
      appliedDateByCode[code]=q.date;
    appendIntra(code,q);
  }
  const upd=(obj,code)=>{
    const q=quotes[code];if(!fresh(q,code))return;
    const prev=prevOf(q,code);
    obj.close=Math.round(q.price*100)/100;
    if(prev)obj.gain_pct=Math.round((q.price/prev-1)*10000)/100;
    // 指數卡 last_date 跟著套用日期走：落後標示在快照收盤價
    // 套上後消失，不會價格已是新收盤、卡片還寫資料落後
    if(q.date&&(!obj.last_date||q.date>obj.last_date))
      obj.last_date=q.date;
    n++;
  };
  for(const code of Object.keys(D.stocks)){
    upd(D.stocks[code],code);
    if(fresh(quotes[code],code))liveCandle(D.stocks[code],quotes[code]);
  }
  for(const x of D.indices)upd(x,x.code);
  for(const lst of [D.trend16,D.reversal,D.top_scores])
    for(const x of (lst||[]))upd(x,x.code);
  // A/B 候選卡的 close 是訊號日收盤，不覆寫；只在熱力圖/趨勢/右下角顯示現價
  for(const r of (D.rotation||[])){
    for(const m of (r.member_rows||[])){
      const q=quotes[m.code];if(!fresh(q,m.code))continue;
      const prev=prevOf(q,m.code);
      if(prev)m.gain_pct=Math.round((q.price/prev-1)*10000)/100;
      if(q.amount)m.amount=q.amount;
    }
    const gs=(r.member_rows||[]).map(m=>m.gain_pct).filter(v=>v!=null);
    if(gs.length){r.avg_pct=Math.round(gs.reduce((a,b)=>a+b,0)/gs.length*100)/100;
      r.up=gs.filter(v=>v>0).length}
  }
  // 已套用日期記主交易日，不記台指期夜盤的次日，否則下一輪刷新
  // 當天收盤報價會被 liveAppliedDate 擋掉、標頭快照日期也多一天
  if(n&&batchDate&&(!liveAppliedDate||batchDate>liveAppliedDate))
    liveAppliedDate=batchDate;
  return n;
}
function liveStatusRender(){
  const el=document.getElementById('liveStatus');if(!el)return;
  const dot=document.getElementById('liveDot');
  const open=marketOpenNow(); // 含台指期夜盤：圓點/倒數照常
  const stockOpen=stockOpenNow(); // 股票盤：收盤狀態文字用這個判
  if(dot)dot.className='dot'+((liveOn&&open)?' on':'');
  const btn=document.getElementById('liveToggle');
  if(btn){btn.textContent=t('live_title')+'：'+(liveOn?t('live_on'):t('live_off'));
    btn.className=liveOn?'on':''}
  const nowBtn=document.getElementById('liveNow');if(nowBtn)nowBtn.textContent=t('live_now');
  const note=document.getElementById('liveNote');if(note)note.textContent=t(D.market==='tw'?'live_note_tw':'live_note');
  updateSparkViewButtons();
  // 收盤後已套用比頁面收盤資料新的快照：標頭補上快照日期，
  // 避免只看「資料日期」以為還停在舊收盤（訊號仍以收盤資料為準）
  const sub=document.getElementById('pageSub');
  if(sub&&liveAppliedDate&&D.data_date&&liveAppliedDate>D.data_date)
    sub.textContent=t('formal_data_date')+' '+D.data_date+'｜'+t('generated')
      +' '+D.generated_at+'｜'+(stockOpen?t('live_src_snapshot')
        :t('snap_close_date'))+' '+liveAppliedDate;
  let txt;
  if(!liveOn)txt=t('live_closed');
  else if(liveState==='fail')txt=t('live_fail')
    +(liveErrKind?'（'+t('live_fail_'+liveErrKind)+'）':'');
  else if(liveState==='snapstale')txt=t('live_snap_stale')
    .replace('{at}',liveSnapFull||liveSnapAt||'?')
    .replace('{age}',liveSnapAge!=null?liveSnapAge:'?');
  else if(liveState==='stale')txt=t('live_stale');
  else if(!stockOpen&&liveSource==='snapshot'&&liveAppliedDate
      &&D.data_date&&liveAppliedDate>D.data_date)
    txt=t('live_closed_snap').replace('{date}',liveAppliedDate);
  else if(!stockOpen)txt=t('live_closed');
  else if(liveAt)txt=t('live_open')+'｜'+t('live_updated')+' '+liveAt
    +(liveSource?'｜'+t('live_source')+'：'
      +(liveSource==='backup'?t('live_src_backup')
        :liveSource==='snapshot'?t('live_src_snapshot')+' '+liveSnapAt
          +'（'+liveSnapAge+' '+t('live_min_ago')+'）'
        :liveSource):'');
  else txt=t('live_waiting');
  if(liveAt&&liveState!=='fail'&&(!stockOpen||!liveOn))
    txt+='｜'+t('live_updated')+' '+liveAt;
  if(stockOpen&&liveSource==='snapshot'&&liveSnapAge!=null&&liveSnapAge>15)
    txt+='｜⚠ '+t('snap_delayed')+' '+liveSnapAge+' '+t('live_min_ago');
  if(liveDirectSupplement)txt+='｜'+t('direct_supplemented');
  if(liveSnapStaleWarn)txt+='｜⚠ '+t('snap_stale_direct')
    .replace('{at}',liveSnapFull||liveSnapAt||'?')
    .replace('{age}',liveSnapAge!=null?liveSnapAge:'?');
  if(liveOn&&open){
    if(liveBusy)txt+='｜'+t('live_refreshing');
    else if(liveNextAt){
      const sec=Math.max(0,Math.ceil((liveNextAt-Date.now())/1000));
      txt+='｜'+t('live_next')+' '+sec+' '+t('live_sec');
    }
  }
  el.textContent=txt;
  const act=document.getElementById('liveActions');
  if(act){act.style.display=(liveState==='snapstale'||liveSnapStaleWarn)?'':'none';
    act.textContent=t('live_actions_link')}
}
window.__liveLang=liveStatusRender;
async function liveRefresh(manual){
  if(liveBusy)return;
  if(!manual&&(!liveOn||document.hidden)){liveStatusRender();return}
  // 直連補價/失敗判定以股票盤為準：台指期夜盤時股票已收盤，
  // 只套快照停在收盤結果，不拿延遲直連價覆寫、也不報失敗
  const openNow=stockOpenNow();
  liveBusy=true;liveStatusRender();
  const detailEl=document.getElementById('detail');
  const detailOpen=!!(currentCode&&detailEl&&detailEl.style.display!=='none'
    &&D.stocks[currentCode]);
  const oldLen=detailOpen?D.stocks[currentCode].ohlc.length:0;
  const wasAtEnd=detailOpen&&view.end>=oldLen;
  const wasSelLast=detailOpen&&!window.__chartScrubbing&&selectedK!=null&&selectedK>=oldLen-1;
  try{
    // 順序：同源快照（伺服器端約每5分鐘更新）→ 直連 CNBC/TradingView/Yahoo。
    // 快照套用不到今日價（例如假日舊日期）時再試直連，不直接判失敗。
    liveDirectSupplement=false;liveSnapStaleWarn=false;
    let quotes=await fetchLiveSnapshot();
    let n=quotes?applyLive(quotes):0;
    const fromSnapshot=n>0;
    if(n)liveSource='snapshot';
    // 今日價覆蓋率不到半數也要直連補：MIS 部分失敗時快照雖新、
    // 指數有跳，多數個股仍停昨收（2026-12-30 09:10 僅31/124檔
    // 今日價），只看快照年齡會誤判已更新、不補價。
    const lowCoverage=openNow&&liveTodayCount
      <Object.keys(D.stocks).length/2;
    if(openNow&&(!n||lowCoverage||(fromSnapshot&&liveSnapAge>12))
        &&(manual||Date.now()-liveDirectAt>=60000)){
      liveDirectAt=Date.now();
      // 快照延遲>12分鐘：再試直連補新價。時間已知且不比序列最後一點新者
      // 不套（避免延遲來源把價格倒退）；其餘走 applyLive 同一 fresh 規則。
      try{
        const direct=D.market==='tw'?await fetchLiveTW():await fetchLiveUS();
        const filtered={};
        for(const [code,q] of Object.entries(direct||{})){
          const pts=seriesPts(code);
          if(q&&q.time&&pts.length&&quoteHM(q)<=pts[pts.length-1][0]
             &&(!q.date||q.date<=intraSeries[code].d))continue;
          filtered[code]=q;
        }
        const n2=applyLive(filtered);
        if(fromSnapshot){
          if(n2)liveDirectSupplement=true;
          liveSource='snapshot';
        }else{n=n2;quotes=direct;
          if(n2&&liveSnapAge!=null&&liveSnapAge>15)liveSnapStaleWarn=true}
      }catch(e){if(!fromSnapshot)throw e;liveSource='snapshot'}
    }
    if(!n&&!openNow){
      // 盤外快照沒有比頁面新的資料：維持收盤資料，不算失敗；
      // 但已存入的分時序列（最後交易日）仍要畫出來
      renderIndices();renderList();
      if(detailOpen)drawIntra(currentCode);
      // 收盤後今日走勢仍稀疏（快照停更）：CNBC 1D 回填補完整，
      // 補不到維持畫點＋最後一點標示，不假裝完整
      maybeBackfillCNBCIntra();
      liveState='waiting';liveBusy=false;liveStatusRender();return;
    }
    if(!n){
      const dates=Object.values(quotes||{}).map(q=>q.date).filter(Boolean);
      throw new Error(dates.length&&stockOpenNow()
        &&dates.every(d=>d<marketToday())?'stale':'no quotes');
    }
    liveState='ok';liveErrKind='';
    liveAt=new Intl.DateTimeFormat('zh-TW',{timeZone:'Asia/Taipei',hour:'2-digit',
      minute:'2-digit',second:'2-digit',hour12:false}).format(new Date());
    liveFailStreak=0;
    renderIndices();renderList();renderRotation();
    // 直連/快照價格有跳但分時稀疏時頁面端回填當日走勢（CNBC 1D，
    // 指數+個股、節流上限見 maybeBackfillCNBCIntra；非同步不擋刷新）
    maybeBackfillCNBCIntra();
    if(currentTheme&&document.getElementById('theme').style.display!=='none')
      showTheme(currentTheme,true);
    if(detailOpen){
      // 詳情頁開著：今日K棒跟著跳，視窗若原本貼齊最新一根就跟著延伸，
      // 選中的若是最新一根也跟到新K棒；使用者在看舊K棒則不打擾
      const st=D.stocks[currentCode],nLen=st.ohlc.length;
      if(wasAtEnd&&nLen>oldLen&&!window.__chartScrubbing){view.start+=nLen-oldLen;view.end=nLen}
      if(wasSelLast)selectedK=nLen-1;
      draw(currentCode);drawIntra(currentCode);
      const set=(id,txt)=>{const e=document.getElementById(id);if(e)e.textContent=txt};
      set('ddDate',st.last_date);set('ddClose',fmt(st.close));
      const g=document.getElementById('ddGain');
      if(g){g.textContent=pct(st.gain_pct);g.className=cls(st.gain_pct)}
    }
  }catch(e){
    // 盤中且快照已過舊（>15分鐘或報價日不是今天）：主因是快照沒更新
    // （GitHub 排程延遲/跳過/卡住），直連備援也沒補到今日價才會走到這裡；
    // 狀態列講清快照停在何時，不把責任推給使用者瀏覽器。
    const snapOld=stockOpenNow()&&liveSnapAge!=null
      &&(liveSnapAge>15||(liveSnapDate&&liveSnapDate<marketToday()));
    liveState=snapOld?'snapstale':((e&&e.message==='stale')?'stale':'fail');
    liveErrKind=liveErrClassify(e);liveFailStreak++;
    console.error('liveRefresh failed',e);
    try{renderIndices();renderList();if(detailOpen)drawIntra(currentCode)}catch(_){}}
  liveBusy=false;
  // 成功每15秒刷新；連續失敗拉長間隔（30秒、60秒封頂）避免被來源限流，成功即恢復15秒
  const delay=(liveState==='fail'||liveState==='snapstale')
    ?Math.min(60000,LIVE_MS*Math.pow(2,Math.min(2,liveFailStreak))):LIVE_MS;
  liveNextAt=Date.now()+delay;
  liveStatusRender();
}
function liveSchedule(){
  clearInterval(liveTimer);clearInterval(liveTick);
  liveNextAt=Date.now()+LIVE_MS;
  // 每秒更新倒數；到時自動刷新（盤外/關閉/背景分頁不抓，倒數也不顯示）
  liveTick=setInterval(()=>{
    if(liveOn&&marketOpenNow()&&!document.hidden&&!liveBusy
       &&liveNextAt&&Date.now()>=liveNextAt)liveRefresh(false);
    else liveStatusRender();
  },1000);
  liveStatusRender();
  // 開頁先抓一次快照（盤外也抓：收盤後停在最後快照的最新價，
  // 不退回前一交易日收盤；之後只有盤中才每15秒續抓）
  if(liveOn)liveRefresh(false);
}
function toggleLive(){
  liveOn=!liveOn;localStorage.setItem('wl-live',liveOn?'1':'0');
  liveSchedule();
}
document.addEventListener('visibilitychange',()=>{
  if(!document.hidden&&liveOn)liveRefresh(false)});

applyStatic();renderList();renderRotation();routeHash();liveSchedule();
"""


def _spark_svg(pts, w=180, h=36, gain_pct=None):
    """大盤小走勢圖（伺服器端先畫一份，JS 切語言時重畫）。

    線色依當日漲跌 gain_pct（正紅、負綠、0/無資料中性灰），與 JS
    sparkSVG 同規則，避免首屏與 JS 重繪前後顏色跳變。
    """
    if not pts or len(pts) < 2:
        return ""
    mn, mx = min(pts), max(pts)
    rg = (mx - mn) or 1
    col = ("#8a94a0" if not gain_pct
           else "#d32f2f" if gain_pct > 0 else "#1e8e3e")
    xy = [(i / (len(pts) - 1) * w, h - 2 - (p - mn) / rg * (h - 4))
          for i, p in enumerate(pts)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" aria-hidden="true">'
            f'<polygon points="0,{h} {line} {w},{h}" fill="{col}" opacity="0.12"/>'
            f'<polyline points="{line}" fill="none" stroke="{col}" stroke-width="1.6"/>'
            f'<circle cx="{xy[-1][0]:.1f}" cy="{xy[-1][1]:.1f}" r="2" fill="{col}"/></svg>')


def render_page(payload):
    data_json = json.dumps(payload, ensure_ascii=False, separators=(',', ':'))
    i18n_json = json.dumps({
        "langs": [c for c, _ in LANGS], "ui": UI,
        "phrases": [[zh, tr] for zh, tr in PHRASES],
        "notes": NOTES, "notes_common": NOTES_COMMON,
    }, ensure_ascii=False, separators=(',', ':'))
    def _idx_stale(x):
        # 首屏（JS 重繪前）也要標指數日線落後，不讓舊收盤冒充最新
        ld = x.get("last_date")
        if ld and payload.get("data_date") and ld < payload["data_date"]:
            return f'<span class="warn">⚠ 指數資料落後，資料至 {ld}</span>'
        return ""

    idx_cards = "".join(
        f'<div class="idxcard" onclick="openStock(\'{x["code"]}\')">'
        f'<b>{x["name"]}</b><br><span class="idxclose">{x["close"]:,.2f}</span> '
        f'<span class="{"up" if x["gain_pct"] >= 0 else "down"}"><b>{x["gain_pct"]:+.2f}%</b></span>'
        f'{_idx_stale(x)}'
        f'<span class="idxspark spark">{_spark_svg(x.get("spark"), gain_pct=x.get("gain_pct"))}</span>'
        f'<span class="muted">{x["note"]}｜點看指數圖</span></div>'
        for x in payload["indices"])
    if payload.get("rotation"):
        industries = [(r["industry"], r.get("industry_en") or translate_industry(r["industry"]))
                      for r in payload["rotation"]]
    else:
        industries = [(i, translate_industry(i)) for i in sorted(
            {s["industry"].split("｜")[0] for s in payload["stocks"].values()
             if s["industry"] != "指數"})]
    ind_opts = "".join(
        f'<option value="{i}" data-en="{en}">{i}</option>'
        for i, en in industries)
    lang_opts = "".join(f'<option value="{c}">{label}</option>'
                         for c, label in LANGS)
    trend_section = (f"<h2 id='trendTitle'>趨勢股 16 檔</h2>"
                     f"<p class='sub' id='trendNote'>{payload.get('trend_note','')}</p>"
                     "<div id='trend'></div>"
                     if payload["trend16"] else "")
    rotation_section = ""
    if payload.get("rotation"):
        rotation_section = f"""<h2 id="rotationTitle">今日題材輪動（產業平均漲跌）</h2>
<p class="sub" id="rotationNote">{payload.get('rotation_note','')}</p>
<p class="sub" id="heatHint"></p>
<div id="rotation"></div>"""
    sections = f"""{rotation_section}
{trend_section}
<div style="margin:18px 0 2px"><label id="indLabel" for="ind">產業篩選（只篩選下方 A級／B級／右下角清單）</label><br>
<select id="ind" onchange="renderList()"><option value="">全部產業</option>{ind_opts}</select></div>
<h2 id="gradeATitle">{payload.get('grade_a_title','A級候選訊號（紙上觀察）')}</h2>
<p class="sub" id="gradeANote">{payload['candidate_note']}</p>
<p class="sub" id="abandonExplain"></p>
<div id="cand"></div>
<h2 id="gradeBTitle">{payload.get('grade_b_title','B級觀察訊號（不與A級混算）')}</h2>
<p class="sub" id="gradeBNote">{payload.get('grade_b_note','')}</p>
<div id="candb"></div>
<h2 id="revTitle">右下角開盤觀察清單（低檔反轉，勝率未達50%標準）</h2><div id="rev"></div>
"""
    return f"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{payload['title']}</title><style>{CSS}</style>
<script>try{{var _t=localStorage.getItem('site-theme');if(_t==='dark'||_t==='light')document.documentElement.setAttribute('data-theme',_t);}}catch(e){{}}</script></head>
<body><div class="wrap">
<div id="list">
<div class="searchbar"><div class="searchrow">
<input id="q" placeholder="搜尋代號／名稱／產業（觀察池內）" oninput="renderList()" onkeydown="if(event.key==='Enter')document.getElementById('searchResults').scrollIntoView({{behavior:'smooth'}})">
<select id="lang" class="langsel" aria-label="Language" onchange="setLang(this.value)">{lang_opts}</select>
<select id="themesel" class="themesel" aria-label="深色模式" onchange="setSiteTheme(this.value)">
<option value="auto">跟隨系統</option><option value="light">淺色</option><option value="dark">深色</option></select>
</div><div id="qhint" class="muted"></div>
<nav class="anchornav" aria-label="快速跳區">
<button id="navMarket" onclick="jumpTo('secMarket')">大盤</button>
<button id="navHeat" onclick="jumpTo('rotationTitle')">熱力圖</button>
<button id="navTrend" onclick="jumpTo('trendTitle')">趨勢股</button>
<button id="navA" onclick="jumpTo('gradeATitle')">A級</button>
<button id="navB" onclick="jumpTo('gradeBTitle')">B級</button>
<button id="navRev" onclick="jumpTo('revTitle')">右下角</button>
</nav></div>
<div id="searchResults" class="poolout"></div>
<section class="hero" id="secMarket" aria-label="大盤狀態">
<h1 id="pageTitle">{payload['title']}</h1>
<div class="sub" id="pageSub">資料日期 {payload['data_date']}｜產生時間 {payload['generated_at']}</div>
<div class="idx" id="idx">{idx_cards}</div>
<p class="market-note" id="marketNote">{payload['market_note']}</p>
<div id="stats"></div>
<div class="livebar"><span class="dot" id="liveDot"></span>
<button id="liveToggle" onclick="toggleLive()">盤中即時刷新：開啟</button>
<button id="liveNow" onclick="liveRefresh(true)">立即刷新</button>
<span class="sparkview" role="group" aria-label="走勢圖模式"><button id="sv-auto" onclick="setSparkView('auto')">自動</button><button id="sv-intra" onclick="setSparkView('intra')">盤中走勢</button><button id="sv-d30" onclick="setSparkView('d30')">近30日</button></span>
<span id="liveStatus">等待首次刷新…</span>
<a id="liveActions" href="https://github.com/jerryliou123/StockWatchList/actions/workflows/intraday.yml" target="_blank" rel="noopener" style="display:none">到 Actions 手動 Run「盤中報價快照」</a>
<span class="muted" id="liveNote"></span></div>
<div class="warn" id="warnBox">紙上觀察，不是買進推薦，也不預測漲跌。右下角策略回測勝率未達 50% 標準；候選策略證據不足以投入真實資金。參考進場價是判斷基準線，不是保證買得到的價格；開盤遠高於基準就不要追。</div>
</section>
<div id="mainSections">{sections}</div>
<details id="methodBox"><summary id="methodSummary">說明：策略與風險</summary><p id="methodNote">{payload['method_note']}</p></details>
</div>
<div id="theme" style="display:none"></div>
<div id="detail" style="display:none"></div>
</div>
<script>window.DATA={data_json};</script>
<script>window.I18N={i18n_json};</script>
<script>{JS}</script>
</body></html>"""

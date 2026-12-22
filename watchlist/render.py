"""產生單檔 HTML 觀察清單頁（離線可開，無外部 CDN）。

版面（量身訂製 GUI）：搜尋框置頂、接著大盤狀態卡先看大盤；台股與美股一致來源分級，
A級候選、B級觀察、右下角依序；美股趨勢16檔在右下角之後。響應式：手機單欄、
電腦多欄卡片牆；清單卡片精簡只留關鍵數字，點進詳情才看公司介紹與完整指標；
深淺色跟隨系統（prefers-color-scheme）。精簡卡片整卡可點；
詳情 K 線可縮放/平移，輔助畫線開關顏色與線對應；返回還原位置。
"""
import json

CSS = """
:root{color-scheme:light dark;--bg:#f6f7f9;--card:#fff;--ink:#1a1d21;--muted:#666;--line:#e3e6ea;--tag:#eef1f5;--tagink:#444;--warnbg:#fff4e0;--warnline:#f0c36d;--warnink:#5c4300;--accent:#b45309}
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,'PingFang TC','Microsoft JhengHei',sans-serif;background:var(--bg);color:var(--ink)}
.wrap{max-width:1600px;margin:0 auto;padding:12px 20px 32px;width:100%;box-sizing:border-box}
h1{font-size:20px;margin:4px 0 2px}h2{font-size:18px;margin:24px 0 6px;padding-left:10px;border-left:5px solid var(--accent)}
h3{font-size:15px;margin:16px 0 4px}
.sub{color:var(--muted);font-size:13px}
.searchbar{position:sticky;top:0;z-index:20;background:var(--bg);padding:8px 0 6px}
.searchbar input{width:100%;padding:11px 12px;font-size:16px}
.hero{background:var(--card);border:1px solid var(--line);border-top:5px solid var(--accent);border-radius:14px;padding:14px 16px;margin:8px 0 10px}
.hero .market-note{font-size:16px;font-weight:700;margin:8px 0 2px}
.warn{background:var(--warnbg);color:var(--warnink);border:1px solid var(--warnline);border-radius:8px;padding:8px 10px;font-size:13px;margin:10px 0}
.idx{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px;margin-top:8px}
.idxcard{background:var(--bg);border-radius:10px;padding:10px 12px;cursor:pointer;border:1px solid var(--line)}
.idxcard .idxclose{font-size:22px;font-weight:800}
.cards{display:grid;grid-template-columns:1fr;gap:8px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px;cursor:pointer}
.card:hover{border-color:var(--accent)}
.card.dual{border:2px solid #d32f2f}.badge{display:inline-block;background:#d32f2f;color:#fff;border-radius:6px;padding:1px 7px;font-size:12px;margin-left:6px}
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
.rot{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin:8px 0;display:grid;grid-template-columns:1fr;gap:2px 28px}
.rotrow{display:grid;grid-template-columns:86px 1fr 118px;gap:8px;align-items:center;padding:3px 0;cursor:pointer;font-size:13px}
.rotbar{position:relative;height:14px;background:var(--tag);border-radius:4px}
.rotbar i{position:absolute;top:0;height:100%;border-radius:4px}
.rotbar .zero{position:absolute;left:50%;top:-2px;width:1px;height:18px;background:#bbb}
.rotmeta{color:var(--muted);font-size:12px;text-align:right}
.detail-grid{display:grid;grid-template-columns:1fr;gap:14px;align-items:start}
.detail-side{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
@media(min-width:700px){.cards{grid-template-columns:repeat(2,1fr)}}
@media(min-width:900px){.rot{grid-template-columns:1fr 1fr}.detail-grid{grid-template-columns:minmax(0,1fr) 320px}}
@media(min-width:1100px){.cards{grid-template-columns:repeat(3,1fr)}}
@media(min-width:1500px){.cards{grid-template-columns:repeat(4,1fr)}}
@media(min-width:1900px){.cards{grid-template-columns:repeat(5,1fr)}}
@media(prefers-color-scheme:dark){:root{--bg:#14161a;--card:#1e2126;--ink:#e8eaed;--muted:#9aa0a6;--line:#333;--tag:#2a2e35;--tagink:#ccc;--warnbg:#3a2f14;--warnline:#8a6d2f;--warnink:#f5d78a;--accent:#f59e0b}}
"""

JS = r"""
const D=window.DATA;let view={start:0,end:0};let toggles={support:true,resistance:true,supply:true,trend:true,fib:true,ema9:true};
const COLORS={support:'#3b6fe0',resistance:'#f08c1e',supply:'#a855f7',trend:'#0ea8c7',fib:'#93a5bc',ema9:'#888'};
function fmt(x,d=2){return x==null||isNaN(x)?'—':Number(x).toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d})}
function pct(x){return x==null||isNaN(x)?'—':(x>=0?'+':'')+x.toFixed(2)+'%'}
function cls(x){return x>=0?'up':'down'}
function cardHTML(s,kind){
  // 清單卡片精簡：只留關鍵數字與標籤；公司介紹與完整指標點進詳情再看
  const dual=s.dual?'<span class="badge">★ 強進場提示（雙策略同時訊號）</span>':'';
  let body='';
  if(kind==='rev'){
    body=`<div class="grid">
      <div>收盤<b>${fmt(s.close)}</b></div><div>評分<b>${s.score.toFixed(0)}</b></div>
      <div>參考進場（頸線）<b>${fmt(s.entry)}</b></div><div>止損<b>${fmt(s.stop)}</b></div>
      <div>狀態<b>${s.status}</b></div></div>`
      +(s.exclusion?`<div class="muted">未列入：${s.exclusion}</div>`:'');
  }else if(kind==='revpaper'){
    body=`<div class="grid">
      <div>訊號日<b>${s.signal_date}</b></div><div>評分<b>${s.score.toFixed(0)}</b></div>
      <div>${s.entry_price?'紙上進場':'參考進場'}<b>${fmt(s.entry_price||s.entry_ref)}</b></div>
      <div>狀態<b>${s.status_zh}</b></div></div>`;
  }else if(kind==='cand'){
    body=`<div class="grid">
      <div>訊號日收盤<b>${fmt(s.close)}</b></div><div>指標分數<b>${s.indicator_score}</b></div>
      <div>放棄門檻<b>${fmt(s.abandon)}</b></div><div>狀態<b>${s.status_zh}</b></div></div>`;
  }else{
    body=`<div class="grid"><div>收盤<b>${fmt(s.close)}</b></div>
      <div>漲跌<b class="${cls(s.gain_pct)}">${pct(s.gain_pct)}</b></div>
      <div>趨勢分<b>${s.trend_score}</b></div></div>`;
  }
  const grade=s.grade?`<span class="tag">${s.source_zh}｜${s.hist_win}</span>`:'';
  return `<div class="card${s.dual?' dual':''}" id="card-${s.code}" onclick="openStock('${s.code}')">
    <b>${s.code} ${s.name}</b>${dual}<br><span class="tag">${s.industry}</span>${grade}${body}</div>`;
}
function cardWall(items,kind,empty){
  return items.length?'<div class="cards">'+items.map(s=>cardHTML(s,kind)).join('')+'</div>'
    :'<p class="muted">'+empty+'</p>';
}
function renderList(){
  const q=(document.getElementById('q').value||'').toLowerCase();
  const ind=document.getElementById('ind').value;
  const match=s=>(!q||(s.code+' '+s.name+' '+s.industry+' '+(s.desc||'')).toLowerCase().includes(q))&&(!ind||s.industry.includes(ind));
  const rev=D.reversal.filter(match), cand=D.candidates.filter(match);
  const candB=(D.candidates_b||[]).filter(match);
  const formal=D.reversal.filter(s=>s.status==='符合條件').length;
  const shelved=D.reversal.filter(s=>s.held_back).length;
  const stats='<p class="statsline"><b>A級候選 '+D.candidates.length+' 檔｜B級觀察 '+(D.candidates_b||[]).length+' 檔｜右下角正式 '+formal+' 檔｜擱置 '+shelved+' 檔</b></p>';
  document.getElementById('stats').innerHTML=stats;
  const formalList=rev.filter(s=>s.status==='符合條件');
  const shelvedList=rev.filter(s=>s.held_back);
  const topList=D.top_scores.filter(s=>!s.qualifies).filter(match);
  const revHTML='<h3>右下角正式符合（'+formalList.length+' 檔）：只符合右下角條件，不是雙訊號</h3>'
    +'<p class="muted">「正式符合」只代表通過右下角評分與防追高／觸發檢查；只有同一檔同時是 A級候選待進場，才會另外標「★ 強進場提示（雙策略同時訊號）」。沒有那個標籤，就不是雙訊號。</p>'
    +cardWall(formalList,'rev','右下角正式符合 0 檔（誠實顯示，不硬湊）')
    +'<h3>擱置（'+shelvedList.length+' 檔）：符合條件，但大盤偏弱先擱置</h3>'
    +'<p class="muted">擱置＝評分與觸發都過關、只因大盤偏弱不列正式清單，不是新進場點；大盤轉強才重新評估。</p>'
    +cardWall(shelvedList,'rev','擱置 0 檔')
    +'<h3>分數最高但未列入（前 '+topList.length+' 檔）</h3>'
    +'<p class="muted">這區不是擱置、也不是正式清單：分數高仍要過防追高與觸發檢查（單日漲幅、距月線、築底區間、量能），每張卡寫明未列入原因。</p>'
    +cardWall(topList,'rev','無')
    +'<h3>近30日紙上紀錄（右下角；已進場者不是新進場點，不與A/B級混算）</h3>'
    +'<p class="muted">正式符合（大盤強）才紙上進場：隔日開盤、跳空>5%放棄、目標2R、止損、5日未轉強時間出場、最長20日；擱置只記錄未進場、不計損益。同股同型態20日冷卻去重。'+(D.reversal_paper_note||'')+'</p>'
    +cardWall((D.recent_rev||[]).filter(match),'revpaper','右下角近30日紙上紀錄 0 筆');
  document.getElementById('rev').innerHTML=revHTML;
  document.getElementById('cand').innerHTML=
    cardWall(cand,'cand','A級最新訊號 0 檔')
    +'<h3>近30日紙上紀錄（A級；已進場者不是新進場點）</h3>'
    +cardWall((D.recent||[]).filter(match),'cand','A級近30日紙上紀錄 0 筆');
  const bEl=document.getElementById('candb');
  if(bEl)bEl.innerHTML=cardWall(candB,'cand','B級最新訊號 0 檔')
    +'<h3>近30日紙上紀錄（B級；已進場者不是新進場點，不與A級混算）</h3>'
    +cardWall((D.recent_b||[]).filter(match),'cand','B級近30日紙上紀錄 0 筆');
  if(D.trend16.length)document.getElementById('trend').innerHTML=cardWall(D.trend16.filter(match),'trend','無符合搜尋的趨勢股');
  const hint=document.getElementById('qhint');
  if(hint)hint.textContent=q?('搜尋「'+q+'」· A級 '+cand.length+' 檔 · B級 '+candB.length+' 檔 · 右下角 '+rev.length+' 檔 · 按 Enter 跳到下方結果'):'';
}
let rotAll=false;
function renderRotation(){
  const el=document.getElementById('rotation');if(!el||!D.rotation||!D.rotation.length)return;
  const rows=rotAll?D.rotation:D.rotation.slice(0,12);
  const max=Math.max(1,...D.rotation.map(r=>Math.abs(r.avg_pct)));
  el.innerHTML='<div class="rot">'+rows.map(r=>{
    const w=Math.abs(r.avg_pct)/max*50, up=r.avg_pct>=0;
    const bar=`<i style="${up?'left:50%':'right:50%'};width:${w}%;background:${up?'#d32f2f':'#1e8e3e'}"></i>`;
    const lu=r.limit_up?`｜${D.market==='tw'?'漲停':'大漲'} ${r.limit_up}`:'';
    return `<div class="rotrow" style="${r.n===1?'opacity:.6':''}" onclick="openTheme(decodeURIComponent('${encodeURIComponent(r.industry)}'))" title="點選看此題材全部股票">
      <b>${r.industry}${r.n===1?'（1檔）':''}</b><div class="rotbar"><span class="zero"></span>${bar}</div>
      <div class="rotmeta"><span class="${cls(r.avg_pct)}"><b>${pct(r.avg_pct)}</b></span>｜漲 ${r.up}/${r.n}${lu}<br>最強 ${r.top_name} ${pct(r.top_gain_pct)}</div></div>`;
  }).join('')
  +(D.rotation.length>12?`<button style="grid-column:1/-1" onclick="rotAll=!rotAll;renderRotation()">${rotAll?'收起（只看前12）':'展開全部 '+D.rotation.length+' 類'}</button>`:'')
  +'</div>';
}
let currentTheme=null,detailFrom='list';
function openTheme(cat){
  sessionStorage.setItem('scrollY',window.scrollY);
  location.hash='theme='+encodeURIComponent(cat);showTheme(cat);
}
function showTheme(cat){
  currentTheme=cat;
  const rot=(D.rotation||[]).find(r=>r.industry===cat);
  let codes=rot&&rot.members?rot.members:Object.values(D.stocks)
    .filter(s=>s.industry!=='指數'&&s.industry.split('｜')[0]===cat).map(s=>s.code);
  const revMap={};[...D.reversal,...D.top_scores].forEach(s=>revMap[s.code]=s);
  const items=codes.map(c=>D.stocks[c]).filter(Boolean)
    .sort((a,b)=>(b.gain_pct??-999)-(a.gain_pct??-999));
  document.getElementById('list').style.display='none';
  document.getElementById('detail').style.display='none';
  const el=document.getElementById('theme');el.style.display='block';window.scrollTo(0,0);
  const head=rot?`<p class="sub">今日平均 <span class="${cls(rot.avg_pct)}"><b>${pct(rot.avg_pct)}</b></span>｜漲 ${rot.up}/${rot.n} 檔｜資料日期 ${D.data_date}｜依今日漲幅排序，點股票看技術圖</p>`:'';
  el.innerHTML=`<button onclick="backTheme()">← 返回清單</button>
    <h2>${cat}（${items.length} 檔）</h2>${head}`
    +(items.length?'<div class="cards">'+items.map(s=>{const r=revMap[s.code];
      const st=r?`<div class="muted">右下角評分 ${r.score.toFixed(0)}｜狀態：${r.status}${r.exclusion&&!r.qualifies?'｜未列入：'+r.exclusion:''}</div>`:'';
      return `<div class="card" id="card-${s.code}" onclick="openStock('${s.code}','theme')">
      <b>${s.code} ${s.name}</b><br><span class="tag">${s.industry}</span>
      <div class="grid"><div>收盤<b>${fmt(s.close)}</b></div>
      <div>今日漲跌<b class="${cls(s.gain_pct)}">${pct(s.gain_pct)}</b></div></div>${st}</div>`}).join('')
      +'</div>':'<p class="muted">此題材目前無股票資料</p>');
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
  document.getElementById('detail').style.display='none';
  if(detailFrom==='theme'&&currentTheme){
    location.hash='theme='+encodeURIComponent(currentTheme);showTheme(currentTheme);
    const el=document.getElementById('card-'+sessionStorage.getItem('lastCode'));
    if(el){el.scrollIntoView({block:'center'});el.classList.add('hl');
      setTimeout(()=>el.classList.remove('hl'),1600)}
    return;
  }
  location.hash='';document.getElementById('list').style.display='block';
  const y=+sessionStorage.getItem('scrollY')||0;window.scrollTo(0,y);
  const el=document.getElementById('card-'+sessionStorage.getItem('lastCode'));
  if(el){el.classList.add('hl');setTimeout(()=>el.classList.remove('hl'),1600)}
}
function showDetail(code){
  const s=D.stocks[code];if(!s)return;
  document.getElementById('list').style.display='none';
  document.getElementById('theme').style.display='none';
  const el=document.getElementById('detail');el.style.display='block';window.scrollTo(0,0);
  const a=s.aux;let auxTxt=`<p><b>市場結構：</b>${a.structure}</p>`;
  if(a.support)auxTxt+=`<p><span class="sw" style="background:${COLORS.support}"></span>支撐 ${fmt(a.support.price)}（碰${a.support.touches}次，距現價 ${pct(a.support.dist_pct)}）</p>`;
  if(a.resistance)auxTxt+=`<p><span class="sw" style="background:${COLORS.resistance}"></span>壓力 ${fmt(a.resistance.price)}（距現價 ${pct(a.resistance.dist_pct)}）</p>`;
  if(a.supply)auxTxt+=`<p><span class="sw" style="background:${COLORS.supply}"></span>供給區 ${fmt(a.supply.low)}–${fmt(a.supply.high)}（下緣距現價 ${pct(a.supply.dist_pct)}）</p>`;
  if(a.fib)auxTxt+=`<p><span class="sw" style="background:${COLORS.fib}"></span>Fib（${a.fib.direction}，錨點 ${fmt(a.fib.low)}–${fmt(a.fib.high)}）：`+
    Object.entries(a.fib.levels).map(([k,v])=>k+'% '+fmt(v)).join('｜')+'</p>';
  auxTxt+='<p class="muted">輔助畫線為固定規則自動計算，未回測驗證，不作進場依據。</p>';
  const btn=(k,label)=>`<button id="tg-${k}" class="${toggles[k]?'':'off'}" onclick="toggle('${k}','${code}')" style="border-color:${COLORS[k]}"><span class="sw" style="background:${COLORS[k]}"></span>${label}</button>`;
  el.innerHTML=`<button onclick="back()">← 返回${detailFrom==='theme'?'題材頁':'清單'}</button>
    <h2>${s.code} ${s.name}</h2><span class="tag">${s.industry}</span>
    <div class="detail-grid"><div>
    <div>${['1M','3M','6M','1Y','全部'].map(p=>`<button onclick="setRange('${p}','${code}')">${p}</button>`).join(' ')}
    <button onclick="setRange('全部','${code}')">重置檢視</button></div>
    <div style="margin:6px 0">${btn('support','支撐')}${btn('resistance','壓力')}${btn('supply','供給區')}${btn('trend','趨勢線')}${btn('fib','Fib')}${btn('ema9','EMA9')}</div>
    <canvas id="cv" height="420"></canvas>
    <p class="muted">手機雙指捏合縮放、單指拖曳平移；桌機滾輪縮放、拖曳平移。均線 MA5 橘／MA10 青／MA20 紫／MA60 灰藍。</p>
    </div><aside class="detail-side">
    <h3>公司在做什麼</h3><p>${s.desc||'—'}</p>
    <div class="grid">
      <div>資料日期<b>${s.last_date}</b></div><div>收盤<b>${fmt(s.close)}</b></div>
      <div>今日漲跌<b class="${cls(s.gain_pct)}">${pct(s.gain_pct)}</b></div>
      <div>EMA9<b>${fmt(s.ema9)}</b></div><div>RSI14<b>${fmt(s.rsi14,1)}</b></div>
      <div>KD<b>${fmt(s.k,1)}/${fmt(s.d,1)}</b></div></div>
    <h3>輔助畫線判讀</h3>${auxTxt}
    </aside></div>`;
  view={start:Math.max(0,s.ohlc.length-120),end:s.ohlc.length};
  draw(code);bindChart(code);
}
function toggle(k,code){toggles[k]=!toggles[k];document.getElementById('tg-'+k).classList.toggle('off',!toggles[k]);draw(code)}
function setRange(p,code){const n=D.stocks[code].ohlc.length;const m={'1M':22,'3M':66,'6M':132,'1Y':260,'全部':n}[p];
  view={start:Math.max(0,n-m),end:n};draw(code)}
function bindChart(code){
  const cv=document.getElementById('cv');let drag=null,pinch=null;
  const clamp=()=>{const n=D.stocks[code].ohlc.length;let w=view.end-view.start;
    w=Math.max(15,Math.min(n,w));view.start=Math.max(0,Math.min(n-w,view.start));view.end=view.start+w};
  cv.onwheel=e=>{e.preventDefault();const w=view.end-view.start;const f=e.deltaY>0?1.15:0.87;
    const c=view.start+w/2;view.start=c-w*f/2;view.end=c+w*f/2;clamp();draw(code)};
  cv.onpointerdown=e=>{drag={x:e.clientX,start:view.start}};
  cv.onpointermove=e=>{if(!drag)return;const w=view.end-view.start;
    view.start=drag.start-(e.clientX-drag.x)/cv.clientWidth*w;view.end=view.start+w;clamp();draw(code)};
  cv.onpointerup=cv.onpointerleave=()=>drag=null;
  cv.ontouchmove=e=>{if(e.touches.length===2){e.preventDefault();
    const d=Math.hypot(e.touches[0].clientX-e.touches[1].clientX,e.touches[0].clientY-e.touches[1].clientY);
    if(pinch){const w=view.end-view.start;const f=pinch/d;const c=view.start+w/2;
      view.start=c-w*f/2;view.end=c+w*f/2;clamp();draw(code)}pinch=d}};
  cv.ontouchend=()=>pinch=null;
}
function draw(code){
  const s=D.stocks[code],cv=document.getElementById('cv');if(!cv)return;
  const dpr=window.devicePixelRatio||1;cv.width=cv.clientWidth*dpr;cv.height=420*dpr;
  const ctx=cv.getContext('2d');ctx.scale(dpr,dpr);
  const W=cv.clientWidth,H=420,padR=64,padB=22,volH=60,priceH=H-padB-volH;
  const rows=s.ohlc.slice(view.start,view.end);if(!rows.length)return;
  let hi=Math.max(...rows.map(r=>r[2])),lo=Math.min(...rows.map(r=>r[3]));
  const a=s.aux;
  if(toggles.supply&&a.supply){hi=Math.max(hi,a.supply.high)}
  const pad=(hi-lo)*0.06||1;hi+=pad;lo-=pad;
  const X=i=>i/(rows.length-1||1)*(W-padR),Y=p=>priceH-(p-lo)/(hi-lo)*priceH;
  ctx.font='11px sans-serif';
  // 供給區
  if(toggles.supply&&a.supply){ctx.fillStyle='rgba(168,85,247,.18)';
    ctx.fillRect(0,Y(a.supply.high),W-padR,Y(a.supply.low)-Y(a.supply.high));
    ctx.fillStyle=COLORS.supply;ctx.fillText('供給區',4,Y(a.supply.high)-3)}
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
  if(toggles.support&&a.support)hline(a.support.price,COLORS.support,'支撐');
  if(toggles.resistance&&a.resistance)hline(a.resistance.price,COLORS.resistance,'壓力');
  // K線（紅漲綠跌，台股慣例）+ 量
  const bw=Math.max(1,(W-padR)/rows.length*0.7);
  const vmax=Math.max(...rows.map(r=>r[5]))||1;
  rows.forEach((r,i)=>{const up=r[4]>=r[1];ctx.strokeStyle=ctx.fillStyle=up?'#d32f2f':'#1e8e3e';
    ctx.beginPath();ctx.moveTo(X(i),Y(r[2]));ctx.lineTo(X(i),Y(r[3]));ctx.stroke();
    const y1=Y(Math.max(r[1],r[4])),y2=Y(Math.min(r[1],r[4]));
    ctx.fillRect(X(i)-bw/2,y1,bw,Math.max(1,y2-y1));
    ctx.globalAlpha=.45;ctx.fillRect(X(i)-bw/2,H-padB-r[5]/vmax*volH,bw,r[5]/vmax*volH);ctx.globalAlpha=1});
  // 軸標籤
  ctx.fillStyle='#888';
  for(let g=0;g<=4;g++){const p=lo+(hi-lo)*g/4;ctx.fillText(fmt(p),W-padR+4,Y(p)+4)}
  ctx.fillText(rows[0][0],2,H-6);ctx.fillText(rows[rows.length-1][0],W-padR-70,H-6);
}
function routeHash(){
  const m=location.hash.match(/stock=([^&]+)/);
  if(m){showDetail(decodeURIComponent(m[1]));return}
  const t=location.hash.match(/theme=([^&]+)/);
  if(t){showTheme(decodeURIComponent(t[1]));return}
}
window.addEventListener('hashchange',routeHash);
renderList();renderRotation();routeHash();
"""


def render_page(payload):
    data_json = json.dumps(payload, ensure_ascii=False)
    idx_cards = "".join(
        f'<div class="idxcard" onclick="openStock(\'{x["code"]}\')">'
        f'<b>{x["name"]}</b><br><span class="idxclose">{x["close"]:,.2f}</span> '
        f'<span class="{"up" if x["gain_pct"] >= 0 else "down"}"><b>{x["gain_pct"]:+.2f}%</b></span>'
        f'<br><span class="muted">{x["note"]}｜點看指數圖</span></div>'
        for x in payload["indices"])
    industries = sorted({s["industry"].split("｜")[0]
                         for s in payload["stocks"].values()
                         if s["industry"] != "指數"})
    ind_opts = "".join(f'<option value="{i}">{i}</option>' for i in industries)
    trend_section = ("<h2>趨勢股 16 檔</h2><div id='trend'></div>"
                     if payload["trend16"] else "")
    rotation_section = ""
    if payload.get("rotation"):
        rotation_section = f"""<h2>今日題材輪動（產業平均漲跌）</h2>
<p class="sub">{payload.get('rotation_note','')}</p>
<div id="rotation"></div>"""
    sections = f"""{rotation_section}
<h2>{payload.get('grade_a_title','A級候選訊號（紙上觀察）')}</h2>
<p class="sub">{payload['candidate_note']}</p>
<div id="cand"></div>
<h2>{payload.get('grade_b_title','B級觀察訊號（不與A級混算）')}</h2>
<p class="sub">{payload.get('grade_b_note','')}</p>
<div id="candb"></div>
<h2>右下角開盤觀察清單（低檔反轉，勝率未達50%標準）</h2><div id="rev"></div>
{trend_section}"""
    return f"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{payload['title']}</title><style>{CSS}</style></head>
<body><div class="wrap">
<div id="list">
<div class="searchbar"><input id="q" placeholder="搜尋代號／名稱／產業（觀察池內）" oninput="renderList()" onkeydown="if(event.key==='Enter')document.getElementById('stats').scrollIntoView({{behavior:'smooth'}})">
<div id="qhint" class="muted"></div></div>
<section class="hero" aria-label="大盤狀態">
<h1>{payload['title']}</h1>
<div class="sub">資料日期 {payload['data_date']}｜產生時間 {payload['generated_at']}</div>
<div class="idx">{idx_cards}</div>
<p class="market-note">{payload['market_note']}</p>
<div id="stats"></div>
<div class="warn">紙上觀察，不是買進推薦，也不預測漲跌。右下角策略回測勝率未達 50% 標準；候選策略證據不足以投入真實資金。參考進場價是判斷基準線，不是保證買得到的價格；開盤遠高於基準就不要追。</div>
</section>
<select id="ind" onchange="renderList()"><option value="">全部產業</option>{ind_opts}</select>
{sections}
<details><summary>說明：策略與風險</summary><p>{payload['method_note']}</p></details>
</div>
<div id="theme" style="display:none"></div>
<div id="detail" style="display:none"></div>
</div>
<script>window.DATA={data_json};</script>
<script>{JS}</script>
</body></html>"""

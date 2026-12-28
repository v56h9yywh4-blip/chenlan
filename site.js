'use strict';
const el=id=>document.getElementById(id),fmt=x=>x.toLocaleString('en-US'),esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const boot=JSON.parse(el('initial').textContent);
const card=(a,b,u)=>'<a class="article" href="'+esc(u)+'" target="_blank" rel="noopener noreferrer"><div><span class="title">'+esc(a)+'</span><span class="sub">'+esc(b)+'</span></div><span class="arrow">↗</span></a>';
const url=x=>'https://github.com/'+x.name;
const chinaDate=iso=>new Date(Date.parse(iso)+28800000).toISOString().slice(0,10);
el('links').innerHTML=[['政策 · 中国政府网','政策文件与官方解读','https://www.gov.cn/zhengce/'],['经济 · 国家统计局','最新发布与数据解读','https://www.stats.gov.cn/sj/zxfb/'],['科技 · 新华网','科研动态与行业进展','https://www.news.cn/tech/'],['民生 · 央视新闻','社会与日常生活','https://news.cctv.com/china/']].map(a=>card(...a)).join('');
let mode='weekly',data=boot.data,take=15,selected;
const ai=x=>x.tags.includes('AI'),tool=x=>x.tags.includes('实用软件')||x.tags.includes('自动化');
const languages=()=>{el('lang').innerHTML='<option value="">所有语言</option>';[...new Set(data.repos.map(x=>x.lang).filter(Boolean))].sort().forEach(l=>el('lang').add(new Option(l,l)))};
function draw(){
 document.querySelectorAll('[data-mode]').forEach(b=>{const yes=b.dataset.mode===mode;b.className=yes?'sel':'';b.setAttribute('aria-pressed',yes)});
 const query=el('q').value.toLowerCase().trim(),key=['created','ai','tools','all'].includes(mode)?'stars':mode;
 const rows=data.repos.filter(x=>(mode==='all'||(mode==='ai'?ai(x):mode==='tools'?tool(x):x[mode]!=null))&&(!el('lang').value||x.lang===el('lang').value)&&[x.name,x.summary,x.lang,...x.tags].join(' ').toLowerCase().includes(query)).sort((a,b)=>b[key]-a[key]);
 const label={weekly:'周新增',daily:'日新增',monthly:'月新增',created:'新项目累计',ai:'累计星数',tools:'累计星数',all:'累计星数'}[mode];
 el('rule').textContent=key==='stars'?'按累计星数排序':'按'+label+'星数排序';
 el('amount').textContent=rows.length+' 个项目';
 el('items').innerHTML=rows.slice(0,take).map((x,i)=>{const [author,n]=x.name.split('/');return '<div class="repo row"><span class="num '+(i<3?'top':'')+'">'+String(i+1).padStart(2,'0')+'</span><div class="body"><a class="title" target="_blank" rel="noopener noreferrer" href="'+esc(url(x))+'"><span class="owner">'+esc(author)+' / </span>'+esc(n)+' <small>↗</small></a><span class="desc">'+esc(x.summary)+'</span><span class="meta"><span>'+esc(x.lang||'多语言')+'</span>'+(key==='stars'?'':'<span>累计 '+fmt(x.stars)+' ★</span>')+x.tags.slice(0,2).map(t=>'<span class="tag">'+esc(t)+'</span>').join('')+(x.created?'<span>'+chinaDate(x.created).slice(5)+' 创建</span>':'')+'<button class="trendBtn" data-repo="'+esc(x.name)+'">趋势 ↗</button></span></div><span class="gain">'+(key==='stars'?'★ ':'+')+fmt(x[key])+'<small>'+label+'</small></span></div>'}).join('')||'<p class="empty">当前没有匹配项，可换一个关键词或栏目。</p>';
 el('more').hidden=rows.length<=take
}
function display(){
 const archive=data!==boot.data,stale=(Date.now()-Date.parse(data.at))>3*3600000;
 el('fresh').textContent=archive?'历史快照':stale?'等待更新':'每小时更新';
 el('stamp').textContent=data.at.slice(0,16).replace('T','  ')+' 采集';
 el('summary').innerHTML='<b>'+data.repos.length+'</b> 个项目<span class="sep">/</span><b>'+data.repos.filter(ai).length+'</b> 个 AI 项目<span class="sep">/</span><b>'+data.repos.filter(x=>x.created).length+'</b> 个新项目';
 const missing=data.coverage.filter(f=>f.error).map(f=>f.name);
 const note=[archive?'正在查看历史榜单':stale?'本次数据已超过 3 小时，请留意采集时间':'',missing.length?'以下来源未完整更新　'+missing.join('、'):''].filter(Boolean);
 el('banner').innerHTML=note.length?'<div class="notice">'+esc(note.join(' · '))+'</div>':'';
 el('coverage').innerHTML=data.coverage.map(f=>'<div class="source">'+esc(f.name)+'<span>'+esc(f.error||f.count+' 条')+'</span></div>').join('');
 el('featured').innerHTML=data.repos.filter(ai).sort((a,b)=>Number(/[\u4e00-\u9fa5]/.test(b.summary))-Number(/[\u4e00-\u9fa5]/.test(a.summary))||(b.daily||0)-(a.daily||0)).slice(0,3).map(x=>card(x.name,x.summary,url(x))).join('')||'<p>本期暂无数据</p>';
 el('q').value='';languages();take=15;draw()
}
function curve(n){
 document.querySelectorAll('[data-days]').forEach(b=>b.className=Number(b.dataset.days)===n?'sel':'');
 const values=(boot.counts[selected.toLowerCase()]||[]).filter(([t])=>Date.parse(t)<=Date.parse(data.at)&&(Date.parse(data.at)-Date.parse(t))<n*86400000);
 let row=data.repos.find(x=>x.name===selected);
 if(!values.length||values.at(-1)[0]!==data.at)values.push([data.at,row.stars]);
 let low=Math.min(...values.map(x=>x[1])),high=Math.max(...values.map(x=>x[1])),span=Date.parse(values.at(-1)[0])-Date.parse(values[0][0]);
 let dots=values.map(([t,k])=>[10+400*(Date.parse(t)-Date.parse(values[0][0]))/(span||1),125-105*(k-low)/Math.max(1,high-low),t,k]);
 let graph=values.length>1?'<svg viewBox="0 0 420 145" class="chart" role="img" aria-label="累计星数变化"><path stroke="#dfe9e3" d="M10 20H410M10 72H410M10 125H410"/><polyline points="'+dots.map(([a,b])=>a+','+b).join(' ')+'" stroke="#116c59" stroke-width="2.6" fill="none"/>'+dots.map(([a,b,t,k])=>'<circle cx="'+a+'" cy="'+b+'" r="3.7" fill="#116c59"><title>'+esc(t.slice(0,10))+' · '+fmt(k)+'</title></circle>').join('')+'</svg>':'<p class="para">目前只有一天的记录，下一次采集到该项目的日快照后将显示曲线。</p>';
 el('curve').innerHTML=graph+'<div class="quiet">累计星数 · 只展示入榜且有记录的日期</div>'+values.slice().reverse().map(([t,k])=>'<div class="source">'+esc(t.slice(0,16).replace('T',' '))+'<span>'+fmt(k)+' ★</span></div>').join('')
}
el('items').onclick=e=>{let b=e.target.closest('[data-repo]');if(!b)return;selected=b.dataset.repo;el('name').textContent=selected;curve(7);el('trend').showModal()};
el('close').onclick=()=>el('trend').close();
document.querySelectorAll('[data-days]').forEach(b=>b.onclick=()=>curve(Number(b.dataset.days)));
el('q').oninput=el('lang').onchange=()=>{take=15;draw()};
el('more').onclick=()=>{take+=15;draw()};
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{mode=b.dataset.mode;take=15;draw()});
el('allAI').onclick=()=>{mode='ai';el('q').value='';el('lang').value='';take=15;draw();el('finder').scrollIntoView()};
el('dates').add(new Option('最新榜单',''));
boot.history.forEach(day=>el('dates').add(new Option(day+' · 日快照',day)));
el('dates').onchange=async e=>{
 const key=e.target.value;el('dates').disabled=true;
 try{if(key){const r=await fetch('./archive/'+key+'.json');if(!r.ok)throw Error();data=await r.json()}else{data=boot.data}
 mode='weekly';display();el('hero').scrollIntoView()}
 catch{el('banner').innerHTML='<div class="notice">历史快照暂时无法读取，请稍后再试。</div>';el('banner').scrollIntoView()}
 finally{el('dates').disabled=false}
};
display();
setInterval(async()=>{if(document.hidden||data!==boot.data||el('trend').open)return;
 try{const r=await fetch('./latest.json',{cache:'no-store'});if(r.ok&&(await r.json()).at>boot.data.at)el('banner').innerHTML='<div class="notice">有新榜单了　<a href="./">查看最新内容</a></div>'}catch{}},300000);

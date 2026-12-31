// Record the version explicitly acknowledged, independently of page loads, polls and chat windows.
let newsBaseline=0,newsLimit=30,newsShowAll=false;
const chatOnlyWindow=()=>new URLSearchParams(location.search).has('chat');
function newsStartup(){
 const day=Math.floor(new Date().setHours(0,0,0,0)/1000);
 const last=qxRead('seen',0);
 threadSince=Number.isFinite(last)&&last>0?last:day;
 newsBaseline=qxRead('news-base',threadSince);
 if(!Number.isFinite(newsBaseline)||newsBaseline<=0)newsBaseline=day;
 if(chatOnlyWindow())return;
 if(!qxRead('news-base',0))qxWrite('news-base',newsBaseline);
 if(performance.getEntriesByType('navigation')[0]?.type==='reload')threadSince=qxRead('news-since',threadSince);
 else{qxWrite('news-since',threadSince);qxWrite('seen',threadOpened)}
}
// The worker snapshot contains only its last 80 events. Backfill a small local index,
// fetching the full record only on click. Use a separate request with no research settings.
const newsHistory=new Map();
let newsCursor=0,newsBusy=false,newsError='',newsCoverage=null,newsRetryAt=0,newsQueued=false;
async function syncNewsHistory(inspect=false){
 const head=threadData?.newsHead;
 if(!isDesk||!liveConnected||chatOnlyWindow()||!Number.isSafeInteger(head)||head<0||!newsBaseline)return;
 if(newsBusy){newsQueued||=inspect;return}
 if(!inspect&&(head===newsCursor||now()<newsRetryAt))return;
 if(head<newsCursor){newsCursor=0;newsHistory.clear()}
 newsBusy=true;newsError='';
 try{
  let coverage=inspect;
  do{
   const response=await fetch('/research',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},
    body:JSON.stringify({op:'today-page',window:windowId,since:newsBaseline,opened:threadSince,head,cursor:newsCursor,coverage}),
    signal:AbortSignal.timeout(16000)});
   if(!response.ok)throw Error();
   const data=await response.json();
   if(!Array.isArray(data.events)||!Number.isSafeInteger(data.cursor)||data.cursor>head||
    (newsCursor<head&&data.cursor<=newsCursor)||data.cursor<newsCursor)throw Error();
   if(coverage)newsCoverage=data.coverage;
   coverage=false;
   for(const event of data.events)newsHistory.set(event.id,event);
   newsCursor=data.cursor;
  }while(!departed&&newsCursor<head);
  newsRetryAt=0
 }catch{
  newsError='部分历史记录未能载入，当前只显示已取得的变化。';newsRetryAt=now()+60
 }finally{
  newsBusy=false;
  if(!departed){
   newsRefresh();
   if(newsQueued||threadData?.newsHead!==head){
    const again=newsQueued;newsQueued=false;syncNewsHistory(again)
   }
  }
 }
}
ui['news-retry']=()=>syncNewsHistory(true);

function newsAllowed(job,refs){
 const cfg=runs.get(job)?.cfg;
 return refs.every(x=>!x.private&&x.source!=='qq'&&(!x.source||
   ((!Array.isArray(cfg?.sites)||cfg.sites.includes(x.source))&&(!Array.isArray(liveCfg.sites)||liveCfg.sites.includes(x.source)))))
}
function newsFact(e){
 const f=e.f;
 if(!f||!e.online||f.raw||f.private||f.pending?.private)return false;
 return newsAllowed(e.online,[...f.support||[],...f.against||[],...f.pending?.support||[],...f.pending?.against||[]])
}
function newsBook(x){
 return !x.private&&newsAllowed(x.job,[...x.references||[],{source:x.site}])
}
function newsChanges(){
 const all=[],read=new Set(db.newsRead||[]),hidden=new Set(db.dismissed||[]),groups=new Map();
 const add=(kind,id,stamp,at,title,summary,action,target,priority=0,group='',detail='')=>{
  if(!at||at<newsBaseline)return;
  const key=JSON.stringify([kind,id,stamp]);
  const item={kind,key,at,title,summary,action,target,priority,seen:read.has(key)};
  if(!group){all.push(item);return}
  const previous=groups.get(group);
  const member={key,target,detail,at,seen:item.seen};
  if(!previous){
   item.members=[member];groups.set(group,item);all.push(item)
  }else{
   previous.members.push(member);
   if(priority>previous.priority||priority===previous.priority&&at>previous.at){
    previous.summary=summary;previous.priority=priority
   }
   previous.at=Math.max(previous.at,at);
   previous.seen&&=item.seen
  }
 };
 for(const e of evidence){
  const f=e.f;if(!newsFact(e)||hidden.has(e.id))continue;
  const t=factChange(f);
  if(t<newsBaseline)continue;
  const change=f.pending||f.against?.length||f.versions?.length||factDue(f)||f.life?.changed;
  if(!change&&f.relevance!=='direct')continue;
  const why=f.pending?'新旧判断待复核':factDue(f)?'时效待查':f.against?.length?'出现反面材料':f.versions?.length?'判断有修订':f.life?.changed?'核实记录有变化':'新证据';
  const types=[...(f.relevance==='direct'&&e.at===t?['evidence']:[]),...(f.pending||f.against?.length?['conflict']:[]),...(f.versions?.length?['revision']:[]),...(factDue(f)?['expiry']:[])];
  const watched=(db.follows||[]).filter(w=>matchesFollow(w,e,t,types));
  const label=watched.length?'关注「'+watched.map(w=>w.label).join('、')+'」 · ':'';
  const statement=f.statement||e.question||'';
  // Keep different subjects, conditions, competing versions and positions separate.
  const group=statement?JSON.stringify([e.online,e.name,why,f.state,statement.trim(),f.life?.condition,
   f.life?.starts,f.life?.expires,f.pending?.statement]):'';
  const details=uniq([...(f.support||[]),...(f.against||[]),...(f.pending?.support||[])].map(r=>r.title||r.source).filter(Boolean));
  const stamp=[t,f.noticeKey||f.lifeKey||f.state];
  if(f.noticeKey&&f.lifeKey&&read.has(JSON.stringify(['研究',e.id,[t,f.lifeKey]])))read.add(JSON.stringify(['研究',e.id,stamp]));
  add('研究',e.id,stamp,t,e.name,label+why+' · '+short(statement||e.claim,100),'evidence',e.id,
   watched.length?3:change?2:1,group,short(details.join('、')||e.kind,100))
 }
 const events=new Map(newsHistory);
 for(const x of threadData?.events||[])events.set(x.id,x);
 for(const x of events.values())if(!x.private&&x.source!=='qq')add('巡游',x.id,x.at,x.at,x.title,short(x.reason||x.question,100),'qx-event',x.id);
 for(const x of db.books||[])if(newsBook(x))add('文章',x.id,x.at,x.at,x.title,x.kind+' · '+x.author,'qx-book',x.id);
 return all.sort((a,b)=>Number(a.seen)-Number(b.seen)||b.priority-a.priority||b.at-a.at)
}
function newsCheck(){
 if(!isDesk)return '本地快照，无法核对后台采集。';
 if(!liveConnected||linkFault)return '尚未确认采集状态 · '+(linkFault||'后台未连接');
 const reads=[...runs.values()].flatMap(j=>j.reads||[]).filter(x=>x.at>threadSince&&x.site!=='qq');
 const errors=reads.filter(r=>r.error).sort((a,b)=>b.at-a.at);
 const result=reads.some(r=>!r.error)||newsCoverage?.success>0;
 if(newsCoverage?.last&&(!errors.length||newsCoverage.last.at>=errors[0].at))
  errors.unshift({...newsCoverage.last,error:newsCoverage.last.status});
 if(errors.length){
  const last=errors[0];
  return (result?'部分采集未完成':'未能采集')+' · '+(platforms[last.site]||last.site)+' · '+short(last.error,100)+' · '+date(last.at,true)
 }
 const pending=[...runs.values()].reduce((n,j)=>n+(j.routes||[]).filter(b=>['pending','review'].includes(b.status)).length,0);
 if(pending)return '还有 '+pending+' 条线索在等待判断或核实。';
 if(result)return '已检查近期采集记录，暂无新的未读变化。';
 return background?.paused?'后台已暂停，期间没有新的采集记录。':'暂无近期采集记录，无法判断是否有变化。'
}
function newsCard(x){
 const summary=[x.kind,x.seen?'已读':x.at<threadSince?'上次未读':'未读',date(x.at,true),x.summary].join(' · ');
 const multi=x.members?.length>1;
 const heading=multi?`<details class="news-group"><summary><strong>${esc(x.title)} · ${x.members.length} 份记录</strong><small>${esc(summary)}</small></summary>
 ${x.members.sort((a,b)=>b.at-a.at).map(m=>row('evidence',m.target,m.detail||x.title,date(m.at,true)+' · '+(m.seen?'已读':'未读'))).join('')}</details>`:row(x.action,x.target,x.title,summary);
 const keys=multi?x.members.map(m=>m.key):[x.key];
 return `<div class="news-row">${heading}${button(x.seen?'news-undo':'news-read',JSON.stringify(keys),x.seen?'标为未读':'标为已读','', 'text')}</div>`
}
function newsPanel(){
 const all=newsChanges(),unread=all.filter(x=>!x.seen),items=newsShowAll?all:unread;
 const cards=items.slice(0,newsLimit).map(newsCard).join('');
 const note=newsBusy?'正在核对本机历史记录…':newsError||[newsCoverage?.limited?'采集状态只覆盖最近 90 天。':'',newsCoverage?.fault?'有采集记录未能保存。':''].join('');
 const controls=button('news-all','',newsShowAll?'只看未读':'含已读','','text');
 const status=newsCheck();
 return qxPanel('研究、巡游与阅读 · '+unread.length+' 条未读',
  (note?'<p role="status">'+esc(note)+(newsError?button('news-retry','','重试','','text'):'')+'</p>':'')+
  ((cards&&unread.length||note)&&!status.includes('未完成')&&!status.includes('未能采集')?'':'<p>'+esc(status)+'</p>')+
  `<div id="news-items">${cards}</div><div class="buttons">${items.length>newsLimit?button('news-more','','再看 '+Math.min(30,items.length-newsLimit)+' 条','next','text'):''}
  ${unread.length?button('news-page','','将已列出的未读项标为已读','ok','text'):''}</div>`,controls)
}
function newsRefresh(){
 const el=$('#news-panel');
 if(el&&dlg.open){
  const y=dlg.scrollTop,expanded=new Set([...el.querySelectorAll('details[open] [data-a=evidence]')].map(b=>b.dataset.id));
  el.innerHTML=newsPanel();
  for(const b of el.querySelectorAll('details [data-a=evidence]'))if(expanded.has(b.dataset.id))b.closest('details').open=true;
  dlg.scrollTop=y
 }
 const badge=$('.press-news');
 if(badge)badge.outerHTML=editionUpdates()
}
function newsSet(keys,seen){
 if(chatOnlyWindow())return;
 const before=db.newsRead||[],set=new Set(before);
 // Only the current version appears in Today. Retire superseded receipts when it is acknowledged.
 const targets=new Set(keys.map(k=>JSON.parse(k)).filter(([kind])=>kind==='研究').map(([,id])=>id));
 if(targets.size)for(const k of set){
  try{const [kind,id]=JSON.parse(k);if(kind==='研究'&&targets.has(id))set.delete(k)}catch{}
 }
 for(const key of keys)if(seen)set.add(key);else set.delete(key);
 db.newsRead=[...set];
 if(!save()){db.newsRead=before;return toast('已读状态尚未保存')}
 newsRefresh()
}
ui['news-all']=()=>{newsShowAll=!newsShowAll;newsLimit=30;newsRefresh()};
ui['news-read']=key=>newsSet(JSON.parse(key),true);
ui['news-undo']=key=>newsSet(JSON.parse(key),false);
ui['news-more']=()=>{newsLimit+=30;newsRefresh()};
ui['news-page']=()=>newsSet($$('#news-items [data-a=news-read]').flatMap(b=>JSON.parse(b.dataset.id)),true);

// Persist scroll offsets per publication, with no article text in the separate position store.
function resumeReading(key){
 const paper=dlg.querySelector('.long-page,.brief-body');
 if(!paper||!key)return;
 paper.dataset.pageMark=key;
 keepReading();
 const pos=qxRead('reading-marks',[])?.find?.(m=>m?.key===key);
 if(pos?.y>0)dlg.scrollTop=pos.y
}
let readingTimer,readingMark;
function keepReading(){
 clearTimeout(readingTimer);
 if(!readingMark)return;
 const mark=readingMark;readingMark=null;
 const old=qxRead('reading-marks',[]);
 qxWrite('reading-marks',[mark,...(Array.isArray(old)?old:[]).filter(x=>x.key!==mark.key)].slice(0,200))
}
dlg.addEventListener('scroll',()=>{
 const key=dlg.querySelector('[data-page-mark]')?.dataset.pageMark;
 if(!key||!dlg.open||chatOnlyWindow())return;
 if(readingMark?.key!==key)keepReading();
 readingMark={key,y:Math.round(dlg.scrollTop)};
 clearTimeout(readingTimer);readingTimer=setTimeout(keepReading,200)
});
window.addEventListener('pagehide',keepReading);

const followTypes={evidence:'新增直接证据',conflict:'反证或分歧',revision:'判断修订',expiry:'到期或待复查'};
function followEnabled(w){
 return !w.disabled&&(!w.job||runs.has(w.job))
}
function matchesFollow(w,e,t,types){
 if(!followEnabled(w)||w.job&&w.job!==e.online||t<w.after||!w.types.some(k=>types.includes(k)))return false;
 const f=e.f;
 if([f.noticeKey,f.lifeKey||f.state].some(k=>k&&w.baseline?.includes(JSON.stringify([e.id,k,t]))))return false;
 if(!w.terms.length)return true;
 const text=[e.name,e.question,...[...f.support||[],...f.against||[]].flatMap(x=>[x.title,x.quote])].filter(Boolean).join(' ');
 return w.terms.some(s=>textHit(text,s))
}
function followList(){
 const rows=(db.follows||[]).map(w=>{
  const j=runs.get(w.job);
  const scope=w.job?(j?short(boardTitle(j),42):'研究未载入'):'全部研究';
  return row('news-follow',w.id,w.label,[w.disabled?'已停用':followEnabled(w)?'已关注':'等待研究载入',scope,w.types.map(k=>followTypes[k]).join('、'),'设于 '+date(w.after,true)].join(' · '),'settings')
 });
 return qxPanel('关注变化',rows.join('')||'<p>可关注某个课题或关键词。出现新证据、反证、修订或到期记录时，在今日优先显示。</p>',button('news-follow','','新增关注','add','text'))
}
ui['news-follow']=id=>followForm(id,'');
ui['news-follow-case']=job=>followForm('',job);
function followForm(id,job){
 const w=db.follows?.find(x=>x.id===id);
 if(id&&!w)return toast('关注已移除，请重新打开');
 const active=w?.job||job||'';
 const cases=[...runs.values()].map(j=>option(j.id,short(boardTitle(j),62),active)).join('');
 showBox('关注研究变化',`<p>只匹配本空间已收集的研究，打开今日和收到更新时检查。不会向模型发送关键词，不会恢复暂停的研究，也不会由会员身份推算时间。</p>
 <label>关注对象<input id="watch-label" maxlength="100" value="${esc(w?.label||(job&&runs.has(job)?short(boardTitle(runs.get(job)),90):''))}" placeholder="给自己看的名称"></label>
 <label>范围<select id="watch-case">${option('','全部研究',active)+cases+(active&&!runs.has(active)?option(active,'关联研究暂未载入',active):'')}</select></label>
 <label>关键词，用逗号分开，任一命中即可<input id="watch-terms" maxlength="500" placeholder="指定课题时可留空" value="${esc(w?.terms.join('，')||'')}"></label>
 <h3>提醒条件</h3>${Object.entries(followTypes).map(([k,name])=>`<label><input type="checkbox" name="follow-type" value="${k}" ${!w||w.types.includes(k)?'checked':''}> ${name}</label>`).join('')}
 <label><input type="checkbox" id="watch-disabled" ${w?.disabled?'checked':''}> 暂停这项关注</label>
 <p role="status" id="watch-status">按设置后的新变化提醒，优先展示在今日。需要定时通知时，请另设个人提醒。</p>
 <div class="buttons">${button('news-follow-save',id,'保存关注','ok','btn primary')+(w?button('news-follow-delete',id,'删除关注','trash','text'):'')+button('back','','返回')}</div>`,false,true)
}
function saveFollows(rows){
 const old=db.follows;db.follows=rows;
 if(!save()){db.follows=old;return toast('关注未保存')}
 closeDialog();refresh();ui['desk-news']()
}
ui['news-follow-delete']=id=>{
 if(confirm('删除这项关注？原研究和资料会保留。'))saveFollows((db.follows||[]).filter(w=>w.id!==id))
};
ui['news-follow-save']=id=>{
 const label=$('#watch-label').value.trim(),job=$('#watch-case').value;
 const terms=uniq($('#watch-terms').value.split(/[,，\n]/).map(s=>s.trim()).filter(Boolean));
 const types=$$('[name=follow-type]:checked').map(el=>el.value),disabled=$('#watch-disabled').checked;
 if(!label||(!job&&!terms.length)||!types.length||terms.length>12)return $('#watch-status').textContent='请填写对象，选择课题或填写 1 至 12 个关键词，并勾选至少一种变化。';
 const old=db.follows?.find(w=>w.id===id);
 if(id&&!old)return toast('关注已变化，请重新打开');
 const same=old&&old.job===job&&sameData(old.terms,terms)&&sameData(old.types,types);
 const after=same?old.after:now();
 const baseline=same?old.baseline:evidence.filter(e=>e.f&&factChange(e.f)>=after).map(e=>JSON.stringify([e.id,e.f.noticeKey||e.f.lifeKey||e.f.state,factChange(e.f)]));
 const entry={id:id||crypto.randomUUID(),label,job,terms,types,disabled,after,baseline};
 saveFollows([entry,...(db.follows||[]).filter(w=>w.id!==id)])
};
function validFollow(w){
 return !!(w&&typeof w.id==='string'&&typeof w.label==='string'&&typeof w.job==='string'&&Number.isFinite(w.after)&&Array.isArray(w.terms)&&w.terms.every(t=>typeof t==='string')&&
 Array.isArray(w.types)&&w.types.every(t=>Object.hasOwn(followTypes,t))&&Array.isArray(w.baseline)&&w.baseline.every(t=>typeof t==='string'))
}

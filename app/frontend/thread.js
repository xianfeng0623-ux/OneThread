// Four workspaces share one evidence graph. Navigation never mutates investigation state.
let threadCase='',threadRestoring=false,threadData=null,threadSince=0;
const threadBack=[],threadViews={},threadOpened=now();
const threadGroups={
 today:[['today','今日概览'],['day','每日简报'],['home','起始页']],
 world:[['world','探索路径'],['journey','探索控制'],['trail','探索记录']],
 cases:[['cases','问题档案'],['mind','思维导图'],['study','研究台'],['topics','我的主题']],
 library:[['archive','知识星盘'],['library','目录与资料'],['notes','收藏与笔记'],['essays','深度文章']]
};
function threadGroup(){
 if(page==='world'&&space.type==='area')return 'library';
 return Object.keys(threadGroups).find(k=>threadGroups[k].some(x=>x[0]===page))||'settings'
}
function enterResearch(){
 const active=background?.paused||threadData?.tracePaused?[]:db.minds.filter(m=>{
  const j=runs.get(m.id);
  return j?!j.auto&&j.status==='running':mindBusy.has(m.id)
 });
 const m=active.find(m=>m.id===db.lastStudy)||active.sort((a,b)=>b.at-a.at)[0];
 return m?ui['open-map'](m.id):navigate('mind')
}
ui['desk-enter']=id=>{
 document.body.classList.remove('open');$('#shade').hidden=true;
 if(id==='library')return threadSky('area');
 if(id==='world')return threadSky('path');
 if(id==='cases')return enterResearch();
 if(id==='today'){archive=false;issueTab='report';viewIssue=''}
 navigate(id)
};
function sectionTools(){
 const group=threadGroup();
 if(page==='home'||group==='settings'||page==='day')return '';
 const links=group==='library'?[['archive','星盘'],['library','资料库'],['notes','收藏与笔记'],['essays','深度文章']]:
  group==='world'?[['world','探索路径'],['journey','探索控制'],['trail','探索记录']]:
  [['mind','调查桌'],['topics','我的主题']];
 const id=page==='world'&&space.type==='area'?'archive':page;
 return '<nav class="desk-tools" aria-label="本页工具">'+links.map(([k,t])=>k===id&&!(k==='mind'&&activeMind())?'':button('qx-tab',k,t,'','text')).join('')+
  (group==='cases'&&activeMind()&&page==='mind'?button('qx-case',mindId,'研究档案','book','text'):'')+ib('desk-menu','','layers','栏目工具','ib desk-menu')+'</nav>'
}
ui['desk-menu']=()=>{
 const g=threadGroup();
 showBox('栏目工具',threadGroups[g].filter(([k])=>!['study','cases'].includes(k)).map(([k,t])=>row('qx-tab',k,k==='mind'?'调查桌':t,'')).join('')+
  (page==='mind'&&activeMind()?row('qx-case',mindId,'研究档案','当前答案、证据与进度'):''))
};
function threadView(){return Object.fromEntries(['viaCover','exampleView','z','x','y','overview','lock','type','who','pathFocus','soloKey','beforeSolo','pinnedBranch','targetName','targetId','cloudScale','cloudSelected','requested','includeExample','steps'].map(k=>[k,space[k]]))}
function threadRemember(){
 if(page==='world'&&!space.viaCover&&!space.exampleView)threadViews[space.type]=threadView();
 threadBack.push({page,threadCase,activeTask,focus,mindId,scroll:screen.scrollTop,origin:skyOrigin,sky:page==='world'?threadView():null,viewIssue});
 if(threadBack.length>32)threadBack.shift()
}
function threadSky(type){
 if(page==='world'&&space.type===type&&!space.exampleView)return;
 const saved=threadViews[type];
 if(!saved){skyOrigin=null;return openSpace(type,'',false,false)}
 if(page==='world')threadRemember();
 Object.assign(space,saved,{all:[],hoverKey:'',exampleView:false});skyOrigin=null;navigate('world',true)
}
ui['thread-back']=()=>{
 const prev=threadBack.pop();if(!prev)return;
 if(page==='world'&&!space.viaCover&&!space.exampleView)threadViews[space.type]=threadView();
 threadRestoring=true;
 try{
  ({threadCase,activeTask,focus,mindId,viewIssue}=prev);
  skyOrigin=prev.origin||null;
   if(prev.sky)Object.assign(space,prev.sky,{all:[],hoverKey:''});
  navigate(prev.page,true);screen.scrollTop=prev.scroll
 }finally{threadRestoring=false}
};
ui['qx-tab']=id=>{
 document.body.classList.remove('open');$('#shade').hidden=true;
 if(id==='archive'||id==='world'){closeDialog();return threadSky(id==='archive'?'area':'path')};
 if(id==='cases')threadCase='';
 if(id==='mind'&&page==='cases'&&threadCase)return ui['open-map'](threadCase);
 navigate(id)
};
const reminderBasis={user:'自己指定',account:'账号页面显示',notice:'公开公告',estimate:'个人估算',unknown:'依据未分类'};
function alertCaption(n){
 const basis=Object.hasOwn(reminderBasis,n.basis)?reminderBasis[n.basis]:reminderBasis.unknown;
 return basis+' · '+n.source
}
function urgentInsert(){
 const due=qxRead('reminders',[]).filter(n=>!n.done&&!alertStale(n)&&n.time<=now()).sort((a,b)=>a.time-b.time);
 return '<div id="press-urgent">'+due.map(n=>'<button '+act('qx-alert',n.id)+'><strong>到时提醒</strong><b>'+esc(n.label)+'</b><small>'+esc(date(n.time,true))+' · '+esc(alertCaption(n))+'</small>'+I('next',14)+'</button>').join('')+'</div>'
}
function editionUpdates(){
 const n=newsChanges().filter(x=>!x.seen).length;
 return button('desk-news','','提醒与研究动态'+(n?' · '+n:''),'time','text press-news')
}
ui['desk-news']=()=>{newsShowAll=false;newsLimit=30;syncNewsHistory(true);showBox('提醒与研究动态',threadToday(),true)};
function qxTitle(kicker,title,caption,tools=''){
 return `<header class="qx-title"><div><small>${esc(kicker)}</small><h1>${esc(title)}</h1><p>${esc(caption)}</p></div><div class="buttons">${tools}</div></header>`
}
const qxNum=i=>String(i).padStart(2,'0');
function qxPanel(name,body,tools=''){
 return `<section class="qx-panel"><header><h2>${esc(name)}</h2>${tools}</header>${body}</section>`
}
function threadToday(){
 const notices=qxRead('reminders',[]).sort((a,b)=>a.time-b.time);
 const alerts='<div id="tray-warning" role="status">'+esc(trayProblem)+'</div>'+notices.map(n=>row('qx-alert',n.id,n.label,(n.done?'已处理 · ':alertStale(n)?'依据已变 · 待确认 · ':n.time<=now()?'已到时间 · ':'')+date(n.time,true)+' · '+alertCaption(n)+(trayLabel(n)?' · '+trayLabel(n):''),'time')).join('');
 return qxTitle('ONE THREAD    /    '+date(threadOpened,true),'今日',threadSince?'自 '+date(threadSince,true)+' 打开以来':'循一线，寻万象',button('qx-alert','','添加提醒','add')+button('nav','cases','查看研究','research','btn primary'))+
 qxPanel('个人提醒',alerts+(!notices.length?'<p>暂无个人提醒。</p>':''),button('qx-review','','历史复核','history','text'))+
  '<div id="news-panel">'+newsPanel()+'</div>'+followList()+
  qxPanel('值得细读',qxShelf().filter(newsBook).slice(0,3).map(qxBook).join('')||'<p>暂无收录的长文。</p>','<div class="buttons">'+originalsButton()+button('nav','essays','文库','next','text')+'</div>')+
  '<div class="buttons">'+button('nav','journey','管理探索','next','text')+button('platform-log','0','查看采集记录','history','text')+'</div>'
}
ui['qx-review']=()=>showBox('待复核和有分歧的材料',evidence.filter(e=>newsFact(e)&&(e.f.pending||e.f.against?.length||e.f.versions?.length)).map(e=>row('evidence',e.id,e.name,date(e.at,true)+' · '+e.question)).join(''),true);
// The tray only receives opaque schedule keys and timestamps after explicit consent.
let traySeq=0,trayLast=null,trayProblem='',trayStates={};
function trayLabel(n){
 if(!n?.trayToken||n.done||alertStale(n))return '';
 const s=trayStates[n.trayToken];
 return trayProblem||(!s?'等待托盘同步':s.sent?'已提交给 Windows · '+date(s.sent,true):s.retry?'通知提交失败，稍后重试':'已安排托盘通知')
}
async function syncTray(force=false){
 if(!isDesk||!db.trayClient||memory||storageProblem||isolation.length)return;
 const items=(db.reminders||[]).filter(n=>n.trayToken&&!n.done&&!alertStale(n))
  .map(n=>({token:n.trayToken,due:n.time}));
 const signature=JSON.stringify([db.trayClient,items]);
 if(signature===trayLast&&(!force||!items.length&&!trayProblem))return;
 try{if(storedText!==localStorage.getItem(key))return}catch{return}
 trayLast=signature;
 const seq=++traySeq;
 try{
  const r=await fetch('/tray-reminders',{method:'POST',keepalive:items.length<800,signal:AbortSignal.timeout(6000),
   headers:{'Content-Type':'application/json','X-Shiwen':'1'},
   body:JSON.stringify({client:db.trayClient,revision:db.revision,items})});
  const v=await r.json();
  if(seq!==traySeq)return;
  if(!r.ok||v.error||!v.items)throw Error();
  trayStates=v.items;
  const warning=!v.active&&items.length?'托盘未运行，启动后台后才能通知':'';
  if(warning&&warning!==trayProblem)toast(warning);
  trayProblem=warning
 }catch{
  if(seq!==traySeq)return;
  const warning='托盘同步失败，旧通知可能仍有效。请保持窗口打开，稍后自动重试';
  if(trayProblem!==warning)toast(warning);
  trayProblem=warning
 }
 const line=$('#tray-state');
 if(line)line.textContent=trayLabel(db.reminders?.find(n=>n.id===line.dataset.reminder))||trayProblem;
 const banner=$('#tray-warning');if(banner)banner.textContent=trayProblem
}
function qxRead(k,fallback){
 if(['books','reminders','milestones'].includes(k)&&Array.isArray(db[k]))return structuredClone(db[k]);
 try{return JSON.parse(localStorage.getItem(key+'.thread.'+k))??fallback}catch{return fallback}}
function qxWrite(k,val){
 if(['books','reminders','milestones'].includes(k)){
  const old=db[k];db[k]=val;
  if(save())return true;
  db[k]=old;return false
 }
 try{localStorage.setItem(key+'.thread.'+k,JSON.stringify(val));return true}catch{toast('本机存储不可用，内容尚未保存');return false}}
ui['qx-alert']=(id,memoryId='')=>{
 const n=qxRead('reminders',[]).find(x=>x.id===id);
 const zone=Intl.DateTimeFormat().resolvedOptions().timeZone||'本地时区';
 const basis='<label>时间来源<select name="alertBasis">'+Object.entries(reminderBasis).map(([k,v])=>'<option value="'+k+'" '+(k===(n?n.basis||'unknown':'user')?'selected':'')+'>'+v+'</option>').join('')+'</select></label>';
 const stamp=n?.reviewed?'<small>上次确认 '+esc(date(n.reviewed,true))+' · 设置时区 '+esc(n.zone||'未知')+'。时间按当前时区显示。</small>':'';
 showBox('个人提醒',input('提醒事项','alertTitle',n?.label||'')+reminderSource(n,memoryId)+`<label>本机时间 · ${esc(zone)}<input type="datetime-local" name="alertTime" value="${n?new Date(n.time*1000-new Date(n.time*1000).getTimezoneOffset()*60000).toISOString().slice(0,16):''}"></label>`+stamp+basis+input('时间依据（如平台显示、自己估算）','alertFrom',n?.source||'')+`<label><input type="checkbox" id="qx-notify" ${n?.notify?'checked':''}> 窗口运行时通知，显示事项和依据</label>${isDesk?`<label><input type="checkbox" id="qx-tray" ${n?.trayToken?'checked':''}> 托盘运行时通知，关窗后仍有效</label><small>仅显示到期条数。退出后台后暂停，重启后补发。Windows 可能静音或隐藏通知。</small><p id="tray-state" role="status" data-reminder="${esc(id)}">${esc(trayLabel(n)||trayProblem)}</p>`:''}<p>提醒仅保存在本机。估算时间请标清依据。</p><div class="buttons">${button('qx-alert-save',id,'保存提醒','ok','btn primary')}${n&&!n.done?button('qx-alert-done',id,'已处理','ok'):''}${n?button('qx-alert-remove',id,'删除','delete'):''}</div>`)
 if(isDesk){
  for(const [a,b] of [['#qx-notify','#qx-tray'],['#qx-tray','#qx-notify']])$(a).onchange=()=>{if($(a).checked)$(b).checked=false};
  syncTray(true)
 }
};
ui['qx-alert-done']=id=>{
 const items=qxRead('reminders',[]);
 if(qxWrite('reminders',items.map(n=>n.id===id?{...n,done:now()}:n))){closeDialog();refresh()}
};
ui['qx-alert-remove']=id=>{if(confirm('删除这条个人提醒？')&&qxWrite('reminders',qxRead('reminders',[]).filter(n=>n.id!==id))){closeDialog();refresh()}};
ui['qx-alert-save']=async id=>{
 const field=k=>dlg.querySelector('[name="'+k+'"]').value.trim();
 const time=Date.parse(field('alertTime'))/1000,label=field('alertTitle'),source=field('alertFrom');
 if(!time||!label||!source)return toast('请填好事项、时间和依据');
 const memoryId=field('alertMemory'),sourceMemory=db.memories.find(m=>m.id===memoryId&&!m.disabled);
 if(memoryId&&!sourceMemory)return toast('请选择有效的关联记忆或改为独立提醒');
 const before=qxRead('reminders',[]).find(t=>t.id===id);
 const saveButton=dlg.querySelector('[data-a="qx-alert-save"]');
 const tray=isDesk&&$('#qx-tray').checked;
 let notify=!tray&&$('#qx-notify').checked;
 if(tray&&time<=0)return toast('请核对托盘提醒时间');
 if(tray&&qxRead('reminders',[]).filter(n=>n.trayToken&&n.id!==id&&!n.done).length>=1000)return toast('当前最多可同时安排 1000 条托盘提醒');
 if(notify&&(!window.Notification||await Notification.requestPermission()!=='granted')){toast('系统通知未授权，提醒只在今日展示');notify=false}
 if(!saveButton.isConnected||!dlg.open||memoryId&&(!db.memories.some(m=>m.id===memoryId&&m.version===sourceMemory.version&&!m.disabled)))return toast('关联状态已改变，请重新核对');
 const sent=before?.sent&&before.time===time&&before.notify===notify;
 if(tray)db.trayClient??=crypto.randomUUID();
 const trayToken=tray?(before?.trayToken&&before.time===time&&!before.done?before.trayToken:crypto.randomUUID()):undefined;
 if(qxWrite('reminders',[...qxRead('reminders',[]).filter(n=>n.id!==id),{id:id||crypto.randomUUID(),label,time,source,basis:field('alertBasis'),zone:Intl.DateTimeFormat().resolvedOptions().timeZone,reviewed:now(),notify,sent,trayToken,...(memoryId?{memoryId,memoryVersion:sourceMemory.version}:{})}])){closeDialog();refresh();qxNotify()}
};
function qxNotify(){
 if(!window.Notification||Notification.permission!=='granted'||location.search.includes('chat='))return;
 const list=qxRead('reminders',[]);let changed=false;
 for(const n of list)if(!n.done&&!alertStale(n)&&n.notify&&!n.sent&&n.time<=now())try{new Notification(n.label,{tag:n.id,body:date(n.time,true)+' · '+alertCaption(n)});n.sent=now();changed=true}catch{}
 if(changed)qxWrite('reminders',list)
}
function threadStart(){
 scheduleUpdates();
 newsStartup();
 if(page==='day')refresh();

 syncTray(true);qxNotify();setInterval(()=>{syncTray(true);qxNotify();const e=$('#press-urgent');if(e&&!e.contains(document.activeElement)){const html=urgentInsert();if(e.outerHTML!==html)e.outerHTML=html}},30000)
}

function threadCases(m){
 const j=runs.get(m.id),routes=m.solution?primaryItems(planIndex(m).root):[],facts=(j?.findings||[]).filter(f=>f.relevance==='direct').sort((a,b)=>b.at-a.at);
 const gaps=(j?.sharedWork||[]).filter(v=>['缺口','分歧','未完成'].includes(v.kind)),unclear=facts.filter(f=>f.pending||f.against?.length||factDue(f));
 const summary=routes.map((n,i)=>row('qx-claim',n.id,qxNum(i+1)+'　'+n.title,[n.kind,n.summary?.answer||n.desc||primaryItems(n).map(x=>x.title).join('、')].filter(Boolean).join(' · '))).join('');
 const cite=f=>row('evidence','online'+f.id,f.name,[factState(f),date(factChange(f),true),f.statement].join(' · '));
 return qxTitle('CASE FILE    /    '+(m.track?'持续追踪':'手动更新'),mapLabel(m),m.status+(m.displayTitle&&j?.topic?' · 研究目标　'+j.topic:''),button('open-map',m.id,'编辑导图','branch','btn primary')+button('qx-ask',m.id,'问千寻','spark')+(isDesk?button('space-share',m.id,'共享摘要','book'):''))+
 `<div class="qx-cols"><div>${qxPanel('当前答案',summary||facts.slice(0,4).map(cite).join('')||m.nodes.filter(n=>n.parent==='root'&&!n.route).map(n=>row('open-map',m.id,n.title,n.desc)).join('')||'<p>尚无足够依据形成结论。</p>',routes.length?button('qx-compare',m.id,'条件对比','list','text'):'')}
 ${qxPanel('分歧与待核实',unclear.map(cite).join('')+gaps.map(v=>'<p>'+esc(v.text||v.title||v.summary||v.kind)+'</p>').join('')+(!unclear.length&&!gaps.length?'<p>暂无已登记的争议或缺口。</p>':''))}
 <details class="qx-panel"><summary>原始依据　${facts.length}</summary>${facts.map(cite).join('')}</details></div>
 <div>${j?qxPanel('调查进度',`<p>${esc(j.hint)}</p><div class="buttons">${jobAction(j)+button('job',j.id,'详情','route')+button('qx-queue',j.id,'问题队列','list')}</div>`+j.history.slice(-6).reverse().map(e=>'<p><small>'+esc(date(e.at,true))+'</small>'+esc(e.note)+'</p>').join('')):''}
 ${qxPanel('研究工具','<div class="buttons">'+(j?button('news-follow-case',m.id,'关注变化','time'):'')+button('qx-time',m.id,'证据时间轴','time')+button('qx-xlsx',m.id,'导出 Excel','download')+button('map-track',m.id,m.track?'停止追踪':'开启追踪','time')+'</div>')}
 ${qxPanel('关联文章',qxShelf().filter(v=>v.job===m.id).map(qxBook).join('')||'<p>暂无关联文章</p>',j?'<div class="buttons">'+originalsButton(m.id)+longStart(m.id)+'</div>':'')}</div></div>`
}
ui['qx-case']=id=>{
 const m=mapByKey(id);
 if(!m)return toast('没有找到对应研究');
 if(page!=='mind'||mindId!==id)ui['open-map'](id);
 threadCase=id;
 showBox('研究档案','<div class="case-report">'+threadCases(m)+'</div>',true);
};
ui['qx-task']=id=>openTask(id);
ui['qx-claim']=id=>{if(activeMind()?.id===threadCase)ui['plan-detail'](id)};
ui['qx-compare']=id=>{mindId=id;compareDialog()};
ui['qx-ask']=id=>chatWindow('请根据已查到的证据，解释当前结论和还缺的资料。','',id);
ui['qx-time']=id=>showBox('证据时间轴 · 按收录时间',evidence.filter(n=>n.online===id).sort((a,b)=>b.at-a.at).map(n=>row('evidence',n.id,date(n.at,true)+'　'+n.name,n.question)).join('')||'没有带时间的证据',true);
ui['qx-xlsx']=async id=>{
 const m=mapByKey(id),j=runs.get(id),d=comparisonData(m),cs=d.sets[d.slot].filter(c=>!c.off);
 const rows=[['问题',mapLabel(m)],['研究目标',m.name],['方案','条件 / 类型','当前说明',...cs.map(c=>c.support)]];
 if(m.solution)for(const n of comparisonRows(m))rows.push([n.title,n.kind,n.summary?.answer||n.desc,...cs.map(c=>{const r=checkCondition(c,n,d);return r.mark+' · '+r.reason})]);
 else for(const n of m.nodes.filter(n=>n.id!=='root'))rows.push([n.title,n.origin,n.desc]);
 rows.push([],['收录时间','判断','核实状态','原话','出处','链接']);
 for(const f of j?.findings||[])for(const v of [...f.support,...(f.against||[])])rows.push([date(f.at,true),f.statement,f.state,v.quote,v.title,v.url]);
 if(!isDesk)return toast('请在桌面版中导出工作簿');
 try{
  const count=await downloadVerifiedBook(rows,mapLabel(m));toast('工作簿已回读 '+count+' 行，已请求浏览器下载。')
 }catch(e){toast(e.message)}
};
function qxShelf(){return qxRead('books',[])}
function qxBook(n){return row('qx-book',n.id,n.title,n.kind+' · '+n.author+' · '+date(n.at,true),'book')}
ui['qx-book']=id=>{
 const n=qxShelf().find(x=>x.id===id);if(!n)return;
 showBox(n.kind,longReading(n),true,true);resumeReading('book:'+n.id)
};
ui['qx-collect']=id=>{
 const n=byId[id];
 showBox('收录到深度文章',input('标题','qx-title',videos[n?.bv]?.title||n?.name||'')+input('作者或来源','qx-author',videos[n?.bv]?.author||'')+input('原文地址（可选）','qx-url',n?.url||'')+input('正文或摘录','qx-text',n?.claim||'',true)+`<label>内容性质<select id="qx-kind"><option>外部原文摘录</option><option>外部原文</option><option>AI 整理</option><option>原创调查</option></select></label><label>关联课题<select id="qx-study"><option value="">无</option>${db.minds.map(m=>'<option value="'+esc(m.id)+'" '+(m.id===n?.online?'selected':'')+'>'+esc(mapLabel(m))+'</option>').join('')}</select></label>`+button('qx-save-book',id,'保存','ok','btn primary'),true,true);
 dlg.querySelector('textarea').maxLength=150000
};
ui['qx-save-book']=ref=>{
 const val=k=>dlg.querySelector('[name="qx-'+k+'"]').value.trim();
 const title=val('title'),author=val('author'),url=val('url'),body=val('text');
 if(!title||!author||!body||url&&!/^https?:\/\//i.test(url))return toast('请补全标题、作者和正文，链接仅支持 HTTP 或 HTTPS');
 if(qxWrite('books',[{id:crypto.randomUUID(),title,author,body,url,ref,job:$('#qx-study').value,kind:$('#qx-kind').value,at:now()},...qxShelf()])){closeDialog();refresh();toast('已收录到知识库')}
};

function qxStatus(v){
 if(v.id===threadData?.checking)return '主管正在预查';
 if(v.job)return v.review?.decision==='link'?'关联既有课题':'已移交寻迹';
 if(v.pending){
  if(!v.manual&&!threadData?.auto)return '自动立题已关闭';
  const state=v.manual?'等待移交':v.approved?'已通过预查':'等待预查';
  return state+(threadData?.traceWait?' · '+threadData.traceWait:'')
 }
 return ({defer:'暂缓立题',error:'预查未完成',interrupted:'预查中断',cancelled:'已取消'})[v.review?.decision]||'建议';
}
function qxForumAction(refs,id,route=false){
 const options=Object.entries(threadData?.forums||{}).filter(([key,label])=>refs.some(r=>[key,label].includes(r.source)&&r.url));
 return options.map(([key,label])=>button(route?'qx-forum-route':'qx-follow',key+'|'+id,
  (route?'转巡游看':'浏览')+(options.length>1?label:'')+(key==='stack'?'相关问题':'同一板块'),'compass')).join('')
}
function qxByline(author,at){
 return [author,at?'发布于 '+publishedAt(at):''].filter(Boolean).map(esc).join(' · ')
}
function qxEvent(v){return row('qx-event',v.id,v.title,date(v.at,true)+' · '+v.source+' · '+qxStatus(v))}
ui['qx-event']=async id=>{
 const v=threadData?.events.find(v=>v.id===id)||(await live('roam-record',{event:id}))?.event;
 if(!v)return toast('未找到这条巡游记录');
 const r=v.review,checking=threadData?.checking===id,state=checking?'checking':v.pending?'pending':'suggest';
 const report=r&&!checking?`<h3>${r.decision==='manual'?'手动移交':'处理记录'}　<small>${esc(date(r.at,true))}</small></h3>
  ${r.access?`<small>${esc(r.access)} · 对照 ${r.looked.length} 条旧记录</small>`:''}
  <p>${esc(r.reason)}</p>${r.citation?`<blockquote>${esc(r.citation)}</blockquote>`:''}
  ${r.matched?`<p>关联记录　${esc(r.matched)}</p>`:''}
  ${r.gain?`<p>预期收获　${esc(r.gain)}</p><p>${esc(r.question)}<br>首条检索　${esc(r.query)}</p>`:''}
  ${r.calls?`<small>建档时设定上限 ${r.calls} 次，连续 3 轮没有新增判断时停止。</small>`:''}
  ${r.passages?.length?`<details><summary>补读内容 · ${r.passages.length}</summary>${r.passages.map(p=>`<p>${esc(p.kind)} ${esc(p.ref)}　${esc(p.text)}</p><small>${qxByline(p.author,p.published)} ${briefSourceUrl(p.url)?goLink(briefSourceUrl(p.url),'定位原文'):''}</small>`).join('')}</details>`:''}`:'';
 const parent=v.parentRoute?row('route-info',v.parentRoute,'从寻迹回到巡游','查看上一条线索'):v.parentRoam?row('qx-event',v.parentRoam,'上一条推荐','查看巡游起点'):'';
 showBox('巡游记录',`<small>${esc(v.source)}${v.access?' · '+esc(v.access):''}${v.via?' · '+esc(v.via):''}${v.angle?'　·　'+esc(roamAngle[v.angle]):''}　·　${esc(date(v.at,true))}　·　${qxStatus(v)}</small><h2>${esc(v.title)}</h2><small>${qxByline(v.author,v.published)}</small>${parent}<blockquote>${esc(v.quote||'仅有标题')}</blockquote><p>${esc(v.reason)}</p>
 <h3>发现时的问题</h3><p>${esc(v.question)}</p><p>拟检索　${esc(v.query)}</p>${report}
 <div class="buttons">${objectTools(objectKey('roam',v.id))+goLink(v.url,'原文')}${v.job?button('job',v.job,'研究进度','route'):button('qx-handoff',id+'|'+state,state==='suggest'?'直接交给寻迹':'取消移交','route')}${qxForumAction([v],id)}${v.source==='B 站'?button('qx-related',v.bv+'|'+id,'浏览相关推荐','compass'):v.source==='Hacker News'?button('qx-follow','hn|'+id,'浏览同一投稿人的帖子','compass'):v.source==='V2EX'&&v.node?button('qx-follow','v2|'+id,'在最新主题中看同一板块','compass'):''}</div>`,true,true)
};
ui['qx-queue']=id=>openBoard(id);
function qxRouteOrigin(o){
 const jump=row('qx-event',o.id,'巡游起点',o.title);
 if(!o.question)return jump;
 const ref=o.ref?' · '+o.ref:'';
 let link=briefSourceUrl(o.citationUrl)||o.url;
 if(o.source==='Hacker News'&&o.kind==='评论'&&/^\d{1,16}$/.test(o.ref))link='https://news.ycombinator.com/item?id='+o.ref;
 if(o.source==='B 站'&&o.kind==='分 P 标题'&&/^\d{1,5}$/.test(o.ref)&&/^BV[A-Za-z0-9]{10}$/.test(o.bv))link='https://www.bilibili.com/video/'+o.bv+'/?p='+o.ref;
 return jump+`<details><summary>移交依据 · 待核实</summary>
 <p>最初的问题　${esc(o.question)}</p>
 <small>${esc(o.source)} · ${esc(o.kind||(o.quote?'简介':'标题'))}${esc(ref)}　${esc(date(o.at,true))}</small>
 <blockquote>${esc(o.citation||o.quote||o.title)}</blockquote><small>${qxByline(o.citationAuthor||(!o.citationUrl&&o.author),o.citationPublished||(!o.citationUrl&&o.published))}</small>
 ${link?goLink(link,link===o.url?'查看原帖':'定位原文'):''}
 <p>${esc(o.judgment||o.reason)}</p>
 ${o.gain?`<p>待核实　${esc(o.gain)}</p>`:''}
 ${o.check?`<p>立题　${esc(o.check)}</p>`:''}
 <p>首条检索　${esc(o.firstQuery||o.query)}</p></details>`
}
function threadRoute(j,b,k){
 const origin=b.roamOrigin, refs=[b.newRef,b.ref,origin].filter(r=>r&&!r.private);
 const story=refs.some(r=>['hackernews','Hacker News'].includes(r.source)&&/^https:\/\/news\.ycombinator\.com\/item\?id=\d+$/.test(r.url));
 const bv=refs.filter(r=>['bilibili','B 站'].includes(r.source)).map(r=>r.url?.match(/^https:\/\/(?:www\.)?bilibili\.com\/video\/(BV[A-Za-z0-9]{10})(?:[/?#]|$)/)?.[1]).find(Boolean);
 const board=refs.some(r=>['v2ex','V2EX'].includes(r.source)&&r.node);
 const handoff=origin?qxRouteOrigin(origin):'';
 return '<div class="buttons">'+button('qx-route-ask',k,'问千寻','spark')+qxForumAction(refs,k,true)+(board?button('qx-board-route',k,'转巡游看同一板块','compass'):'')+(story?button('qx-follow-route',k,'转巡游看同一投稿人','compass'):'')+(bv?button('qx-related-route',bv+'|'+k,'转巡游看相关推荐','compass'):'')+(b.userHold?button('qx-release',k,'解除暂停','spark'):['running','ready','waiting','pending','review'].includes(b.status)?button('qx-hold',k,'暂停这条线索','pause'):'')+(!b.bridge&&b.status!=='running'?button('qx-redirect',k,'从这里转向','branch'):'')+'</div>'+handoff
}
ui['qx-route-ask']=k=>ui['object-ask'](objectKey('lead',...k.split('|')));
for(const action of ['hold','release','redirect'])ui['qx-'+action]=async k=>{
 const [id,route]=k.split('|'),b=runs.get(id).routes.find(v=>v.id===route);
 const text=action==='redirect'?prompt('新的公开检索问题，保留原分支和已收集的证据。'):'';if(action==='redirect'&&!text?.trim())return;
 const data=await live('branch-control',{id,route,action,text,expected:b.status});if(data?.jobs){closeDialog();toast('已更新线索，保留课题暂停状态')}
};
const roamAngle={interest:'长期兴趣',near:'相邻领域',unknown:'陌生方向'};
function roamSessions(c){
 if(!c?.sessions?.length)return '';
 const rows=c.sessions.map(s=>{
  const held=s.status==='paused',ended=s.status==='ended',active=['reading','screening'].includes(s.status);
  const state=held?'已暂停':ended?'已结束':s.status==='failed'?'未完成':c.roamPaused?'巡游暂停':active?s.status==='reading'?'读取中':'筛选中':'等待调度';
  const key=[s.source,s.session,s.revision].join('|');
  return `<article class="crew-item session-row" data-status="${held?'paused':active&&!c.roamPaused?'running':s.status}">
   <div class="hrow"><b>${esc(s.label)}　<small>${esc(s.session.slice(-6).toUpperCase())} · ${esc(roamAngle[s.angle]||'公开推荐')}</small></b><span class="crew-topic">${state}</span></div>
   <p>${esc(s.detail)}${s.finishing&&(!active||c.roamPaused)?' · 已发出的请求还在收尾':''}</p>
   <small>共 ${s.rounds} 轮　·　发现 ${s.found} 条　·　模型 ${s.usage.calls||0} 次${s.usage.reported?'　·　已报告 '+s.usage.tokens+' tokens':''}${s.last?'　·　'+esc(date(s.last,true)):''}</small>
   ${s.pendingFeeds?.length?`<details><summary>定向巡游 · ${s.pendingFeeds.length} 条</summary>${s.pendingFeeds.map(t=>`<div class="buttons">${t.parentRoute?button('route-info',t.parentRoute,t.label+' · 查看线索','route','text'):t.parentRoam?button('qx-event',t.parentRoam,t.label+' · 查看起点','route','text'):esc(t.label)}<small>${esc(t.key)}</small>${button('qx-unfollow',s.source+'|'+t.key,'取消请求','','text')}</div>`).join('')}</details>`:''}
   <div class="buttons">${button('roam-log',s.session,'工作记录','history','text')+button('roam-action',key+'|'+(ended?'new':held?'resume':'pause'),ended?'新建会话':held?'恢复':'暂停',ended?'add':held?'spark':'pause','text')+(ended?'':button('roam-action',key+'|end','结束','','text'))}</div>
   </article>`
 }).join('');
 const next=c.after>now()&&!c.roamPaused?'最早下轮时间　'+date(c.after,true):'';
 return qxPanel('调查员 · 巡游会话',rows+'<small>'+esc(next)+'</small>',button('qx-config','','并发与方向','settings','text'))
}
ui['roam-log']=token=>{
 const s=threadData?.sessions?.find(t=>t.session===token);
 if(!s)return toast('会话已变化，请查看巡游记录');
 showBox('巡游会话 · '+s.label,[...s.history].reverse().map(h=>`<div class="crew-item"><small>${esc(date(h.at,true))}　${esc(roamAngle[h.angle]||'')}</small><p>${esc(h.message)}</p>${(h.events||[]).map((id,i)=>button('qx-event',id,threadData.events.find(v=>v.id===id)?.title||'发现 '+(i+1),'next','text')).join('')}</div>`).join('')||'<p>还没有工作记录。</p>')
};
ui['roam-action']=v=>{
 const [source,session,revision,operation]=v.split('|');
 if(operation==='end'&&!confirm('结束这次巡游会话？已有发现和研究会保留。再次巡游此来源需新建会话。'))return;
 return qxCommand({action:'session',source,session,revision:Number(revision),operation})
};
function threadJourney(){
 const c=threadData,ledger=serviceCaps?.budget||{};
 const meter=(name,value,max,hint,action)=>qxPanel(name,`<strong class="qx-count">${value??'—'} <small>/ ${max??'—'} 次</small></strong><progress max="${max||1}" value="${value||0}"></progress><p>${esc(hint)}</p>`,action);
 const pause=(k,p)=>c?button('qx-toggle',k,p?'恢复':'暂停',p?'spark':'pause','text'):'';
 const global=[...runs.values()].flatMap(j=>j.routes.filter(b=>b.scope==='world'||j.auto).map(b=>({b,j})));
 const lines=global.filter(x=>x.b.status==='running'||x.b.status==='ready'),pending=global.filter(x=>['pending','review'].includes(x.b.status));
 return qxTitle('INVESTIGATION    /    CHANNELS','探索控制',background?.paused?'后台已全局暂停':c?'直接提问、首轮检索和引用已有资料不占自动探索次数。':'当前后台未提供双通道状态',button('platform-log','0','平台访问','history')+button('control-open','','后台','settings')+button('qx-config','','额度与时间','time'))+
 `<div class="qx-cols">${meter('寻迹',ledger.used,ledger.limit,c?.tracePaused?'已暂停，保留各个课题的状态':c?.traceWait||c?.traceNote||'按问题搜索、验证和回溯',pause('trace',c?.tracePaused))}
 ${meter('巡游',ledger.roamUsed,ledger.roamLimit,c?.message||'未连接到巡游服务',c?.sources?.length?pause('roam',c.roamPaused):button('qx-config','','选择来源','settings','text'))}</div>
 ${qxPanel('全局探索',`<p>正在探索 ${lines.filter(x=>x.b.status==='running').length}　·　准备探索 ${lines.filter(x=>x.b.status==='ready').length}　·　待定 ${pending.length}</p>`+lines.sort((x,y)=>Number(y.b.status==='running')-Number(x.b.status==='running')).slice(0,6).map(({j,b})=>row('route-info',j.id+'|'+b.id,b.label,(j.status==='paused'?'课题暂停':b.status==='running'?'正在探索':'准备探索')+' · '+b.hint)).join(''),'<div class="buttons">'+button('job-start','','添加起点','add','text')+button('qx-queue','world','决策与队列','list','text')+'</div>')}
 ${roamSessions(c)}
  ${qxPanel('巡游记录',(c?.events||[]).map(qxEvent).join('')||'<p>还没有发现记录。选择来源并开启后，千寻会从平台推荐中寻找线索。</p>')}
 <small>寻迹和巡游分别按模型请求计数。模型服务的实际收费与平台访问限制由服务方决定。</small>`
}
function threadSettings(){return '<div class="qx-settings buttons">'+button('nav','journey','寻迹与巡游','compass')+button('study-budget','','研究额度','time')+button('live-settings','','平台与并发','settings')+button('desktop-conditions','','运行条件','time')+crewButton()+button('spaces','','知识空间','library')+button('desk-audio','','声音与动效','settings')+button('updates','','版本与组件','folder')+button('qx-guide','','使用引导','book')+'<div class="qx-mix">'+volumeSliders()+'</div></div>'}
ui['qx-guide']=()=>showBox('循一线，寻万象',skipHomeChoice()+row('choose-mode','','选择使用模式','新手引导或高级模式')+row('real-start','','跟着千寻调查一个真实问题','接入模型，观察探索，暂停课题后查看知识库和今日。')+row('walk-start','0','离线演示','使用样例练习界面，不调用模型。')+(qxRead('walkPosition',0)?row('walk-start','resume','从上次练习继续','仅保存进度，不保存练习材料。'):'')+row('nav','home','返回主界面','星盘与最近一次研究')+row('desk-tour','0','快速阅读使用说明','查看调查示例与配置说明。')+row('desk-enter','today','进入今日','阅读每日简报、研究变化和提醒。')+row('desk-enter','world','02　探索','从一个起点沿路径查找引文与原始查询。')+row('desk-enter','library','03　知识库','滚轮放大，点击概念查档，可搜索定位。')+row('desk-enter','cases','04　研究','提出问题，按方案比较条件和证据。')+button('back','','结束','ok'));
async function qxCommand(params){
 if(!threadData)return toast('请打开新版桌面后台');
 const res=await live('channel-config',{version:threadData.version,...params});if(res?.channels){closeDialog();refresh();toast(params.action==='related'?'已加入定向巡游，按原有时段和暂停设置执行':params.action==='cancel-related'?'已取消巡游请求':'已保存')}
}
ui['desktop-conditions']=()=>{
 const c=threadData;
 if(typeof c?.keepWorking!=='boolean')return toast('请先连接新版桌面后台');
 showBox('后台运行条件',`<p>当前空间 · ${esc(background?.paused?'已全局暂停':background?.waiting||'按寻迹与巡游各自的时段运行')}</p>
 <label><input type="checkbox" id="keep-working" ${c.keepWorking?'checked':''}> 关闭最后一个窗口后继续自动探索</label>
 <small>主窗口与独立对话窗口都计入。异常断开最多约 105 秒后识别。等待期间保留任务进度，托盘提醒仍可用。</small>
 <label>连续空闲几分钟后才开始自动探索<input type="number" id="idle-minutes" min="0" max="1440" step="1" required value="${c.idleMinutes}"></label>
 <small>填 0 不限空闲时间。仅向 Windows 查询空闲时长。重新使用电脑后不再分配自动任务，已发出的请求可能仍在收尾。手动暂停的任务始终保持暂停。</small>
 <div class="buttons">${button('conditions-save',c.version,'保存运行条件','ok','btn primary')}${button('qx-config','','设置运行时段','time')}</div>`)
};
ui['conditions-save']=version=>{
 const input=$('#idle-minutes');if(!input.reportValidity())return;
 return qxCommand({action:'conditions',version:Number(version),keepWorking:$('#keep-working').checked,idleMinutes:input.valueAsNumber})
};
ui['qx-toggle']=lane=>qxCommand({action:'toggle',lane});
ui['qx-handoff']=k=>{const [event,expected]=k.split('|');return qxCommand({action:'handoff',event,expected})};
ui['qx-follow']=k=>{const [source,event]=k.split('|');return qxCommand({action:'related',source,event})};
ui['qx-forum-route']=k=>{const [source,originJob,originRoute]=k.split('|');return qxCommand({action:'related',source,originJob,originRoute})};
ui['qx-board-route']=k=>{const [originJob,originRoute]=k.split('|');return qxCommand({action:'related',source:'v2',originJob,originRoute})};
ui['qx-follow-route']=k=>{const [originJob,originRoute]=k.split('|');return qxCommand({action:'related',source:'hn',originJob,originRoute})};
ui['qx-unfollow']=k=>{const [source,key]=k.split('|');return qxCommand({action:'cancel-related',source,key})};
ui['qx-related']=k=>{const [bv,event]=k.split('|');return qxCommand({action:'related',bv,event})};
ui['qx-related-route']=k=>{const [bv,originJob,originRoute]=k.split('|');return qxCommand({action:'related',bv,originJob,originRoute})};
ui['qx-config']=()=>{
 const c=threadData;if(!c)return toast('请先连接新版后台');
 const field=(k,t,v,max=100000,min=1)=>`<label>${t}<input type="number" id="qx-${k}" min="${min}" max="${max}" value="${v}"></label>`;
 const check=(k,t,on)=>`<label><input type="checkbox" id="qx-${k}" ${on?'checked':''}> ${t}</label>`;
 showBox('寻迹与巡游',`<div class="qx-config">${field('limit','寻迹每日次数',db.quota)}${field('roamLimit','巡游每日次数',c.roamLimit)}${field('parallel','寻迹并发',c.parallel,3)}${field('interval','巡游间隔（分钟）',c.interval,1440)}${field('start','寻迹起始小时',c.start,23,0)}${field('end','寻迹结束小时',c.end,24,0)}${field('fromHour','巡游起始小时',c.fromHour,23,0)}${field('toHour','巡游结束小时',c.toHour,24,0)}</div>
 <small>本地时间，支持跨夜。起止相同表示全天。寻迹内的课题保底比例在模型与额度中调整。</small>
 <h3>巡游安排</h3><div class="qx-config">${field('roamParallel','每轮最多同时巡游的来源',c.roamParallel??1,3)}${Object.keys(roamAngle).map(k=>field(k,roamAngle[k]+'权重',c.weights?.[k]??(k==='interest'?4:3),100,0)).join('')}</div>
 <small>每个来源一个独立会话。各方向按权重轮流筛选，0 表示不安排。增加并发会加快巡游额度消耗，仍受模型并发上限限制。</small>
 <h3>允许巡游的来源</h3>${[['bili','B 站热门或首页、相关推荐 · '+(c.biliAccess||'公开')],['hn','Hacker News 首页与按需浏览同一投稿人'],['v2','V2EX 热门话题与按需筛选同板块最新主题'],
 ...Object.entries(c.forums||{}).map(([k,t])=>[k,t+(k==='stack'?' 热门问题与相关问题':' 最新主题与同一板块')])].map(([k,t])=>check(k,t,c.sources.includes(k))).join('')}
 <p>B 站仅在另行授权后使用账号推荐，其余巡游使用公开访客。标题、简介和公开摘要会交给调查模型。不会点赞、关注、评论或发消息。${button('provider-settings','','查看账号授权','settings','text')}</p>
 ${check('auto','允许主管预查并自主建立研究档案',c.auto)}${check('active','允许按上述设置运行巡游',!c.roamPaused)}
 <p>开启后，每条新建议最多用 1 次寻迹额度对照旧研究。若寻迹也已授权该来源，会尝试补读一次公开介绍或讨论。关闭后只保留建议，仍可手动移交。</p>
 ${field('studyCap','巡游新课题的后续寻迹上限（次）',c.studyCap??20)}
 <div class="buttons">${button('qx-config-save',c.version,'保存','ok','btn primary')}${button('live-settings','','更多平台设置','settings')}</div>`)
};
ui['qx-config-save']=version=>qxCommand({action:'set',version:Number(version),weights:Object.fromEntries(Object.keys(roamAngle).map(k=>[k,$('#qx-'+k).valueAsNumber])),roamParallel:$('#qx-roamParallel').valueAsNumber,...Object.fromEntries(['limit','roamLimit','studyCap','parallel','interval','start','end','fromHour','toHour'].map(k=>[k,$('#qx-'+k).valueAsNumber])),sources:['bili','hn','v2',...Object.keys(threadData.forums||{})].filter(k=>$('#qx-'+k)?.checked),auto:$('#qx-auto').checked,roamPaused:!$('#qx-active').checked});

ui['qx-library']=()=>threadSky('area');
ui['qx-location']=id=>{space.targetId=id;space.targetName=byId[id].name;locateTerm(space.targetName)};

function qxCluster(p){
 let limit=36;
 showBox(p.label,'<input type="search" placeholder="在这些线索中检索" id="cluster-search"><div id="cluster-list"></div>',true);
 const input=$('#cluster-search');
 function draw(){
  const hits=p.cluster.filter(b=>!input.value||match(b.label+' '+b.q,input.value));
  $('#cluster-list').innerHTML=hits.slice(0,limit).map(b=>row('route-info',p.study+'|'+b.id,b.label,({ready:'准备探索',review:'初筛中',pending:'待决策',held:'暂存'})[b.status]+' · '+b.hint)).join('')+(hits.length>limit?button('qx-next','','还有 '+(hits.length-limit)+' 条'):'')||'无匹配项'
 }
 ui['qx-next']=()=>{limit+=36;draw()};input.oninput=()=>{limit=36;draw()};draw()
}

ui['platform-log']=async raw=>{
 const offset=Number(raw)||0,log=await live('platform-log',{offset});
 if(!log?.rows)return;
 const label=site=>esc(platforms?.[site]||site);
 const pager=`<div class="buttons">${offset?button('platform-log',Math.max(0,offset-60),'上一页','prev'):''}
 ${button('platform-log',0,'最新记录','sync','text')}${log.more?button('platform-log',offset+60,'下一页','next'):''}</div>`;
 showBox('平台访问',`<p>今天记录了 ${log.today.reduce((n,r)=>n+r[1],0)} 次采集操作。一次操作可能读取多条资料或发出多个网络请求。平台限额和模型用量各自计算。</p>
 <p>${log.today.map(([site,n])=>label(site)+' '+n+' 次').join('　·　')}</p>
 <small>保留近 90 天的操作摘要。采集器标记只说明访问途径，不能据此判断登录状态。未记录搜索词、账号、群号或原文。</small>
 ${log.fault?'<p role="alert">部分访问记录未能写入，本页可能不完整。</p>':''}
 ${pager}<div class="atlas-diff" id="platform-history">${log.rows.map(r=>`<section>
 <b>${label(r.site)} · ${esc(r.action)}</b>　${esc(r.status)} · ${r.n} 条
 <small>${esc(date(r.at,true))}　${esc(r.mode)}${r.until?'　当时预计可重试 '+esc(date(r.until,true)):''}</small>
 </section>`).join('')||'<p>还没有采集记录。</p>'}</div>`,true,offset||$('#platform-history')?'replace':true)
};

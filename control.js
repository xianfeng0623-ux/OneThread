// One live state drives the header, research controls, and chat. No generated HTML from the model.
let controlState=null,lastContact=0,controlError='',controlBusy=false;
const stampTime=t=>t?new Date(t*1000).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}):'暂无记录';
function consoleState(){
 const r=controlState;
 const online=!!r&&Date.now()-lastContact<22000&&!controlError&&!r.closing;
 const tasks=online?r.active+(r.roaming||0)+Number(!!r.preflight)+(r.screening?.length||0)+Number(!!r.editor)+Number(!!r.atlas)+Number(r.mind||0)+Number(!!r.search?.query):0;
 const title=!online?(controlError||r?'未连接':'连接中'):r.paused?'已暂停':r.waiting?'等待条件':tasks?'运行中':r.jobs?'等待调度':'空闲';
 return {online,tasks,title,state:!online?'missing':r.paused?'paused':r.waiting?'wait':tasks?'on':r.jobs?'wait':'idle'}
}
function headerControl(){
 if(!isDesk)return '';
 const state=consoleState();
 return `<button type="button" class="control-entry ${state.state}" ${act('control-open')} title="查看或管理后台任务" aria-label="后台管理，${state.title}"><i></i><span>后台</span>${state.title}${state.tasks?' · '+state.tasks:''}</button>`
}
function publicJobs(){
 const ids=new Set(controlState?.ids||[]);
 return [...runs.values()].filter(j=>ids.has(j.id))
}
function counters(j){
 return {active:controlState?.activeByJob?.[j.id]||0,ready:j.routes.filter(b=>b.status==='ready').length,
  waiting:j.routes.filter(b=>b.status==='waiting').length,pending:j.routes.filter(b=>b.status==='pending').length,review:j.routes.filter(b=>b.status==='review').length}
}
function taskState(j){
 if(j.status==='paused')return '已暂停';
 if(controlState?.paused&&j.status==='running')return '后台暂停';
 if(controlState?.waiting&&j.status==='running')return '等待条件';
 if(j.status==='quota')return '等待额度';
 if(j.status==='done')return j.track?'等待复查':'已完成';
 if(controlState?.activeByJob?.[j.id])return '探索中';
 if(controlState.screening?.includes(j.id))return '筛选线索';
 if(j.status==='running')return '等待调度';
 return j.status
}
function queueForJobs(jobs){
 return jobs.flatMap(j=>j.routes.filter(b=>b.status==='ready').map(b=>({j,b}))).sort(({b:a},{b:b})=>leadOrder(a,b))
}
function recentOperations(jobs){
 return jobs.flatMap(j=>j.history.slice(-12).map(v=>({job:j.id,topic:questionLabel(j.topic),...v}))).sort((a,b)=>b.at-a.at)
}
function jobQueue(id){
 showBox('调查线索',queueView('',id||''),true,true);
 refreshLeads()
}
ui['ctl-queue']=async id=>{if(await live('sync'))jobQueue(id)};
function taskPanel(j,brief=false){
 const n=counters(j),live=j.status==='running',done=j.status==='done';
 const initial=j.routes.filter(b=>b.plan).length;
 const recent=j.history.at(-1),active=live?activeRoutes(j):[];
 const blocked=db.permissions.research==='no'||controlState.paused;
 const wallet=serviceCaps?.budget;
 const canSpend=!wallet||(j.auto?wallet.shared:wallet.remaining)>0;
 const resume=!live&&!blocked&&canSpend;
 const buttons=(live?button('ctl-pause',j.id,'暂停课题','pause','btn'):resume?button('ctl-resume',j.id,done?'再次探索':'继续此课题','spark','btn primary'):!blocked?button('usage-view','','查看额度','settings','btn'):'')+
  button('job',j.id,'探索进度','route','text')+button('job-diff',j.id,'变化 '+Object.values(changeRows(j).rows).flat().length,'history','text')+button('study-policy',j.id,'停止条件','settings','text')+button('explore-center',j.id,'探索队列','layers','text')+button('ctl-queue',j.id,'线索库 · '+j.routes.filter(b=>b.ref&&b.ref.source!=='qq').length,'layers','text')+(!j.auto?button('open-map',j.id,'打开导图','branch','text'):'')+
  (!brief?button('ctl-track',j.id,j.track?'关闭追踪':'持续追踪','history','text')+button('ctl-talk',j.id,'带着课题聊','spark','text')+(crewReady?button('team',j.id,'协作中心','layers','text'):''):'');
 const work=controlState.work?.filter(t=>t.id===j.id)||[];
 const signal=work.length?work.map(t=>{
  const time=t.started?' · '+stampTime(t.started)+' 开始':'';
  const title=t.role+' · '+t.title,more=(t.hint||'协作中')+time;
  return t.route?row('route-info',j.id+'|'+t.route,title,more):'<div class="ctl-assignment"><b>'+esc(title)+'</b><small>'+esc(more)+'</small></div>'
 }).join(''):active.length?active.slice(0,3).map(b=>row('route-info',j.id+'|'+b.id,b.label,b.hint)).join(''):'';
 const line=live&&controlState.paused?'已停止分配新任务，恢复后台后继续。':live&&controlState.waiting?controlState.waiting:live&&controlState.interestReady===false?'等待同步探索偏好。':!canSpend?(wallet.remaining?'剩余额度已预留给指定课题。':'后续探索额度不足。普通问答和单次检索仍可用。'):j.status==='done'&&j.track&&j.delay?'下次复查　'+stampTime(j.delay):j.status==='paused'?'保留已有进度，继续后从待探索线索接着查。':j.hint;
 return `<section class="task-block"><div class="ctl-head"><small>${j.auto?'自主探索':'指定课题'}</small><b>${taskState(j)}${n.active?' · '+n.active+' 条执行中':''}</b></div>
 <h3>${esc(mapByKey(j.id)?.displayTitle?mapByKey(j.id).name:questionLabel(j.topic))}</h3><div class="ctl-data">${initial?initial+" 个首轮方向　·　":""}第 ${j.round} 轮　·　${j.findings.length} 条研究记录　·　${n.ready} 条待探索${n.waiting?'　·　'+n.waiting+' 条待重试':''}${n.pending?'　·　'+n.pending+' 条待定':''}${n.review?'　·　'+n.review+' 条待筛选':''}</div>
 ${signal||'<p>'+esc(line||'')+'</p>'}
 ${!brief&&recent?'<small>最近记录　'+stampTime(recent.at)+'　'+esc(short(recent.note,82))+'</small>':''}
 <div class="ctl-buttons">${buttons}</div></section>`
}
function ctlReport(){
 const {online,title,state}=consoleState(),r=controlState;
 if(!online)return `<div class="ctl-message">暂时无法读取后台状态。${esc(controlError||'请检查一线千寻托盘是否运行。')}${button('ctl-refresh','','重新连接','sync','btn')}</div>`;
 const all=publicJobs(),budget=serviceCaps?.budget,other=[r.editor?'正在编审简报或介绍':'',r.mind?'正在整理 '+r.mind+' 张导图':'',r.atlas?'正在整理知识地图':''].filter(Boolean);
 if(r.roaming)other.push('正在处理 '+r.roaming+' 路巡游');
 if(r.preflight)other.push('研究主管正在预查巡游建议');
 if(r.screening?.length)other.push('正在筛选 '+r.screening.length+' 个课题的新线索');
 const waiting=all.filter(j=>j.status==='paused').length;
 const reads=all.flatMap(j=>j.reads.map(v=>({...v,topic:j.topic}))).sort((a,b)=>b.at-a.at).slice(0,6);
 const lanes=r.work||[];
 const auto=all.filter(j=>j.auto&&j.status==='running').length;
 const msg=r.paused?'后台已暂停，已发出的请求可能仍在收尾。':r.waiting?r.waiting+'，已发出的请求可能仍在收尾。':db.permissions.research==='no'?'研究权限已关闭，可以在设置里恢复。':!r.jobs&&!r.active?(r.search?.query?'正在执行单次检索。':'当前没有正在探索的课题。')+(waiting?waiting+' 个课题已暂停。':'')+(!auto?'未开启独立的自主探索。':''):(r.jobs+' 个课题已开启，当前有 '+r.active+' 个探索任务实际执行。');
 const threads=lanes.length?`<div class="ctl-threads">${lanes.map(t=>{
  const label=(t.lane==='world'?'自主':'课题')+' · '+t.role;
  const span=t.started?Math.max(0,r.updated-t.started):null;
  const time=span==null?'':span<60?span+' 秒':Math.floor(span/60)+' 分 '+span%60+' 秒';
  const detail=t.hint&&t.hint!==t.title?' · '+short(t.hint,30):'';
  return `<button type="button" ${act(t.route?'route-info':'team',t.route?t.id+'|'+t.route:t.id)}><small>${esc(label)}</small><strong>${esc(short(t.title,40)+detail)}</strong><small>${time}</small></button>`
 }).join('')}</div>`:'';
 const recent=reads.map(v=>`<div class="ctl-log"><span>${stampTime(v.at)} · ${esc(platforms[v.site]||v.site)} · ${esc(v.read)}</span><strong>${esc(short(v.q,52))}</strong><small>${v.n||0} 条 ${esc(v.error||'')}</small></div>`).join('');
 return `<div class="ctl-intro ${state}"><div class="ctl-head"><b><i></i>后台${title}</b><small>${stampTime(r.updated)} 更新</small></div><p>${esc(msg)}</p>
 <div class="ctl-data">课题线程 ${lanes.filter(t=>t.lane==='study').length}　·　自主线程 ${lanes.filter(t=>t.lane==='world').length}　·　寻迹 ${budget?.used??0} / ${budget?.limit??db.quota}　·　巡游 ${budget?.roamUsed??0} / ${budget?.roamLimit??'—'}</div>
 ${threads}
 ${other.length?'<p>'+other.join(' · ')+'</p>':''}
 ${r.fault?'<p>调度异常　'+esc(r.fault)+'</p>':''}
 <div class="ctl-buttons">${button('explore-center','','探索中心','layers','btn primary')+button('desktop-conditions','','运行条件','settings')+button('ctl-global',r.paused?'start':'stop',r.paused?'恢复后台':'暂停全部',r.paused?'spark':'pause','btn')+button('ctl-refresh','','刷新','sync','text')+button('live-settings','','检索来源','settings','text')+button('usage-view','','额度与权限','settings','text')}</div></div>
 ${r.search?.query?`<section class="task-block"><b>单次检索 · ${esc(r.search.query)}</b><p>${Object.values(r.search.progress||{}).map(esc).join(' · ')||'等待读取'}</p>${button('ctl-stop-search','','停止本次检索','pause','btn')}</section>`:''}
 <div class="ctl-head"><h3>探索任务 · ${all.length}</h3><div>${button('ctl-new','','新建课题','add','text')+button('job-start','','启动自主探索','orbit','text')}</div></div>
 ${all.sort((a,b)=>Number(b.status==='running')-Number(a.status==='running')).map(j=>taskPanel(j)).join('')||'<p>还没有课题。可以从一个具体问题开始。</p>'}
 ${r.recentSearches?.length?'<h3>最近单次检索</h3>'+r.recentSearches.map(v=>'<div class="ctl-log"><span>'+stampTime(v.at)+'</span><strong>'+esc(v.query)+'</strong><small>'+esc(v.sites.map(t=>(platforms[t.site]||t.site)+' '+t.count+' 条 '+t.error).join(' · '))+'</small></div>').join(''):''}
 ${recent?'<h3>课题最近读取</h3>'+recent:''}<div class="ctl-buttons">${button('sources','','查看独立的 B 站巡游','orbit','text')}</div>`
}
function syncControl(data,error=''){
 if(data?.runtime){
  controlState={...data.runtime,ids:data.ids,fault:data.fault};lastContact=Date.now();controlError=''
 }else if(error)controlError=error;
 const head=$('#bar .control-entry');if(head){
  const btn=document.createElement('template');btn.innerHTML=headerControl();
  const updated=btn.content.firstElementChild;
  if(updated){head.className=updated.className;head.setAttribute('aria-label',updated.getAttribute('aria-label'));if(head.innerHTML!==updated.innerHTML)head.innerHTML=updated.innerHTML}
 }
 const ctl=$('#control-center');
 if(ctl&&dlg.open){
  const top=dlg.scrollTop,active=ctl.contains(document.activeElement)?document.activeElement:null;
  const html=ctlReport();
  if(ctl.lastReport!==html){
   ctl.innerHTML=html;ctl.lastReport=html;
   if(active)Array.from(ctl.querySelectorAll('[data-a]')).find(t=>t.dataset.a===active.dataset.a&&t.dataset.id===active.dataset.id)?.focus({preventScroll:true})
  }
  dlg.scrollTop=top
 }
 const entry=$('#chat-control');
 if(entry&&entry.lastReport!==headerControl()){entry.innerHTML=entry.lastReport=headerControl()}
 for(const group of $$('#conversation [data-live-task]')){
  const id=group.dataset.liveTask;
  const j=publicJobs().find(x=>x.id===id);
  const content=consoleState().online&&j?taskPanel(j,true):'';
  if(group.lastReport!==content)group.innerHTML=group.lastReport=content
 }
}
ui['control-open']=async()=>{
 showBox('后台管理','<div id="control-center">'+ctlReport()+'</div>',true,true);
 await live('sync')
};
ui['ctl-new']=()=>{draftMind='';navigate('mind');$('#mind-start input')?.focus()};
ui['ctl-talk']=id=>{closeDialog();chatWindow('','',id)};
ui['ctl-refresh']=()=>live('sync');
ui['ctl-stop-search']=async()=>{
 const data=await live('chat-stop-search');
 if(data)toast('已要求停止本次检索，正在收尾')
};
function chatReceipt(text,id='',room=chatRoom){
 db.chats.push({via:'一线千寻 · 后台　'+stampTime(Date.now()/1000),room,text,control:true,taskIds:id?[id]:[],at:Date.now()});
 save();if(dlg.open&&$('#conversation')&&room===chatRoom)fillChat()
}
async function taskCommand(action,id,expected,chat=false,value=null){
 if(controlBusy){if(chat)chatReceipt('上一条操作还未完成，请稍候再试。');return}
 const room=chatRoom;
 controlBusy=true;
 try{
  if(!await live('sync'))throw Error(controlError||'无法读取后台');
  const j=publicJobs().find(v=>v.id===id);
  if(!j)throw Error('未找到课题，请刷新');
  if((expected&&j.status!==expected)||(action==='resume'&&j.status==='running')||(action==='pause'&&j.status==='paused'))throw Error('课题状态已变化，请查看实时状态');
  if(action==='prioritize'&&!j.routes.some(b=>b.id===value&&publicRoute(b)&&['waiting','ready'].includes(b.status)))throw Error('这条线索已不在待探索队列，请刷新。');
  if(['resume','prioritize'].includes(action)&&controlState.paused)throw Error('全局后台已暂停，请先恢复后台');
  if(['resume','prioritize'].includes(action)&&!allowJob())throw Error('研究未获授权，未启动');
  if(action==='track'&&value===j.track)throw Error('追踪设置已生效。');
  if(action==='track'&&!j.track&&!allowJob())throw Error('未开启持续追踪');
  const r=await live(action==='resume'?'chat-resume':action,{id,fromChat:true,expected:j.status,...(action==='track'?{value:!j.track,expectedTrack:j.track}:action==='prioritize'?{route:value,expectedRev:j.rev}:{})});
  if(!r)throw Error(linkFault||'未收到后台回执');
  const fresh=runs.get(id);
  if(!fresh||action==='pause'&&fresh.status!=='paused'||action==='resume'&&fresh.status==='paused')throw Error('请刷新并核实任务状态');
  if(action==='prioritize'&&(!fresh.routes.some(b=>b.id===value&&b.manual)||j.status==='paused'&&fresh.status!=='paused'))throw Error('未核实指定线索的优先状态，请刷新。');
  const msg='《'+short(questionLabel(fresh.topic),38)+'》'+(action==='prioritize'?'已安排优先追查「'+short(j.routes.find(b=>b.id===value)?.label||'',26)+'」，'+taskState(fresh):action==='track'?(fresh.track?'已开启持续追踪':'已关闭持续追踪'):taskState(fresh))+'。当前第 '+fresh.round+' 轮。';
  if(chat)chatReceipt(msg,id,room);else toast(msg)
 }catch(err){if(chat)chatReceipt(err.message,'',room);else toast(err.message)}
 finally{controlBusy=false}
}
for(const op of ['resume','pause','track'])ui['ctl-'+op]=id=>taskCommand(op,id,null,!!$('#conversation')&&dlg.open);
async function globalCommand(paused,chat=false){
 const room=chatRoom;
 const reply=msg=>chat?chatReceipt(msg,'',room):toast(msg);
 if(controlBusy)return reply('上一条操作还未完成，请稍候再试。');
 controlBusy=true;
 try{
  if(!await live('sync'))throw Error('无法读取后台，请重试。');
  if(controlState.paused===paused)return reply(paused?'后台已暂停。':'后台已开启。单独暂停的课题仍需手动继续。');
  if(!paused&&db.permissions.research==='no')throw Error('请先在设置中开启研究权限。');
  if(!paused&&controlState.jobs&&!askAccess('research','恢复后台后，将继续之前开启的课题，按设置使用探索额度。'))return reply('已取消，后台仍暂停。');
  const data=await live('global-pause',{value:paused,expected:!paused});
  if(data?.runtime?.paused!==paused)throw Error(linkFault||'未收到后台回执，请刷新。');
  reply(paused?'已暂停全局调度，已发出的请求会收尾。':'已恢复后台。单独暂停的课题不会自动开始。')
 }catch(e){reply(e.message)}finally{controlBusy=false}
}
ui['ctl-global']=mode=>globalCommand(mode==='stop',!!$('#conversation')&&dlg.open);

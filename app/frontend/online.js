const runs=new Map(),windowId=uid(),kindName={channel:'频道消息',auto_caption:'自动字幕',article:'文章',comment:'评论',post:'帖子',transcript:'字幕',asr:'语音转写',ocr:'画面文字',video:'视频简介',answer:'回答'};
let platforms={},liveCfg={},liveBusy=false,linkFault='',liveConnected=false,latestLive=0,departed=false;
const activeRoutes=j=>j.routes.filter(b=>b.status==='running');
const pendingCount=j=>j.routes.filter(b=>['ready','waiting'].includes(b.status)).length;
const jobTitle=j=>background?.paused&&j.status==='running'?'后台已暂停':j.status==='running'?(j.filtering?'评估相关性':activeRoutes(j).length?`${activeRoutes(j).length} 条并行探索 · ${pendingCount(j)} 条排队`:!currentInterests()?'等待设置长期方向':`待探索 ${pendingCount(j)} 条`):
 ({quota:countUsed()>=db.quota?'等待次日额度':serviceCaps?.budget?.shared===0?'仅剩指定课题保底额度':'额度已恢复，可继续',paused:j.stopReason?'已暂停 · '+j.stopReason:'已暂停',done:j.track?'等待下次追踪':'已探索现有线索'})[j.status]||j.hint;
const routeState=b=>({pending:'待定',review:'初筛中',ready:'待探索',running:'探索中',complete:'已读',waiting:'等待重试'})[b.status]||'待核实';
function applyJob(j){
 j.findings=j.findings.map(f=>f.readerReady?f:{...publicFinding(f),readerReady:true,pending:f.pending?publicFinding(f.pending):null,versions:f.versions?.map(publicFinding)});
 const old=runs.get(j.id);runs.set(j.id,j);
 const byRoute=new Map(j.routes.map(r=>[r.id,r]));
 const showIds=new Set(j.findings.map(f=>'online'+f.id));
 for(let i=evidence.length-1;i>=0;i--){
  const n=evidence[i];
  if(n.online===j.id&&!showIds.has(n.id)){evidence.splice(i,1);delete byId[n.id];delete videos[n.bv];
   if(!atTerm(n.name))terms.splice(terms.indexOf(n.name),1);
   if(!evidence.some(x=>x.domain===n.domain))domains.splice(domains.indexOf(n.domain),1)
  }
 }
 for(const f of j.findings){
  if(!publicRoute(byRoute.get(f.route)))continue;
  const a=f.support[0],id='online'+f.id,bv='study'+f.id,author=platforms[a.source]||a.source;
  const n={bv,id,online:j.id,f,engine:f.raw?'原文':'研究模型',domain:f.domain,group:f.group,name:f.name,at:f.at,
   claim:a.quote,body:a.text,question:f.statement,ask:'',url:a.url,time:a.second,kind:author+' · '+(kindName[a.kind]||a.kind)};
  if(byId[id])Object.assign(byId[id],n);else{byId[id]=n;evidence.unshift(n)}
  videos[bv]={bv,title:a.title,author,lane:f.state,at:f.at,notes:[byId[id]],text:[]};
  if(!terms.includes(f.name))terms.push(f.name);
  if(!domains.includes(f.domain))domains.push(f.domain);
 }
 if(j.auto)return;
 let m=db.minds.find(t=>t.id===j.id);
 if(!m){
  m={name:j.topic,id:j.id,at:now(),nodes:[{id:'root',title:j.topic,desc:'',parent:'',proof:[],origin:'我'}],ignored:[],journal:[]};
  db.minds.unshift(m)
 }
 syncGoalView(m,j);
 const valid=new Set(['root',...j.routes.filter(b=>forMap(j,b)).map(b=>b.id),...j.findings.filter(f=>f.relevance==='direct'&&forMap(j,byRoute.get(f.route))).map(f=>f.id)]);
 m.savedPositions??={};
 const gone=new Map(m.nodes.filter(n=>n.remote&&!n.manual&&!valid.has(n.id)).map(n=>[n.id,n.parent]));
 for(const n of m.nodes)if(gone.has(n.id))m.savedPositions[n.id]={dx:n.dx,dy:n.dy,rx:n.rx,ry:n.ry,fold:n.fold};
 m.nodes=m.nodes.filter(n=>!gone.has(n.id));for(const n of m.nodes)while(gone.has(n.parent))n.parent=gone.get(n.parent);
 const ids=new Map(m.nodes.map(n=>[n.id,n])),was=m.nodes.length,alias=new Map();
 const foldNew=!m.overview&&j.routes.filter(b=>b.rnd).length>=6;
 function put(id,parent,title,desc,proof,route){
  if(!ids.has(parent))return;
  let n=ids.get(id);
  if(!n){
   if(m.ignored.includes(title)||m.removed?.includes(id))return;
   n={id,parent,title,desc,proof,origin:'AI',remote:true,route,fold:!!route&&foldNew,...m.savedPositions[id]};delete m.savedPositions[id];
   m.nodes.push(n);ids.set(id,n)
  }
  if(!n.manual){n.desc=desc;n.title=title;n.proof=proof}
 }
 for(const r of j.routes){
  if(!forMap(j,r))continue;
  if(!r.ref&&r.parent==='root'&&(r.plan||r.label===j.topic)){alias.set(r.id,'root');continue}
  if(!r.rnd&&r.status!=='running')continue;
  const p=alias.get(r.parent)||r.parent;
  put(r.id,p,r.label,r.bridge?r.bridge.state+' · '+r.bridge.hypothesis:routeState(r)+' · '+(r.ref?.quote||r.why),[],r.id)
 }
 for(const f of j.findings){
  if(f.relevance!=='direct'||!forMap(j,byRoute.get(f.route)))continue;
  put(f.id,alias.get(f.route)||f.route,f.name,factState(f)+' · '+f.statement,['online'+f.id],'')
 }
 if(!m.overview&&m.nodes.length>=15&&was<15)for(const n of m.nodes)if(n.route&&!n.manual&&n.parent==='root'&&!n.userFold)n.fold=true;
 m.track=j.track;m.status=j.status==='running'?`问题内 ${activeRoutes(j).filter(b=>forMap(j,b)).length} 条探索中 · ${j.routes.filter(b=>forMap(j,b)&&b.status==='ready').length} 条待探索`:jobTitle(j);m.live=true;m.runs=j.runs;
 if(j.goalId&&j.status==='paused'&&j.routes.some(b=>b.stage==='seed'))m.status='已暂停 · 继续追查后按新目标规划';
 if(was!==m.nodes.length){m.at=now();if(was<=1)m.camera=null}
 if(old?.history.at(-1)?.note!==j.history.at(-1)?.note){
  m.journal=[...j.routes.filter(b=>forMap(j,b)&&b.rnd).map(b=>({at:Math.floor((b.started||b.created)/1e6),note:b.label+' · '+b.hint,remote:true})),...m.journal.filter(h=>!h.remote)].sort((a,b)=>b.at-a.at).slice(0,300)
 }
}
function jobAction(j,resume='继续'){
 if(j.status==='running')return button('job-pause',j.id,'暂停','pause','btn primary');
 if(j.status==='quota'&&(countUsed()>=db.quota||serviceCaps?.budget?.shared===0))return button('study-budget',j.id,'调整额度','settings','btn primary');
 if(studyStop(j))return button('study-policy',j.id,'调整停止条件','settings','btn primary');
 return button('job-resume',j.id,resume,'spark','btn primary')
}
ui['usage-view']=()=>{prefSection='ai';navigate('settings');if(guidePreparing)guideSetupBar();$('#meter')?.scrollIntoView({block:'center'})};
function jobButtons(j){
 return `<div class="buttons">${button('job',j.id,'查看路径','route')+(typeof crewButton==='function'?crewButton(j.id):'')+jobAction(j)}${j.auto?'':button('open-map',j.id,'打开导图','branch')}${button('job-sky',j.id,'星图','orbit')}</div>`
}
function progressList(){
 return Array.from(runs.values(),j=>`<section class="panel pad investigation"><div class="hrow"><h3>${esc(short(jobDisplayName(j),60))}</h3>${tag(jobTitle(j))}</div>
 <small>已启动 ${j.round} 次对象检索　·　${j.findings.length} 条记录　·　${j.findings.filter(f=>f.state==='有独立印证'&&!f.pending).length} 条有独立印证　·　${j.findings.filter(f=>f.state==='部分印证').length} 条部分印证</small>
 ${activeRoutes(j).map(r=>row('route-info',j.id+'|'+r.id,r.label,r.hint)).join('')||`<p>${esc(j.hint)}</p>`}${jobButtons(j)}${typeof returnList==='function'?returnList(j,true):''}</section>`).join('')||'<p>从一条公开线索开始，一线千寻会顺着新发现继续查。</p>'
}
function systemBar(){
 if(!background?.resident)return '';
 const pause=background.paused,limited=countUsed()>=db.quota,manual=atlasView.auto?'自动归类':'手动归类';
 return `<section class="system-bar"><div><b>${pause?'后台已暂停':background.waiting?'暂缓探索':limited?'今日探索额度已用完':'后台常驻'}</b>　${pause?'恢复后继续原进度':background.waiting?esc(background.waiting):limited?'次日零点重置 · '+countUsed()+' / '+db.quota+'，仍可提问':serviceCaps?.load?'指定课题 '+serviceCaps.load.study+' 条 · 自主探索 '+serviceCaps.load.world+' 条运行中':'按后台条件运行'}<small>${manual} · ${atlasView.count||0} 个概念 · ${atlasView.multi||0} 个跨领域 · ${esc(atlasView.status||'')}</small></div>
 <div class="buttons">${button('atlas-dialog','','分类版本','history')}${button('global-toggle','',pause?'恢复后台':'暂停后台',pause?'spark':'pause')}</div></section>`
}
function updateSystem(){
 for(const el of document.querySelectorAll('.system-slot')){
  const html=systemBar();if(el.dataset.rev!==html){el.innerHTML=html;el.dataset.rev=html}
 }
 const toggle=$('#atlas-auto');if(toggle&&document.activeElement!==toggle)toggle.checked=db.atlasAuto!==false
}
ui['global-toggle']=()=>globalCommand(!background?.paused);
ui['atlas-dialog']=()=>{
 const a=atlasView;if(!background?.resident)return toast('打开常驻版后可使用全图版本');
 const versions=a.history||[];
 const cur=a.id;
 showBox('知识地图版本',`<h3>当前地图 · ${a.count||0} 个概念</h3><p>${esc(a.summary||'使用本地分类，等待 AI 归类')}</p>
 <small>${a.multi||0} 个跨领域概念 · ${esc(a.status||'')}</small>
 <div class="buttons">${a.proposal?atlasPendingButton():button('atlas-run','','重新整理全图','spark','btn primary')}</div>
 <h3>跨领域归属</h3>
 ${Object.entries(a.items||{}).filter(([name,paths])=>paths.length>1&&atTerm(name)).map(([name,paths])=>row('evidence',atTerm(name).id,name,paths.map(p=>p[0]).join('　·　'))).join('')||'<p>还没有通过复核的交叉归属。</p>'}
 <h3>可恢复版本</h3><p>保留前两版。恢复只改变地图归类，不移除原文或改动导图。</p>
 ${versions.map(v=>row('atlas-restore',JSON.stringify([v.id,cur]),v.at?date(v.at,true)+' · '+v.count+' 个概念':'最初的本地分类',v.summary,'history')).join('')||'<small>下一次分类变化后可在这里恢复。</small>'}`,true,true)
};
ui['atlas-restore']=async raw=>{
 const [version,known]=JSON.parse(raw);
 if(known!==atlasView.id)return toast('地图已更新，请重新查看版本');
 if(!confirm('恢复此版本？当前地图仍会保留。'))return;
 if(await live('atlas-restore',{version})){closeDialog();toast('已恢复地图分类')}
};
ui['atlas-run']=async()=>{
 if(!canFlash('semantic'))return;
 if(await live('atlas-run')){closeDialog();toast('已开始整理，移动原有分类前会请你确认')}
};
document.addEventListener('change',e=>{
 if(e.target.id!=='atlas-auto')return;
 db.atlasAuto=e.target.checked;save();live('poll')
});

function liveHub(){
 if(!isDesk)return '';
 return `<section class="livehub"><div class="hrow"><h2>自主探索</h2><div class="buttons">${typeof crewButton==='function'?crewButton():''}${button('queue','world','全局待探索','layers')}${button('job-start','','新起点','add','btn primary')}${button('live-settings','','来源设置','settings')}</div></div>
 <small>跟随公开资料里的新对象继续探索。在「研究」中提出问题，进入对应的调查导图。</small><div class="system-slot">${systemBar()}</div><div id="live-list">${progressList()}</div></section>`
}
let pendingPaint=false;
function flushLiveView(){
 if(!pendingPaint||dlg.open)return;
 pendingPaint=false;updateLiveUI(true,false)
}
dlg.addEventListener('close',flushLiveView);
document.addEventListener('pointerup',()=>{if(pendingPaint)requestAnimationFrame(flushLiveView)});
document.addEventListener('pointercancel',flushLiveView);
function updateLiveUI(changed,force){
 if(page==='home')threadRecent();
 const el=$('#live-list');if(el){
  const latest=linkFault?`<p>${esc(linkFault)}</p>`:progressList();
  if(latest!==el.lastList){el.innerHTML=latest;el.lastList=latest}
 }
 if(!changed&&!force)return;
 if(dlg.open||$('#board, #skypane, .answer-board')?.matches(':active')){pendingPaint=true;return}
 const m=activeMind();
 if(page==='mind'&&m&&m.live&&$('#board')){
  if(!dlg.open&&(force||m.solution||m.live||$('.answer-board')||typeof editStates!=='undefined'&&editStates.get(m.id)?.busy||$('.order-act')?.textContent.trim()!=='AI 整理'))mindPage();
  else if(!dlg.open&&!$('#board').matches(':active')){
   $('#mindStatus').textContent=m.status;drawBoard();
   const ctr=$('#live-controls');if(ctr)ctr.innerHTML=liveControls(m);
   const meter=$('#mindStatus + small');if(meter)meter.textContent=`${m.nodes.length} 张卡片　·　今日共享 ${countUsed()} / ${db.quota}`
  }
 }else if(page==='world'&&$('#skypane')&&!chronicle){layoutSky();paintSky()}
 else if(!dlg.open&&['mind','day','library','today','cases','journey'].includes(page)&&!(document.activeElement?.matches('input,textarea,select'))&&(force||changed))refresh()
}
let windowSeq=0;
async function sendLive(op,params={}){
 const res=await fetch('/research',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},
  body:op==='leave'?JSON.stringify({op,window:windowId,windowSeq:++windowSeq}):JSON.stringify({op,windowSeq:++windowSeq,autoExplore:db.permissions.semantic==='auto'&&db.permissions.research==='auto',window:windowId,knownEdition:desk.id,preferredDomains:db.liked,hiddenBriefIds:db.dismissed.slice(-1200),autoBrief:db.autoBrief!==false&&db.permissions.semantic==='auto'&&db.permissions.research==='auto',autoIntro:db.autoIntro!==false&&db.permissions.semantic==='auto'&&db.permissions.research==='auto',knownAtlas:atlasView.id,autoMind:db.autoMind!==false&&db.permissions.semantic==='auto'&&db.permissions.research!=='no',knownPlans:Object.fromEntries(db.minds.filter(m=>m.solution).map(m=>[m.id,m.serverVersion||m.solution.version])),semantic:db.permissions.semantic!=='no',autoAtlas:db.atlasAuto!==false&&db.permissions.semantic!=='no',limit:db.quota,rev:Object.fromEntries(Array.from(runs,([k,v])=>[k,v.rev])),interests:currentInterests(),block:db.permissions.research==='no',...params}),
  keepalive:op==='leave',signal:AbortSignal.timeout(op==='article-write'?300000:['chat-search','decision-talk'].includes(op)?132000:16000)});
 if(!res.ok)throw Error('请重新打开新版「启动一线千寻」');
 const data=await res.json();if(data.error)throw Error(data.error);return data
}
async function live(op,params={}){
 if(!isDesk||departed)return;
 try{
  const data=await sendLive(op,params);
  const channelChange=data.channels&&(
   page==='journey'? !sameData(data.channels,threadData):
   page==='world'&&space.type==='path'? !sameData(data.channels.events,threadData?.events)||!sameData(data.channels.upstream,threadData?.upstream):
   (page==='day'||$('#news-panel'))&&!sameData(data.channels,threadData));
  if(data.channels)threadData=data.channels;
   if(!data.jobs)return data;
  liveConnected=true;linkFault=data.fault?'调度异常 · '+data.fault:'';
  const systemChanged=!!data.runtime&&background?.paused!==data.runtime.paused;
  if(data.runtime)background=data.runtime;
  const reclassified=!!data.atlas&&(data.atlas.id!==atlasView.id||!sameData(data.atlas.proposal,atlasView.proposal));
  if(data.atlas)atlasView={...atlasView,...data.atlas};
  const newsSitesChanged=!sameData(liveCfg?.sites,data.cfg?.sites);
  platforms=data.sites;liveCfg=data.cfg;webReady=!!data.webReady;
  serviceCaps={studyCalls:data.studyCalls,vector:data.vector,budget:data.budget,load:data.load};
  if(data.budget&&'studyReserve' in liveCfg){
   db.studyReserve=data.budget.percent;db.studySlots=liveCfg.studySlots;db.quota=data.budget.limit
  }
  if(data.used!==db.usage[dateKey()]){db.usage[dateKey()]=data.used;updateMeter()}
  showAllocation();updateSystem();refreshResearchSetup();
  let changed=false,structural=false,sound='';
  const watching=page==='world'&&space.type==='path'&&!chronicle;
  for(const j of data.jobs){
   const old=runs.get(j.id);if(old&&old.rev>=j.rev)continue;
   structural||=!old||old.findings.length!==j.findings.length||old.status!==j.status||old.round!==j.round;
   if(old&&!chronicle&&(watching||page==='mind'&&mindId===j.id)){
    const selected=watching&&space.soloKey&&space.traces.nodes.get(space.soloKey);
    if(!selected||selected.study===j.id){
     if(j.status==='done'&&old.status!=='done')sound='finish';
     else if(j.track!==old.track)sound=j.track?'tracking':'untrack';
     else if(j.routes.length>old.routes.length){
      const previous=new Set(old.routes.map(b=>b.id));
      const added=j.routes.filter(b=>!previous.has(b.id)&&(!selected||space.soloKeys.has(j.id+'|'+b.parent)));
      if(added.length)sound=added.some(b=>b.bridge)?'news':added.some(b=>b.parent&&b.parent!=='root')?'join':'step'
     }else if(j.findings.length>old.findings.length)sound=watching?'notice':'material';
     else if(j.round>old.round&&!sound)sound='snap'
    }
   }
   applyJob(j);changed=true
  }
  if(op==='launch')cue('launch');else if(sound)cue(sound);
  for(const k of runs.keys())if(!data.ids.includes(k)&&op==='drop')runs.delete(k);
  syncControl(data);
  if(data.decisions){decisionState=data.decisions;paintBoard()}
  const newWriting=syncEdition(data.editorial);
  if(newsBaseline&&!chatOnlyWindow()){
   if((page==='day'||$('#news-panel'))&&(changed||channelChange||newsSitesChanged))newsRefresh();
   syncNewsHistory(false)
  }
  if((changed||newWriting)&&$('#search-field')&&dlg.open)localResults(false);
  const updatedPlans=typeof syncPlans==='function'&&syncPlans(data);if(changed||updatedPlans)save();updateLiveUI((channelChange&&['journey','world','day'].includes(page))||changed&&page==='world'||newWriting&&page==='day'||updatedPlans||reclassified||systemChanged||structural||changed&&!!activeMind(),op!=='poll');
  return data
 }catch(e){if(!['sync','poll','leave'].includes(op))cue('failed');linkFault=e.message;if(op==='poll'||op==='sync')syncControl(null,e.message);if(op!=='poll')toast(e.message);else if($('#live-list')){$('#live-list').lastList='';$('#live-list').textContent=e.message}}
}
async function pulse(){
 if(liveBusy||departed)return;
 liveBusy=true;try{await live('poll')}finally{liveBusy=false}
}
function connectLive(){
 if(!isDesk)return;
 pulse();setInterval(pulse,5500);
 addEventListener('pagehide',()=>{departed=true;sendLive('leave').catch(()=>{})});
 addEventListener('pageshow',()=>{departed=false;pulse()});
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)pulse()})
}
function liveControls(m){return button('qx-case',m.id,'研究档案','book')+(runs.has(m.id)?button('study-budget',m.id,'额度与条件','time'):'')+investigationControls(m)}
function investigationControls(m){
 const j=runs.get(m.id);
 if(j&&background?.paused)return button('global-toggle','','恢复后台','spark','btn primary')+button('job',m.id,'探索进度','route');
 return j?(j.routes.some(b=>b.bridge&&publicRoute(b))?button('recalls',m.id,'回溯研究','history'):'')+button('job',m.id,'探索进度','route')+jobAction(j,'继续追查'):
 mindBusy.has(m.id)?button('stop-map','','暂停','pause'):button('map-run','','继续追查','spark','btn primary')
}
function allowJob(){
 if(db.permissions.research==='no'){toast('请先在设置中允许研究');return false}
 return askAccess('research','允许本任务在已选平台公开检索问题和衍生关键词，并通过已配置的 Agent 分析公开资料、按设置中的长期方向筛选线索，并关联已授权的历史课题进行补查吗？网关可能转发上游。新问题的首轮检索与本机公开摘录复核不扣次数，后续探索按模型请求计数。关窗后按后台运行条件执行，可从托盘暂停或退出。')
}
async function startJob(m,branch,auto=false){
 if(!liveConnected)await live('poll');
 if(!liveConnected)return toast(linkFault||'正在连接研究服务');
 const current=runs.get(m.id);
 if(current&&studyStop(current))return ui['study-policy'](m.id);
 if(!allowJob())return;
 const r=branch?.route,fresh=!auto&&!branch&&!runs.has(m.id);
 if(fresh&&!serviceCaps?.budget){m.status='重启一线千寻后台后可按新版额度规则提问';save();if(activeMind()===m)mindPage();return toast(m.status)}
 const result=await (r?live('prioritize',{id:m.id,route:r}):live('launch',{topic:runs.get(m.id)?.topic||m.name,id:m.id,...(fresh&&m.studyCalls?{studyCalls:m.studyCalls}:{}),track:!!m.track,focus:branch?.title||'',parent:branch?.id||'root',auto,cfg:{...liveCfg,limit:db.quota,ai:true}}));
 if(result&&fresh&&runs.has(m.id))attachFirstSources(mapByKey(m.id)||m);
 return result
}
const initialInterests='赚钱、了解世界的发展、尽量节省钱、学习思维工具';
const currentInterests=()=>db.pursuitConfigured||db.pursuit?db.pursuit:initialInterests;
function publicRoute(b){return b&&!['archive','review','pending','ignored'].includes(b.status)}
function forMap(j,b){return publicRoute(b)&&b.stage!=='preview'&&b.scope==='map'&&!j.auto}
function leadState(b){
 const labels={discard:'已丢弃',preview:'待预探索',deepen:'待深入调查',watch:'暂存观察',archive:'仅留出处',manual:'手动优先'};
 if(b.status==='running'&&b.stage==='preview')return '预探索中';
 return (['ready','archive'].includes(b.status)&&labels[b.decision])||routeState(b)
}
function leadScore(b){
 if(b.director?.order)return (b.director.lane==='open'?'新方向 · ':b.director.lane==='extend'?'扩展 · ':'')+'决策 #'+b.director.order+' · '+b.director.group;
 const r=b.rating;
 return r?.tierLabel||b.hint||''
}
function leadOrder(a,b){
 const tier=v=>v.manualOrder||(v.director?.order?10000-v.director.order:({S:5,A:4,B:3,C:2,D:1,X:0}[v.rating?.tier]??3));
 const points=v=>v.queueBias||0;
 return Number(!!b.manual||!b.ref)-Number(!!a.manual||!a.ref)||tier(b)-tier(a)||Number(!!b.bridge)-Number(!!a.bridge)||
 points(b)-points(a)||Number(!!b.rnd)-Number(!!a.rnd)||b.priority-a.priority||a.created-b.created
}
function leadDetails(b){
 if(b.director)return (b.director.opens?'<p><b>查清后还能追什么</b>　'+esc(b.director.opens)+'</p>':'')+'<h3>'+esc(b.director.order?'决策顺序 #'+b.director.order+' · '+b.director.group:'主管复核')+'</h3><p>'+esc(b.director.why)+'</p><details><summary>原始评分 · 仅作参考</summary>'+leadDetails({...b,director:null})+'</details>';
 const r=b.rating,p=b.preview,first=b.initialRating;
 if([3,4].includes(r?.version))return leadReportV3(b);
 if(!r&&b.legacyRating?.points!=null)return '<p>等待按已知办法重新判断。上次研究价值 '+Number(b.legacyRating.points)+' 分。</p>';
 if(!r)return b.ref&&b.value&&!b.bridge?'<p>这条线索沿用旧评分。课题恢复后，尚未调查的普通线索会分批重评。</p>':'';
 const axes=[['fit','长期相关',25],['answer','当前问题',20],['gain','知识增量',15],['branch','发散潜力',15],['use','实用性',10],['trust','材料支持',10],['time','时效性',5]];
 const gap={meaning:'对象或含义仍不明确',mechanism:'背后的机制还需查证',conditions:'具体条件还需查证',conflict:'不同来源说法有分歧',clear:'已有足够信息判断调查价值',noise:'未发现有效关联'};
 const next={deepen:'已排队，等待深入调查',preview:'将先查已有原文，必要时再查公开摘要',watch:'等待新出处或手动优先探索',archive:'不继续自动探索',manual:'已由你指定优先调查'};
 const sub=p?.refs?.length?'初评 → 复评':p?'仍用初评':'初次评估';
 const enhanced=r.version===2;
 const preview=enhanced&&r.provisional&&b.stage==='preview';
 const reasons=enhanced?(r.notes||[]).join('，'):'';
 const headline=preview?'补查优先度 '+r.opportunity+' 分':(enhanced?'当前研究价值 ':'')+leadScore(b);
 const covered=['instance','repeat'].includes(r.features?.novelty);
 const explain=covered?'同类新实例的价值上限为 24 分，完全重复的上限为 12 分。':esc(r.reason)+'。'+esc(gap[r.gap]||'待核实')+'。';
 const difference=enhanced&&r.novelty?'<p><b>'+esc(r.novelty)+'</b>'+esc(r.methodName?' · 对照「'+r.methodName+'」':'')+(r.bonus?' · 探索优先 +'+Number(r.bonus):'')+'</p>'+(r.delta?'<blockquote>'+esc(r.delta)+'</blockquote>':''):'';
 const valuation=enhanced?'<div class="lead-values">'+(preview?'<b>当前研究价值 '+r.points+' 分</b>':'')+(b.status==='archive'?'<span>已移出队列</span>':'<span>排队分 '+(r.priority+5*Number(!!b.recommended))+'</span>')+'</div>'+difference+
  '<p>'+esc([r.role,reasons].filter(Boolean).join(' · '))+'</p>':'';
 const metrics=axes.map(([key,title,weight])=>{
   const n=r.scores[key],old=first?.scores[key],changed=old!=null&&old!==n;
   return '<div class="lead-axis"><span>'+title+'</span><i><b style="width:'+Number(n)*20+'%"></b></i><span>'+(changed?old+' → ':'')+n+'/5</span></div>'
 }).join('');
 const refs=(p?.refs||[]).map(x=>x.local?refCard(x):'<article class="sourcecard"><small>'+esc(platforms[x.source]||x.source)+' · 搜索摘要，未核实</small><h3>'+esc(x.title)+'</h3><blockquote>'+esc(x.quote)+'</blockquote>'+goLink(x.url,'原始出处')+'</article>').join('');
 const sources=p?'<h3>预探索依据</h3><p>本地补读 '+p.local+' 段，公开检索 '+p.log.length+' 次，共评估 '+p.count+' 段。'+(p.log.some(l=>l.failed)?'部分来源未能读取。':'')+'</p>'+(refs?'<details><summary>查看采纳的 '+p.refs.length+' 段材料</summary>'+refs+'</details>':'<small>没有可采纳的新依据，已保留初评分。</small>'):'';
 const desc=['archive','ready'].includes(b.status)?next[b.decision]:b.stage==='preview'?'正在补查语境':leadState(b);
 return '<section class="lead-report"><small>'+sub+' · '+(r.world?'全局探索':'问题研究')+'</small><h2>'+esc(headline)+'</h2>'+valuation+'<b>'+esc(desc||leadState(b))+'</b><p>'+explain+'</p>'+metrics+
 '<div class="lead-meta">问题原始分 '+r.total+'　全局原始分 '+r.independent+'　调查成本 '+r.cost+'/5</div>'+
 '<details><summary>如何计分与排队</summary><p>'+axes.map(x=>x[1]+' '+x[2]+'%').join('、')+'。全局队列去掉当前问题一项，其余权重按比例换算。每项按 0 至 5 分评估。</p><p>七项原始分经内容校正后得到当前研究价值。仅被列举、缺乏具体用途、信息重复或短语残缺时会限制分数。待补查线索另看路径、可核对的页面和能否解决具体疑问。多个页面不代表多方证实。</p><p>优先调查不同做法、改变可行性的条件和反例。已知办法换个名字或供应方，只保留出处，等新证据再评。能引用差异原文的线索，深入时排队最多加 8 分，研究价值不变。</p><p>预探索按补查优先度排队，复评后看研究价值。每增加一级调查成本减 2 分，协作推荐加 5 分。每四次预探索为较早的线索留一次机会。达到 55 分、符合方向且有可用依据才深入。手动优先、回溯和线程分配也影响次序。</p></details></section>'+sources
}
function queueView(which='',job=''){
 return '<section id="lead-browser" data-job="'+esc(job)+'" data-tab="'+esc(which)+'"><div id="lead-tabs" class="buttons"></div><div id="lead-overview"></div><input id="queue-filter" type="search" aria-label="搜索全部线索" placeholder="搜索全部线索、调查方向和来路"><small id="queue-match" aria-live="polite"></small><div id="queue-items"></div></section>'
}
function refreshLeads(start=0){
 const panel=$('#lead-browser');if(!panel)return;
 const jobs=publicJobs().filter(j=>!panel.dataset.job||panel.dataset.job===j.id);
 const items=[],groups=new Map(),parents=new Map();
 for(const j of jobs){
  for(const b of j.routes)parents.set(j.id+'|'+b.id,b.label);
  for(const b of j.routes){
   if(!b.ref||b.ref.source==='qq'||b.status==='ignored')continue;
   const active=['ready','waiting','running'].includes(b.status);
   const category=active?(b.scope==='world'?'world':'map'):b.status==='complete'?'done':b.status==='archive'?'saved':'pending';
   items.push({b,j,category,from:parents.get(j.id+'|'+b.parent)||questionLabel(j.topic)});
   if(b.director?.group&&!b.director.order){
    const k=j.id+'|'+b.director.group;
    if(!groups.has(k))groups.set(k,[]);
    groups.get(k).push(b.label)
   }
  }
 }
 const counts={map:0,world:0,done:0,saved:0,pending:0,all:items.length};
 for(const v of items)counts[v.category]++;
 const labels={map:'课题待查',world:'全局待查',saved:'暂存与归档',done:'已调查',pending:'待定与初筛',all:'全部线索'};
 const filter=$('#queue-filter').value.trim().toLowerCase();
 const tab=filter?'all':panel.dataset.tab||(counts.map?'map':counts.world?'world':'all');
 $('#lead-tabs').innerHTML=Object.entries(labels).filter(([key])=>key!=='pending'||counts.pending).map(([key,s])=>button('lead-tab',key,s+' '+counts[key],'','btn '+(tab===key?'chosen':''))).join('');
 const active=items.filter(v=>v.category===tab);
 const ordered=active.filter(v=>v.b.director?.order&&!v.b.manual);
 const msg={map:ordered.length?'主管安排了 '+ordered.length+' 个优先方向。先探索新路径，再验证边界和补全已知。相同用途的线索可展开查看。':'当前课题的任务，手动指定和执行中的优先。',world:'与长期兴趣相关的独立线索。这里的顺序只用于全局探索。',saved:'包括并入调查方向的线索、待补证和不再追查的内容。点击可查看出处与原因。',done:'已完成调查的线索，保留原有结论和发现路径。',all:'包含待查、暂存和已调查的线索。这里不按优先级编号。',pending:'等待判断是否需要继续调查。'};
 $('#lead-overview').innerHTML='<p>'+esc(jobs.length===1?questionLabel(jobs[0].topic):'所有课题')+' · 共 '+items.length+' 条公开线索</p><p>'+msg[tab]+'</p>';
 const rows=tab==='all'?items:active;
 const matches=filter?rows.filter(({b,from})=>[b.label,b.q,b.director?.group,b.director?.why,b.director?.opens,from].join(' ').toLowerCase().includes(filter)):rows;
 const ranked=tab==='map'||tab==='world';
 if(ranked)matches.sort((x,y)=>x.j.id.localeCompare(y.j.id)||Number(y.b.status==='running')-Number(x.b.status==='running')||leadOrder(x.b,y.b));
 else if(!filter)matches.sort((x,y)=>Number(y.b.created)-Number(x.b.created));
 else matches.sort((x,y)=>Number(y.b.label.toLowerCase().includes(filter))-Number(x.b.label.toLowerCase().includes(filter)));
 const end=Math.min(matches.length,start+50);
 const parts=[];
 for(let i=start;i<end;i++){
  const {b,j,category,from}=matches[i],d=b.director;
  const key=j.id+'|'+b.id,caption=d?.order?d.group:b.label;
  const section=b.manual?'手动优先':d?.order?'决策 #'+d.order:ranked?(b.bridge?'回溯研究':b.rnd?'继续核查':labels[category]):labels[category];
  const info=[section,({frontier:'探索新路径',boundary:'验证边界',check:'补全已知'})[d?.intent],leadState(b),d?.opens||d?.why||b.hint,'来自 '+short(from,36)].filter(Boolean).join(' · ');
  if(ranked&&jobs.length>1&&(i===start||matches[i-1].j!==j))parts.push('<h3>'+esc(questionLabel(j.topic))+'</h3>');
  parts.push(row('route-info',key,caption,info));
  const related=d?.order&&groups.get(j.id+'|'+d.group);
  if(related?.length&&ranked)parts.push('<details class="lead-related"><summary>合并查证 · '+related.length+' 条</summary>'+items.filter(x=>x.j===j&&!x.b.director?.order&&x.b.director?.group===d.group).map(x=>row('route-info',j.id+'|'+x.b.id,x.b.label,x.from)).join('')+'</details>')
 }
 $('#queue-match').textContent=matches.length?(filter?'全部线索中找到 '+matches.length+' 条　':'')+(start+1)+'–'+end+' / '+matches.length:'暂无匹配线索';
 $('#queue-items').innerHTML=parts.join('')+'<div class="buttons">'+(start?button('lead-page',start-50,'上一页','prev'):'')+(end<matches.length?button('lead-page',end,'下一页','arrow'):'')+'</div>';
}
ui['lead-tab']=which=>{$('#lead-browser').dataset.tab=which;$('#queue-filter').value='';refreshLeads()};
ui['lead-page']=n=>{refreshLeads(+n);$('#lead-browser').scrollIntoView({block:'start'})};
document.addEventListener('input',e=>{if(e.target.id==='queue-filter')refreshLeads()});
function refCard(a){
 if(!a)return '';
 return `<article class="sourcecard"><small>${esc(platforms[a.source]||a.source)} · ${esc(kindName[a.kind]||a.kind)}${forumFloor(a)}${a.part&&a.source==='bilibili'?' · P'+esc(a.part):''}${a.author?' · '+esc(a.author):''}${a.at?' · 发布 '+publishedAt(a.at):''}${a.acquired?' · 取得 '+date(a.acquired,true):''}${a.second!=null?' · '+mm(a.second):''}</small><h3>${esc(a.title)}</h3>${a.before?'<small>前文　'+esc(a.before)+'</small>':''}<blockquote>${esc(a.quote)}</blockquote>${a.after?'<small>后文　'+esc(a.after)+'</small>':''}<div class="buttons">${button('context-quote',JSON.stringify([a.key,a.quote]),'定位原句','book','text')+button('citation',quoteToken(a),'复制引文','link','text')}${a.url?goLink(a.url,'原始出处'):''}</div></article>`
}
function liveEvidence(n,back=false,replace=false){
 markRead(n);headers();
 const f=n.f,j=runs.get(n.online),p=f.pending;
 const body=x=>`${tag(x.state)}<h3>${esc(x.statement)}</h3>${amountHints(x.statement,x.support)}<p>${esc(x.why)}</p><h3>依据</h3>${x.support.map(refCard).join('')}${x.against.length?(x.corrected?'<h3>作者更正</h3>':'<h3>相反证据</h3>')+x.against.map(refCard).join(''):''}`;
 const choice=(v,t)=>button('live-review',n.id+'|'+v,t);
 showBox('概念档案',`${caseHead(n)}<div class="buttons">${toggleSave(n.id)}${button('add-note',n.id,'笔记','edit')+button('locate-term',n.name,'定位','locate')+button('route-info',n.online+'|'+f.route,'发现路径','route')}</div>${pathLinks(n)}${entryIntro(n)}${provenance(n)}${lifeDetail(n)}${answerTimeline(f)}${body(f)}<div id="local-quotes"></div>${reviewBlock(n)+refActions(n)+noteList(n.id)}${button('attach',n.id,'关联已有课题','link')}${typeof sourceConnections==='function'?sourceConnections(f):''}
 ${p?`<h2>新发现的分歧</h2>${body(p)}${choice('accept','采用新版')+choice('keep','保留现版')}`:''}
 ${(f.versions||[]).map((x,i)=>`<details><summary>历史版本 · ${date(x.at,true)}</summary>${body(x)}${choice(i,'回滚至此版')}</details>`).join('')}`,true,replace?'replace':true);
 locateSources(n).catch(()=>{})
}
function researchCoverage(j){
 const plan=j.routes.filter(b=>b.plan),logs=j.reads.filter(x=>x.method).slice(-24).reverse();
 if(!plan.length&&!logs.length)return '';
 const planned=plan.length?`<h3>首轮调查 · ${plan.length} 个方向</h3><small>调查方向用于分工，结论需另行核实。</small>${plan.map(b=>row('route-info',j.id+'|'+b.id,b.plan.label+' · '+routeState(b),'检索「'+b.plan.query+'」　'+(b.plan.why||''))).join('')}`:'';
 const recent=logs.length?`<h3>最近的检索筛选</h3><small>候选按原始结果统计，实际读到按返回材料的来源统计。评论条数另计。</small>
 ${logs.map(x=>row('route-info',j.id+'|'+x.route,(platforms[x.site]||x.site)+' · '+short(x.q,40),
 x.method+(x.reviewed?' + 模型复核':x.relevant?' · 本地排序':'')+'　'+x.sample+' 条候选 → '+x.relevant+' 条入围 → '+(x.chosen||0)+' 条选中 → 读到 '+(x.opened||0)+' 个来源')).join('')}`:'';
 return '<section class="search-coverage">'+planned+recent+'</section>'
}
function showJob(id,back=true){
 const j=runs.get(id);if(!j)return;
 const explored=j.routes.filter(b=>b.rnd&&publicRoute(b)).sort((a,b)=>b.rnd-a.rnd);
 const archive=j.routes.filter(b=>b.status==='archive'&&b.decision!=='watch');
 const retained=j.routes.filter(b=>b.status==='archive'&&b.decision==='watch');
 const instance=b=>b.rating?.tier?b.rating.tier==='C':['instance','repeat'].includes(b.rating?.features?.novelty);
 const known=retained.filter(instance);
 const watch=retained.filter(b=>!instance(b));
 const methods=new Map();
 for(const b of known){const name=b.rating.methodName||'其他实例';if(!methods.has(name))methods.set(name,[]);methods.get(name).push(b)}
 const recent=j.routes.filter(b=>b.preview).sort((a,b)=>b.preview.at-a.preview.at).slice(0,6);
 const screen=j.routes.filter(b=>b.status==='review');
 showBox('探索进度',`<h2>${esc(jobDisplayName(j))}</h2>${jobDisplayName(j)!==j.topic?'<small>原研究问题　'+esc(j.topic)+'</small>':''}${tag(jobTitle(j))} ${tag(j.track?'定期追踪已开启':'定期追踪已关闭','quiet')} ${j.status==='paused'?'<p>当前已暂停，即使到了追踪时间也不会启动，继续探索后才生效。</p>':''} ${tag('待判断 '+screen.length)} ${tag('留档 '+archive.length,'quiet')}
 ${button('explore-center',id,'探索中心','layers','btn primary')}
 ${j.directorPlan?'<section class="paper"><h3>历史主管计划</h3><small>'+esc(stampTime(j.directorPlan.at))+' · 对照 '+j.directorPlan.reviewed+' 条线索</small><p>'+esc(j.directorPlan.goal)+'</p><p>'+esc(j.directorPlan.known)+'</p>'+j.routes.filter(b=>b.director?.order&&['ready','running','waiting'].includes(b.status)).sort(leadOrder).map(b=>row('route-info',id+'|'+b.id,'#'+b.director.order+'　'+b.director.group,b.director.opens||b.director.why)).join('')+'</section>':''}
 ${resultsPanel(j)}<p>${esc(j.hint)}</p>${button('study-budget',id,'额度与条件','time')}${jobButtons(j)}<div class="buttons">${button('queue','map|'+id,'课题待查','branch')}${button('queue','all|'+id,'全部线索','list')}${button('job-refresh',id,'刷新进度')}</div>
 ${!currentInterests()?'<p>请在设置里填写长期方向，新发现的线索会暂存到判断完成。</p>':''}
 ${recent.length?'<h3>最近预探索</h3>'+recent.map(b=>row('route-info',id+'|'+b.id,b.label,leadScore(b)+' · '+leadState(b)+' · '+(b.rating.methodName?b.hint:b.rating.reason))).join(''):''}
 ${known.length?'<details><summary>已知办法的补充 · '+known.length+'</summary><p>保留出处，不占自动探索队列。出现新证据时会重新判断，也可以手动优先探索。</p>'+Array.from(methods,([name,items])=>'<h3>'+esc(name)+' · '+items.length+'</h3>'+items.map(b=>row('route-info',id+'|'+b.id,b.label,b.rating.novelty+' · '+leadScore(b))).join('')).join('')+'</details>':''}
 ${watch.length?'<details><summary>暂存观察 · '+watch.length+'</summary>'+watch.map(b=>row('route-info',id+'|'+b.id,b.label,leadScore(b)+' · '+b.hint)).join('')+'</details>':''}
 ${researchCoverage(j)}${typeof returnList==='function'?returnList(j,true):''}<h3>已启动的对象</h3>${explored.map(b=>row('route-info',id+'|'+b.id,short(b.label,60),`${b.scope==='world'?'全局':'问题'} · ${b.hint}`)).join('')||'<p>尚未开始读取</p>'}
 <details><summary>仅留出处 · ${archive.length}</summary>${archive.map(b=>row('route-info',id+'|'+b.id,b.label,b.hint)).join('')}</details>
 <details><summary>平台读取记录</summary>${j.reads.slice().reverse().map(x=>`<p>${esc(platforms[x.site])} · ${esc(x.q)} · ${esc(x.read)} · ${x.n} 条　${date(x.at,true)} ${esc(x.error||!x.n?readAdvice(j,x):'')}</p>`).join('')}</details>
 <details><summary>近期日志</summary>${j.history.slice().reverse().map(x=>`<p>${stampTime(x.at)}　${esc(x.note)}</p>`).join('')}</details>
 ${j.private?.length?'<details><summary>授权群本机匹配 · 不送入模型</summary>'+j.private.map(x=>`<blockquote>${esc(x.body)}</blockquote>`).join('')+'</details>':''}`,true,back)
}
function showRoute(k){
 const [id,r]=k.split('|'),j=runs.get(id),b=j?.routes.find(t=>t.id===r);
 if(!b)return;
 if(b.bridge)return showBox(b.label,returnDetails(j,b),true,true);
 const chain=[],seen=new Set();let p=b;
 while(p&&!seen.has(p.id)){seen.add(p.id);chain.unshift(p.label);p=j.routes.find(t=>t.id===p.parent)}
 const links=j.crossings.filter(x=>x.to===r);
 const items=j.findings.filter(f=>f.route===r);
 showBox(b.label,`<small>${esc(chain.join('　→　'))}</small><p>${tag(b.status==='review'?'待判断':leadState(b))} ${tag(b.scope==='world'?'全局探索':'问题研究','quiet')} ${b.value&&!b.rating?tag(leadScore(b)):''}</p>
 ${b.rawLabel?'<p>原始线索　'+esc(b.rawLabel)+'</p><p>检索词　'+esc(b.q)+'</p><blockquote>'+esc(b.rewriteProof)+'</blockquote>':''}
 ${leadDetails(b)}<h3>发现时的线索</h3>${b.hypothesis?tag('调查假设 · 尚未证实','quiet'):''}${b.inquiry?.question?'<p>待查问题　'+esc(b.inquiry.question)+'</p>':''}${b.inquiry?.query?'<p>最初拟查　'+esc(b.inquiry.query)+'</p>':''}<p>${esc(b.why)}</p>${b.newRef?refCard(b.newRef):''}${typeof sourceConnections==='function'?sourceConnections(b):''}${refCard(b.ref)}${links.length?`<details><summary>其他发现路径</summary>${links.map(x=>refCard(x.ref)).join('')}</details>`:''}
 ${threadRoute(j,b,k)}${button('trace-mark',k,markKey(k)?'取消重要标记':'标记重要','spark','text')}<h3>查询「${esc(b.q)}」</h3><p>${esc(b.hint)}</p>
 <div class="buttons">${b.status==='running'||b.userHold?'':button('priority',k,'优先探索','spark','btn primary')}${button('job',id,'研究进度','route')+button('job-sky',k,'定位路径','orbit')}</div>
 ${items.map(f=>row('evidence','online'+f.id,f.name,f.state+' · '+f.statement)).join('')}
 <h3>从这里发现</h3>${j.routes.filter(v=>v.parent===r&&publicRoute(v)).map(v=>row('route-info',id+'|'+v.id,v.label,(v.scope==='world'?'全局 · ':'')+routeState(v))).join('')||'<p>暂无已选中的新线索</p>'}`,true,true)
}
Object.assign(ui,{
 'queue':which=>{const [tab,id]=which.split('|');showBox('调查线索',queueView(tab,id),true,true);refreshLeads()},
 'job':id=>showJob(id),
 'job-refresh':async id=>{await pulse();showJob(id,false)},
 'route-info':showRoute,
 'job-sky':k=>{const [id,r]=k.split('|');space.requested=r;space.who='both';openSpace('path');const p=space.all.find(t=>t.routeKey===(id+'|'+(r||runs.get(id).routes[0]?.id)));if(p&&(r||space.traces.studies.length>1))pickTrail(p)},
 'priority':async k=>{if(!allowJob())return;const [id,route]=k.split('|');closeDialog();await live('prioritize',{id,route})},
 'job-pause':async id=>{closeDialog();await live('pause',{id})},
 'job-resume':async id=>{const j=runs.get(id);closeDialog();await startJob({name:j.topic,id,track:j.track},null,j.auto)},
 'live-doc':key=>openContext(key),
 'live-review':async k=>{const [id,choice]=k.split('|'),n=byId[id];if(!confirm('确认更新此条知识的复核记录？'))return;if(await live('review',{id:n.online,finding:n.f.id,choice,expected:n.f.lifeKey})){liveEvidence(byId[id],false,true)}},
 'job-start':()=>manageForm('job-new','给自主探索一个起点',input('可以公开搜索的关键词','seed')+'<p>从材料里找到下一跳，按价值加入全局待探索。你可以随时暂停。</p>','','开始探索'),
 'live-settings':()=>{
  const c=liveCfg;
  if(!liveConnected)return toast('尚未连接研究服务');
  const opt=(k,t)=>`<label><input type="checkbox" name="${k}" ${c[k]?'checked':''}> ${t}</label>`;
  manageForm('live-options','跨平台探索',`<div class="buttons">${button('platform-preset','open','加上免配置来源','add','text')+button('platform-preset','undo','恢复原选项','history','text')}</div><small>免配置来源包括 ${openSites.filter(k=>platforms[k]).map(k=>esc(platforms[k])).join('、')}。保存后才生效。</small><div class="lookup-advice" role="status"></div><div class="source-options">${Object.entries(platforms).map(([k,t])=>`<label><input type="checkbox" name="sites" value="${k}" ${c.sites.includes(k)?'checked':''}> ${esc(t)}</label>`).join('')}</div>
  <small>${platforms.github?'GitHub 仅读取公开仓库的项目说明、议题和回复。达到平台限额后自动暂缓。':'旧版研究服务仍在运行。关闭所有一线千寻窗口，等待后台空闲退出，再打开新版。'}</small>
  ${button('web-settings','','网页搜索设置','settings','text')+button('provider-settings','','账号与频道','settings','text')}<p>网页搜索还需配置服务并允许后台调用。勾选的来源可收到公开检索词。Telegram 只查你指定的公开广播频道。V2EX 仅筛选近期主题。更改来源会影响后台任务。</p>${input('贴吧范围','bar',c.bar)}<label>中文论坛<select name="forum">${['opensuse-cn','100ask','flarum-cn'].map(v=>option(v,v,c.forum)).join('')}</select></label>
  <label>每个检索词在每个平台最多深读几条<input type="number" name="depth" min="1" max="6" required value="${c.depth||3}"></label>
  <small>可设 1 至 6 条。先按关键词和本机 BGE 语义排序，研究任务再由「搜索结果筛选」Agent 挑选。只读相关结果，遇到限流会暂缓。单次检索仅用本地排序。</small>
  <label>每条视频最多读取分 P<input type="number" name="parts" min="1" max="1000" value="${c.parts}"></label>
  <label>持续追踪复查间隔（分钟）<input type="number" name="interval" min="10" max="10080" value="${c.interval}"></label>
  <p>仅对有权处理的媒体启用本机处理。提取的公开文字可交给模型复核。</p><div class="source-options">${opt('asr','缺字幕时语音转写')+opt('ocr','画面 OCR')}</div>
  ${input('本人获准读取的 QQ 群号（可留空）','group',c.group,false,false)}<small>仅在本机查找与起点相关的近期消息，不交给模型，不触发公开搜索。设置适用于所有任务。</small>`,'','保存来源');updateSourceTotals();inspectAccountScope()
 }
});
document.addEventListener('submit',async ev=>{
 const f=ev.target,form=new FormData(f);
 if(f.id==='job-new'){
  const seed=form.get('seed')?.trim();if(!seed)return;
  closeDialog();await startJob({name:seed,id:uid(),track:true},null,true)
 }
 if(f.id==='live-options'){
  const c=Object.fromEntries(form);c.sites=form.getAll('sites');c.depth=+c.depth;c.parts=+c.parts;c.interval=+c.interval;
  c.asr=form.has('asr');c.ocr=form.has('ocr');c.limit=db.quota;c.studyReserve=db.studyReserve;c.studySlots=db.studySlots;c.ai=true;
  for(const k of ['newShare','decisionWindow','decisionThreshold','decisionCalls'])if(liveCfg[k]!=null)c[k]=liveCfg[k];
  if(!c.sites.length)return toast('至少选择一个来源');
  if(await live('settings',{cfg:c})){
    if(!f.isConnected)return;
    if(f.dataset.returnSearch&&modalBack.length)backBox();else closeDialog();
    toast('已更新来源')
   }
 }
});
const originalInfo=ui['node-info'],originalTrack=ui['map-track'],originalRemove=ui['map-remove-ok'];
ui['node-info']=()=>{const n=currentNode();if(n.route&&runs.has(mindId))showRoute(mindId+'|'+n.route);else originalInfo()};
ui['map-track']=async id=>{const j=runs.get(id);if(!j)return originalTrack(id);if(!j.track&&!allowJob())return;await live('track',{id,value:!j.track});refresh()};
ui['map-remove-ok']=async id=>{if(runs.has(id)&&!await live('drop',{id}))return;originalRemove(id)};

let mindId='',selected='',draftMind='',draftCalls='',mindBusy=new Set(),undoMaps=new Map(),activeTrace=false;
const activeMind=()=>db.minds.find(t=>t.id===mindId),nodeBy=(m,id)=>m.nodes.find(n=>n.id===id);
function mindPage(){
 watch?.disconnect();const m=activeMind();
 if(!m){
 screen.innerHTML=`<div class="wrap case-desk"><section class="mindIntro">${detectiveSketch()}<div class="eyebrow">${I('branch')} 思维导图　 /　 顺藤摸瓜</div>
 <h1>从一个问题开始</h1><p>从原始材料里找线索，按解决办法整理成图。每条路线都可以接着查。</p>
 ${guidePreparing?'<div id="guide-prompt">'+guidePrompt()+'</div>':''}
 ${seedPanel()}<form id="mind-start"><input maxlength="160" name="question" value="${esc(draftMind)}" required placeholder="想深入了解什么？" aria-label="研究主题"><button class="btn primary">开始研究 ${I('arrow')}</button></form>
 <div class="chips">${['如何免费获取可用的 Token？','本地语音识别怎么选？','知识图谱怎样帮助检索？'].map(v=>button('example',v,v,'','chip')).join('')}</div>
 ${isDesk?localOnlyPanel():''}
 ${isDesk&&!studySeed?'<label class="study-cap">本题后续探索上限<input type="number" name="studyCalls" form="mind-start" min="1" max="100000" step="1" placeholder="可选" value="'+esc(draftCalls)+'"> 次　<small>留空跟随每日额度</small></label>':''}
 ${isDesk?'<div id="research-setup">'+researchSetup()+'</div>':'<small>'+modelHint()+'</small>'}</section>
 <div class="hrow"><h2>我的导图 <small style="display:inline">${db.minds.length}</small></h2>${button('nav','topics','我的主题','folder','text')}</div>
 <div class="grid two">${db.minds.map(map=>`<article class="panel pad case-file"><span class="file-id">${fileNumber(map.id)}</span><div class="hrow">${tag(map.track?'定期追踪已开启':'手动更新',map.track?'':'quiet')}<div class="map-actions">${button('map-title',map.id,'改标题','edit','text')+ib('map-delete',map.id,'trash','删除导图')}</div></div>
 <button class="note-main" ${act('open-map',map.id)}><h2>${esc(map.name)}</h2><p>${esc(map.status)}${map.track&&runs.get(map.id)?.status==='paused'?' · 暂停期间不自动启动':''}</p></button><small>${date(map.at,true)}　·　${map.nodes.length} 张卡片${map.solution?'　·　按路线归类':''}</small>
 <div class="buttons">${button('open-map',map.id,'进入导图','branch','text')+button('qx-case',map.id,'研究档案','book','text')+button('map-track',map.id,map.track?'停止追踪':'开启追踪','time','text')}</div></article>`).join('')}</div>
 ${db.minds.length?'':empty('还没有研究中的问题。在这里提问，才会生成导图。')}${studyNotes()}</div>`;return
 }
 if((m.solution||m.live)&&typeof solutionPage==='function')return solutionPage(m);
 if(!nodeBy(m,selected))selected='root';
 screen.innerHTML=`<div class="board-top"><div>${ib('mind-home','','prev','所有导图')}${caseBoardTitle(m)}</div>
 <div>${button('outline','','大纲','list','text')+carryTools(m)+button('choose-layout','',layoutLabel(m),'','btn layout-mode')}${button('map-track',m.id,m.track?'追踪中':'持续追踪',m.track?'ok':'time','btn '+(m.track?'chosen':''))}${ib('map-history','','history','研究记录')}${ib('map-export','','download','导出导图')}${ib('full','','maximize','全屏')}</div></div>
 <div class="mind-tools">${typeof organizeAction==='function'?organizeAction(m):''}${isDesk?button('map-run','','沿选中分支追查','spark'):''}${button('node-add','','子节点','add')+button('node-edit','','编辑','edit')+button('node-merge','','合并','link')+button('node-remove','','删除','trash')+button('map-undo','','撤销','history')+button('node-fold','','折叠分支','layers')+button('map-all','','展开全部','maximize')+button('map-compact','','收起到主干','layers')+button('map-shape','','整理布局','branch')+button('node-info','','依据','book')+button('node-ai','','AI 改图','spark')}</div>
 <div id="board"><div id="sheet"></div><div class="boardScale">${ib('board-z','-','minus','缩小')}${button('board-fit','','适应画布','','text')}${ib('board-z','+','add','放大')}</div></div>
 <div class="mind-bottom"><div><b id="mindStatus">${esc(m.status)}</b><small>${modelHint()}　·　${m.nodes.length} 张卡片　·　今日共享 ${countUsed()} / ${db.quota}</small></div>
 <div id="live-controls">${liveControls(m)}</div></div>`;
 const board=$('#board');drawBoard();bindBoard(board);
 watch=new ResizeObserver(()=>{if(board.isConnected&&(m.size?.[0]!==board.clientWidth||m.size?.[1]!==board.clientHeight)){drawBoard()}});watch.observe(board)
}
document.addEventListener('input',e=>{if(e.target.matches('#mind-start input'))draftMind=e.target.value;if(e.target.matches('.study-cap input'))draftCalls=e.target.value});
// The guide observes the same submission as an ordinary online study. Only
// material-backed and local maps need to seed cards before the engine replies.
async function beginStudy(form,topic){
 const guided=guidePreparing,submit=form.querySelector('button.primary'),studyCalls=Number(form.elements.studyCalls?.value||0);
 if(submit.disabled)return;
 submit.disabled=true;
 try{
  if(!liveConnected)await live('poll');
  if(!form.isConnected){if(!liveConnected)toast('后台未连接，请稍后再试');return}
  if(guided&&(!agentCatalog||!allowedAgent(agentCatalog,agentCatalog.default)))return ui['real-start']();
  if(!liveConnected||background?.paused||db.permissions.research==='no'||!liveCfg.sites?.length){
   return ui['study-budget']('')
  }
  const existing=[...runs.values()].find(j=>!j.auto&&j.topic.trim().toLowerCase()===topic.toLowerCase());
  if(guided&&existing){
   showBox('已有同名课题','<p>不会重复建题或恢复已暂停的研究。</p>'+button('guide-existing',existing.id,'用原课题继续引导','branch')+button('close','','换个问题','','text'));return
  }
  const id=uid();
  if(studyCalls&&!serviceCaps?.studyCalls)return toast('请先从托盘退出并重新启动新版后台，才能应用本题上限');
  const res=await startJob({id,name:topic,track:false,studyCalls});
  const m=mapByKey(id);
  if(!res||!runs.has(id)||!m){
   if(linkFault&&form.isConnected)showBox('未能确认研究已开始','<p>'+esc(linkFault)+'</p><p>请先在我的导图中核对是否已创建，再重试。</p>'+button('study-budget','','检查额度与来源','settings'));
   return
  }
  if(draftMind.trim()===topic){draftMind='';draftCalls=''}
  log('新建导图 · '+topic);
  if(page==='mind'&&!mindId)ui['open-map'](id);
  if(guided&&guidePreparing)guideCreated(m)
 }finally{submit.disabled=false}
}
ui['guide-existing']=id=>{const m=mapByKey(id);if(m&&runs.has(id)){ui['open-map'](id);guideCreated(m)}};
function initMap(q,localOnly=false,review=false,seed=null){
 const m={name:q,localOnly,id:uid(),at:now(),status:'从已有材料寻找线索',track:false,nodes:[{id:'root',title:q,desc:'',parent:'',proof:[],origin:'我'}],journal:[],ignored:[],runs:0};
 m.localJudge=review;
 if(seed){
  m.carriedRefs=$$('.carry-list input:checked').map(x=>x.value);
  m.taskId=seed.task;m.briefKey=seed.brief;
  m.excludedRefs=seed.refs.filter(id=>!m.carriedRefs.includes(id));
  m.nodes[0].proof=m.carriedRefs.slice();
  for(const k of m.carriedRefs){const n=byId[k];if(n)m.nodes.push({id:uid(),parent:'root',manual:true,origin:'我',title:refTitle(n),desc:n.claim,proof:[k]})}
  studySeed=null
 }
 db.minds.unshift(m);cue('fileNew');draftMind='';draftCalls='';log('新建导图 · '+q);ui['open-map'](m.id);research(m,null,false)
}
function mapSnapshot(m){undoMaps.set(m.id,JSON.stringify(m))}
function mapSaved(m,note,manual=true){
 if(manual)m.edit=(m.edit||0)+1;m.at=now();m.journal.unshift({at:m.at,note});m.journal.length=Math.min(100,m.journal.length);save();
 if(page==='mind'&&activeMind()===m){if(!dlg.open||m.solution||m.live)mindPage();else drawBoard()}
}
function updateFoldActions(){
 const m=activeMind(),n=currentNode(),el=$('.mind-tools [data-a="node-fold"]');
 if(!el||!n)return;
 const kids=m.nodes.some(x=>x.parent===n.id);
 el.disabled=!kids;el.innerHTML=I('layers',16)+(n.fold&&kids?'展开分支':'收起分支');
 $('.mind-tools [data-a="map-all"]').innerHTML=I(m.overview?'prev':'maximize',16)+(m.overview?'返回原视图':'展开全部')
}
function overviewMap(){
 const m=activeMind();
 if(m.overview){
  const v=m.overview;delete m.overview;
  const prior=new Map(v.nodes);
  for(const n of m.nodes)if(prior.has(n.id)){const [fold,user]=prior.get(n.id);n.fold=fold;n.userFold=user}
  selected=nodeBy(m,v.selected)?v.selected:'root';
  m.camera=m.shown===v.layout&&m.size?.join()===v.size?.join()?v.camera:null
 }else{
  m.overview={nodes:m.nodes.map(n=>[n.id,[!!n.fold,!!n.userFold]]),selected,camera:{...m.camera},size:m.size,layout:m.shown};
  m.nodes.forEach(n=>n.fold=false);
  fitBoard(m,treeCoordinates(m),true)
 }
 drawBoard();save()
}
function compactMap(){
 const m=activeMind();delete m.overview;selected='root';
 const parents=new Set(m.nodes.map(n=>n.parent));
 for(const n of m.nodes)if(parents.has(n.id)){n.fold=n.id!=='root';n.userFold=true}
 fitBoard(m,treeCoordinates(m),true);drawBoard();save()
}
function foldAt(id){
 const m=activeMind(),n=nodeBy(m,id);
 if(!n||!m.nodes.some(v=>v.parent===id))return;
 const from=treeCoordinates(m).find(v=>v.n===n);
 selected=id;delete m.overview;
 n.fold=!n.fold;cue(n.fold?'fold':'unfold');n.userFold=true;
 const coords=treeCoordinates(m),to=coords.find(v=>v.n===n);
 if(!from||!to||id==='root')fitBoard(m,coords,true);
 else if(m.camera){
  const c=m.camera;
  c.x+=(from.x-to.x)*c.z;c.y+=(from.y-to.y)*c.z
 }
 drawBoard();save()
}
function isLocalCandidate(n){
 return !n.route&&n.proof?.length&&['本机','待查'].includes(n.origin)
}
function drawBoard(){
 const m=activeMind(),sheet=$('#sheet');if(!m||!sheet)return;
 const coords=treeCoordinates(m),by=new Map(coords.map(p=>[p.n.id,p]));if(!by.has(selected))selected='root';
 if(!m.camera||m.size?.[0]!==$('#board').clientWidth||m.size?.[1]!==$('#board').clientHeight)fitBoard(m,coords,!!m.overview);
 let edges='',cards='';
 for(const p of coords){const {n,x,y,branch,kids}=p,a=by.get(n.parent);
  if(a)edges+=cluePath(a,p,m.shown==='radial');
  cards+=`<div class="thought ${a?'':'origin'} ${selected===n.id?'selected':''}" data-card="${n.id}" tabindex="0" role="button" style="left:${x}px;top:${y}px;${cluePalette(branch,!a)}" title="${esc(n.title+' · '+n.desc)}">
   ${casePin(p,branch)}<div><span>${esc(!a?'研究问题':n.origin||'线索')}</span><span>${n.fold&&kids?'已折叠':n.route?'线索来源':isLocalCandidate(n)?n.proof.length+' 条候选':n.proof?.length?(byId[n.proof[0]]?.f?.support.length||n.proof.length)+' 条依据':a?'待核对':''}</span></div>
   <b>${esc(n.title)}</b>${a?`<small>${esc(n.desc||'双击编辑')}</small>`:''}${kids?`<button type="button" class="unfold-card" ${act('branch-show',n.id)} aria-label="${n.fold?'展开':'收起'} ${esc(n.title)} 的 ${kids} 个分支" aria-expanded="${!n.fold}" title="${n.fold?'展开':'收起'} ${kids} 个分支">${n.fold?'＋'+kids:'−'}</button>`:''}${ib('node-after',n.id,'add','添加下级',kids?'ib add-below':'ib')}</div>`
 }
 updateFoldActions();$('.layout-mode').textContent=layoutLabel(m);
 sheet.innerHTML=caseLines(by.get('root'),edges)+cards;
 caseTrace($('#board'),coords);
 moveSheet()
}
function moveSheet(){const m=activeMind(),el=$('#sheet');if(!m?.camera||!el)return;const {x,y,z}=m.camera;caseFace($('#board'),z);el.style.transform=`translate(${x}px,${y}px) scale(${z})`;$('.boardScale .text').textContent=Math.round(z*100)+'% · 适应'}
function fitBoard(m,coords=treeCoordinates(m),all=false){
 const el=$('#board'),xs=coords.map(p=>p.x),ys=coords.map(p=>p.y),l=Math.min(...xs),t=Math.min(...ys),w=Math.max(...xs)+212-l,h=Math.max(...ys)+98-t;
 const radial=m.shown==='radial',W=radial?2*Math.max(106-l,Math.max(...xs)+106):w,H=radial?2*Math.max(49-t,Math.max(...ys)+49):h;
 const z=clamp(Math.min(Math.max(el.clientWidth-64,20)/W,Math.max(el.clientHeight-78,20)/H),all?.001:el.clientWidth<550?.32:radial?.43:.72,1.1);
 if(radial){m.size=[el.clientWidth,el.clientHeight];m.camera={x:el.clientWidth/2-106*z,y:el.clientHeight/2-49*z,z};clearZoomControl(el,coords,m.camera);return}
 m.size=[el.clientWidth,el.clientHeight];m.camera={x:Math.max(20,(el.clientWidth-w*z)/2)-l*z,y:(el.clientHeight-h*z)/2-t*z,z};clearZoomControl(el,coords,m.camera)
}
function boardScale(f,x=$('#board').clientWidth/2,y=$('#board').clientHeight/2){
 const m=activeMind(),c=m.camera;
 const coords=treeCoordinates(m),w=Math.max(...coords.map(p=>p.x))+212-Math.min(...coords.map(p=>p.x)),h=Math.max(...coords.map(p=>p.y))+98-Math.min(...coords.map(p=>p.y));
 const z=clamp(c.z*f,Math.min(.035,$('#board').clientWidth/w*.18,$('#board').clientHeight/h*.18),2.4);
 scaleCue(c.z,z);c.x=x+(c.x-x)*z/c.z;c.y=y+(c.y-y)*z/c.z;c.z=z;moveSheet();save()
}
function bindBoard(el){
 let drag;
 el.onwheel=e=>{if(e.target.closest('.boardScale'))return;e.preventDefault();let b=el.getBoundingClientRect();boardScale(Math.exp(-.002*e.deltaY),e.clientX-b.left,e.clientY-b.top)};
 el.onpointerdown=e=>{
  if(e.button!==0||e.target.closest('button'))return;const m=activeMind(),c=m.camera,id=e.target.closest('[data-card]')?.dataset.card,n=nodeBy(m,id);
  if(n){selected=id;$$('.thought').forEach(v=>v.classList.toggle('selected',v.dataset.card===id));updateFoldActions()}
  const [ox,oy]=offsetKeys(m);drag={ox,oy,x:e.clientX,y:e.clientY,left:n?n[ox]||0:c.x,top:n?n[oy]||0:c.y,n,id:e.pointerId};
  el.setPointerCapture(e.pointerId)
 };
 el.onpointermove=e=>{if(!drag||drag.id!==e.pointerId)return;let x=e.clientX-drag.x,y=e.clientY-drag.y;if(!drag.moved&&Math.hypot(x,y)<4)return;
  const m=activeMind(),c=m.camera;
  if(drag.n){if(!drag.moved)mapSnapshot(m);drag.n[drag.ox]=drag.left+x/c.z;drag.n[drag.oy]=drag.top+y/c.z;drawBoard()}
  else{c.x=drag.left+x;c.y=drag.top+y;moveSheet()}drag.moved=true};
 el.onpointerup=el.onpointercancel=e=>{
  if(!drag)return;const n=drag.n,m=activeMind();if(drag.moved&&n){if(e.type==='pointerup')cue('snap');m.edit=(m.edit||0)+1}
  if(n&&!drag.moved&&e.type==='pointerup'){
   if(el.lastTap?.id===n.id&&performance.now()-el.lastTap.time<370){if(n.route||n.proof?.length)ui['node-info']();else ui['node-edit']();el.lastTap=null}
   else el.lastTap={id:n.id,time:performance.now()}
  }drag=null;save()
 };
 el.onkeydown=e=>{if(e.target.closest('button'))return;const id=e.target.closest('[data-card]')?.dataset.card;if(e.key==='Enter'&&id){selected=id;ui['node-info']()}else if(e.key===' '&&id){e.preventDefault();foldAt(id);$('#sheet [data-card="'+id+'"]').focus({preventScroll:true})}}
}
const currentNode=()=>nodeBy(activeMind(),selected);
function nodeForm(add){
 const n=currentNode();manageForm('node-form',add?'添加子节点':'编辑卡片',input('名称','title',add?'':n.title)+input('说明','desc',add?'':n.desc,true,false)+`<label>附加依据<select name="ref">${option('','不添加新依据','')+evidence.map(v=>option(v.id,v.name+' · '+short(v.claim,24))).join('')}</select></label>`,add?'add':'edit')
}
function underNode(m,n){
 const ids=new Set([n.id]);for(let i=0;i<ids.size;i++){const key=[...ids][i];m.nodes.filter(x=>x.parent===key).forEach(x=>ids.add(x.id))}return ids
}
function commitEdit(m,note,fit=true){delete m.overview;if(fit)m.camera=null;closeDialog();mapSaved(m,note)}
document.addEventListener('submit',e=>{
 const f=e.target,fields=Object.fromEntries(new FormData(f)),m=activeMind();
 if(f.id==='mind-start'&&fields.question?.trim()){
  if(guidePreparing&&fields.localOnly==='on')return toast('这次引导需要联网研究。取消「只查本机资料」，或退出引导后使用本机模式。');
  if(isDesk&&fields.localOnly!=='on'&&!studySeed&&(guidePreparing||db.permissions.research!=='no')){
   beginStudy(f,fields.question.trim());return
  }
  initMap(fields.question.trim(),fields.localOnly==='on',fields.localJudge==='on',studySeed);return
 }
 if(!m)return;
 const n=currentNode();
 if(f.id==='node-form'&&fields.title?.trim()){
  mapSnapshot(m);const add=f.dataset.key==='add',v=add?{id:uid(),parent:n.id,origin:'我',proof:[]}:n;
  if(add){m.nodes.push(v);n.fold=false}Object.assign(v,{title:fields.title.trim(),desc:fields.desc,manual:true});if(fields.ref)v.proof=uniq([...(v.proof||[]),fields.ref]);if(v.id==='root'){m.name=v.title;m.displayTitle=true}
  cue(add?"pin":"pencil");selected=v.id;commitEdit(m,(add?'新建':'编辑')+' · '+v.title,add)
 }
 if(f.id==='merge-form'){
  const dest=nodeBy(m,fields.target);if(!dest)return;mapSnapshot(m);
  dest.desc=[dest.desc,n.title,n.desc].filter(Boolean).join(' · ');dest.proof=uniq([...(dest.proof||[]),...(n.proof||[])]);dest.manual=true;dest.fold=false;
  m.nodes.forEach(u=>{if(u.parent===n.id)u.parent=dest.id});(m.removed??=[]).push(n.id);m.nodes=m.nodes.filter(u=>u!==n);m.ignored.push(n.title);cue('link');selected=dest.id;commitEdit(m,'合并到 '+dest.title)
 }
 if(f.id==='ai-change'&&fields.cmd?.trim()){closeDialog();research(m,n,false,fields.cmd.trim())}
});
Object.assign(ui,{
 'open-map':id=>{if(!mapByKey(id))return toast('未找到这份导图');if(page!=='mind'||mindId!==id)threadRemember();db.lastStudy=id;save();mindId=id;selected='root';threadRestoring=true;try{navigate('mind',true)}finally{threadRestoring=false}},
 'mind-home':()=>navigate('mind'),
 'example':id=>{draftMind=id;$('#mind-start input').value=id;$('#mind-start input').focus()},
 'mind-task':seedFromTask,
 'map-delete':id=>removeConfirm('确认删除这张导图及本图研究记录？原始资料保留。',id,'map-remove-ok'),
 'map-remove-ok':id=>{db.minds=db.minds.filter(t=>t.id!==id);undoMaps.delete(id);done('已移除导图')},
 'map-track':id=>{const m=db.minds.find(t=>t.id===id);if(!m)return;if(!m.track&&!confirm('仅在一线千寻窗口开启时，资料库更新后检查这张图。使用 AI 时共享每日额度。确认持续追踪？'))return;m.track=!m.track;cue(m.track?'tracking':'untrack');m.seen=libraryStamp();m.checked=findEvidence(m.name).map(e=>e.id);m.journal.unshift({at:now(),note:m.track?'开启追踪':'关闭追踪'});save();refresh()},
 'map-history':()=>{const m=activeMind();showBox('研究记录',`<h3>${esc(m.name)}</h3><p>${esc(m.status)}</p>`+m.journal.map(v=>`<div class="note-entry"><small>${date(v.at,true)}　${new Date(v.at*1000).toLocaleTimeString()}</small><p>${esc(v.note)}</p></div>`).join(''))},
 'map-export':()=>{const m=activeMind();
  const walk=(n,i)=>[' '.repeat(i*2)+'- '+n.title+'　'+n.desc,...(n.proof||[]).map(k=>byId[k]).filter(Boolean).map(e=>' '.repeat(i*2+2)+'- ['+e.name+']('+e.url+') '+e.claim),...m.nodes.filter(v=>v.parent===n.id).flatMap(v=>walk(v,i+1))];
  download('一线千寻导图-'+m.id+'.md',['# '+m.name,'',m.status,'',...walk(m.nodes[0],0),'','## 研究记录',...m.journal.map(e=>'- '+e.note)].join('\n'))},
 'board-fit':()=>{fitBoard(activeMind(),treeCoordinates(activeMind()),true);moveSheet();save()},
 'board-z':v=>boardScale(v==='-'?.8:1.25),
 'branch-show':id=>foldAt(id),
 'map-all':overviewMap,
 'map-compact':compactMap,
 'node-add':()=>nodeForm(true),
 'node-after':id=>{selected=id;nodeForm(true)},
 'node-edit':()=>nodeForm(false),
 'node-fold':()=>foldAt(selected),
 'node-remove':()=>{const n=currentNode(),m=activeMind();if(n.id==='root')return toast('整张导图请在列表里删除');removeConfirm(`移除「${n.title}」及其分支，共 ${underNode(m,n).size} 张卡片？`,n.id,'remove-branch')},
 'remove-branch':id=>{const m=activeMind(),n=nodeBy(m,id),ids=underNode(m,n);mapSnapshot(m);selected=n.parent;(m.removed??=[]).push(...ids);m.ignored.push(...m.nodes.filter(v=>ids.has(v.id)).map(v=>v.title));m.nodes=m.nodes.filter(v=>!ids.has(v.id));commitEdit(m,'移除分支 · '+n.title)},
 'node-merge':()=>{const m=activeMind(),n=currentNode(),group=underNode(m,n);
  const list=m.nodes.filter(v=>!group.has(v.id)&&v.id!=='root');
  if(!list.length)return toast('先选中可以合并的分支卡片');
  manageForm('merge-form','合并节点',`<p>将「${esc(n.title)}」的说明、子节点和依据保留在目标卡片上。</p><label>合并到<select name="target">${list.map(v=>option(v.id,v.title)).join('')}</select></label>`,'','合并')},
 'map-undo':()=>{const m=activeMind(),old=undoMaps.get(m.id);if(!old)return toast('没有可撤销的更改');const prior=JSON.parse(old);Object.assign(m,{nodes:prior.nodes,name:prior.name,ignored:prior.ignored,removed:prior.removed||[],camera:prior.camera,mapChanges:prior.mapChanges||[],displayTitle:prior.displayTitle,routeLabels:prior.routeLabels||{},buckets:prior.buckets||{},routeOffsets:prior.routeOffsets||{}});undoMaps.delete(m.id);if(m.live&&runs.has(m.id))applyJob(runs.get(m.id));commitEdit(m,'已撤销上一步',false)},
 'map-shape':()=>{const m=activeMind();mapSnapshot(m);const [ox,oy]=offsetKeys(m);m.nodes.forEach(n=>n[ox]=n[oy]=0);commitEdit(m,'重新整理布局')},
 'node-info':()=>{const n=currentNode(),items=n.proof?.map(id=>byId[id]).filter(Boolean)||[];
 showBox(isLocalCandidate(n)?'本机候选资料':'卡片依据',`<h2>${esc(n.title)}</h2>${isLocalCandidate(n)?'<p>仅按文字匹配，尚未核实与问题的相关性。请点开摘录核对原文。</p>':''}<p>${esc(n.desc)}</p><div class="buttons">${objectTools(objectKey('node',activeMind().id,n.id))+button('node-edit','','编辑','edit')+button('node-run','','沿此分支继续','spark')}</div>${items.length?items.map(e=>row('evidence',e.id,e.name+' · '+e.kind,e.claim)).join(''):'<p>这张卡片还没有关联原话，不能当作核实过的结论。</p>'}`)},
 'node-ai':()=>manageForm('ai-change','让一线千寻修改这一支',`<p>「${esc(currentNode().title)}」　保留已有手工修改，依据本地材料补充或调整分支。</p>`+input('修改要求','cmd','',true),'','提交'),
 'node-run':()=>{closeDialog();research(activeMind(),currentNode(),false)},
 'map-run':()=>research(activeMind(),selected==='root'?null:currentNode(),false),
 'stop-map':()=>{activeMind().halt=true;toast('本次请求返回后暂停')}
});
// Match content words before building pairs. Never bridge a removed phrase.
function findEvidence(question,count=12){
 const normalizeText=s=>String(s||'').normalize('NFKC').toLowerCase();
 const text=normalizeText(question);
 const parts=text.replace(/为什么|有什么|怎么样|怎么|什么|如何|好用|是否|能否|可用的|可以|一个|哪些|这个|根据|请问|获取|帮我|到底|有关|关于|之间|关系|提供|使用|[的了呢吗吧呀啊和与在是有我想把]/g,' ')
   .match(/[a-z0-9][a-z0-9_+#.-]*|[\u3400-\u9fff]{2,}/g)||[];
 const latin=uniq(parts.filter(k=>/^[a-z0-9]/.test(k)).map(k=>k.replace(/[.-]+$/,'')).filter(k=>k.length>=2));
 const groups=uniq(parts.filter(k=>/^[\u3400-\u9fff]/.test(k)));
 const pairs=uniq(groups.flatMap(k=>Array.from({length:k.length-1},(_,i)=>k.slice(i,i+2))));
 const concepts=terms.map(normalizeText).filter(t=>t.length>=2&&/[\u3400-\u9fff]/.test(t)&&text.includes(t));
 const specific=groups.filter(g=>g.length>=3);
 if(!latin.length&&!pairs.length&&!concepts.length)return [];
 const ranked=[];
 for(const n of evidence){
  const name=normalizeText(n.name),claim=normalizeText(n.claim);
  const content=name+' '+claim;
  const tokens=new Set((content.match(/[a-z0-9][a-z0-9_+#.-]*/g)||[]).flatMap(v=>[v.replace(/[.-]+$/,''),...v.split(/[._-]/)]));
  const exact=concepts.some(t=>content.includes(t)),english=latin.filter(t=>tokens.has(t));
  const matches=pairs.filter(t=>content.includes(t));
  const phrase=specific.some(t=>content.includes(t));
  // A video title, a generated question, or one incidental pair in a long question
  // is insufficient evidence. Preserve an explicitly named local concept.
  if(!exact&&!english.length&&!phrase&&matches.length<Math.min(2,pairs.length||2))continue;
  if(latin.length&&!english.length&&!exact&&!phrase)continue;
  const score=Number(exact)*8+Number(phrase)*5+english.length*6+matches.length+
   Number(name.length>=2&&text.includes(name))*12+matches.filter(t=>name.includes(t)).length*3;
  ranked.push({n,score})
 }
 return ranked.sort((a,b)=>b.score-a.score).slice(0,count).map(v=>v.n)
}
async function checkLocalSources(question,focus,refs,manual,room){
 if(!refs.length)return [];
 const sources=asSources(refs);
 const result=await modelCall('relevance',{question,focus,sources},manual,null,room);
 if(!Array.isArray(result.items))throw Error('未收到有效的相关性判断');
 const found=new Map();
 for(const v of result.items){
  if(!v||typeof v.id!=='string')continue;
  found.set(v.id,found.has(v.id)?null:v)
 }
 const picked=[];
 for(const [i,item] of sources.entries()){
  const v=found.get(item.id);
  if(!v||!['direct','unrelated','unclear'].includes(v.relation))throw Error('相关性判断不完整');
  if(v.relation!=='direct')continue;
  const quote=typeof v.quote==='string'?v.quote.trim():'';
  if(quote.length<Math.min(5,item.quote.length)||!quote||!item.quote.includes(quote))continue;
  picked.push(refs[i])
 }
 return picked
}
async function shortlist(query,allowAI,manual,topic,valid=()=>true,room=''){
 const lexical=findEvidence(query,12);
 if(!isDesk||!serviceCaps?.vector)return {refs:lexical,method:'关键词筛选',verified:false};
 // Only public records already in the library. No notes, QQ or preference text.
 let pool=evidence.filter(n=>n.claim&&n.kind&&n.f?.support?.[0]?.source!=='qq');
 const candidates=new Map(lexical.map(e=>[e.id,e]));
 let vector=false;
 try{
  const scored=[];
  for(let off=0;off<pool.length;off+=900){
   if(!valid())throw Error('任务已暂停');
   const rows=asSources(pool.slice(off,off+900)).map(({id,name,quote})=>({id,name,quote}));
   const response=await fetch('/local-search',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},
     body:JSON.stringify({query:query.slice(0,1150),rows}),signal:AbortSignal.timeout(90000)});
   const result=await response.json();
   if(!Array.isArray(result.items))throw Error('模型暂不可用');
   scored.push(...result.items)
  }
  scored.sort((a,b)=>b.score-a.score);
  const limit=Math.max(allowAI?.43:.57,(scored[0]?.score||0)-.11);
  const seen=new Set(scored.slice(0,10).filter(v=>v.score>=limit).map(v=>v.id));
  for(const id of seen)if(byId[id])candidates.set(id,byId[id]);
  vector=true
 }catch{}
 const method=vector?'本机向量初筛':'向量不可用，已用文字筛选';
 const refs=[...candidates.values()].slice(0,22);
 if(!refs.length||!allowAI||!valid())return {refs,method,verified:false};
 if(manual&&db.minds.find(m=>m.id===room)?.localOnly){
  const ok=await approveLocalReview(topic,query,refs);
  if(!ok||!valid())return {refs,method:method+' · 未向模型发送',verified:false}
 }
 const verified=await checkLocalSources(topic,query,refs,manual,room);
 return {refs:verified,method:method+' · 模型复核 '+refs.length+' 条',verified:true}
}
function appendLocal(m,parent,query,local,verified){
 const origin=verified?'AI 复核':'本机';
 if(parent.id!=='root'){
   for(const e of local.slice(0,5))addFinding(m,parent,{title:e.name,desc:e.claim,proof:[e.id]},origin);
 }else{
   for(const group of localBranches(query,local)){
    const a=addFinding(m,parent,group,origin);if(!a)continue;
    for(const n of group.children||[])addFinding(m,a,n,origin);
    if(group.next)addFinding(m,a,{title:group.next,desc:'待查条件'},'提纲')
   }
 }
}
async function attachFirstSources(m){
 if(m.localSeen||!serviceCaps?.vector||db.permissions.research==='no')return;
 const edit=m.edit||0;
 m.localSeen=true;
 const valid=()=>db.minds.includes(m)&&!m.halt&&(m.edit||0)===edit&&db.permissions.research!=='no'&&runs.get(m.id)?.status!=='paused'&&!background?.paused;
 try{
  const r=await shortlist(m.name,true,true,m.name,valid,m.id);
  if(!valid())return;
  if(r.verified&&r.refs.length)appendLocal(m,m.nodes[0],m.name,r.refs,true);
  mapSaved(m,r.method+' · '+(r.verified?r.refs.length:0)+' 条适合当前问题',false)
 }catch(err){if(valid()){m.localSeen=false;mapSaved(m,'本机资料未加入 · '+err.message,false)}}
}
function localBranches(q,refs){
 const groups=new Map();
 for(const e of refs){const g=displayPaths(e)[0].at(-1)||districtOf(e);if(!groups.has(g))groups.set(g,{title:g,desc:e.name,proof:[],children:[]});const a=groups.get(g);if(a.proof.length<3){a.proof.push(e.id);a.children.push({title:e.name,desc:short(e.claim,55),proof:[e.id]})}}
 return groups.size?[...groups.values()]:[{title:'厘清概念与范围',desc:'先找原始说明或定义',next:'哪些条件决定适用范围？'},{title:'实际用例',desc:'查使用条件与代价',next:'有哪些可复核的真实记录？'},{title:'限制和反例',desc:'核实哪些情形不适用',next:'哪些证据会推翻当前判断？'}]
}
function addFinding(m,parent,n,origin){
 const title=String(n.title||'').trim().slice(0,150);if(!title||m.ignored.includes(title)||eq(title,parent.title))return null;
 const proof=uniq((Array.isArray(n.proof)?n.proof:[]).filter(id=>byId[id]));
 let node=m.nodes.find(v=>v.parent===parent.id&&eq(v.title,title));
 if(!node){node={id:uid(),parent:parent.id,title,desc:short(String(n.desc||''),480),proof,origin};m.nodes.push(node)}
 else{node.proof=uniq([...(node.proof||[]),...proof]);if(!node.manual&&origin==='AI'&&n.desc)node.desc=short(String(n.desc),480)}
 return node
}
const libraryStamp=()=>[records.length,records[0]?.at,evidence.length,evidence[0]?.id].join('/');
function runTracker(){
 for(const m of db.minds)if(!m.live&&m.track&&m.seen!==libraryStamp()&&!mindBusy.has(m.id)&&findEvidence(m.name).some(e=>!(m.checked||[]).includes(e.id)))research(m,null,true)
}
async function research(m,branch,auto,cmd=''){
 if(!m||mindBusy.has(m.id))return toast('研究正在进行');
 if(isDesk&&!auto&&!cmd&&!m.localOnly&&db.permissions.research!=='no')return startJob(m,branch);
 if(isDesk&&!liveConnected)await live('poll');
 const parent=branch||m.nodes[0],hasAI=(!m.localOnly||m.localJudge||!!cmd)&&canFlash('research',auto);
 if(cmd&&!hasAI)return toast('请在独立窗口开启模型研究权限');
 const startN=m.nodes.length;
 m.halt=false;mindBusy.add(m.id);const edit=m.edit||0;m.status='正在检索本机资料…';
 const active=()=>activeMind()===m&&page==='mind';
 if(active())mindPage();
 let reason='',query=[m.name,branch?.title,branch?.desc].filter(Boolean).join(' '),attempted=new Set(),frontier=parent;
 try{
  if(!hasAI||m.localOnly&&!cmd){
   const current=()=>db.minds.includes(m)&&!m.halt&&(m.edit||0)===edit&&(!auto||m.track);
   const r=await shortlist(query,hasAI,!auto&&startN===1,m.name,current,m.id);
   if(!current()){reason='资料已变化，保留原图';return}
   if(!auto)mapSnapshot(m);
   appendLocal(m,parent,query,r.refs,r.verified);
   reason=r.method+' · '+(r.refs.length?(r.verified?'保留 '+r.refs.length+' 条相关资料':r.refs.length+' 条候选，相关性待核实'):'暂无匹配摘录，保留待查方向');
  }else{
   let first=true;
   if(!branch&&!cmd&&m.checkpoint&&nodeBy(m,m.checkpoint.id)){query=m.checkpoint.query;frontier=nodeBy(m,m.checkpoint.id);attempted=new Set(m.checkpoint.ids);first=attempted.size===0}
   while(!m.halt&&db.minds.includes(m)){
    const current=()=>db.minds.includes(m)&&!m.halt&&(m.edit||0)===edit&&(!auto||m.track)&&db.permissions.research!=='no';
    const local=await shortlist(query,true,!auto&&first&&!cmd&&startN===1,m.name,current,m.id);
    if(!current()){reason='资料已变化，保留原图';break}
    const refs=local.refs.filter(r=>!attempted.has(r.id));
    if(!first&&!refs.length){reason='已查完匹配资料，等待新来源';break}
    m.checkpoint={id:frontier.id,query,ids:[...attempted]};save();refs.forEach(e=>attempted.add(e.id));
    const v=await modelCall('research',{topic:m.name,focus:frontier.title,query,command:first?cmd:'',known:m.nodes.map(n=>n.title).slice(-80),sources:asSources(refs)},false,null,m.id);
    if(!db.minds.includes(m)||m.halt||auto&&!m.track){reason='已暂停';break}
    if((m.edit||0)!==edit||!m.nodes.includes(frontier)){reason='编辑已保留，请按最新卡片继续';break}
    if(first&&!auto)mapSnapshot(m);
    const before=m.nodes.length;
    const allowed=new Set(refs.map(n=>n.id));
    const filter=n=>({...n,proof:Array.isArray(n.proof)?n.proof.filter(id=>allowed.has(id)):[]});
    if(cmd&&first&&v.rewrite&&typeof v.rewrite==='string'&&!frontier.manual)frontier.desc=v.rewrite.slice(0,480);
    const found=[];
    for(const a of (Array.isArray(v.branches)?v.branches:[]).slice(0,8)){
     if(!a)continue;const p=addFinding(m,frontier,filter(a),'AI');if(!p)continue;
     found.push(p);
     for(const child of (Array.isArray(a.children)?a.children:[]).slice(0,5))if(child)addFinding(m,p,filter(child),'AI');
    }
    m.runs++;m.journal.unshift({at:now(),note:'检索「'+short(query,56)+'」 · '+refs.length+' 条候选，新增 '+(m.nodes.length-before)+' 张卡片。'+short(String(v.summary||''),185)});
    first=false;m.status='沿新线索追查 · 已查 '+attempted.size+' 条';m.camera=null;save();if(active())mindPage();
    if(v.enough===true&&refs.length&&found.some(p=>p.proof.length)){reason='本轮已整理 · '+short(String(v.summary||'等待核实'),85);break}
    if(!v.next||!found.length||m.nodes.length===before||!refs.length||cmd){reason=refs.length?'本轮已整理，缺口见研究记录':'待补充来源 · 当前为候选方向';break}
    query=String(v.next).slice(0,160);frontier=found.find(n=>n.title===v.parent)||found.find(v=>v.proof.length);
    if(!frontier){reason='线索尚无依据，待补材料';break}
   }
  }
  if(!m.halt&&!reason.includes('编辑已保留')){m.seen=libraryStamp();m.checked=findEvidence(m.name).map(e=>e.id);if(hasAI)m.checkpoint=null}
 }catch(err){reason=err.message+' · 可稍后继续';if(m.nodes.length===1)for(const item of localBranches(m.name,[]))addFinding(m,m.nodes[0],item,'待查')}
 finally{
  mindBusy.delete(m.id);if(db.minds.includes(m)){
   m.status=m.halt?'已暂停，保留当前进度':reason||'待继续';
   if(!m.halt&&edit===(m.edit||0)){
    parent.fold=false;
    if(m.nodes.length!==startN)m.camera=null;
    if(startN===1&&m.nodes.length>10){
     let c=treeCoordinates(m);
     for(const p of c.filter(x=>x.depth>0&&x.kids).sort((a,b)=>b.kids-a.kids)){
      if(c.length<=9)break;p.n.fold=true;c=treeCoordinates(m)
     }
    }
   }
   mapSaved(m,m.status+' · 本轮新增 '+Math.max(0,m.nodes.length-startN)+' 张',false)
  }
 }
}

function openTask(id){
 db.lastStudy=id;save();if(page!=='study'||activeTask!==id)threadRemember();activeTask=id;threadRestoring=true;try{navigate('study',true)}finally{threadRestoring=false}
}
function manageForm(name,title,fields,id='',submit='保存'){
 showBox(title,`<form id="${name}" data-key="${esc(id)}">${fields}<div class="buttons">${button('back','','取消')}<button class="btn primary">${submit}</button></div></form>`,false,true)
}
const input=(title,key,val='',long=false,req=true)=>`<label>${title}${long?`<textarea name="${key}" maxlength="5000" rows="4" ${req?'required':''}>${esc(val)}</textarea>`:`<input name="${key}" value="${esc(val)}" maxlength="180" ${req?'required':''}>`}</label>`;
function editTask(t={},e=null){
 manageForm('task-editor',t.id?'编辑课题':'新建研究',
 input('研究问题','title',t.title||e?.ask||e?.question||e?.name)+input('已有判断或待验证的条件','desc',t.desc||'',true,false)+input('成功标准，每行一项','accept',t.accept||'',true,false)+input('拒绝条件，每行一项','reject',t.reject||'',true,false)+
 referenceChecks(t.entries||(e?relatedRefs(e):[]),t.entries?.map(n=>n.id)||[])+`<input type="hidden" name="briefKey" value="${esc(t.briefKey||'')}"><input type="hidden" name="ref" value="${esc(e?.id)}">${e?`<div class="hint">将关联证据 · ${esc(e.name)}</div>`:''}`,t.id)
}
function topicForm(id,edit){
 const t=edit?db.topics.find(t=>t.id===id):null,par=customParent(t?.parent||id);
 if(!par||par.depth>10)return toast('主题最多可展开到 11 层');
 manageForm('topic-editor',edit?'编辑主题':'添加子主题',`<p>上级主题　${esc(par.name)}</p><input name="parent" type="hidden" value="${esc(par.id)}">${input('主题名称','name',t?.name)}${input('说明','detail',t?.detail,true,false)}<label>关联资料<select name="ref">${option('','暂不关联',t?.ref)}${evidence.map(n=>option(n.id,n.name+' · '+n.engine+' · '+n.claim.slice(0,25),t?.ref)).join('')}</select></label>`,t?.id)
}
function removeConfirm(title,id,action){
 showBox('确认移除',`<p>${esc(title)}</p><div class="buttons">${button('back','','取消')}${button(action,id,'移除','trash','btn danger')}</div>`,false,true)
}
function refresh(){const y=screen.scrollTop;render();screen.scrollTop=y}
function done(label){
 log(label);closeDialog();refresh();toast(label)
}
function revealTopic(id){openPersonalTopic(id)}
function sourceInfo(){
 const total=k=>records.reduce((a,v)=>a+Number(v[k]||0),0);
 showBox('巡游与资料来源',`<h2>B 站公开资料</h2><p>${records.length} 条视频 · ${terms.length} 个概念 · ${evidence.length} 条摘录</p>
 <div class="hint">平台字幕 ${total('sub')} 条　·　本机转写 ${total('asr')} 条　·　评论 ${total('comments')} 条<br>最近收录　${date(records[0].at,true)}</div>
 <p>${location.protocol==='file:'?'当前打开的是可离线阅读的资料快照。通过启动器打开可读取最新资料。':'当前从本机巡游库只读加载。有新资料时会提示刷新。'}</p><p id="run-state">采集和模型由巡游后台管理。</p>
 ${row('nav','library','浏览全部视频')+row('compare-model','','查看模型摘录')}${goLink('http://127.0.0.1:18739/','打开已启动的巡游后台')}`,false,true);
 runState()
}
async function runState(){
 if(location.protocol==='file:')return;
 try{
  const r=await (await fetch('/status')).json();
  if($('#run-state'))$('#run-state').textContent=r.state?'巡游后台 · '+r.state+'　今日已用 '+r.spent+' / '+r.limit:'巡游后台当前未连接，已有资料可以正常阅读。'
 }catch{}
}
document.addEventListener('submit',e=>{
 e.preventDefault();const form=e.target;if(['speak','agent-provider'].includes(form.id))return;
 const k=form.dataset.key,f=Object.fromEntries(new FormData(form));
 for(const v of form.querySelectorAll('[required]'))if(!v.value.trim())return toast('请填写必填项');
 switch(form.id){
 case 'cost-edit':if(!calc())return;db.cost=$$('#cost-edit input[type=number]').map(el=>+el.value);db.costNames=[f.a.trim()||'方案 A',f.b.trim()||'方案 B'];log('更新成本比较');backBox();toast('已保存比较');break;
 case 'task-editor':{
  let t=db.tasks.find(x=>x.id===k);
  if(!t){t={id:uid(),status:0,briefKey:f.briefKey||'',refs:uniq([f.ref,...new FormData(form).getAll('carry')].filter(x=>x&&byId[x]))};db.tasks.unshift(t)}
  Object.assign(t,{title:f.title.trim(),desc:f.desc,accept:f.accept,reject:f.reject,goal:classify(f.title+f.desc),seed:false,at:now()});
  log('保存课题 · '+t.title);openTask(t.id);break
 }
 case 'note-editor':{
  const item=readNotebookEntry(form,k,f);let idx=db.notes.findIndex(x=>x.id===k);
  if(idx<0)db.notes.unshift(item);else db.notes[idx]=item;
  log('保存'+item.type);if(!memory){removeDraft(form);clearExtraDraft(form)}if(page==='notes')filterNotes=true;
  if(modalBack.length){
    backBox();if(dlg.open&&!dlg.classList.contains('reading')&&byId[item.parent])evidenceBox(item.parent)
  }else{closeDialog();refresh()}toast('已保存笔记');break
 }
 case 'topic-editor':{
  const parent=customParent(f.parent);const t={...f,parent:parent.key,domain:parent.domain,id:k||'m'+uid()};const found=db.topics.find(x=>x.id===k);
  if(found)Object.assign(found,t);else db.topics.push(t);
  log('保存主题 · '+t.name);closeDialog();refresh();revealTopic(t.id);break
 }
 case 'extend':{
  const t={id:'u'+uid(),name:f.name,goal:classify(f.name),detail:f.detail,parent:k,at:now()};db.userTrails.push(t);
  log('添加线索 · '+t.name);showTrail(t.id);break
 }
 }
});
document.addEventListener('input',e=>{
 if(e.target.id==='q'){
  const input=e.target;
  clearTimeout(input.refreshList);
  input.refreshList=setTimeout(()=>{
   if(!input.isConnected)return;
   query=input.value;$('#lib-results').innerHTML=libraryRows()
  },85)
 }
 if(e.target.id==='search-field')searchResults();
 if(e.target.id==='find-text'){readerState.continuous=false;passages()}
 if(e.target.closest('#cost-edit'))calc()
});
document.addEventListener('change',e=>{
 const {id,value}=e.target;
 if(['feed','model','domain'].includes(id)){if(id==='domain')domain=value;else db[id]=value;save();$('#lib-results').innerHTML=libraryRows()}
 if(id==='file'&&e.target.files?.length)importFile(e.target.files[0])
});
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&!dlg.open&&page==='mind'&&$('.answer-board')&&currentView().v.expanded.size){e.preventDefault();ui['plan-back']();return}
 if(e.key==='Escape'&&!dlg.open&&page==='world'&&space.type==='path'&&space.pathFocus&&!document.body.matches('.open,.sheet')){e.preventDefault();ui['trail-back']();return}
 if(e.key==='Escape'&&!dlg.open){document.body.classList.remove('open','full','sheet');$('#shade').hidden=true}
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();searchBox()}
 if(e.target.id==='search-field')keySearch(e);
});
function feedPrefs(){
 showBox('精选偏好',`<p>勾选的领域优先显示在今日摘录里，下一期简报也会参考。简报优先考虑你在设置里填写的长期方向和最近研究的问题。</p><div class="chips">${fieldNames().map(d=>button('like',d,d,db.liked.includes(d)?'ok':'','btn '+(db.liked.includes(d)?'chosen':''))).join('')}</div>${button('brief-directions','','修改长期方向','settings','text')+button('clear-dis','','恢复已隐藏内容','history','text')}`)
}
function runAction(a,id){
 if(Object.hasOwn(ui,a))return ui[a](id);
 const n=byId[id],task=db.tasks.find(t=>t.id===activeTask);
 switch(a){
 case 'menu':document.body.classList.toggle('open');$('#shade').hidden=!document.body.classList.contains('open');break;
 case 'nav':if(id==='cases')threadCase='';navigate(id);break;
 case 'theme':db.theme=threadTheme()==='dark'?'light':'dark';try{localStorage.setItem('oneThread.appearance',db.theme)}catch{}save();refresh();break;
 case 'search':searchBox();break;
 case 'back':backBox();break;
 case 'close':closeDialog();break;
 case 'new':editTask({},n);break;
 case 'ask':editTask({title:id});break;
 case 'sources':sourceInfo();break;
 case 'compare-model':compareModels();break;
 case 'domain-library':domain=id;librarySource=libraryType='';db.feed='all';db.model='全部';query='';navigate('library',true);break;
 case 'term':{const e=atTerm(id);if(e){if(page==='world'&&!dlg.open)locateTerm(id);else evidenceBox(e.id,false,true)}break}
 case 'locate-term':locateTerm(id);break;
 case 'cost':costBox();break;
 case 'video':videoBox(id);break;
 case 'reader':reader(id);break;
 case 'load-video':setAt(readerState.idx,true);break;
 case 'seek':setAt(+id,false);break;
 case 'transcript':readerState.tab=id;readerState.continuous=false;passages();break;
 case 'evidence':evidenceBox(id,false,true);break;
 case 'tour':evidenceBox(id,true);break;
 case 'finish':closeDialog();refresh();break;
 case 'feed-pref':feedPrefs();break;
 case 'like':db.liked=db.liked.includes(id)?db.liked.filter(x=>x!==id):[...db.liked,id];issue=newIssue();dayIdx=0;save();refresh();if(dlg.open)feedPrefs();break;
 case 'skip':db.dismissed.push(id);dayIdx=0;done('已隐藏，可在每日简报的「已隐藏」中单独恢复');break;
 case 'clear-dis':issue=newIssue();db.dismissed=[];done('已恢复显示');break;
 case 'clear-filter':query=domain=librarySource=libraryType='';libraryOffset=screen.scrollTop=0;db.feed='all';db.model='全部';save();refresh();break;
 case 'save':
  db.bookmarks=isSaved(id)?db.bookmarks.filter(x=>x!==id):[id,...db.bookmarks];
  save();syncSaved();if(page==='notes')refresh();toast(isSaved(id)?'已收藏':'已移出收藏');break;
 case 'filter':researchTab=id;refresh();break;
 case 'task':openTask(id);break;
 case 'study-back':if(threadBack.at(-1)?.page==='mind')ui['thread-back']();else navigate('mind');break;
 case 'edit-task':editTask(task);break;
 case 'status':task.status=+id;log('更新课题 · '+task.title+' · '+opts[task.status]);refresh();break;
 case 'find-ref':searchBox(id);break;
 case 'attach':showBox('关联已有课题',db.tasks.map(t=>row('attach-to',t.id,t.title,t.refs.includes(id)?'已关联':opts[t.status])).join('')+`<input id="pending-id" type="hidden" value="${esc(id)}">`,false,true);break;
 case 'attach-to':{const t=db.tasks.find(t=>t.id===id),ref=$('#pending-id').value;if(!t.refs.includes(ref))t.refs.push(ref);done('已关联课题');break}
 case 'link-ref':if(!task.refs.includes(id))task.refs.push(id);done('证据已关联');break;
 case 'remove-ref':task.refs=task.refs.filter(x=>x!==id);if(task.proofs)delete task.proofs[id];done('已解除关联');break;
 case 'task-export':taskReport(task);break;
 case 'delete-task':removeConfirm('移除这个课题？笔记会保留在「收藏与笔记」中。',id,'delete-ok');break;
 case 'delete-ok':db.tasks=db.tasks.filter(t=>t.id!==id);activeTask='';done('课题已移除');break;
 case 'bookmarks':filterNotes=!!+id;refresh();break;
 case 'add-note':noteForm(id);break;
 case 'edit-note':noteForm('',id);break;
 case 'del-note':removeConfirm('确认删除这条笔记？',id,'del-ok');break;
 case 'del-ok':db.notes=db.notes.filter(n=>n.id!==id);done('笔记已删除');break;
 case 'add-child':topicForm(id,false);break;
 case 'edit-child':topicForm(id,true);break;
 case 'drop-child':if(childrenOf(id).length)return toast('请先移除下级主题');removeConfirm('移除主题？关联的原文会保留。',id,'child-ok');break;
 case 'child-ok':db.topics=db.topics.filter(t=>t.id!==id);focus=null;done('主题已移除');break;
 case 'topic-task':editTask({title:db.topics.find(t=>t.id===id).name});break;
 case 'custom':revealTopic(id);break;
 case 'trail-new':manageForm('extend','延伸「'+trailLabel(id)+'」',input('新线索','name')+input('为什么想到这里','detail','',true,false),id);break;
 case 'trail-task':editTask({title:trail[+id][0],desc:trail[+id][1],goal:trail[+id][3]});break;
 case 'showTerrain':case 'showLines':db[a]=!db[a];save();closeDialog();refresh();break;
 case 'full':document.body.classList.toggle('full');document.body.classList.remove('sheet','hide-panel');break;
 case 'export':downloadSettings();break;
 case 'import':$('#file').click();break;
 case 'confirm-import':applyPortable();break;
 case 'reload':location.reload();break
 }
}
document.addEventListener('click',e=>{
 if(e.target===$('#shade'))return runAction('menu','');
 const b=e.target.closest('[data-a]');if(!b||e.defaultPrevented)return;
 runAction(b.dataset.a,b.dataset.id)
});
dlg.addEventListener('close',()=>{if(!dlg.open){dlg.innerHTML='';modalBack=[]}});
dlg.addEventListener('click',e=>{if(e.target===dlg){const r=dlg.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)closeDialog()}});
if(!location.hash&&!location.search&&!qxRead('skipHome',false))page='home';
if(isDesk&&location.hash==='#models'){
 page='settings';prefSection='models';history.replaceState(null,'',location.pathname)
}
normalize();render();threadOpening();runTracker();connectLive();if(typeof threadStart==="function")threadStart();
startFirstGuide();
if(isDesk&&location.hash==='#control'){
 history.replaceState(null,'',location.pathname);ui['control-open']()
}
let readingCatalog;
function readCatalog(){
 if(readingCatalog)return readingCatalog;
 readingCatalog=(async()=>{
  const res=await fetch('/catalog',{cache:'no-store',signal:AbortSignal.timeout(15000)});
  if(!res.ok)throw Error('视频库读取失败');
  const fresh=await res.json();
  if(!Array.isArray(fresh)||!fresh.length||fresh.some(v=>!v.bv||!Array.isArray(v.notes)))throw Error('无有效资料');
  for(const v of fresh){
   videos[v.bv]=v;
   const i=records.findIndex(r=>r.bv===v.bv);
   if(i===-1)records.push(v);else records[i]=v;
   for(const note of v.notes){
    const id=stable(v,note),e={...note,id,bv:v.bv,at:v.at};
    if(byId[id])Object.assign(byId[id],e);
    else{evidence.unshift(e);byId[id]=e}
    if(!terms.includes(e.name))terms.push(e.name);
    if(!domains.includes(e.domain))domains.push(e.domain)
   }
  }
  records.sort((a,b)=>b.at-a.at)
 })().finally(()=>{readingCatalog=null});
 return readingCatalog
}
if(location.protocol==='http:')setInterval(async()=>{
 try{
  const data=await(await fetch('/revision',{cache:'no-store'})).json(),meta=document.documentElement.dataset;
  if(data.revision===meta.rev)return;
  if(meta.ui&&data.ui!==meta.ui){
   if(!$('#update')){
    const b=document.createElement('button');b.id='update';b.className='btn primary';b.textContent='界面已更新 · 重新加载';b.dataset.a='reload';document.body.append(b)
   }
   return
  }
  await readCatalog();meta.rev=data.revision;runTracker();
  if(!dlg.open&&!chronicle&&['day','world'].includes(page))refresh()
 }catch{}
},60000);

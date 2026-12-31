// References are handles into the current space. Only handles and version tags enter chat history.
const objectDrafts=new Map(),objectLimit=8;
const objectNames={record:'概念',node:'方案',lead:'线索',roam:'巡游',area:'星区'};
const objectKey=(type,id,part='')=>JSON.stringify([type,id,part]);
const objectList=room=>objectDrafts.get(room)||[];
const objectRefs=keys=>uniq(keys.map(k=>byId[k]).filter(Boolean));
function permittedReference(ref,job){
 return !ref||ref.source!=='qq'&&(!job?.cfg?.sites||job.cfg.sites.includes(ref.source))&&(!liveCfg.sites||liveCfg.sites.includes(ref.source))
}
function permittedRecord(e){
 if(!isPublicExcerpt(e)||e.source==='qq')return false;
 if(!e.online)return true;
 const j=runs.get(e.online);
 return !!j&&controlState?.ids?.includes(j.id)&&[...(e.f?.support||[]),...(e.f?.against||[])].every(r=>permittedReference(r,j))
}
function objectNodeList(m){
 if(!hasPlan(m))return editableOutline(m);
 const {root}=planIndex(m),nodes=[];
 function visit(n){nodes.push(n);for(const child of n.kids)visit(child)}
 visit(root);return nodes
}
function resolveObject(key,room,cache=null){
 let parsed;try{parsed=JSON.parse(key)}catch{return}
 if(!Array.isArray(parsed)||parsed.length!==3||parsed.some(k=>typeof k!=='string'))return;
 const [type,id,part]=parsed;
 const fits=job=>!job||generalRoom(room)||room===job;
 let personal=false,refs=[],fields,title,origin;
 if(type==='node'){
  const m=mapByKey(id);if(!m||!fits(id))return;
  let nodes=cache?.get(m);
  if(!nodes){nodes=new Map(objectNodeList(m).map(n=>[n.id,n]));cache?.set(m,nodes)}
  const n=nodes.get(part);if(!n)return;
  const records=objectRefs([...(n.source?.proof||n.proof||[]),...(n.leaves||[]).flatMap(l=>l.proof||[])]);
  if(records.some(e=>!permittedRecord(e)))return;
  refs=records.slice(0,8);
  personal=!!(!m.live||n.override||n.personal||n.custom||n.source?.manual||m.displayTitle&&n.id==='root');
  title=n.title;origin=personal?m.name:runs.get(id)?.topic||m.name;
  fields={mapId:id,node:part,parent:n.parent,kind:n.kind,description:short(n.desc||'',650),revision:m.solution?.version}
 }else if(type==='record'){
  const e=byId[id];if(!permittedRecord(e)||!fits(e.online))return;
  title=e.name;origin=e.kind;refs=[e];
  fields={ref:id,job:e.online,statement:short(e.f?.statement||e.question||'',420),state:e.f?.state,at:e.at}
 }else if(type==='lead'){
  const j=runs.get(id),b=j?.routes.find(t=>t.id===part);
  if(!fits(id)||!b||!controlState?.ids?.includes(id)||b.status==='ignored'||![b.ref,b.newRef].every(r=>permittedReference(r,j)))return;
  const ref=b.newRef||b.ref;
  title=b.label;origin=j.topic;
  refs=evidence.filter(e=>e.online===id&&e.f?.route===part&&permittedRecord(e)).slice(0,4);
  fields={id,route:part,label:title,topic:j.topic,scope:b.scope,status:b.status,state:b.userHold?'已暂停':b.status==='archive'?'已归档':leadState(b),
   query:b.q,reason:short(b.director?.why||b.hint||b.why||'',400),round:b.rnd||0,preview:!!b.preview,source:ref?.source,quote:short(ref?.quote||'',380)}
 }else if(type==='roam'){
  const v=threadData?.events?.find(x=>x.id===id);if(!v||!generalRoom(room)||v.source==='qq')return;
  title=v.title;origin=v.source;
  fields={event:id,quote:short(v.quote||'',380),query:v.query,question:v.question,reason:v.reason,at:v.at,status:qxStatus(v)}
 }else if(type==='area'){
  if(!generalRoom(room))return;
  let path;try{path=JSON.parse(id)}catch{return}
  if(!Array.isArray(path)||path[0]!=='group'||path.length<2)return;
  const trail=path.slice(1),names=new Set(),indexKey=JSON.stringify(trail.map(tierKey));
  let areas=cache?.get('areas');
  if(!areas){
   areas=new Map();
   for(const e of evidence)if(permittedRecord(e))for(const path of displayPaths(e)){
    const prefix=[];
    for(const tier of path){
     prefix.push(tierKey(tier));
     const id=JSON.stringify(prefix);
     if(!areas.has(id))areas.set(id,[]);
     areas.get(id).push(e)
    }
   }
   cache?.set('areas',areas)
  }
  for(const e of areas.get(indexKey)||[]){
   if(!names.has(e.name)&&refs.length<5)refs.push(e);
   names.add(e.name)
  }
  if(!names.size)return;
  title=trail.at(-1);origin=trail.join(' › ');
  fields={count:names.size,examples:[...names].sort().slice(0,12)}
 }else return;
 const data={type,title,origin,...fields,refs:refs.map(e=>e.id)};
 const stamp=JSON.stringify([data,personal,refs.map(e=>[e.claim,e.f?.state,e.at,e.name,e.url,e.f?.support?.map(a=>[a.title,a.quote,a.url]),e.f?.against?.map(a=>[a.title,a.quote,a.url])])]);
 if(isPrivateKey(stamp))return;
 const version=(memoryMark(stamp)>>>0).toString(36)+'-'+stamp.length;
 return {key,version,type,title,origin,personal,refs,data:{...data,version}}
}
function checkedObjects(items,room,allow=true,cache=new Map()){
 return items.map(v=>{
  const item=resolveObject(v.key,room,cache);
  if(!item)throw Error('引用已移除或当前会话无权访问，请移除后重新选择。');
  if(item.version!==v.version)throw Error('「'+short(item.title,26)+'」已经更新，请点引用标签查看新版并重新确认。');
  if(item.personal&&!allow)throw Error('本次未授权发送手工导图内容。请移除相关引用，或在允许引用时重试。');
  return item
 })
}
function objectSources(items){
 const refs=[];
 for(let i=0;i<8;i++)for(const v of items)if(v.refs[i]&&!refs.includes(v.refs[i]))refs.push(v.refs[i]);
 return refs.slice(0,10)
}
function objectHandle(v){return {key:v.key,version:v.version}}
function objectTools(key){
 return '<button type="button" class="btn" draggable="true" title="提问，或拖至与千寻对话" '+act('object-ask',key)+'>'+I('spark',16)+' 问千寻</button>'
}
function pinObjects(keys,open=false){
 const room=$('#conversation')?chatRoom:open?lastGeneral():chatRoom;
 if(roomRuns.has(room))return toast('这次对话仍在回复，请稍后再添加');
 const list=objectList(room).slice(),cache=new Map();
 if(uniq(keys).length>objectLimit)return toast('一次最多引用 '+objectLimit+' 项，请缩小范围');
 for(const key of uniq(keys)){
  const v=resolveObject(key,room,cache);
  if(!v)return toast('当前会话无法引用该对象，请核对来源授权或在通用会话中选择');
  const i=list.findIndex(o=>o.key===key);
  if(i>=0&&list[i].version!==v.version&&!confirm('「'+short(v.title,36)+'」已更新，改用当前版本？'))return;
  list[i<0?list.length:i]=objectHandle(v)
 }
 if(list.length>objectLimit)return toast('一次可引用 '+objectLimit+' 项，请缩小范围或移除部分引用');
 objectDrafts.set(room,list);
 if(open&&!$('#conversation'))chatWindow('','',room);
 drawObjects();$('#speak textarea')?.focus()
}
ui['object-ask']=key=>pinObjects([key],true);
ui['object-remove']=key=>{
 if(talking)return;
 objectDrafts.set(chatRoom,objectList(chatRoom).filter(t=>t.key!==key));drawObjects()
};
function objectChip(handle,room,editable,cache){
 if(!handle||typeof handle.key!=='string'||typeof handle.version!=='string')return '';
 const v=resolveObject(handle.key,room,cache),changed=v&&v.version!==handle.version;
 const name=v?objectNames[v.type]+' · '+short(v.title,22)+(v.type==='node'&&v.title!==v.origin?' / '+short(v.origin,10):'')+(changed?'（已更新）':v.personal?'（手工）':''):'引用已不可用';
 return '<span class="qx-object" title="'+esc((v?.origin||'')+' · '+handle.version)+'">'+button('object-view',JSON.stringify(handle),name,'','text')+
  (editable?ib('object-remove',handle.key,'close','移除 '+name):'')+'</span>'
}
function objectContext(previous,room,allow){
 const cache=new Map(),blocked=new Set();
 for(const v of previous){
  if(v.personalSelection&&!allow)blocked.add(v.localId);
  if(v.objectLinks){
   try{checkedObjects(v.objectLinks,room,allow,cache)}catch{blocked.add(v.localId)}
  }
  if(v.objectReply){
   const original=previous.find(x=>x.localId===v.inReplyTo);
   if(!original?.objectLinks?.length||blocked.has(original.localId))blocked.add(v.localId)
  }
 }
 return previous.filter(v=>!blocked.has(v.localId)&&!blocked.has(v.inReplyTo))
}
function objectHistory(v,cache){
 if(!Array.isArray(v.objectLinks)||!v.objectLinks.length)return '';
 return '<div class="qx-handles"><small>本轮选择</small>'+v.objectLinks.slice(0,objectLimit).map(x=>objectChip(x,roomOf(v),false,cache)).join('')+'</div>'
}
function drawObjects(){
 const box=$('#qx-objects');if(!box)return;
 box.inert=talking;
 const picks=objectList(chatRoom),cache=new Map();
 box.innerHTML=button('object-picker','','引用对象','link','text')+picks.map(v=>objectChip(v,chatRoom,true,cache)).join('')+
  (picks.length>1?button('object-compare','','比较所选','layers','text'):'')
}
ui['object-compare']=()=>{
 const t=$('#speak textarea');if(!t.value.trim()){t.value='请比较选中的对象，说明适用条件、主要差异和还缺哪些依据。';t.dispatchEvent(new Event('input',{bubbles:true}))}t.focus()
};
ui['object-view']=raw=>{
 const handle=JSON.parse(raw),v=resolveObject(handle.key,chatRoom);
 if(!v)return toast('原对象已不可用。');
 const d=v.data,same=v.version===handle.version;
 const action={lead:['route-info',d.id+'|'+d.route],record:['evidence',d.ref],roam:['qx-event',d.event],node:['open-map',d.mapId]}[v.type];
 showBox('核对引用',`<small>${esc(objectNames[v.type])}　·　${esc(v.origin)}</small><h2>${esc(v.title)}</h2>
 <p>${same?'与选择时一致':'内容已变更，下方展示当前版本'}　${esc(handle.version)}${same?'':' → '+esc(v.version)}</p>
 <p>${esc([d.state,d.description,d.statement,d.reason,d.query,d.quote,d.examples?.join('、')].filter(Boolean).join('\n'))}</p>
 <div class="buttons">${button('object-reuse',v.key,same?'加入本轮':'引用当前版本','link')}${action?button(...action,'打开来源','book'):''}</div>
 ${v.refs.map(e=>row('evidence',e.id,e.name,e.claim)).join('')}`,false,true)
};
ui['object-reuse']=key=>{backBox();pinObjects([key])};

function* objectOptions(room,kind){
 const global=!!generalRoom(room);
 for(const m of db.minds){
  if(!global&&room!==m.id||kind&&kind!=='node')continue;
  for(const n of objectNodeList(m))yield [objectKey('node',m.id,n.id),'方案',n.title,m.name]
 }
 if(!kind||kind==='record')for(const e of evidence){
  if((global||!e.online||e.online===room)&&permittedRecord(e))yield [objectKey('record',e.id),'概念',e.name,e.kind]
 }
 if(!kind||kind==='lead')for(const j of publicJobs()){
  if(!global&&j.id!==room)continue;
  for(const b of j.routes)if(b.status!=='ignored'&&[b.ref,b.newRef].every(r=>permittedReference(r,j)))
   yield [objectKey('lead',j.id,b.id),'线索',b.label,j.topic]
 }
 if(global&&(!kind||kind==='roam'))for(const e of threadData?.events||[])if(e.source!=='qq')yield [objectKey('roam',e.id),'巡游',e.title,e.source]
}
function drawPicker(limit=30){
 const list=$('#qx-choice');if(!list)return;
 const q=normalizedToolName($('#qx-object-query').value),kind=$('#qx-kind').value;
 const rows=[],picked=objectList(chatRoom);
 for(const [key,type,title,from] of objectOptions(chatRoom,kind)){
  if(!normalizedToolName(title+' '+from).includes(q))continue;
  if(rows.length>=limit){rows.push(button('object-more',limit+30,'再看 30 项','','text'));break}
  const selected=picked.some(v=>v.key===key);
  rows.push('<button type="button" draggable="true" aria-pressed="'+selected+'" '+act('object-toggle',key)+'>'+I(selected?'ok':'add',15)+'<span>'+esc(type+' · '+title)+'</span><small>'+esc(from)+'</small></button>')
 }
 list.innerHTML=rows.join('')||'<small>当前会话内没有匹配项</small>'
}
ui['object-picker']=()=>{
 const el=$('#qx-picker');
 el.hidden=!el.hidden;
 if(el.hidden)return $('#speak textarea').focus();
 el.innerHTML='<div class="hrow"><select id="qx-kind" aria-label="对象类型">'+[['','全部'],['node','方案'],['record','概念'],['lead','线索'],['roam','巡游']].map(([k,t])=>option(k,t,'')).join('')+'</select><input id="qx-object-query" type="search" placeholder="按名称或所属课题检索">'+button('object-picker','','完成','','text')+'</div><div id="qx-choice"></div>';
 
 drawPicker();$('#qx-object-query').focus()
};
dlg.addEventListener('input',e=>{if(e.target.id==='qx-object-query')drawPicker()});
dlg.addEventListener('change',e=>{if(e.target.id==='qx-kind')drawPicker()});
ui['object-more']=n=>drawPicker(+n);
ui['object-toggle']=key=>{
 if(talking)return;
 if(objectList(chatRoom).some(v=>v.key===key))ui['object-remove'](key);else pinObjects([key]);
 const b=[...$$('#qx-choice button')].find(t=>t.dataset.id===key);
 if(b){
  const selected=objectList(chatRoom).some(v=>v.key===key);
  b.setAttribute('aria-pressed',String(selected));b.querySelector('svg').outerHTML=I(selected?'ok':'add',15);b.focus()
 }
};
function skyObject(p){
 if(space.exampleView||!p||p.range||p.cluster)return;
 if(p.routeKey)return objectKey('lead',...p.routeKey.split('|'));
 if(p.roam)return objectKey('roam',p.roam.id);
 if(p.e)return objectKey('record',p.e.id);
 if(p.mind)return objectKey('node',p.mind,'root');
 if(p.trail)return objectKey('area',p.key)
}
function pointedObject(e){
 const b=e.target.closest('[data-a]'),a=b?.dataset.a,id=b?.dataset.id;
 if(a==='object-ask'||a==='object-toggle')return id;
 if(a==='route-info')return objectKey('lead',...id.split('|'));
 if(a==='evidence')return objectKey('record',id);
 if(a==='qx-event')return objectKey('roam',id);
 const card=e.target.closest('[data-card]');
 if(card&&activeMind())return objectKey('node',activeMind().id,card.dataset.card);
 const sky=e.target.closest('#skypane');
 if(!sky||chronicle||b&&!b.matches('.starName'))return;
 const r=sky.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;
 return skyObject(a==='cloud-into'?space.atlas.byKey.get(id):a==='star'?space.all[+id]:space.type==='area'?chartHit(x,y):trailHit(x,y))
}
document.addEventListener('contextmenu',e=>{
 const key=pointedObject(e);if(!key)return;
 e.preventDefault();pinObjects([key],true)
});
let objectDrag='';
document.addEventListener('dragstart',e=>{
 if(!e.target.closest('[draggable=true]'))return;
 objectDrag=pointedObject(e)||'';
 if(objectDrag){e.dataTransfer.setData('application/x-qx-ref','1');e.dataTransfer.effectAllowed='copy'}
});
document.addEventListener('dragend',()=>{objectDrag=''});
for(const event of ['dragover','drop'])document.addEventListener(event,e=>{
 if(!objectDrag||!e.target.closest('#conversation,#speak,#qx-objects,[data-a=chat]')||!e.dataTransfer.types.includes('application/x-qx-ref'))return;
 e.preventDefault();
 if(event==='drop'){const key=objectDrag;objectDrag='';pinObjects([key],true);if($('#qx-picker'))$('#qx-picker').hidden=true}
});
// Shift-drag quotes an object; starting on empty sky selects a rectangle. Plain drag stays untouched.
document.addEventListener('pointerdown',e=>{
 if(!e.shiftKey||e.button!==0||dlg.open||chronicle)return;
 const sky=e.target.closest('#skypane'),key=pointedObject(e);
 if(!key&&!sky)return;
 e.preventDefault();e.stopPropagation();
 const overlay=document.createElement('div'),x=e.clientX,y=e.clientY;
 overlay.className=key?'qx-object-float':'qx-region';overlay.textContent=key?'拖至「与千寻对话」':'';
 document.body.appendChild(overlay);
 const move=ev=>{
  if(ev.pointerId!==e.pointerId)return;
  const a=ev.clientX,b=ev.clientY;
  Object.assign(overlay.style,key?{left:a+12+'px',top:b+12+'px'}:{left:Math.min(x,a)+'px',top:Math.min(y,b)+'px',width:Math.abs(x-a)+'px',height:Math.abs(y-b)+'px'})
 };
 const finish=ev=>{
  if(ev.pointerId!==e.pointerId)return;
  overlay.remove();
  document.removeEventListener('pointermove',move,true);document.removeEventListener('pointerup',finish,true);document.removeEventListener('pointercancel',finish,true);
  if(ev.type==='pointercancel')return;
  ev.stopPropagation();
  const a=ev.clientX,b=ev.clientY;
  const suppress=click=>{click.preventDefault();click.stopImmediatePropagation()};
  document.addEventListener('click',suppress,true);setTimeout(()=>document.removeEventListener('click',suppress,true),0);
  if(key){
   if(Math.hypot(x-a,y-b)<6||document.elementFromPoint(a,b)?.closest('[data-a=chat]'))pinObjects([key],true);
   return
  }
  const r=sky.getBoundingClientRect();
  const list=space.type==='area'?space.cloudDraw.filter(p=>p.visible):space.drawn.filter(p=>p.hit);
  const selected=new Set(list.filter(p=>(p.X+r.left-x)*(p.X+r.left-a)<=0&&(p.Y+r.top-y)*(p.Y+r.top-b)<=0));
  // A selected branch already contains its descendants. Keep narrower selections precise.
  const keys=Array.from(selected).filter(p=>{
   if(space.type==='area')for(let u=p.parent;u;u=u.parent)if(selected.has(u))return false;
   return true
  }).map(skyObject).filter(Boolean);
  if(keys.length)pinObjects(keys,true);else toast('框内没有可引用的星点，试试放大星群')
 };
 move(e);document.addEventListener('pointermove',move,true);document.addEventListener('pointerup',finish,true);document.addEventListener('pointercancel',finish,true)
},true);

async function selectedLeadCommand(q,objects,room){
 const text=q.trim().replace(/[。？！?!]+$/,'');
 const action=/^(?:请|帮我|先|直接|把这条线索|将这条线索)*(?:暂停|停下|先停)(?:这条线索|这条|它|调查|探索|一下)?$/.test(text)?'hold':
  /^(?:请|帮我|直接)*(?:解除暂停|继续|恢复)(?:这条线索|这条|它|探索)?$/.test(text)?'release':'';
 if(!action)return null;
 const reply=text=>({via:'千寻 · 单条线索',text,refs:[],control:true});
 if(objects.length!==1||objects[0].type!=='lead')return reply('请只选中一条线索再操作。没有改变任何课题。');
 const {id,route,status,title}=objects[0].data,j=runs.get(id);
 const b=j?.routes.find(x=>x.id===route);
 if(!b||room!==chatRoom||!dlg.open)return reply('目标已变化，未执行。');
 if(action==='hold'&&b.userHold)return reply('「'+title+'」已经暂停。');
 if(action==='hold'&&!['ready','running','waiting','pending','review'].includes(status)||action==='release'&&!b.userHold)return reply('当前线索状态不支持该操作，未改变课题。');
 const label=action==='hold'?'暂停':'解除暂停';
 if(action==='release'&&db.permissions.research==='no')return reply('研究权限已关闭，线索仍暂停。');
 if((action==='hold'||db.permissions.research!=='auto')&&!confirm('仅对「'+title+'」'+label+'？课题本身的暂停状态保持不变。'))return reply('已取消，没有改变线索。');
 const data=await live('branch-control',{action,id,route,expected:status,expectedRev:j.rev,fromChat:true});
 const fresh=data?.jobs?.find(t=>t.id===id)?.routes.find(t=>t.id===route);
 if(!fresh||(action==='hold'?fresh.status!=='held'||!fresh.userHold:!!fresh.userHold||fresh.status==='held'))
  return {...reply('没有收到「'+title+'」状态变更的有效回执，请刷新核对。'),failed:true};
 return reply('「'+title+'」已'+label+'。当前状态为'+(fresh.userHold?'单条暂停':leadState(fresh))+'。'+(runs.get(id)?.status==='paused'?'所属课题仍暂停。':'')+(action==='hold'&&status==='running'?'已发出的请求可能仍在结束。':''))
}

function objectWorkbookRows(objects,answer=''){
 const rows=[['一线千寻 · 方案与出处',date(now(),true)],['所选对象','来源 / 课题','类型','说明或研究问题','状态','本次引用版本']];
 const evidenceRows=[];
 for(const v of objects){
  const d=v.data;
  rows.push([v.title,v.origin,d.kind||objectNames[v.type],d.description||d.statement||d.question||d.reason||d.examples?.join('、')||'暂无说明',d.state||d.status||'待核对',v.version]);
  if(d.quote)evidenceRows.push([v.title,'线索原话',d.quote,d.source||v.origin,'',d.at?date(d.at,true):'']);
  for(const e of v.refs){
   if(e.f){
    for(const [kind,list] of [['支持材料',e.f.support],['相反材料',e.f.against]])for(const ref of list||[])
     evidenceRows.push([v.title,kind,ref.quote,ref.title||e.name,ref.url,e.at?date(e.at,true):'',e.id])
   }else evidenceRows.push([v.title,e.kind,e.claim,videos[e.bv]?.title||e.name,e.url,e.at?date(e.at,true):'',e.id,e.time!=null?mm(e.time):''])
  }
 }
 if(answer)rows.push([],['对话答复 · 请核对原文',answer]);
 rows.push([],['关联对象','材料类型','引文','来源','链接','记录时间','资料编号','视频位置'],...evidenceRows);
 if(!evidenceRows.length)rows.push(['暂无关联原话，不能据此推定结论成立。']);
 return rows
}
async function downloadVerifiedBook(rows,title,check){
 const res=await sendLive('workbook',{rows});
 if(!res.file||res.verifiedRows!==rows.length)throw Error('未收到完整的工作簿校验结果，请检查后台版本。');
 if(check)check();
 const content=Uint8Array.from(atob(res.file),c=>c.charCodeAt(0));
 const url=URL.createObjectURL(new Blob([content],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}));
 const a=document.createElement('a');a.download=title.replace(/[\\/:*?"<>|]/g,'_').slice(0,60)+'.xlsx';a.href=url;
 try{a.click()}finally{setTimeout(()=>URL.revokeObjectURL(url),60000)}
 return res.verifiedRows
}
function chatBookAction(v){
 if(!isDesk||!v.hasObjectBook)return '';
 return '<div class="buttons">'+button('object-book',v.localId,'导出所选与答复 · Excel','download','btn')+'<small aria-live="polite"></small></div>'
}
ui['object-book']=async id=>{
 const room=chatRoom,answer=chatHistory(room).find(v=>v.localId===id&&v.hasObjectBook);
 const b=$$('#conversation [data-a="object-book"]').find(k=>k.dataset.id===id);
 const picks=answer&&chatHistory(room).find(v=>v.localId===answer.inReplyTo)?.objectLinks;
 if(!b||b.disabled||!picks?.length)return;
 const status=b.nextElementSibling;
 b.disabled=true;status.textContent='正在核对所选版本…';
 try{
  const items=checkedObjects(picks,room);
  if(items.some(v=>v.type==='lead'||v.type==='roam'||v.data.job||v.data.mapId&&mapByKey(v.data.mapId)?.live)&&!await live('sync'))throw Error('未能同步所选资料，未导出。');
  const check=()=>{
   if(!dlg.open||chatRoom!==room||!b.isConnected)throw Error('对话已切换，未下载。');
   return checkedObjects(picks,room)
  };
  const rows=objectWorkbookRows(check(),answer.text);
  const count=await downloadVerifiedBook(rows,'一线千寻 · '+items[0].title+'等'+items.length+'项',check);
  status.textContent='已回读 '+count+' 行，已请求浏览器下载。'
 }catch(e){status.textContent=e.message}finally{b.disabled=false}
};

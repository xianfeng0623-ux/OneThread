// Keep the user's outline separate from the research evidence and AI versions.
const mapLabel=m=>m.displayTitle?m.name:questionLabel(m.name);
const mapHeading=m=>`<h2 title="${esc(m.name)}"><button type="button" ${act('map-title',m.id)}>${esc(mapLabel(m))}</button></h2>${ib('map-title',m.id,'edit','修改导图标题')}`;
const mapByKey=id=>db.minds.find(m=>m.id===id);
const jobDisplayName=j=>mapByKey(j.id)?.name||j.topic;
const hasPlan=m=>!!(m.live||m.solution);
const visibleBranches=n=>[n,...primaryItems(n).flatMap(visibleBranches)];
function editedPlan(m,tree){
 const {root,index}=tree;
 // Numeric group ids may be recycled after an AI revision. Match by semantic path.
 for(const n of index.values()){
  const parent=index.get(n.parent);
  n.anchor=n.category?JSON.stringify([parent?.category||'',n.category]):n.id
 }
 const changes=m.mapChanges||[];
 if(!changes.length)return tree;
 const anchors=new Map([...index.values()].map(n=>[n.anchor,n]));
 for(const x of changes){
  let n=anchors.get(x.anchor);
  if(!n&&x.members?.length){
   const ids=new Set(x.members);
   const choices=[...index.values()].filter(k=>k.category&&!k.custom&&!!k.g===x.top&&k.leaves.filter(v=>ids.has(v.id)).length>Math.max(ids.size,k.leaves.length)/2);
   if(choices.length===1&&!choices[0].override)n=choices[0]
  }
  if(!n&&x.custom){
   n={id:x.anchor,anchor:x.anchor,title:x.title,category:x.title,desc:'',kind:'手工节点',kids:[],leaves:[],parent:'root',custom:true};
   index.set(n.id,n);root.kids.push(n)
  }
  if(!n||n===root||n.override)continue;
  n.override=x;n.anchor=x.anchor;anchors.set(x.anchor,n);
  if(x.title)n.title=x.title;
  if(x.desc!==undefined){n.desc=x.desc;n.editedDesc=true}
 }
 for(const n of index.values()){
  const x=n.override;if(!x)continue;
  if(x.parent){
   const dest=anchors.get(x.parent)||root;
   if(dest!==index.get(n.parent)&&!visibleBranches(n).includes(dest)){
    const prev=index.get(n.parent);prev.kids=prev.kids.filter(k=>k!==n);
    dest.kids.push(n);n.parent=dest.id
   }
  }
 }
 for(const n of index.values())if(n.override?.hidden){
  const parent=index.get(n.parent);parent.kids=parent.kids.filter(k=>k!==n)
 }
 // Moved branches retain their own source links. Recount the visible hierarchy.
 function recount(n){
  const all=new Set(n.kids.filter(k=>k.source).map(k=>k.source));
  for(const key of n.summary?.members||[]){
   const card=index.get('card_'+key);
   if(card?.source&&!m.buckets?.[key])all.add(card.source)
  }
  for(const child of primaryItems(n))for(const leaf of recount(child))all.add(leaf);
  if(n!==root&&!n.source)n.leaves=[...all];
  return n.leaves
 }
 recount(root);
 return tree
}
function editableOutline(m){
 if(hasPlan(m)){
  const {root}=planIndex(m);
  return visibleBranches(root)
 }
 const list=m.nodes.map(n=>({...n,anchor:n.id,kids:[],personal:true}));
 const nodes=new Map(list.map(n=>[n.id,n]));
 for(const n of list.slice(1))nodes.get(n.parent)?.kids.push(n);
 return list
}
function changeStamp(m){return [m.edit||0,m.solution?.version||'',m.name].join('|')}
function mapRevision(m,n){
 return {map:m.id,topic:runs.get(m.id)?.topic,goalId:m.goalId||'',stamp:changeStamp(m),node:n.anchor,before:n.id==='root'?m.name:n.title}
}
function patchBranch(m,n,fields){
 m.mapChanges??=[];
 let x=m.mapChanges.find(x=>x.anchor===n.anchor);
 if(!x){
  x={anchor:n.anchor,label:n.title,top:!!n.g,members:n.leaves?.slice(0,100).map(v=>v.id)};
  m.mapChanges.push(x)
 }
 Object.assign(x,fields)
}
function commitBranch(op){
 const m=mapByKey(op.map);
 if(!m||changeStamp(m)!==op.stamp)throw Error('导图已变化，请重新选择节点。');
 const list=editableOutline(m),n=list.find(n=>n.anchor===op.node),parent=list.find(k=>k.anchor===op.parent);
 if(!n||(n.id==='root'?m.name:n.title)!==op.before)throw Error('找不到原节点，请重新选择。');
 const adding=op.action==='add',root=n.id==='root'&&!adding,removing=op.action==='remove';
 const title=op.title?.trim(),planned=hasPlan(m);
 if(!['add','edit','remove'].includes(op.action)||root&&removing)throw Error('无法执行这个操作。');
 if(!removing&&(!title||title.length>180||(op.desc?.length||0)>5000))throw Error('请检查标题和说明，标题最多 180 字。');
 if(op.parent&&(!parent||root||!adding&&visibleBranches(n).includes(parent)))throw Error('上级节点不可用，请重新选择。');
 if(!planned&&adding&&m.nodes.length>=500)throw Error('本地导图卡片太多，请先整理。');
 const dest=adding?n:parent||list.find(k=>k.id===n.parent);
 const oldUndo=undoMaps.get(m.id);
 mapSnapshot(m);
 const note=(removing?'移除节点':adding?'添加节点':root?'修改导图标题':'编辑节点')+' · '+(removing?n.title:title);
 if(root){
  m.name=title;m.displayTitle=true;m.nodes[0].title=title;m.nodes[0].manual=true
 }else if(planned){
  if(adding)(m.mapChanges??=[]).push({custom:true,anchor:'own_'+uid(),parent:n.anchor,title,desc:op.desc||''});
  else if(removing)patchBranch(m,n,{hidden:true});
  else{
   const fields={title};
   if(op.desc!==undefined&&op.desc!==n.desc)fields.desc=op.desc;
   if(parent&&parent.id!==n.parent)fields.parent=parent.anchor;
   patchBranch(m,n,fields)
  }
 }else if(adding){
  m.nodes.push({id:uid(),parent:n.id,title,desc:op.desc||'',origin:'我',manual:true,proof:[]});
  nodeBy(m,n.id).fold=false
 }else if(removing){
  const ids=underNode(m,n);
  m.nodes=m.nodes.filter(k=>!ids.has(k.id));(m.removed??=[]).push(...ids);m.ignored.push(n.title)
 }else{
  Object.assign(nodeBy(m,n.id),{title,desc:op.desc??n.desc,manual:true,...(parent?{parent:parent.id}:{})});
  if(parent)nodeBy(m,parent.id).fold=false
 }
 delete m.overview;
 if(!planned)m.camera=null;
 m.edit=(m.edit||0)+1;m.at=now();m.journal.unshift({at:m.at,note});m.journal.length=Math.min(100,m.journal.length);
 save();
 if(memory){
  const prior=JSON.parse(undoMaps.get(m.id));
  for(const k of Object.keys(m))if(!(k in prior))delete m[k];
  Object.assign(m,prior);
  if(oldUndo)undoMaps.set(m.id,oldUndo);else undoMaps.delete(m.id);
  throw Error('本机存储空间不足，改动没有保存。请先导出备份。')
 }
 if(planned&&!removing){
  const v=viewFor(m);for(let k=dest;k;k=list.find(x=>x.id===k.parent))v.expanded.add(k.id)
 }
 if(page==='mind'&&(!activeMind()||m===activeMind()))mindPage();
 return note
}
function branchEditor(m,id,add=false){
 if(!m)return toast('找不到这张导图');
 const list=editableOutline(m),n=list.find(k=>k.id===id);
 if(!n)return toast('节点已变化，请重新选择');
 const root=id==='root'&&!add,skip=new Set(visibleBranches(n));
 const ops=root?button('plan-child','root','添加路线','add','text'):button('plan-child',id,'添加子节点','add','text')+button('branch-remove','','移除节点','trash','text');
 const title=root?m.name:add?'':n.title,desc=n.desc||'';
 const caption=root?'修改导图标题':add?id==='root'?'添加路线':'添加子节点':'编辑节点';
 const path=k=>k.parent&&k.parent!=='root'?short(list.find(v=>v.id===k.parent)?.title||'',20)+' / '+k.title:k.title;
 showBox(caption,`<form id="branch-form">
 ${add?'<small>添加到「'+esc(short(n.title,56))+'」下</small>':''}
 ${input(root?'导图标题':'节点标题','title',title)}
 ${root?goalControls(m):input('说明','desc',add?'':desc,true,false)}
 ${root||add?'':'<label>上级节点<select name="parent">'+list.filter(k=>!skip.has(k)).map(k=>option(k.id,k.id==='root'?'研究问题（一级路线）':path(k),n.parent)).join('')+'</select></label>'}
 <div class="branch-actions">${add?'':ops}<span></span>${button('back','','取消')}<button class="btn primary">保存</button></div></form>`,false,true);
 const f=$('#branch-form');
 f.dataset.revision=JSON.stringify(mapRevision(m,n));f.dataset.add=add?'1':'';
 f.elements.title.focus();f.elements.title.select()
}
async function submitBranch(remove=false,version=''){
 const f=$('#branch-form');if(!f)return;
 const op=JSON.parse(f.dataset.revision),m=mapByKey(op.map);
 if(remove&&!confirm('从导图移除「'+op.before+'」及其子节点？研究原文保留，可撤销。'))return;
 const data=new FormData(f),parent=data.get('parent');
 try{
  if(parent)op.parent=editableOutline(m).find(n=>n.id===parent)?.anchor;
  const edit={...op,action:remove?'remove':f.dataset.add?'add':'edit',title:data.get('title'),desc:data.get('desc')??undefined};
  const sync=version||data.has('syncGoal');
  f.inert=true;
  const note=sync?await changeGoal(edit,version):commitBranch(edit);
  if(!note)return;
  cue(remove?'unlink':f.dataset.add?(op.parent==='root'?'link':'branch'):'pencil');
  if(f.isConnected)closeDialog();toast('已保存 · '+short(note,45))
 }catch(err){const msg=f.querySelector('.goal-error');if(msg)msg.textContent=err.message;else toast(err.message)}
 finally{f.inert=false}
}
document.addEventListener('submit',e=>{if(e.target.id==='branch-form'){e.preventDefault();submitBranch()}});
Object.assign(ui,{
 'map-title':id=>branchEditor(mapByKey(id),'root'),
 'plan-edit':id=>branchEditor(activeMind(),id),
 'plan-child':id=>branchEditor(mapByKey($('#branch-form')?JSON.parse($('#branch-form').dataset.revision).map:mindId),id,true),
 'branch-remove':()=>submitBranch(true),
 'plan-hidden':()=>{
  const m=activeMind();
  showBox('已移除节点','<p>恢复节点时会一起恢复它仍然保留的子节点。</p>'+m.mapChanges.filter(x=>x.hidden).map(x=>row('branch-restore',x.anchor,x.title||x.label,'恢复到导图','history')).join(''))
 },
 'branch-restore':anchor=>{
  const m=activeMind(),x=m?.mapChanges?.find(x=>x.anchor===anchor);
  if(!x?.hidden)return;
  mapSnapshot(m);delete x.hidden;commitEdit(m,'恢复节点 · '+(x.title||x.label))
 }
});

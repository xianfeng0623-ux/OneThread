// A solution is an index over stable card ids. Never overwrite research parents.
const editStates=new Map(),views=new Map();
function viewFor(m){
 let v=views.get(m.id);
 if(!v){
  v={expanded:new Set(),positions:{}};views.set(m.id,v)
 }
 return v
}
function acceptPlan(m,plan){
 if(!plan?.version||!Array.isArray(plan.groups)||m.solution?.version===plan.version)return false;
 if(m.solution)m.solutionVersions=[m.solution,...(m.solutionVersions||[])].slice(0,2);
 m.solution=plan;delete m.rawView;return true
}
function syncPlans(data){
 let changed=false;
 for(const [id,state] of Object.entries(data.mindEdits||{})){
  const m=db.minds.find(v=>v.id===id);if(!m||(state.goalId||'')!==(m.goalId||''))continue;
  const last=editStates.get(id);
  editStates.set(id,{busy:!!state.busy,status:state.status});
  if(state.plan&&receiveRoutes(m,state.plan,state.prior)){changed=true;if(last?.busy&&!state.busy&&page==='mind')cue('sorted')}
  if(last?.busy!==state.busy||last?.status!==state.status)changed=true
 }
 return changed
}
function organizeAction(m){
 const item=editStates.get(m.id);
 return isDesk?button('organize-map','',item?.busy?item.status:'AI 整理','spark','btn order-act'):''
}
function questionLabel(q){return (q||'').split(/[？?。\n]/)[0]||q}
const materialNames={route:'途径依据',condition:'条件与限制',method:'相关技术',lead:'待核实',context:'旁支参考'};
function primaryItems(n){
 return n.kids.filter(k=>k.category||k.personal)
}
function extraItems(focus,index){
 return focus.leaves.map(n=>index.get('card_'+n.id)).filter(n=>n?.extra)
}
function extraPanel(){
 const {focus,index}=currentView(),items=extraItems(focus,index);
 const sections=['lead','context'].map(t=>{
  const pool=items.filter(n=>n.extra===t);
  if(!pool.length)return '';
  return '<h3>'+materialNames[t]+' · '+pool.length+'</h3>'+pool.map(n=>{
   const parent=index.get(n.parent),up=index.get(parent.parent);
   const trail=[up?.g?up.title:'',parent.title].filter(Boolean).join(' › ');
   return row('plan-drill',n.id,n.title,trail+'　'+short(n.desc,70))
  }).join('')
 }).join('');
 showBox('线索与参考','<p>'+esc(short(focus.title,55))+' · 线索保留来路，旁支资料供对照，均不作为解法依据。</p>'+sections,true)
}
// A discovery is a lead. A reviewed finding can still lack independent corroboration.
function routeEvidence(n){
 const leaves=n.leaves.filter(x=>!x.manual);
 const studies=leaves.filter(x=>n.refs?.includes(x.id));
 const refs=[...new Set(studies.flatMap(x=>x.proof||[]))].map(k=>byId[k]).filter(Boolean);
 const leads=leaves.filter(x=>x.route&&!n.refs?.includes(x.id)).length;
 const results=refs.map(x=>x.f).filter(Boolean);
 const kind=results.some(x=>x.pending||x.against?.length)?'有分歧':
  results.some(x=>factDue(x))?'时效待查':
  results.some(x=>x.state==='部分印证')?'部分印证':
  results.some(x=>x.state==='待独立核实')?'待独立核实':
  studies.length?'有材料记录':leads?'仅有线索':'待核对';
 return {kind,refs,leads,count:studies.length}
}
function linksToStudies(story){
 const ids=new Set(Object.keys(story.refs)),links=[];
 for(const m of db.minds){
  if(!m.solution?.routeSchema||!m.nodes.some(x=>x.proof?.some(k=>ids.has(k))))continue;
  const {index,root}=planIndex(m);
  for(const route of primaryItems(root)){
   for(const entry of primaryItems(route)){
    if(!entry.category||!entry.evidence?.refs.some(r=>ids.has(r.id)))continue;
    links.push(row('brief-plan',m.id+'|'+entry.id+'|'+story.key,route.title+' › '+entry.title,questionLabel(m.name),'branch'))
   }
  }
 }
 return links.length?'<section class="study-links"><h3>这条材料用在哪儿</h3>'+links.join('')+'</section>':''
}
function articlesFor(entry){
 if(!entry.evidence?.refs.length)return '';
 const ids=new Set(entry.evidence.refs.map(r=>r.id)),seen=new Set(),links=[];
 for(const issue of articleView().items)for(const parent of issue.stories){
  for(const story of [parent,...reportsFor(parent)]){
   if(seen.has(story.key)||!Object.keys(story.refs).some(k=>ids.has(k)))continue;
   seen.add(story.key);
   links.push(row('related-article',story.key,story.title,(story.parent?'补充调查':'调查简报')+' · '+sourceDay(story),'book'))
  }
 }
 return links.length?'<h3>引用同一材料的简报</h3>'+links.join(''):''
}
ui['brief-plan']=key=>{
 const [id,entry,story]=key.split('|'),m=db.minds.find(x=>x.id===id);
 if(!m)return toast('这张图已更新');
 const node=planIndex(m).index.get(entry);
 if(!node?.leaves.length)return toast('这条做法已调整');
 const v=viewFor(m);
 v.reading={top:dlg.scrollTop,open:$$('#dialog .paragraph-proof[open]').map(p=>p.dataset.pos),
  marked:$$('#dialog figure.quoted').map(q=>[q.parentElement.dataset.pos,q.dataset.ref])};
 v.expanded.add(node.parent);v.article=story;v.spot=entry;
 ui['open-map'](id);
 const card=$('#board [data-card="'+entry+'"]');
 if(card){card.focus({preventScroll:true});if(matchMedia('(max-width:670px)').matches)card.scrollIntoView({block:'center'})}
};
ui['brief-return']=key=>{
 const found=articleByKey(key),m=activeMind();
 if(!found)return toast('简报材料已更新');
 const reading=m&&viewFor(m).reading;
 if(m){const v=viewFor(m);delete v.article;delete v.spot;delete v.reading}
 archive=false;issueTab='report';viewIssue=found.issue.id;
 navigate('day');readBrief(key,false);
 if(reading){
  for(const block of $$('#dialog .paragraph-proof'))block.open=reading.open.includes(block.dataset.pos);
  for(const q of $$('#dialog figure[data-ref]'))if(reading.marked.some(([pos,ref])=>pos===q.parentElement.dataset.pos&&ref===q.dataset.ref))q.classList.add('quoted');
  dlg.scrollTop=reading.top
 }
};
function planIndex(m){
 const a=m.solution||{groups:[]},groups=new Map(),index=new Map(),ordered=[];
 const make=(id,title,parent,kind,desc='',meta={})=>{
  const n={id,title,parent,kind,desc,kids:[],leaves:[],...meta};index.set(id,n);
  if(parent)index.get(parent).kids.push(n);return n
 };
 const root=make('root',mapLabel(m),'','研究问题','');
 const paths=a.paths||{},members=new Map(m.nodes.map(n=>[n.id,n]));
 for(const g of withLocks(m,a.groups)){
  if(!Number.isInteger(g.id)||g.id<1||groups.has(g.id))continue;
  const kind=g.candidate?'待核实':g.fit==='alternative'?'部分替代':g.fit==='conditional'?'有前提条件':'可选路线';
  const top=make('g'+g.id,g.name,'root',kind,g.scope,{g,summary:g,category:g.name});
  groups.set(g.id,top);
  for(const [i,name] of Object.entries(g.sections||{}))if(/^\d+$/.test(i))make('g'+g.id+'s'+i,name,top.id,g.details?.[i]?.candidate?'待核实':'具体做法','',{summary:g.details?.[i],category:name})
 }
 for(const n of m.nodes.slice(1)){
  const path=paths[n.id]||[],manual=m.buckets?.[n.id];
  const pinned=Array.isArray(manual)&&[...groups.values()].find(g=>g.category===manual[0]);
  let parent=pinned&&(pinned.kids.find(n=>n.title===manual[1])||pinned);
  if(!parent||!parent.id.startsWith('g'))parent=index.get('g'+path[0]+'s'+path[1])||groups.get(path[0]);
  const type=a.types?.[n.id]||(n.route?'lead':paths[n.id]&&!path[0]?'lead':'');
  const extra=!pinned&&(type==='context'||type==='lead')?type:(!parent&&!n.manual?'lead':'');
  const personal=n.manual&&!parent&&!path.length&&!n.route&&n.origin==='我';
  if(personal)parent=index.get('card_'+n.parent)?.personal?index.get('card_'+n.parent):root;
  if(!parent){
   const key=type==='context'?'context':paths[n.id]?'uncertain':'later';
   const label=key==='context'?'旁支参考':key==='uncertain'?'待核实线索':'新增与手工卡片';
   parent=index.get(key)||make(key,label,'root','待归类',paths[n.id]?'保留原始来路':'尚未加入这版整理')
  }
  const copy=!n.manual&&!pinned&&a.copy?.[n.id];
  const item=make('card_'+n.id,copy?.headline||n.title,parent.id,materialNames[type]||(n.proof?.length?'研究记录':'原始卡片'),copy?.answer||n.desc,{source:n,extra,personal,primary:!extra,copy});
  ordered.push(item);
  for(let k=parent;k;k=index.get(k.parent)){k.leaves.push(n);if(!extra)k.primary=true}
 }
 // One archive location per card. Comparisons can also support other approaches.
 for(const n of index.values()){
  if(!n.category||n.g)continue;
  for(const key of n.summary?.members||[]){
   if(m.buckets?.[key]||!members.has(key))continue;
   for(let p=n;p;p=index.get(p.parent))if(!p.leaves.some(x=>x.id===key))p.leaves.push(members.get(key))
  }
 }
 for(const g of index.values()){
  g.kids=g.kids.filter(v=>v.source||v.leaves.length);
  g.kids.sort((a,b)=>Number(!!a.source)-Number(!!b.source)||Number(!!a.source?.route)-Number(!!b.source?.route));
  const ids=new Set(g.leaves.map(n=>n.id));
  const refs=g.summary?.refs||[];
  if(g.summary?.answer&&(refs.length||g.summary.candidate)&&refs.every(id=>ids.has(id)&&!members.get(id)?.manual)){
   g.desc=g.summary.answer;g.refs=refs;
   if(g.summary.headline&&!g.category)g.title=g.summary.headline
  }
  if(g.category&&!g.g&&g.summary){
   g.evidence=routeEvidence(g);
   g.kind=g.evidence.kind
  }
  if(g.category&&m.routeLabels?.[g.id]?.original===g.category)g.title=m.routeLabels[g.id].name;
  if(g===root)g.desc=primaryItems(g).length?'点击路线，展开具体做法':'正在等待可归类的材料';
  if(!g.source&&!g.desc)g.desc=primaryItems(g).slice(0,3).map(n=>n.title).join(' · ')||'只有线索，尚缺直接依据';
 }
 return editedPlan(m,{root,index,ordered})
}
function currentView(){
 const m=activeMind();if(!m)return null;
 const v=viewFor(m),tree=planIndex(m);
 return {m,v,focus:tree.root,...tree}
}
function openPlanCard(key){
 const {m,v,index}=currentView(),n=index.get(key);if(!n)return;
 if(key==='root'||!primaryItems(n).length)return explainPlanCard(key);
 cue(v.expanded.has(key)?'fold':'unfold');
 if(v.expanded.has(key))v.expanded.delete(key);else v.expanded.add(key);
 mindPage()
}
function explainPlanCard(key){
 cue('unfold');
 const {m,index}=currentView(),n=index.get(key);if(!n)return;
 const source=n.source;
 const origin=source&&nodeBy(m,source.parent);
 const title=n.kind;
 if(source)selected=source.id;else selected='root';
 const tools=source?(source.origin==='我'?button('node-add','','添加子项','add'):'')+button('node-edit','','编辑','edit')+button('node-merge','','合并','link')+button('node-remove','','删除','trash')+button('plan-move',source.id,'调整归类','layers')+(isDesk?button('map-run','','沿此追查','spark'):''):(n.category||key==='root'?button('plan-edit',key,key==='root'?'改标题':'编辑节点','edit')+button('plan-child',key,key==='root'?'添加路线':'添加子节点','add'):'');
 const old=m.solutionVersions?.[0],prior=old&&old.routeSchema===1&&old.questionId===m.solution?.questionId&&n.category&&!n.g&&old.groups.find(g=>'g'+g.id===n.parent)?.details?.[key.split('s')[1]];
 const compare=prior?.answer&&prior.answer!==n.desc&&n.summary?.answer===n.desc?'<details class="raw-quote"><summary>对照上一版说明</summary><p>'+esc(prior.answer)+'</p></details>':'';
 const shared=(n.summary?.members||[]).map(k=>index.get('card_'+k)).filter(k=>k&&!m.buckets?.[k.source.id]&&!n.kids.includes(k));
 const items=[...new Set([...n.kids,...shared].filter(k=>k.category||k.source))];
 const entries=(title,records)=>records.length?'<h3>'+title+' · '+records.length+'</h3>'+proofTotals(records)+records.map(k=>row('plan-detail',k.id,k.title,k.source?k.kind:k.leaves.length+' 张材料')).join(''):'';
 const list=entries('分支',items.filter(k=>k.category))+entries('判断依据',items.filter(k=>k.source&&n.refs?.includes(k.source.id)&&!k.extra))+entries('相关材料与待查线索',items.filter(k=>k.source&&(!n.refs?.includes(k.source.id)||k.extra)));
 const support=source?(source.proof||[]).map(id=>byId[id]).filter(Boolean).map(e=>row('evidence',e.id,e.name,e.claim,'book')).join(''):'';
 const history=source?.route&&runs.has(m.id)?button('route-info',m.id+'|'+source.route,'发现来路','route'):'';
 const coverage=n.evidence;
 const note=coverage?[coverage.count?coverage.count+' 条研究记录':'',coverage.leads?coverage.leads+' 条发现线索':'',coverage.kind==='仅有线索'?'尚无独立依据':''].filter(Boolean).join(' · '):source?origin?'发现于 '+origin.title:'原始记录':n.summary?.candidate?'待核实 · 目前只有线索':n.refs?.length?'材料归纳 · 核实状态以原始材料为准':'目录说明 · '+n.leaves.length+' 张卡片';
 showBox(title,`<header class="casehead map-head"><div><small>${fileNumber(m.id)}　/　${esc(title)}</small><h1>${esc(n.title)}</h1><div class="casefacts">${esc(note)}</div></div></header><p>${esc(n.desc)}</p>
 ${key==='root'?choiceSummary(m,true):manuallyLinked(m,n)}${n.copy?'<details class="raw-quote"><summary>原始记录与核实状态</summary><h3>'+esc(source.title)+'</h3><p>'+esc(source.desc)+'</p></details>':''}
 ${newerEvidence(m,currentView()).index.has(key)?button('change-list',key,'核对后续材料','history','btn primary'):''}${compare}<div class="buttons">${n.g?button('outline-focus',n.id,'只看这支','locate'):''}${objectTools(objectKey('node',m.id,key))+history+tools}</div>${articlesFor(n)}
 ${support?'<h3>引用的材料</h3>'+support:''}${list}`,true,true)
}
function solutionPage(m){
 const {v,root,index}=currentView(),allRoutes=primaryItems(root),state=editStates.get(m.id);
 if(v.only&&!allRoutes.some(x=>x.id===v.only))delete v.only;
 const routes=v.only?allRoutes.filter(x=>x.id===v.only):allRoutes;
 const updates=newerEvidence(m,{root,index});
 const breakdown=choiceSummary(m);
 if(breakdown)root.desc=breakdown;
 const display=[];
 const walk=n=>{display.push(n);if(n===root)routes.forEach(walk);else if(v.expanded.has(n.id))primaryItems(n).forEach(walk)};
 walk(root);
 const expandable=visibleBranches(root).filter(r=>r!==root&&primaryItems(r).length),all=expandable.length&&expandable.every(r=>v.expanded.has(r.id));
 const toolbar=button('plan-menu','','工具','layers','btn plan-menu')+(m.proposal?button('review-moves','','待审整理','history','btn primary'):'')+organizeAction(m)+editorModelButton('mind_design')+button('choose-layout','','布局','','btn')+(m.solution?button('plan-history','','整理记录','history','btn'):'')+(undoMaps.has(m.id)?button('map-undo','','撤销','prev','text'):'')+ib('plan-export','','download','导出导图')+ib('full','','maximize','全屏');
 const notYet=m.nodes.slice(1).filter(n=>!n.manual&&!m.solution?.paths?.[n.id]).length;
 const autoOn=db.autoMind!==false&&db.permissions.semantic==='auto'&&db.permissions.research!=='no';
 const hint=runs.get(m.id)?.goalId&&runs.get(m.id).routes.some(b=>b.stage==='seed')?'新目标已保存 · 旧资料待复核':state?.busy?state.status:notYet&&!autoOn?'自动归类已关闭，可点 AI 整理':notYet?notYet+' 张材料待归类':routes.length?'点击路线展开，点击做法查看依据':'等待发现具体办法';
 screen.innerHTML=`<div class="board-top solution-top"><div>${ib('mind-home','','prev','所有导图')}${caseBoardTitle(m)}</div><div>${toolbar}</div></div>
 <div class="solution-nav"><div>${v.only?button('outline-all','','全部路线','prev','text')+'<b>'+esc(routes[0].title)+'</b>':'<b>'+routes.length+' 条路线</b><span>'+esc(hint)+'</span>'}</div>
 <div>${button('outline','','大纲','list','text')+carryTools(m)+(routes.length?button('compare-map','','条件比较','layers','text'):'')+(updates.entries.length?button('change-list','',updates.unread?'新材料 '+updates.unread:'后续材料','history','text'):'')+button('plan-child','root','添加路线','add','text')+(m.mapChanges?.some(x=>x.hidden)?button('plan-hidden','','已移除','history','text'):'')}${m.solution?.updates?.length?button('plan-updates','','本次更新 '+m.solution.updates.length,'history','text'):''}${expandable.length&&!v.only?button('plan-full','',all?'收起全部':'展开全部',all?'layers':'branch','text'):''}${button('plan-dir','','研究材料 '+root.leaves.length,'list','text')}</div></div>
 <div id="board" class="answer-board"><div id="sheet"></div><div class="boardScale">${ib('plan-z','-','minus','缩小')}${button('plan-fit','','适应画布','','text')}${ib('plan-z','+','add','放大')}</div></div>
 <div class="mind-bottom"><div><b id="mindStatus">${esc(m.status)}</b><small>${esc(state?.status&&!state.busy?state.status:'点铅笔编辑节点 · 拖动卡片调整位置')}</small></div>${v.article?button('brief-return',v.article,'返回简报','prev','btn'):''}<div id="live-controls">${liveControls(m)}</div></div>`;
 const board=$('#board');
 const key=[m.orientation||'auto',v.only||'all',...display.map(n=>n.id)].join('|');
 if(Object.keys(v.positions).length>40)v.positions={};
 function paint(){
  const nodes=display.map(n=>({...n,original:n.id,...m.routeOffsets?.[n.id]}));
  const layout={nodes,orientation:v.only&&(!m.orientation||m.orientation==='auto')&&v.fullLayout?v.fullLayout:m.orientation||'auto'};
  // A shallow tree can use both sides of the question. Keep whole families in one column.
  const split=layout.orientation==='auto'&&routes.length>=4&&routes.length<=6&&
    board.clientWidth>=790&&(board.clientWidth>board.clientHeight*1.27||board.clientHeight<routes.length*145)&&
    display.every(n=>!n.parent||n.parent==='root'||index.get(n.parent)?.parent==='root');
  if(split)layout.orientation='radial';
  else if(layout.orientation==='auto'&&routes.length<=5&&nodes.length-routes.length-1<=5)layout.orientation='right';
  const coords=treeCoordinates(layout),lookup=new Map(coords.map(p=>[p.n.id,p]));
  if(split){
   const families=routes.map(g=>({p:lookup.get(g.id),kids:coords.filter(p=>p.n.parent===g.id)}));
   const weight=f=>Math.max(1,f.kids.length);
   const rows=list=>list.reduce((sum,f)=>sum+weight(f),0);
   const cut=Math.ceil(families.length/2);
   let halves=[families.slice(0,cut),families.slice(cut)];
   // Preserve neighbouring routes when possible. Balance the two heights on expand-all.
   if(all){
    const loss=([a,b])=>Math.abs(rows(a)-rows(b))*10+Math.abs(a.length-b.length);
    for(let mask=1;mask<(1<<families.length)-1;mask+=2){
     const parts=[[],[]];
     families.forEach((f,i)=>parts[(mask&(1<<i))?0:1].push(f));
     if(loss(parts)<loss(halves))halves=parts
    }
   }
   const compact=nodes.length>routes.length+1;
   for(const [side,list] of halves.entries()){
    const d=side?1:-1,dy=compact?120:list.length===2?200:165;
    let y=-(rows(list)-1)*dy/2;
    list.forEach((f,i)=>{
     const {p,kids}=f;
     p.x=d*(compact?297:list.length===3&&i===1?362:320)+(p.n.rx||0);
     p.y=y+(weight(f)-1)*dy/2+(p.n.ry||0);
     kids.forEach((k,j)=>{k.x=d*570+(k.n.rx||0);k.y=y+j*dy+(k.n.ry||0)});
     y+=weight(f)*dy
    })
   }
  }
  if(!v.only)v.fullLayout=layout.shown;
  // A sibling that stays closed should not cost a full row in the next column.
  if(layout.shown==='right'&&coords.every(p=>p.depth<=2)){
   const items=coords.filter(p=>p.depth===2),rows=Math.max(routes.length,items.length),gap=124;
   const chosen=routes.filter(r=>items.some(p=>p.n.parent===r.id));
   const unit=routes.length>1?(rows-1)*gap/(routes.length-1):0;
   routes.forEach((r,i)=>{const p=lookup.get(r.id);p.y=(routes.length===1?(rows-1)*gap/2:i*unit)+(p.n.dy||0)});
   const rootPoint=lookup.get('root');rootPoint.y=(rows-1)*gap/2+(rootPoint.n.dy||0);
   let cursor=0;
   for(const g of chosen){
    const group=items.filter(p=>p.n.parent===g.id);
    const anchor=lookup.get(g.id);
    const ideal=(anchor.y-(anchor.n.dy||0))/gap-(group.length-1)/2;
    const start=clamp(ideal,cursor,rows-items.length+items.indexOf(group[0]));
    group.forEach((p,i)=>p.y=(start+i)*gap+(p.n.dy||0));
    cursor=start+group.length
   }
  }
  m.shown=layout.shown;
  coords.sort((a,b)=>display.indexOf(index.get(a.n.id))-display.indexOf(index.get(b.n.id)));
  let lines='',cards='';
  const serial=new Map(allRoutes.map((n,i)=>[n.id,i]));
  const order=routes.map(r=>serial.get(r.id));
  for(const point of coords){
   const {n,x,y,branch}=point,p=lookup.get(n.parent),num=order[branch]??branch;
   if(p)lines+=cluePath(p,{...point,branch:num},layout.shown==='radial');
   const kids=primaryItems(n),expand=p&&kids.length,open=v.expanded.has(n.id);
   const coverage=n.evidence;
   const count=!p?'':expand?(open?'收起 −':kids.length+' 项 ＋'):coverage?.count?coverage.count+' 条记录 ›':coverage?.leads?coverage.leads+' 条线索 ›':n.custom?'查看 ›':(n.leaves.length||1)+' 张材料 ›';
   const more=updates.index.get(n.original)?.filter(x=>x.fresh).length||0;
   const sub=n.editedDesc||(!p&&breakdown)?n.desc:kids.length?kids.map(k=>k.title).join(' · '):n.desc;
   const previewText=!p&&breakdown?breakdown:n.g?'证据 · '+routeEvidence({...n,refs:uniq(n.leaves.filter(x=>!x.route&&x.proof?.length).map(n=>n.id))}).kind+'　'+sub:kids.length?short(kids[0].title,17)+(kids.length>1?' 等 '+kids.length+' 项':''):sub;
   
   cards+=`<div class="thought plan-card ${v.spot===n.id?'from-brief ':''}${p?p.n.id==='root'?'route-card':'route-item':'origin'}" data-card="${esc(n.original)}" ${expand?'aria-expanded="'+open+'"':''} style="left:${x}px;top:${y}px;${cluePalette(num,!p)}" title="${esc(n.title+' · '+n.desc)}">
   ${casePin(point,num)}<div><span>${!p&&breakdown?esc(breakdown.replace('材料支持','支持').replace('待核实','待查').replace('先放下','排除')):more?'<button type="button" class="change-dot" '+act('change-list',n.original)+' title="查看与此路线有关的后续材料">新材料 '+more+'</button>':esc(n.kind)}</span><span>${count}</span></div><b>${esc(n.title)}</b><small>${esc(previewText||'查看内容')}</small>
   <button type="button" class="plan-surface" ${act('plan-focus',n.original)} aria-label="${esc(n.title)}" ${expand?'aria-expanded="'+open+'"':''}></button>${ib('plan-edit',n.original,'edit',p?'编辑节点 · '+n.title:'编辑导图标题','plan-pencil')}</div>`
  }
  $('#sheet').innerHTML=caseLines(lookup.get('root'),lines)+cards;
  caseTrace(board,coords);
  const sig=[board.clientWidth,board.clientHeight,nodes.length,split].join('/');
  if(v.positions[key]?.sig!==sig){fitBoard(layout,coords,true);
   // Fit both columns before drawing. No artificial minimum scale that clips outer cards.
   const camera=layout.camera;
   // Only the expanded side needs a column for its leaves. Use the spare space for bigger type.
   if(split&&nodes.length>routes.length+1){
    const xs=coords.map(p=>p.x),ys=coords.map(p=>p.y);
    const left=Math.min(...xs),top=Math.min(...ys),w=Math.max(...xs)-left+212,h=Math.max(...ys)-top+98;
    const z=clamp(Math.min((board.clientWidth-66)/w,(board.clientHeight-74)/h),.02,1.1);
    Object.assign(camera,{z,x:(board.clientWidth-w*z)/2-left*z,y:(board.clientHeight-h*z)/2-top*z})
   }
   if(split&&nodes.length>routes.length+1)clearZoomControl(board,coords,camera);
   v.positions[key]={...layout.camera,sig}}
  const camera=v.positions[key];v.currentCamera=camera;outlineSelect(v,camera,board,coords);
  const draw=()=>{caseFace(board,camera.z);$('#sheet').style.transform='translate('+camera.x+'px,'+camera.y+'px) scale('+camera.z+')';$('.boardScale .text').textContent=Math.round(camera.z*100)+'% · 适应'};
  draw();v.zoom=(factor,x=board.clientWidth/2,y=board.clientHeight/2)=>{
   if(!factor){delete v.positions[key];paint();return}
   const z=clamp(camera.z*factor,.02,2.5);scaleCue(camera.z,z);camera.x=x-(x-camera.x)*z/camera.z;camera.y=y-(y-camera.y)*z/camera.z;camera.z=z;draw()
  };
  const stacked=()=>matchMedia('(max-width:670px)').matches;
  board.onwheel=e=>{if(stacked())return;e.preventDefault();const r=board.getBoundingClientRect();v.zoom(Math.exp(-.002*e.deltaY),e.clientX-r.left,e.clientY-r.top)};
  let drag;
  board.onpointerdown=e=>{
   if(stacked()||e.target.closest('.boardScale,.plan-pencil,.change-dot')||e.button!==0)return;
   const el=e.target.closest('[data-card]'),id=el?.dataset.card,[ox,oy]=offsetKeys(layout);
   drag={x:e.clientX,y:e.clientY,sx:camera.x,sy:camera.y,el,id,ox,oy,prior:m.routeOffsets?.[id]||{}}
  };
  board.onpointermove=e=>{
   if(!drag)return;
   const x=e.clientX-drag.x,y=e.clientY-drag.y;if(Math.hypot(x,y)<5&&!drag.moved)return;
   if(!drag.moved){board.setPointerCapture(e.pointerId);if(drag.id){
     mapSnapshot(m);
     const el=lookup.get(drag.id);
     drag.base={x:el.x,y:el.y};
     drag.edges=coords.filter(a=>a.n.parent&&(a.n.id===drag.id||a.n.parent===drag.id));
     drag.wires=new Map([...board.querySelectorAll('[data-to]')].map(w=>[w.dataset.to,w]))
    }
    drag.moved=true}
   if(drag.id){drag.delta={[drag.ox]:(drag.prior[drag.ox]||0)+x/camera.z,[drag.oy]:(drag.prior[drag.oy]||0)+y/camera.z};drag.el.style.transform='translate('+x/camera.z+'px,'+y/camera.z+'px)';
    const target=lookup.get(drag.id);
    target.x=drag.base.x+x/camera.z;target.y=drag.base.y+y/camera.z;
    if(drag.id==='root')board.querySelector('.case-lines>g').setAttribute('transform','translate('+(target.x+106)+' '+(target.y+49)+')');
    for(const point of drag.edges)moveWire(drag.wires.get(point.n.id),lookup.get(point.n.parent),point,layout.shown==='radial')
   }
   else{camera.x=drag.sx+x;camera.y=drag.sy+y;draw()}
  };
  board.onpointerup=board.onpointercancel=()=>{
   if(drag?.delta){cue('snap');(m.routeOffsets??={})[drag.id]={...drag.prior,...drag.delta};save();paint()}
   drag=null
  }
 }
 paint();
 let width=board.clientWidth,height=board.clientHeight;
 watch=new ResizeObserver(()=>{
  if(!board.isConnected||width===board.clientWidth&&height===board.clientHeight)return;
  width=board.clientWidth;height=board.clientHeight;paint()
 });watch.observe(board)
}
function changeList(m){
 const {index}=planIndex(m),updates=m.solution?.updates||[];
 const labels={route:'新路线',item:'新做法',evidence:'补到材料',updated:'有更新',corrected:'依据有变，已复核'};
 return updates.map(change=>{
  const id='g'+change.group+(change.section?'s'+change.section:'');
  const item=index.get(id);if(!item?.leaves.length)return '';
  const route=change.section?index.get('g'+change.group):null;
  return row('plan-detail',id,labels[change.kind]+' · '+item.title,(route?route.title+'　':'')+short(item.desc,84))
 }).join('')
}
ui['plan-updates']=()=>{
 const m=activeMind();
 showBox('这次更新了什么',changeList(m)||'<p>本次没有新增路线或做法。</p>',true)
};
function solutionHistory(){
 const m=activeMind(),a=m.solution,st=editStates.get(m.id);
 showBox('整理记录',`<p>${esc(st?.status||'已整理')} · ${date(a.at,true)} · 已处理 ${a.count} 张</p>
 <p>${a.routeSchema?'本次处理 '+a.added+' 张材料。'+(a.rechecked?'另复核 '+a.rechecked+' 张旧材料。':'')+'相同的做法沿用原来的分支，新办法才增加路线。':'此前整理的版本。'}可以恢复前两次的内容。</p>
 ${m.proposal?button('review-moves','','核对待审整理','history','btn primary'):''}${a.updates?.length?'<h3>这次更新了什么</h3>'+changeList(m):''}
 <h3>当前目录</h3>${primaryItems(planIndex(m).root).map(n=>row('plan-drill',n.id,n.title,n.leaves.length+' 张 · '+short(n.desc,65))).join('')}
 <h3>前两个整理版本</h3>${(m.solutionVersions||[]).map((v,i)=>row('plan-restore',i,date(v.at,true)+' · '+v.count+' 张',v.groups.map(g=>g.name).join(' · '),'history')).join('')||'<p>再次整理后可在这里回看。</p>'}`,true)
}
function requestPlan(){
 const m=activeMind(),state=editStates.get(m.id);if(!m)return;
 if(state?.busy)return toast(state.status);
 if(!isDesk||db.permissions.semantic==='no')return toast('在独立窗口的「AI 与权限」中允许语义分类后可整理');
 const liveJob=runs.has(m.id),n=m.nodes.length-1;
 if(!n)return toast('等待导图出现可整理的材料');
 const estimate=Math.ceil(n/72)+Number(!m.solution?.routeSchema&&n>=24&&n<=72);
 showBox('整理问题导图',`<form id="organize-form"><p>新材料优先补到已有路线。只有出现不同的办法，才会增加一级分支。填写归类偏好会重新核对全部材料。</p>
 <label>归类偏好（可选）<textarea name="preference" maxlength="240" placeholder="例如，按获取途径分组，技术和使用限制放在各自的途径下"></textarea></label>
 <p>${liveJob?'仅发送这项研究中的公开材料和问题，不发送私人笔记或核心追求。':'会把这张本机导图的问题、卡片标题和说明（包括手工编辑）发送到配置的模型服务。'}填写的归类偏好也会发送。</p>
 <small>本轮最多约 ${estimate} 次模型调用，已有目录且材料未变时跳过，使用指定课题的探索额度。剩余 ${Math.max(0,db.quota-countUsed())} 次。</small>
 ${state?.status?'<p>'+esc(state.status)+'</p>':''}<div class="buttons">${button('close','','取消')}<button class="btn primary">开始整理</button></div></form>`)
}
document.addEventListener('submit',async e=>{
 if(e.target.id!=='organize-form')return;
 e.preventDefault();
 const m=activeMind(),preference=e.target.elements.preference.value.trim();if(!m)return;
 closeDialog();
 if(runs.has(m.id)){
  const result=await live('mind-organize',{id:m.id,preference});if(result)toast('已开始整理，完成后更新这张图');return
 }
 const edit=m.edit||0,version=m.nodes.map(n=>n.id).join('/');
 editStates.set(m.id,{busy:true,status:'正在整理'});mindPage();
 try{
  const cards=m.nodes.slice(1).map(n=>({key:n.id,name:n.title,via:nodeBy(m,n.parent)?.title||'',text:n.desc||'',record:!!n.proof?.length}));
  const response=await fetch('/mind-sort',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},body:JSON.stringify({question:m.name,room:m.id,cards,preference}),signal:AbortSignal.timeout(480000)});
  const data=await response.json();if(!data.plan)throw Error(data.error||'整理未完成');
  if(!db.minds.includes(m)||(m.edit||0)!==edit||version!==m.nodes.map(n=>n.id).join('/'))throw Error('卡片已变化，保留原图');
  receiveRoutes(m,data.plan);save();cue('sorted');toast(m.proposal?'整理完成，请核对归属调整':'已按路线归类')
 }catch(err){toast(err.message)}finally{
  editStates.delete(m.id);if(page==='mind'&&activeMind()===m)mindPage()
 }
});
Object.assign(ui,{
 'organize-map':requestPlan,
 'plan-focus':id=>openPlanCard(id),
 'plan-detail':id=>explainPlanCard(id),
 'plan-drill':id=>{closeDialog();openPlanCard(id)},
 'plan-rename':id=>ui['plan-edit'](id),
 'plan-history':solutionHistory,
 'plan-restore':async id=>{
  const m=activeMind(),old=m.solutionVersions?.[Number(id)];if(!old)return;
  if(runs.has(m.id)){
   if(m.solution?.version===old.version)return;
   if(!confirm('恢复这版路线和做法？当前版本仍会保存在整理记录里，已采集的材料不会删除。'))return;
   m.requestedRestore=old.version;
   const result=await live('mind-restore',{id:m.id,version:old.version,expected:m.serverVersion||m.solution.version});
   delete m.requestedRestore;
   if(!result||m.solution?.version!==old.version)return;
   views.delete(m.id);closeDialog();if(activeMind()===m)mindPage();toast('已恢复所选版本');return
  }
  m.solutionVersions.splice(Number(id),1);acceptPlan(m,old);closeDialog();save();mindPage()
 },
 'plan-back':()=>{const v=viewFor(activeMind());v.expanded.clear();mindPage()},
 'plan-z':id=>viewFor(activeMind()).zoom(id==='-'?.8:1.25),
 'plan-fit':()=>viewFor(activeMind()).zoom(0),
 'plan-full':()=>{
  const {v,root}=currentView(),groups=visibleBranches(root).filter(r=>r!==root&&primaryItems(r).length);
  const collapse=groups.every(r=>v.expanded.has(r.id));
  cue(collapse?'fold':'spread');
  if(collapse)v.expanded.clear();else groups.forEach(r=>v.expanded.add(r.id))
  mindPage()
 },
 'plan-extra':extraPanel,
 'plan-dir':()=>{const {index}=currentView();showBox('研究材料',planCounts()+'<input type="search" id="plan-search" placeholder="搜索路线、具体做法或原始材料"><div id="solution-list"></div>',true);
  const input=$('#plan-search');(input.oninput=()=>{$('#solution-list').innerHTML=[...index.values()].filter(n=>n.id!=='root'&&(n.leaves.length||n.source||n.custom)&&match(n.title+' '+n.desc+' '+(n.source?.title||n.category||''),input.value)).map(n=>row('plan-detail',n.id,n.title,index.get(n.parent)?.title)).join('')||'<p>没有匹配内容</p>'})();input.focus()},
 'plan-move':id=>{
  const {root}=currentView();
  showBox('调整归类','<p>只调整这张图中的归属。手动指定的归属在下次整理时按名称保留。</p>'+row('plan-put',JSON.stringify([id,'']),'恢复 AI 分类','')+root.kids.filter(n=>n.g).map(g=>row('plan-put',JSON.stringify([id,g.id]),g.title,'放在此方向下')+g.kids.filter(n=>!n.source).map(n=>row('plan-put',JSON.stringify([id,n.id]),'　'+n.title,g.title)).join('')).join(''),true,true)
 },
 'plan-put':raw=>{const [id,k]=JSON.parse(raw),{m,v,index}=currentView();mapSnapshot(m);m.buckets??={};if(k){const t=index.get(k);m.buckets[id]=[t.g?t.category:index.get(t.parent).category,t.g?'':t.category]}else delete m.buckets[id];if(k)v.expanded.add(index.get(k).g?k:index.get(k).parent);closeDialog();save();mindPage();toast('已更新归类')},
 'plan-export':()=>{
  const {m,root,index}=currentView();
  const walk=(n,i)=>[' '.repeat(i*2)+'- '+(n.source?'【'+n.kind+'】':n.g?.candidate?'【待查方向】':'')+n.title+'　'+n.desc,...(n.source?.proof||[]).map(k=>byId[k]).filter(Boolean).map(e=>' '.repeat(i*2+2)+'- ['+e.name+']('+e.url+') '+e.claim),...primaryItems(n).flatMap(k=>walk(k,i+1))];
  download('一线千寻导图-'+m.id+'.md',['# '+m.name,'','材料归纳，核实状态以原始材料为准。','',...primaryItems(root).flatMap(k=>walk(k,0)),'','## 研究材料',...root.leaves.map(k=>index.get('card_'+k.id)).filter(Boolean).flatMap(n=>walk(n,0))].join('\n'))
 }
});

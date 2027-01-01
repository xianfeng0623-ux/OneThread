const topicRules=[
 ['机器人与控制',/仿生机械臂|机械臂|机器人/],
 ['家用设备',/去污能力|洗地/],
 ['结构力学',/中立轴|受力|形变/],
 ['对话与上下文',/对话|上下文|context|记忆|提示词|prompt/i],
 ['检索与知识图谱',/检索|召回|向量|实体|图谱|社区发现|neo4j|embedding|rag\b|数据库|索引|原文修改|同步删除/i],
 ['智能体与工具',/工具调用|调用.*工具|agent|智能体|大模型|mcp\b/i],
 ['生成与创作',/克隆|图像|视频|绘画|剪辑|PhotoCraft|MiniMax|AI工具|生成|多媒体/i],
 ['视觉识别',/视觉|图像识别|二维码|物体识别|文字识别/],
 ['翻译与字幕',/翻译|字幕|断句|同传/],
 ['音频输入与输出',/音源|输出|扬声器|麦克风|声卡/],
 ['语音模型',/语音|转写|微调|识别模型|声学/],
 ['生殖与发育',/排卵|荷尔蒙|子宫|繁殖|发育|幼崽/],
 ['动物行为',/群居|倒立姿态|捕食|迁徙|觅食|交配/],
 ['生物材料',/角蛋白|骨骼|皮肤|毛发/],
 ['建筑结构',/结构|剪力墙|混凝土|钢筋|建筑/],
 ['天体与距离',/光年|距离|星系|宇宙|天体/],
 ['航天与力学',/力学|火箭|运动定律|推力|引力|轨道/]
];
function districtOf(e){
 const rule=topicRules.find(([,rx])=>rx.test(e.name))||topicRules.find(([,rx])=>rx.test(e.question+' '+e.claim));
 return rule?.[0]||'其他概念'
}

const space={type:'path',who:'both',x:0,y:0,z:1,all:[],links:[],lock:'',last:null};
const colors=['#f3bc70','#ffca63','#ff9351','#ffd58e','#ffa453','#f8db99'];
const clamp=(n,lo,hi)=>Math.min(hi,Math.max(lo,n));
const eq=(a,b)=>a.trim().toLowerCase()===b.trim().toLowerCase();
// A display tree is independent from the flat source tags and from a discovery path.
function cleanTier(t){return String(t||'').trim().replace(/\s+/g,' ').slice(0,34)}
function tierKey(t){return cleanTier(t).toLowerCase().replace(/[\s·、/和与_-]/g,'')}
function knowledgePath(e){
 const m=db.semantic[e.name],tag=cleanTier(m?.domains?.[0]||e.domain);
 const g=cleanTier(m?.group||e.group||districtOf(e));
 const assigned=m?.path||e.f?.path;
 const fromAI=Array.isArray(assigned)?assigned.filter(x=>typeof x==='string'&&x.trim()).map(cleanTier):[];
 const raw=fromAI[0]||tag;
 const text=(raw+' '+g).replace(/\s/g,'');
 const cat=raw.replace(/\s/g,'');
 let root=raw,branch='',sub='';
 if(/金融|财经|经济学|市场营销|财务/.test(cat)){
  root='经济与金融';branch=/金融/.test(cat)?'金融服务':'经济学';sub=raw
 }else if(/法律|法学|司法|法规/.test(cat)){
  root='法律与社会';branch='法律'
 }else if(/人工智能|生成式|大模型|机器学习|深度学习|语言模型|智能体|神经网络|^AI|[\/与]AI/i.test(cat)||
     /云服务|云计算|计算机|软件|技术|开发|接口/.test(cat)&&/人工智能|大模型|模型API|AI编程|智能体|[A-Z]AI|生成式|AI服务|Gemini|语言模型|机器学习|深度学习/i.test(text)){
  root='人工智能';
  if(/编程|Coding|代码助手|IDE插件/i.test(text)){
   branch='AI 编程工具';
   if(/订阅|套餐|权益|积分|额度|定价|计费|用量|开销|成本|价格/.test(text))sub='订阅与计费';
   else if(/插件|集成|兼容|客户端/.test(text))sub='开发环境与集成'
  }else if(/智能体|Agent|上下文|对话|提示词/i.test(text)){
   branch='智能体与交互'
  }else if(/视频生成|生成内容|生成与创作|文生|图像生成/.test(text)){
   branch='内容生成'
  }else if(/知识图谱|知识库|检索|向量|召回/i.test(text)){
   branch='知识与检索'
  }else if(/推理性能|部署|推理\/工程|本地推理|训练|微调|架构|视觉识别|算法/.test(text)){
   branch='模型与算法'
  }else if(/服务|API|接口|推理|路由|缓存|计费|平台|订阅|配额|权益|额度/i.test(text)){
   branch='模型服务';
   if(/计费|订阅|定价|价格|额度|配额|权益|用量|套餐/.test(text))sub='价格与额度';
   else if(/API|接入|平台|接口|路由|限流/i.test(text))sub='接口与接入'
  }else if(/产业|公司/.test(text))branch='产业动态';
  else branch='工具与应用'
 }else if(/计算机|云服务|云计算|软件|操作系统|数据库|编程|网络技术|互联网|开发工具|前端开发/.test(cat)){
  root='计算机科学';branch=/硬件|存储/.test(text)?'硬件与存储':/云服务|云计算/.test(text)?'云计算':'软件开发'
 }else if(/教育|学习方法/.test(cat))root='教育学习';
 else if(/天文|宇宙|天体|星系/.test(cat))root='天文探索';
 else if(/声音|语音|音频|声学/.test(cat))root='声音技术';
 else if(/生命科学|生物学|动物学|植物学/.test(cat))root='生命科学';
 else if(/工程制造|土木工程|机械工程|建筑工程/.test(cat))root='工程制造';
 const chain=fromAI.length>=2?[root,...fromAI.slice(1)]:[root,branch,sub];
 if(g&&g!=='其他概念'&&g!=='研究发现')chain.push(g);
 const seen=new Set([tierKey(e.name)]);
 const path=chain.filter(v=>{const k=tierKey(v);if(!k||seen.has(k))return false;seen.add(k);return true});
 return path.length?path:[root||'待整理']
}
let atlasView={id:'',items:{},history:[],reasons:{}},background=null;
function displayPaths(e){
 const paths=Object.hasOwn(atlasView.items,e.name)&&atlasView.items[e.name];
 if(paths?.length)return paths;
 const primary=knowledgePath(e),other=db.semantic[e.name]?.domains||[];
 return [primary,...other.filter(d=>d!==primary[0]&&d!==other[0]).map(d=>[d,db.semantic[e.name].group].filter(Boolean))]
}
function fieldNames(){return fieldTree().map(t=>t.label)}
const inField=(e,d)=>!d||displayPaths(e).some(p=>p[0]===d);
function fieldTree(demo=false){
 const roots=new Map();
 for(const e of demo?exampleCase:evidence)for(const path of demo?[[e.domain,e.group]]:displayPaths(e)){
  let parent=roots,node;
  for(const label of path){
   const k=tierKey(label);
   if(!parent.has(k))parent.set(k,{label,children:new Map(),notes:new Map(),leaves:new Map(),items:[]});
   const p=parent.get(k);node=p;p.items.push(e);parent=p.children;
   if(!p.notes.has(e.name))p.notes.set(e.name,e)
  }
  if(node&&!node.leaves.has(e.name))node.leaves.set(e.name,e)
 }
 const bias=v=>firstDomains.includes(v.label)?firstDomains.indexOf(v.label):100;
 const ranked=Array.from(roots.values()).sort((a,b)=>bias(a)-bias(b)||b.notes.size-a.notes.size||a.label.localeCompare(b.label,'zh'));
 if(demo)return ranked;
 const order=qxRead('sky-order',[]),positions=new Map(order.map((k,i)=>[k,i]));
 if(roots.size&&page==='world'&&space.type==='area'&&(!isDesk||runs.size||liveConnected)){
  const fresh=ranked.filter(n=>!positions.has(n.label)).map(n=>n.label);
  if(fresh.length)qxWrite('sky-order',order.concat(fresh))
 }
 return ranked.sort((a,b)=>(positions.get(a.label)??Infinity)-(positions.get(b.label)??Infinity))
}
// The chart's sectors, angles, stars and index all come from the same tree.
const stellarInks=['#75e4cc','#ff946b','#92bfff','#fac964','#d1a6ff','#fa8fae','#9fe5ff','#c7e075','#ffae76','#a2aaff','#76dfac','#f3a1e5','#83d7ed','#f2d99a','#a2d7a1','#dc98ff'];
const inkMemory={fields:new Map(),trails:new Map()};
function catalogInks(keys,kind='fields'){
 // Preserve each active origin's colour while new evidence changes the sort order.
 const colors=new Map(),memory=inkMemory[kind];
 const used=new Set();
 for(const key of keys){
  const old=memory.get(key);
  if(old&&!used.has(old)){colors.set(key,old);used.add(old)}
 }
 let next=0;
 for(const key of keys){
  if(colors.has(key))continue;
  while(next<stellarInks.length&&used.has(stellarInks[next]))next++;
  const i=next++;
  const base=stellarInks[i%stellarInks.length];
  const cycle=Math.floor(i/stellarInks.length)%3;
  const ink=cycle?'#'+base.slice(1).match(/../g).map(v=>Math.round(parseInt(v,16)*.8+(cycle===1?51:0)).toString(16).padStart(2,'0')).join(''):base;
  colors.set(key,ink);memory.set(key,ink);used.add(ink)
 }
 return colors
}
function chartPoint(s){
 return (label,x,y,c,level,data={},parent)=>{
  const p={label,x,y,c,level,...data};
  s.all.push(p);if(parent)s.links.push([parent,p]);return p
 }
}
function plotFields(s,point){
 const forest=fieldTree(s.exampleView),count=forest.length,span=Math.min(s.w,s.h);
 const outer=Math.min(span*.478,s.w>930?(s.w-335)*.5:Infinity);
 const fit=Math.min(1,outer/355),radius=outer/fit,hub={x:s.w/2,y:s.h/2,r:radius};
 const tau=2*Math.PI,inks=catalogInks(forest.map(d=>d.label));
 const atlas=s.atlas={hub,roots:[],pairs:[],concepts:new Map(),byKey:new Map(),ink:inks};
 s.home={x:0,y:0,z:fit};s.fieldCount=count;
 const counter=s===space&&$('#sky header small');
 if(counter)counter.textContent=s.exampleView?'虚构示例 · 滚轮放大，点击星点查阅原话':count+' 个领域　 ·　 '+terms.length+' 个概念　 ·　 '+evidence.length+' 份摘录';
 function grow(node,parent,slot,depth,order){
  const name=node.label,root=!parent,leaf=!!node.e,trail=[...(parent?.trail||[]),name];
  const reveal=fit*2**Math.min(6,depth);
  const p=point(name,hub.x,hub.y,inks.get(slot.name),leaf?2:root?0:1,{trail,d:slot.name,slot,depth,order,reveal,
    parent,items:node.items,e:node.e,amount:node.notes?.size||1,kids:[],key:JSON.stringify([leaf?'record':'group',...trail])},parent);
  if(parent)parent.kids.push(p);else{slot.root=p;atlas.roots.push(p)}
  atlas.byKey.set(p.key,p);
  if(leaf){
   if(!atlas.concepts.has(name))atlas.concepts.set(name,[]);
   atlas.concepts.get(name).push(p);
   return
  }
  const children=[...node.children.values()].sort((a,b)=>b.notes.size-a.notes.size||a.label.localeCompare(b.label,'zh'));
  for(const e of [...node.leaves.values()].sort((a,b)=>a.name.localeCompare(b.name,'zh')))children.push({label:e.name,e});
  children.forEach((child,i)=>grow(child,p,slot,depth+1,i))
 }
 forest.forEach((d,index)=>grow(d,null,{name:d.label,index},0,index));
 // Distinct cross-field claims and source co-occurrence have separate provenance.
 const sources=new Map(),pairs=new Map();
 function pair(a,b){
  const i=a.slot.index,j=b.slot.index;
  if(i===j)return;
  const key=Math.min(i,j)+'-'+Math.max(i,j);
  if(!pairs.has(key))pairs.set(key,{a:atlas.roots[Math.min(i,j)],b:atlas.roots[Math.max(i,j)],common:new Set(),sources:new Map(),semantic:[]});
  return pairs.get(key)
 }
 for(const [name,stars] of atlas.concepts){
  stars.forEach((a,i)=>{for(const b of stars.slice(i+1))pair(a,b)?.common.add(name)})
 }
 if(!s.exampleView)for(const [name,nodes] of atlas.concepts)for(const link of db.semantic[name]?.links||[]){
  for(const a of nodes)for(const b of atlas.concepts.get(link.to)||[]){
   const match=pair(a,b);if(match)match.semantic.push({a,b})
  }
 }
 for(const root of atlas.roots)for(const e of root.items){
  const ids=e.online?(e.f?.support||[]).map(a=>[a.source,a.thread||a.url||a.key]):[['bilibili',e.bv]];
  for(const [platform,id] of ids){
   if(!id)continue;
   const key=(platform||'')+'|'+id;
   if(!sources.has(key))sources.set(key,new Map());
   const fields=sources.get(key);
   if(!fields.has(root))fields.set(root,e)
  }
 }
 for(const [id,fields] of sources){
  const entries=[...fields];
  entries.forEach(([a,e],i)=>{for(const [b,f] of entries.slice(i+1)){
   if(e.name!==f.name)pair(a,b)?.sources.set(id,[e,f])
  }})
 }
 atlas.pairs=[...pairs.values()].sort((a,b)=>b.common.size-a.common.size||b.sources.size-a.sources.size);
 s.all.forEach((p,i)=>{p.i=i});placeAtlas(atlas,s.all)
}
// Keep every original record searchable, but lay out only one discovery tree per origin.
function plotTrails(s){
 const own=s.who!=='ai',ai=s.who!=='me',nodes=new Map(),mine=[],studies=[],videosInPath=[],returns=[],extra=[];
 function make(key,label,c,fields={}){
  const p={key,label,c,kids:[],also:[],refs:[],mass:1,level:1,x:0,y:0,hit:0,...fields};
  s.all.push(p);p.i=s.all.length-1;nodes.set(key,p);return p
 }
 function attach(parent,p){
  if(!parent||parent===p||p.parent)return;
  for(let a=parent;a;a=a.parent)if(a===p)return;
  p.parent=parent;parent.kids.push(p)
 }
 if(s.exampleView){
  for(const e of exampleCase){
   const p=make(e.id,e.name,colors[1],{demo:e,info:e.why});
   if(e.parent==null)studies.push(p);else attach(nodes.get(exampleCase[e.parent].id),p)
  }
 }
 if(own&&!s.exampleView){
  if(!db.hideExample&&(s.includeExample||!ai||db.userTrails.some(u=>/^\d+$/.test(u.parent))))trail.slice(0,6).forEach(([label,info],i)=>{
   const p=make('own:'+i,label,colors[0],{personal:String(i),info});
   attach(nodes.get('own:'+(i>2?2:i-1)),p);if(!p.parent)mine.push(p)
  });
  for(const u of db.userTrails)make('own:'+u.id,u.name,colors[0],{personal:u.id,added:u.at,info:u.detail});
  for(const u of db.userTrails){
   const p=nodes.get('own:'+u.id);attach(nodes.get('own:'+u.parent),p);if(!p.parent)mine.push(p)
  }
 }
 if(ai&&!s.exampleView){
  const required=new Set(),events=[...(threadData?.events||[]),...(threadData?.upstream||[])];
  for(const v of events)if(v.parentRoute)required.add(v.parentRoute);
  for(const j of runs.values())for(const r of j.routes)if(r.roamOrigin?.parentRoute)required.add(r.roamOrigin.parentRoute);
  for(const j of runs.values())for(const r of j.routes)if(r.bridge&&publicRoute(r))required.add(r.bridge.job+'|'+r.bridge.origin);
  for(const j of runs.values()){
   // The first search can yield several independent roots. Focus the question,
   // so every sibling and later discovery stays visible in the guided view.
   const question=s.guideStudy===j.id&&!j.auto?make('question:'+j.id,j.topic,colors[1],{mind:j.id,study:j.id}):null;
   if(question)studies.push(question);
   const routes=new Map(j.routes.map(b=>[b.id,b]));
   const shown=new Set();
   for(let r of j.routes){
    if(r.status!=='ready'&&r.id!==s.requested&&(!publicRoute(r)||!r.rnd&&r.status!=='running'&&r.parent!=='root'&&!required.has(j.id+'|'+r.id)))continue;
    while(r&&!shown.has(r.id)){shown.add(r.id);r=routes.get(r.parent)}
   }
   for(const r of j.routes){
    if(!shown.has(r.id))continue;
    const key=j.id+'|'+r.id;
    const label=/^(?:的|以及|and\s|of\s)/i.test(r.label)?'待辨析 · '+r.label:r.label;
    const p=make(key,label,r.bridge?colors[0]:r.scope==='world'?colors[2]:colors[1],
     {record:r,routeKey:key,study:j.id,pending:!r.rnd&&r.status!=='running',bridge:r.bridge,info:r.bridge?.hypothesis||r.ref?.quote||r.why,active:r.status==='running'});
    if(r.bridge)returns.push(p)
   }
   for(const r of j.routes){
    const p=nodes.get(j.id+'|'+r.id);if(!p)continue;
    if(question&&r.parent==='root'&&!r.bridge){
     if(r.plan?.label)p.label=r.plan.label;
     attach(question,p)
    }else attach(nodes.get(j.id+'|'+r.parent),p);
    if(!p.parent&&!p.bridge)studies.push(p)
   }
   const clusters=new Map();
   for(const r of j.routes){
    if(shown.has(r.id)||r.rnd||!['pending','review','ready','held'].includes(r.status))continue;
    let root=routes.get(r.parent),limit=50;
    while(root&&!shown.has(root.id)&&limit-->0)root=routes.get(root.parent);
    const anchor=nodes.get(j.id+'|'+root?.id)||studies.find(p=>p.study===j.id);
    const k=anchor?.key||j.id;
    if(!clusters.has(k))clusters.set(k,{anchor,items:[]});
    clusters.get(k).items.push(r)
   }
   for(const [key,{anchor,items}] of clusters){
    const ready=items.filter(i=>i.status==='ready').length;
    const p=make('cluster:'+key,(anchor?'':short(j.topic,14)+' · ')+items.length+' 条线索','#aeb9c8',{pending:true,cluster:items,study:j.id,info:'准备 '+ready+' 条 · 其他待处理 '+(items.length-ready)+' 条'});
    attach(anchor,p)
   }
   const origin=j.routes.find(r=>r.roamOrigin);
   if(origin){
    const root=nodes.get(j.id+'|'+origin.id);
    if(root){const v=origin.roamOrigin;const p=make('roam:'+v.id,v.title,root.c,{roam:v,info:v.source});attach(p,root)}
   }
   for(const f of j.findings){
    const parent=nodes.get(j.id+'|'+f.route),e=byId['online'+f.id];if(!parent||!e)continue;
    const p=make('fact:'+f.id,f.name,parent.c,{e,info:f.statement,reference:parent,level:2});
    parent.refs.push(p)
   }
   for(const t of j.crossings)extra.push([j.id+'|'+t.parent,j.id+'|'+t.to])
  }
  for(const v of events){
   const id='roam:'+v.id;
   if(!nodes.has(id))make(id,v.title,colors[0],{roam:v,info:v.source,pending:!v.job,active:v.id===threadData.checking});
   else nodes.get(id).roam=v;
   if(v.review?.decision==='link'){
    const target=v.review.route||runs.get(v.job)?.routes.find(r=>r.parent==='root')?.id;
    if(target)extra.push([id,v.job+'|'+target])
   }
  }
  const byBV=new Map(s.all.filter(p=>p.roam?.bv).map(p=>[p.roam.bv,p]));
  for(const p of s.all)if(p.roam){
   const v=p.roam;
   const parent=v.parentRoute?nodes.get(v.parentRoute):v.parentRoam?nodes.get('roam:'+v.parentRoam):byBV.get(v.fromBV);
   if(parent)attach(parent,p)
  }
  for(const p of returns)extra.push([p.bridge.job+'|'+p.bridge.origin,p.key]);
  for(const [a,b] of extra){
   const origin=nodes.get(a),target=nodes.get(b);
   if(!origin||!target||origin===target||target.parent===origin||target.also.includes(origin))continue;
   target.also.push(origin)
  }
  for(const v of records.filter(v=>v.notes.length)){
   const p=make('video:'+v.bv,v.title,colors[3],{video:v,info:v.title});
   videosInPath.push(p);
   for(const n of v.notes){
    const e=byId[stable(v,n)];if(!e)continue;
    p.refs.push(make('videoNote:'+e.id,e.name,p.c,{e,reference:p,level:2}))
   }
  }
  for(const m of db.minds){
   if(m.live)continue;
   const live=m.nodes.filter(n=>n.proof?.length&&n.origin==='AI');if(!live.length)continue;
   const root=make('local:'+m.id,m.name,colors[1],{mind:m.id});
   studies.push(root);
   for(const b of live)attach(root,make('local:'+m.id+'|'+b.id,b.title,colors[1],{mind:m.id,e:byId[b.proof[0]]}))
  }
 }
 for(const p of s.all){
  p.next=[];p.sources=p.also.filter(a=>a!==trailParent(p))
 }
 for(const p of s.all){
  const parent=trailParent(p);
  if(parent&&!p.reference)parent.next.push(p)
 }
 const routes=s.all.filter(p=>p.routeKey);
 s.traces={nodes,mine,studies,returns,videosInPath,routes};
 traceScope(s);
 s.milestones=new Set(qxRead('milestones',[]));
 if(!nodes.has(s.pathFocus))s.pathFocus='';
 s.home={x:0,y:0,z:1};
 positionTrails(s);
}
function trailParent(p){
 const b=p.bridge;
 return b&&p.also.find(a=>a.key===b.job+'|'+b.origin)||p.parent||p.reference
}
function trailChain(p){
 const chain=[],seen=new Set();
 while(p&&!seen.has(p)){seen.add(p);chain.unshift(p);p=trailParent(p)}
 return chain
}
function trailTitle(p){
 const label=p.label.trim();
 return p.study&&!p.parent?label.split(/(?<=[？?])|[。\n]/u)[0]||label:label
}
// Each origin has a stable territory. Camera changes never select another tree.
function positionTrails(s){
 const {w,h,traces:t}=s,rand=threadRand(70831),roots=[],seen=new Set();
 const children=new Map(s.all.map(p=>[p,[]]));
 s.links=[];
 for(const p of s.all){
  const a=trailParent(p);
  if(a&&!p.reference)children.get(a).push(p);
  else if(!a&&!p.video)roots.push(p);
  if(a)s.links.push([a,p,!!p.bridge]);
 }
 // Make back-references finite even when two studies point at each other.
 function weigh(p,depth){
  seen.add(p);p.depth=depth;p.level=depth?1:0;p.height=0;p.size=1;p.twigs=[];
  for(const child of children.get(p)){
   if(seen.has(child))continue;
   weigh(child,depth+1);p.twigs.push(child);
   p.height=Math.max(p.height,child.height+1);p.size+=child.size
  }
  p.twigs.sort((a,b)=>b.size-a.size||a.i-b.i);
  p.twigs.forEach((b,i)=>b.rank=i)
 }
 for(const p of [...roots,...t.videosInPath])weigh(p,0);
 for(const p of s.all)if(!p.reference&&!seen.has(p)){roots.push(p);weigh(p,0)}
 const groups=roots.map(p=>({p,weight:1.15+Math.sqrt(p.size)}));
 if(t.videosInPath.length)groups.push({videos:t.videosInPath,weight:roots.length?1+Math.sqrt(t.videosInPath.length)*.57:4});
 groups.sort((a,b)=>b.weight-a.weight);
 const fit=Math.min(1,Math.sqrt(w*h/Math.max(1,groups.length)/100000),w/480,h/280);
 const W=w/fit,H=h/fit;
 s.home={x:0,y:0,z:fit};s.drawn=new Set(s.all);s.traces.roots=roots;
 const inks=catalogInks(roots.map(p=>p.key),'trails');
 for(const root of [...roots,...t.videosInPath]){
  const ink=root.video?'#ecce85':inks.get(root.key);
  const stack=[root];
  while(stack.length){
   const a=stack.pop();a.c=a.pending?'#acb6c5':ink;for(const ref of a.refs)ref.c=ink;
   stack.push(...a.twigs)
  }
 }
 // Close neighbours set the magnification at which small discoveries become legible.
 // Preserve the four-pixel collision cells but query only occupied neighbours.
 const grid=new Set(),bins=new Map(),grain=4;
 function place(p,x,y){
  let X=x,Y=y,col,row,cell;
  for(let i=0;;i++){
   if(i){X=x+Math.cos(i*2.4)*grain*Math.sqrt(i);Y=y+Math.sin(i*2.4)*grain*Math.sqrt(i)}
   col=Math.floor(X/grain);row=Math.floor(Y/grain);cell=col+','+row;
   if(!grid.has(cell))break
  }
  grid.add(cell);p.x=X;p.y=Y;p.onPath=true;p.gap=Infinity;
  const bx=Math.floor(col/8),by=Math.floor(row/8);
  for(let i=bx-1;i<=bx+1;i++){
   const column=bins.get(i);if(!column)continue;
   for(let j=by-1;j<=by+1;j++){
    const list=column.get(j);if(!list)continue;
    for(const a of list){
     if(Math.abs(a.col-col)>7||Math.abs(a.row-row)>7)continue;
     const d=Math.hypot(a.p.x-X,a.p.y-Y);
     a.p.gap=Math.min(a.p.gap,d);p.gap=Math.min(p.gap,d)
    }
   }
  }
  if(!bins.has(bx))bins.set(bx,new Map());
  const bucket=bins.get(bx);
  if(!bucket.has(by))bucket.set(by,[]);
  bucket.get(by).push({col,row,p})
 }
 function tree(p,x,y,u,v){
  const cx=x+u*(.46+rand()*.08),cy=y+v*(.45+rand()*.10);
  const rx=u*.455,ry=v*.435;
  place(p,cx,cy);p.room=u;
  function radiate(a,lo,span,r){
   const weights=a.twigs.map(b=>Math.pow(b.size,.74)),total=weights.reduce((a,b)=>a+b,0);
   for(const [i,b] of a.twigs.entries()){
    const angle=span*weights[i]/total,theta=lo+angle*(.42+.16*rand());
    const dist=r+(1-r)*(.77+.22*rand())/(1+Math.min(a===p?2.25:4.2,b.height*.48));
    place(b,cx+rx*Math.cos(theta)*dist,cy+ry*Math.sin(theta)*dist);
    b.arm=Math.hypot(b.x-a.x,b.y-a.y);
    radiate(b,lo+angle*.035,angle*.93,dist);
    lo+=angle
   }
  }
  radiate(p,rand()*6.28,2*Math.PI,0)
 }
 function tile(items,x,y,u,v){
  if(!items.length)return;
  if(items.length===1){
   const {p,videos}=items[0];
   if(p)return tree(p,x,y,u,v);
   const n=videos.length;t.videoTile={x:x+u/2,y:y+v/2};
   videos.forEach((q,i)=>{
    const a=i*2.39996,r=Math.sqrt((i+.36)/n);
    place(q,x+u*(.5+.424*r*Math.cos(a)),y+v*(.5+.422*r*Math.sin(a)));
    q.room=u;q.level=1
   });
   return
  }
  const total=items.reduce((sum,g)=>sum+g.weight,0);
  let split=1,mass=items[0].weight;
  while(split<items.length-1&&Math.abs(mass+items[split].weight-total/2)<Math.abs(mass-total/2))mass+=items[split++].weight;
  const share=clamp(mass/total,.24,.76);
  if(u>v){
   tile(items.slice(0,split),x,y,u*share,v);
   tile(items.slice(split),x+u*share,y,u*(1-share),v)
  }else{
   tile(items.slice(0,split),x,y,u,v*share);
   tile(items.slice(split),x,y+v*share,u,v*(1-share))
  }
 }
 tile(groups,(w-W)/2+8,(h-H)/2+8,W-16,H-16);
 // Evidence stays close to the discovery it belongs to, without inventing links.
 for(const p of s.all)if(p.refs.length){
  const start=rand()*6.28;
  p.refs.forEach((ref,i)=>{
   const a=start+i*Math.PI*2/p.refs.length;
   const r=clamp((p.arm||55)*.275,8,25)*(1+.14*Math.cos(i*3));
   place(ref,p.x+Math.cos(a)*r,p.y+Math.sin(a)*r);ref.depth=p.depth+1;ref.arm=r
  })
 }
 for(const p of s.all){
  const kind=p.reference?4.2:p.video?(roots.length?2.4:.92):p.active?.88:p.depth===1?(p.rank<=1?1:1.35+p.rank*.064):1.9+Math.max(0,p.depth-2)*.56;
  p.reveal=p.level?Math.min(50,Math.max(kind*fit,(p.reference?40:26)/(p.arm||Infinity),p.video&&!roots.length?0:Math.min(14,12/p.gap))):0;
 }
}
function trailHit(x,y){
 let best,near=Infinity;
 for(const p of space.drawn){
  if(!p.hit||space.soloKeys&&!space.soloKeys.has(p.key))continue;
  const d=Math.hypot(p.X-x,p.Y-y);
  if(d<=p.hit&&d<near){near=d;best=p}
 }
 return best
}
function paintTrails(s,ctx,circle){
 const {w,h,z,traces:t}=s,small=w<640,relative=z/s.home.z;
 const hover=(!s.soloKeys||s.soloKeys.has(s.hoverKey))&&t.nodes.get(s.hoverKey),locked=t.nodes.get(s.pathFocus);
 const focus=hover?.visible?hover:locked?.visible?locked:null;
 const chain=trailChain(focus),branch=new Set(chain);
 if(focus)for(const child of [...focus.next,...focus.refs,...focus.sources])branch.add(child);
 const rows=[],blocks=[];
 const collide=(x,y,a,b)=>blocks.some(([l,t,r,h])=>x<l+r&&x+a>l&&y<t+h&&y+b>t);
 const shown=[],detail=[];
 for(const p of s.all){
  p.hit=0;
  if(s.soloKeys&&!s.soloKeys.has(p.key)||chronicle&&!chronicle.live.has(p.key))continue;
  const ratio=p.reveal?z/p.reveal:relative*2;
  p.lit=branch.has(p);p.shine=clamp((ratio-.34)/.66,0,1);
  if(p===locked||!p.level||s.guideStudy&&p.parent===locked)p.shine=1;
  if(!p.visible)continue;
  if(p.reference&&!p.shine)continue;
  const major=!p.level,top=major||(!chronicle&&(p.active||p.record?.status==='ready'||p.cluster?.length>=4||s.milestones.has(p.key)))||p===locked;
  const radius=major?(small?8:12)*clamp(relative,.39,1.27):top?6:p.video?2.45+p.shine*3:1.47+p.shine*(p.reference?2.3:3.65);
  p.radius=radius;shown.push(p);
  if(p.shine>=.78||top){
   detail.push(p);p.hit=radius+(small?11:7);
   if(major||p===locked||p.active)blocks.push([p.X-radius-5,p.Y-radius-5,2*radius+10,2*radius+10])
  }
 }
 for(const [a,b,dashed] of s.links){
  if(s.soloKeys&&(!s.soloKeys.has(a.key)||!s.soloKeys.has(b.key)))continue;
  if(!db.showLines||b.reference&&!b.shine||chronicle&&(!chronicle.live.has(a.key)||!chronicle.live.has(b.key)))continue;
  if(Math.max(a.X,b.X)<0||Math.min(a.X,b.X)>w||Math.max(a.Y,b.Y)<0||Math.min(a.Y,b.Y)>h)continue;
  const hot=a.lit&&b.lit;
  ctx.lineWidth=hot?2.1:b.reference?.85:.95+.58*b.shine;ctx.globalAlpha=hot?.98:focus?.20:b.reference?.54*b.shine:.56+.32*b.shine;
  ctx.strokeStyle=hot?'#fff0ac':b.c;
  ctx.setLineDash(dashed?[5,4]:b.reference?[2,3]:[]);pathWire(ctx,a,b,hot);
 }
 if(!chronicle&&db.showLines&&focus?.sources.length){
  ctx.strokeStyle='#fff3b5';ctx.lineWidth=1.65;ctx.globalAlpha=.88;ctx.setLineDash([3,5]);
  for(const source of focus.sources)if(!s.soloKeys||s.soloKeys.has(source.key))pathWire(ctx,source,focus,true)
 }
 ctx.setLineDash([]);
 for(const p of shown.sort((a,b)=>b.level-a.level||b.depth-a.depth)){
  const {X:x,Y:y,radius:r,c}=p;
  const hot=focus===p||(!chronicle&&p.active);
  ctx.globalAlpha=(focus&&!p.lit?.45:1)*(.67+.33*p.shine);
  if((!chronicle&&p.active)||(chronicle&&p===locked))rows.push('<i class="qx-pulse" style="left:'+x+'px;top:'+y+'px;--pulse:'+c+'"></i>');
  if(p.video&&p.shine<.56)threadLight(ctx,x,y,9,'#fab550');
  if(!p.level||hot||p.shine>.55){
   threadLight(ctx,x,y,r*(!p.level?6:hot?5:3.2),c);
   circle(x,y,r+3,'#180f15');ctx.strokeStyle=c;ctx.lineWidth=hot?2:1;ctx.stroke()
  }
  circle(x,y,r,hot?'#fff7d0':c);
  if(!chronicle){
   const state=p.record?.status;
   if(state==='ready'){circle(x,y,r,'#061222');ctx.strokeStyle='#a6f2ff';ctx.lineWidth=1.7;ctx.stroke()}
   if(p.record?.userHold||state==='held'||state==='failed'){
    ctx.fillStyle='#ffac70';ctx.font='bold 12px sans-serif';ctx.fillText(p.record?.userHold?'Ⅱ':'!',x+r+2,y-r)
   }
   if(s.milestones.has(p.key)||p.e?.f?.against?.length||p.e?.f?.versions?.length){
    ctx.strokeStyle='#f6bf54';ctx.lineWidth=1.4;ctx.beginPath();ctx.arc(x,y,r+5,0,Math.PI*2);ctx.stroke()
   }
  }
  if(!p.level||!chronicle&&p.active){
   circle(x,y,r*.55,'#fff4ae');ctx.beginPath();ctx.arc(x,y,r+7,0,7);ctx.strokeStyle=c;ctx.stroke()
  }
 }
 ctx.globalAlpha=1;
 // Labels are local to the viewport. Never swap entire studies to show a branch.
 const priority=p=>(p===locked?500:0)+(!p.level?120:p.active?76:p.reference?-5:18)+Math.log2(p.size||1)*3-p.dist/120;
 for(const p of detail.sort((a,b)=>priority(b)-priority(a))){
  const {X:x,Y:y,c}=p,root=!p.level;
  if(relative<(small&&t.roots.length?1.68:.56)&&!root&&p!==locked&&!(s.guideStudy&&p.parent===locked)||x<0||x>w||y<0||y>h)continue;
  const text=chronicle&&p.cluster?'线索群':p.cluster&&p.cluster.length===1?p.cluster[0].label:trailTitle(p),size=root?(small?14:17):p.reference||small?12:14;
  const maxWidth=Math.min(root?clamp(p.room*z*.88,small?125:175,330):relative<1.6?149:240,w-16);
  ctx.font=(root?700:500)+' '+size+'px "Microsoft YaHei UI",sans-serif';
  if(p.titleSize!==size||p.titleText!==text){
   p.titleText=text;p.titleSize=size;p.textWidth=ctx.measureText(text).width
  }
  const width=Math.min(maxWidth,Math.ceil(p.textWidth)+17);
  const two=root&&p.textWidth>width-15, height=two?size*2+13:size+12,gap=p.radius+(root?10:6);
  const side=clamp(x-width/2,6,Math.max(6,w-width-6));
  for(const [a,b] of [[side,y+gap],[side,y-gap-height],[x+gap,y-height/2],[x-gap-width,y-height/2]]){
   if(a<2||b<0||a+width>w-2||b+height>h-3||collide(a-3,b-1,width+6,height+2))continue;
   if(!root&&detail.some(q=>q!==p&&q.X>a-8&&q.X<a+width+8&&q.Y>b-8&&q.Y<b+height+8))continue;
   blocks.push([a,b,width,height]);
   rows.push('<button class="starName path-name '+(root?'major ':'')+(two?'double ':'')+'" title="'+esc(p.label)+'" aria-label="'+esc(p.label)+'" style="--ink:'+c+';font-size:'+size+'px;left:'+a+'px;top:'+b+'px;width:'+width+'px;height:'+height+'px" data-key="'+esc(p.key)+'" '+act('star',p.i)+'><span>'+esc(text)+'</span></button>');break
  }
 }
 if(!s.soloKeys&&!chronicle&&t.videoTile&&relative<2.35&&t.roots.length){
  const x=w/2+(t.videoTile.x-w/2)*z+s.x,y=h/2+(t.videoTile.y-h/2)*z+s.y;
  if(x>53&&x<w-53&&y>14&&y<h-14&&!collide(x-54,y-12,108,24)){
   rows.push('<button class="video-cluster" '+act('video-cluster')+' title="放大查看视频来源" style="left:'+x+'px;top:'+y+'px">视频摘录 · '+t.videosInPath.length+'</button>')
  }
 }
 if(!s.all.length)rows.push(exampleEmpty(false));
 const target=$('#skyHits'),content=rows.join('');
 if(content!==target.lastContent){
  const active=target.contains(document.activeElement)?document.activeElement.dataset.key:null;
  target.innerHTML=content;target.lastContent=content;
  if(active)Array.from(target.children).find(el=>el.dataset.key===active)?.focus({preventScroll:true})
 }
 target.classList.toggle('tracing',!!focus);
 for(const el of target.querySelectorAll('.path-name'))el.classList.toggle('lit',!!t.nodes.get(el.dataset.key)?.lit);
 const solo=$('[data-a=trace-solo]');
 if(solo){
  const label=s.soloKey?'显示全部路径':'只看这条';
  if(solo.textContent!==label)solo.textContent=label;
  solo.setAttribute('aria-pressed',String(!!s.soloKey));
  solo.title=s.soloKey?'当前只看 '+t.nodes.get(s.soloKey)?.label:'显示所选分支、上游来路和后续探索'
 }
 const hint=$('#sky header small');
 const near=detail.reduce((a,b)=>a&&a.dist<b.dist?a:b,null);
 const anchor=focus||(relative>1.5&&near?.dist<Math.min(w,h)*.38?near:null);
 const parts=anchor?trailChain(anchor).map(p=>short(trailTitle(p),19)):[];
 const path=parts.slice(small?-1:-3).join('　›　');
 if(hint){
  const text=s.exampleView?'虚构示例 · 点击星点查看原话与判断':path||(s.soloKey?'仅查看 · '+t.nodes.get(s.soloKey)?.label:'')||(small?'缩放查看路径 · 点击看详情':([t.roots.length&&t.roots.length+' 个探索起点',t.routes.length&&t.routes.length+' 条研究线索',t.videosInPath.length&&t.videosInPath.length+' 条视频'].filter(Boolean).join('　·　')+'　　滚轮放大查看后续，点击节点看详情'));
  if(hint.textContent!==text)hint.textContent=text;
  hint.title=anchor?trailChain(anchor).map(trailTitle).join(' › '):text
 }
 s.last=anchor||null
}
ui['video-cluster']=()=>{
 const s=space,group=s.traces?.videoTile;if(!group)return;
 s.z=Math.min(96,s.home.z*3.35);s.x=(s.w/2-group.x)*s.z;s.y=(s.h/2-group.y)*s.z;
 s.overview=false;s.pathFocus='';s.hoverKey='';s.lock='';paintSky()
};
function pickTrail(p,record=true){
 if(record&&p)cue("along");
 const s=space;if(!p||!s.traces)return;
 if(s.soloKeys&&!s.soloKeys.has(p.key))return toast("请先选择「显示全部路径」");
 if(record&&s.pathFocus!==p.key){
  const {pathFocus='',x,y,z,overview}=s;
  (s.steps??=[]).push({pathFocus,x,y,z,overview})
 }
 const zoom=Math.min(96,Math.max(s.home.z*1.7,p.reveal*1.7,p.room?Math.min(s.w,s.h)*.82/p.room:3.4));
 s.hoverKey='';s.pathFocus=p.key;s.overview=false;s.lock=p.key;s.z=zoom;
 s.x=(s.w/2-p.x)*zoom;s.y=(s.h/2-p.y)*zoom;fitGuideStudy(s);paintSky()
}
ui['trail-focus']=key=>pickTrail(space.traces.nodes.get(key));
ui['trail-back']=()=>{
 const s=space,prev=s.steps?.pop();
 if(prev&&(!s.soloKeys||s.soloKeys.has(prev.pathFocus))&&(!prev.pathFocus||s.traces.nodes.has(prev.pathFocus))){Object.assign(s,prev,{hoverKey:'',lock:''});paintSky();return}
 ui['sky-reset']()
};
ui['trail-open']=key=>{
 const p=space.traces.nodes.get(key);if(!p)return;
 if(p.demo)return exampleFile(p.demo);
 if(chronicle){pauseReplay();return showBox('历史记录','<p>仅显示此时已经记录的事件。回到实时视图后可以指挥调查。</p>'+chronicle.entries.slice(0,chronicle.cursor+1).filter(e=>e.p===key).map(e=>'<p>'+date(e.at,true)+' · '+esc(e.kind)+'　'+esc(e.label)+'</p>').join('')+button('trace-resume','','回到实时','time'))}
 if(p.cluster)return qxCluster(p);if(p.roam)return ui['qx-event'](p.roam.id);if(p.routeKey)return showRoute(p.routeKey);
 if(p.e)return evidenceBox(p.e.id);
 if(p.video)return videoBox(p.video.bv);
 if(p.mind)return ui['open-map'](p.mind);
 if(p.personal!=null)showBox(p.label,`<p>${esc(p.info)}</p><div class="buttons">${button('trail-new',p.personal,'延伸路径','add')+button('ask',p.label,'开始研究','research')}</div>`)
};
ui['trail-more']=kind=>{
 const t=space.traces,selected=t.nodes.get(space.pathFocus);
 const pool=kind==='kids'?selected.next:kind==='also'?selected.sources:kind==='own'?space.all.filter(p=>p.personal!=null):t[kind]||selected?.[kind]||[];
 const names={studies:'研究起点',own:'我的记录',routes:'全部探索节点',returns:'回溯研究',videosInPath:'视频来源',also:'其他发现路径',kids:'后续线索',refs:'原始依据'};
 showBox(names[kind]||'探索路径','<input id="trail-query" type="search" aria-label="查找路径" placeholder="输入名称或上一步的线索"><div id="trail-list"></div>');
 const q=$('#trail-query');
 (q.oninput=()=>$('#trail-list').innerHTML=pool.filter(p=>(!space.soloKeys||space.soloKeys.has(p.key))&&match(p.label+' '+(trailParent(p)?.label||''),q.value)).map(p=>row('trail-pick',p.key,p.label,trailParent(p)?'来自 '+trailParent(p).label:short(p.info,75))).join('')||'<p>没有匹配的线索</p>')();q.focus()
};
ui['trail-pick']=key=>{closeDialog();const p=space.traces.nodes.get(key);pickTrail(p)};
function resetSky(){
 const s=space;s.flight=null;Object.assign(s,s.home||{x:0,y:0,z:1},{overview:true,lock:'',hoverKey:'',cloudScale:1,cloudSelected:''})
}
function fitGuideStudy(s){
 if(!s.guideStudy||s.type!=='path'||chronicle||s.soloKey!=='question:'+s.guideStudy||s.lock!==s.soloKey)return;
 const root=s.traces.nodes.get(s.soloKey);if(!root)return;
 const points=[root,...root.next],xs=points.map(p=>p.x),ys=points.map(p=>p.y);
 const left=Math.min(...xs),right=Math.max(...xs),top=Math.min(...ys),bottom=Math.max(...ys);
 const w=s.w>840?s.w-345:s.w,h=s.h-(s.w>840?0:Math.min(235,s.h*.42));
 s.z=clamp(Math.min((w-104)/Math.max(1,right-left),(h-108)/Math.max(1,bottom-top)),s.minZoom,Math.min(96,s.home.z*6));
 s.x=(s.w-left-right)*s.z/2+(w-s.w)/2;
 s.y=(s.h-top-bottom)*s.z/2+(h-s.h)/2
}
function layoutSky(){
 space.flight=null;
 const s=space,el=$('#skypane'),box=el.getBoundingClientRect(),w=box.width,h=box.height;
 if(!w||!h)return;
 const center=!s.overview&&s.type==='path'?s.all.filter(p=>p.onPath).reduce((a,b)=>a&&a.dist<b.dist?a:b,null):null;
 const anchor=center&&{key:skyKey(center),dx:center.X-s.w/2,dy:center.Y-s.h/2};
 if(s.type==='area'&&!s.overview&&s.w&&s.h){
  const ratio=Math.min(w,h)/Math.min(s.w,s.h);
  s.x*=ratio;s.y*=ratio
 }
 s.w=w;s.h=h;s.all=[];s.links=[];
 const point=chartPoint(s);
 if(s.type==='area'){
  plotFields(s,point);
 }else{
  const first=el.trailKeys==null;
  plotTrails(s);
  const keys=new Set();
  for(const node of s.all){
   keys.add(node.key);
   if(!chronicle&&node.parent&&(!el.trailKeys?.has(node.key)||node.active&&!el.activeKeys?.has(node.key)))
    beginWire(node,first?Math.min(7,node.depth||1)*75:0)
  }
  el.trailKeys=keys;el.activeKeys=new Set(s.all.filter(p=>p.active).map(p=>p.key));

 }
 s.minZoom=s.home.z*.18;
 if(s.overview!==false)resetSky();
 else if(anchor){
  const p=s.all.find(p=>skyKey(p)===anchor.key&&(s.type!=='path'||p.onPath));
  if(p){s.x=anchor.dx-(p.x-w/2)*s.z;s.y=anchor.dy-(p.y-h/2)*s.z}
  else resetSky()
 }
 fitGuideStudy(s)
}
function skyKey(p){return p.key||p.trail?.join('\u241F')||p.routeKey||p.e?.id||p.label}
function aim(p,z){
 if(!p)return;if(space.type==='path')return pickTrail(p);focusStar(p,true)
}
function world(){
 watch?.disconnect();const s=space,area=s.type==='area';
 screen.innerHTML=`<div id="sky" class="${area?'chart-area':'chart-route'}"><header><div><h2>${skyOrigin?button('sky-return','',skyOrigin.page==='home'?'返回首页':'返回出处','prev','sky-origin'):''}${area?'知识地图':'探索路径'}${area?atlasPendingButton():''}</h2><small>${area?`${domains.length} 个领域　 ·　 ${terms.length} 个概念　 ·　 ${records.length} 条视频`:'发现顺序　 ·　 连线不代表技术依赖'}</small></div>
 ${s.exampleView?button('demo-sky','exit',s.fromTour?'返回教程':'退出示例','prev'):''}</header>
 <div id="skypane" tabindex="0" aria-label="星图，滚轮缩放，拖动平移，点击节点查看详情"><canvas id="skyBack"></canvas><div id="skyHits"></div></div>
 <footer>${s.exampleView?button('demo-next','0','虚构示例 · 从原话开始','book','text'):area?`${button('atlas-relations','','关联依据','link','atlas-links')}${button("unpin-sky","","取消高亮","","text")}<span class="skylegend">◎ 领域　 ◉ 子领域　 • 概念　　放大看分支，点击概念查档</span>`:`<div class="trail-key">${button('sky-relations','','路径说明','info','text')}${button('trace-solo','','只看这条','','text')+button('trace-clock','','时间轴','time','text')+button('trace-period','','研究回顾','history','text')}<span>灰色待定　空心准备　呼吸调查中 · 右键提问</span></div>`}
 <div class="skybuttons">${s.targetName?ib('sky-home','','locate','找回 '+s.targetName):''}${(area&&!s.exampleView?ib('cloud-info','','info','当前分支资料'):'')+ib('sky-index','','list','检索清单')}${ib('sky-scale','-','minus','缩小')}${button('sky-reset','','100%','','scaleText')}${ib('sky-scale','+','add','放大')+button('sky-reset','','全图','','sky-fit')}${ib('full','','maximize','全屏')}</div></footer></div>`;
 const el=$('#skypane');layoutSky();paintSky();let pair=new Map(),d0=0;
 el.onwheel=ev=>{
  if(chronicle)cancelAnimationFrame(chronicle.camera);
  const bar=ev.target.closest('.trail-menu,.trail-crumb');
  if(bar){ev.preventDefault();bar.scrollLeft+=ev.deltaX||ev.deltaY;return}
  ev.preventDefault();const r=el.getBoundingClientRect();
  if(area&&performance.now()<layerLockUntil&&Math.sign(-ev.deltaY)===layerDir){layerLockUntil=performance.now()+145;return}
  scaleSky(Math.exp(-clamp(ev.deltaY*(ev.deltaMode?30:ev.ctrlKey?5:1),-130,130)*.0026),ev.clientX-r.left,ev.clientY-r.top,true)};
 let moved=false;
 el.onpointerdown=e=>{if(e.button!==0)return;if(chronicle)cancelAnimationFrame(chronicle.camera);s.flight=null;moved=pair.size>0;if(e.target.closest('.trail-menu,.trail-crumb'))return;pair.set(e.pointerId,[e.clientX,e.clientY]);d0=0};
 el.onpointermove=e=>{
  const pt=pair.get(e.pointerId);
  if(!pt){
   if(s.type==='area'&&e.pointerType==='mouse'){
    const box=el.getBoundingClientRect();
    const id=e.target.closest('[data-star]')?.dataset.star;
    const p=id!=null?s.all[+id]:chartHit(e.clientX-box.left,e.clientY-box.top);
    const key=p?.key||'';
    if(key!==s.hoverKey){s.hoverKey=key;el.style.cursor=key?'pointer':'';requestSky()}
   }
   if(s.type==='path'&&e.pointerType==='mouse'){
    const box=el.getBoundingClientRect();
    const hover=e.target.closest('.path-name')?.dataset.key||trailHit(e.clientX-box.left,e.clientY-box.top)?.key||'';
    if(hover!==s.hoverKey){s.hoverKey=hover;requestSky()}
   }
   return
  }const dx=e.clientX-pt[0],dy=e.clientY-pt[1];
  if(!moved&&Math.hypot(dx,dy)<4)return;moved=true;el.setPointerCapture(e.pointerId);
  pair.set(e.pointerId,[e.clientX,e.clientY]);
  if(pair.size===2){const [a,b]=pair.values(),r=el.getBoundingClientRect(),d=Math.hypot(a[0]-b[0],a[1]-b[1]);if(d0)scaleSky(d/d0,(a[0]+b[0])/2-r.left,(a[1]+b[1])/2-r.top);d0=d}
  else{s.overview=false;s.pathFocus='';s.hoverKey='';s.x+=dx;s.y+=dy;s.lock='';s.cloudSelected='';requestSky()}
 };
 el.onpointerup=el.onpointercancel=e=>{pair.delete(e.pointerId);d0=0};
 el.onpointerleave=e=>{if(s.hoverKey){s.hoverKey='';requestSky()}if(!el.hasPointerCapture(e.pointerId))pair.delete(e.pointerId)};
 el.addEventListener('click',e=>{if(moved&&e.detail&&!e.target.closest('#trace-clock,.trail-menu,.trail-crumb')){e.preventDefault();e.stopPropagation()}moved=false},true);
 el.onkeydown=e=>{if(e.key==='0')ui['sky-reset']();if(['+','=','-'].includes(e.key))ui['sky-scale'](e.key)};
 watch=new ResizeObserver(()=>{if(!el.isConnected)return;if(Math.abs(el.clientWidth-s.w)>.51||Math.abs(el.clientHeight-s.h)>.51){layoutSky();paintSky()}});watch.observe(el)
}
function requestSky(){if(!frame)frame=requestAnimationFrame(()=>{frame=0;if($('#sky'))paintSky()})}
function scaleSky(f,x=space.w/2,y=space.h/2,smooth=false){
 const s=space,r=clamp(s.z*f,s.minZoom,96)/s.z;
 if(s.type==='area')return nebulaScale(s,f,x,y,smooth);
 if(r===1)return;
 s.overview=false;s.hoverKey='';s.pathFocus='';s.x=(s.x+s.w/2-x)*r-(s.w/2-x);s.y=(s.y+s.h/2-y)*r-(s.h/2-y);s.z*=r;s.lock='';requestSky()
}
function skyLine(ctx,a,b,c,dash=[]){
 ctx.beginPath();ctx.setLineDash(dash);ctx.moveTo(a.X,a.Y);ctx.lineTo(b.X,b.Y);ctx.strokeStyle=c;ctx.stroke();ctx.setLineDash([])
}
function paintSky(){
 if(frame){cancelAnimationFrame(frame);frame=0}
 const s=space,{w,h,z}=s,c=$('#skyBack');if(!c||!w||!h)return;
 const ctx=c.getContext('2d'),d=Math.min(2,devicePixelRatio);
 if(c.width!==Math.round(w*d)||c.height!==Math.round(h*d)){c.width=Math.round(w*d);c.height=Math.round(h*d)}
 ctx.setTransform(d,0,0,d,0,0);ctx.clearRect(0,0,w,h);
 const path=s.type==='path',cx=w/2,cy=h/2;
 const circle=(x,y,r,color)=>{ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=color;ctx.fill()};
  atlasGround(ctx,w,h,d,path);if(!path)return paintFields(s,ctx);
 s.all.forEach((p,i)=>{p.i=i;p.X=cx+(p.x-cx)*z+s.x;p.Y=cy+(p.y-cy)*z+s.y;p.dist=Math.hypot(p.X-cx,p.Y-cy);p.visible=(!path||p.onPath)&&p.X>-90&&p.Y>-60&&p.X<w+90&&p.Y<h+60});
 if(path){
  paintTrails(s,ctx,circle);
  $('.scaleText').textContent=Math.round(z/s.home.z*100)+'%';
  $('.scaleText').title='显示全图（0）';
  const minus=$('[data-a="sky-scale"][data-id="-"]');
  if(minus)minus.disabled=z<=s.minZoom+1e-8;
  return
 }
 paintFields(s,ctx)
}

function openSpace(type,label='',includeExample=false,origin=true,viaCover=false,exampleView=false,guideStudy=''){
 stopReplay(false);
 if(page!=='world'){if(origin)rememberSkyOrigin();else skyOrigin=null}else if(space.type!==type&&!space.exampleView&&!exampleView)threadRemember();
 const s=space;Object.assign(s,{type,viaCover,exampleView,guideStudy,soloKey:'',soloKeys:null,beforeSolo:null,pinnedBranch:'',cloudSelected:'',cloudScale:1,includeExample,pathFocus:'',steps:[],hoverKey:'',z:1,x:0,y:0,overview:true,lock:''});navigate('world',true);
 const p=label&&s.all.find(p=>p.e&&p.e.id===s.targetId&&p.label===label)||label&&s.all.find(p=>p.e&&p.label===label)||label&&s.all.find(p=>p.label===label);if(p)aim(p,type==='path'?1.4:Math.max(3.5,p.reveal*1.16))
}
function locateTerm(name){openSpace('area',name)}
function pathLinks(e){
 if(!e)return '';
 const paths=displayPaths(e),reasons=atlasView.reasons?.[e.name]||{};
 return `<section class="field-links"><small>${paths.length>1?'跨领域 · 同一条知识':'地图位置'}</small>`+paths.map((p,i)=>{
  const why=reasons[p[0]];
  return row('field-jump',JSON.stringify([e.id,i]),p.join(' › '),i?'前往另一领域':'在地图中查看','locate')+
   (why?`<details><summary>为什么归在这里</summary><p>${esc(why.why)}</p><blockquote>${esc(why.quote)}</blockquote></details>`:'')
 }).join('')+objectTools(objectKey('record',e.id))+atlasActions(e)+'</section>'
}
ui['field-jump']=raw=>{
 const [id,index]=JSON.parse(raw),e=byId[id];if(!e)return toast('资料已更新');
 const root=displayPaths(e)[index]?.[0];openSpace('area');
 const p=space.all.find(t=>t.e?.name===e.name&&t.d===root);
 if(p)aim(p,Math.min(96,Math.max(5.4,p.reveal*1.4)))
};
function showTrail(id){space.who='both';openSpace('path',trailLabel(id),true)}
ui.space=switchSky;
ui.who=id=>{space.who=id;openSpace('path','',id==='me')};
ui['sky-scale']=v=>{
 const p=space.type==='area'&&space.last;
 const a=v==='+'&&p&&space.cloudDraw.includes(p)&&p.visible?p:null;
 scaleSky(v==='-'?.72:1.39,a?.X,a?.Y,true)
};
ui['unpin-sky']=()=>{space.pinnedBranch=space.cloudSelected=space.lock=space.hoverKey='';paintSky()};
ui['sky-reset']=()=>{space.pinnedBranch='';space.pathFocus='';space.steps=[];space.hoverKey='';resetSky();paintSky()};
ui['sector-aim']=id=>{const p=space.all[+id];if(p)focusStar(p,true)};
ui['sky-index']=()=>{if(space.type==='area')return nebulaSearch();showBox('地图检索清单','<input id="star-find" type="search" placeholder="输入名称定位"><div id="constellations"></div>');const e=$('#star-find');(e.oninput=()=>$('#constellations').innerHTML=space.all.filter(p=>(!space.soloKeys||space.soloKeys.has(p.key))&&match(p.label,e.value)).map(p=>row('fly',p.i,p.label,p.trail?.slice(0,-1).join(' › ')||p.e?.domain||p.d||p.info||'')).join('')||'<p>没有找到</p>')();e.focus()};
ui.fly=i=>{closeDialog();const p=space.all[i];if(p&&space.type==='area'&&!p.level)return ui['sector-aim'](i);if(p)aim(p,Math.min(96,Math.max((p.reveal||0)*1.55,p.level===2?5.4:p.level?2.8:1.8)))};
ui.star=i=>{
 const p=space.all[i];if(!p)return;
 if(space.type==='path'){cue('along');space.hoverKey='';space.pathFocus=p.key;space.last=p;requestSky();return ui['trail-open'](p.key)}
 if(p.routeKey)return showRoute(p.routeKey);
 if(p.e?.demo!=null)return exampleFile(p.e);
 if(p.e){cue('unfold');space.pinnedBranch=p.parent?.key||p.key;space.cloudSelected=p.key;rememberSkyPoint(p);requestSky();return evidenceBox(p.e.id)}
 if(p.video)return videoBox(p.video.bv);
 if(p.mind)return ui['open-map'](p.mind);
 if(p.personal!=null)return showBox(p.label,`<p>${esc(p.info)}</p><div class="buttons">${button('trail-new',p.personal,'延伸路径','add')+button('ask',p.label,'开始研究','research')}</div>`);
 if(p.trail)return focusStar(p)
};
ui.trace=showTrail;
ui.replay=()=>{let i=0;showTrail('0');ticker=setInterval(()=>{if(++i>=6){clearInterval(ticker);return}aim(space.all.find(p=>p.personal===String(i)),1.5)},1550)};
document.addEventListener('click',e=>{
 if(e.target.id!=='skypane')return;
 const r=e.target.getBoundingClientRect(),p=space.type==='path'?trailHit(e.clientX-r.left,e.clientY-r.top):chartHit(e.clientX-r.left,e.clientY-r.top);
 if(p)ui.star(p.i)
});

let skyOrigin=null;
function rememberSkyOrigin(){
 skyOrigin={page,offset:screen.scrollTop,focus,activeTask,mindId,history:dlg.open?[...modalBack,[dlg.innerHTML,dlg.className,dlg.scrollTop,undefined,-1,$('#search-field')?.value]]:[]};
 space.targetName='';space.targetId=''
}
function rememberSkyPoint(p){
 space.targetName=p.label;space.targetId=p.e?.id;
 if(!$('.skybuttons [data-a="sky-home"]'))$('.skybuttons')?.insertAdjacentHTML('afterbegin',ib('sky-home','','locate','找回 '+p.label));
 const home=$('.skybuttons [data-a="sky-home"]');if(home){home.title='找回 '+p.label;home.setAttribute('aria-label',home.title)}
}
function switchSky(type){
 const s=space;if(s.type===type)return;
 if(s.exampleView)return ui['demo-sky'](type);
 const sel=s.type==='path'?s.traces?.nodes.get(s.pathFocus):s.all.find(p=>skyKey(p)===s.lock);
 const ref=sel?.e||sel?.refs?.find(p=>p.e)?.e||byId[s.targetId];
 if(type==='path'&&ref)s.who='both';
 if(ref){s.targetId=ref.id;s.targetName=ref.name}
 openSpace(type,ref?.name||s.targetName||'');
 if(ref&&!s.all.some(p=>p.e?.name===ref.name))toast('另一张图暂无对应记录，已保留返回位置')
}
ui['sky-return']=()=>{
 const old=skyOrigin;if(!old)return;
 if(space.viaCover&&threadBack.at(-1)?.page==='home')return ui['thread-back']();
 skyOrigin=null;mindId=old.mindId;activeTask=old.activeTask;focus=old.focus;navigate(old.page,true);screen.scrollTop=old.offset;
 if(old.history.length){modalBack=old.history;dlg.showModal();backBox()}
};
ui['sky-home']=()=>{
 const p=space.all.find(p=>p.e&&p.e.id===space.targetId)||space.all.find(p=>p.label===space.targetName);
 if(!p)return toast('当前范围内暂无此项');
 aim(p,Math.min(96,Math.max(3.5,(p.reveal||1)*1.4)))
};
ui['sky-relations']=()=>{
 const {roots,routes,returns,videosInPath}=space.traces;
 showBox('探索路径','<p>待定为灰星，空心亮星表示已排队，正在调查时有呼吸光环。金圈表示重要标记、反证或修订。点亮仅代表调查进度，请打开原文核对结论。</p><p>图中共有 '+roots.length+' 个探索起点、'+routes.length+' 条研究线索、'+returns.length+' 条回溯和 '+videosInPath.length+' 条视频。滚轮或双指缩放会逐层显示分支和原始依据，无需选择课题。</p><p>颜色区分探索起点，箭头表示发现顺序，虚线表示回溯，细点线连接依据。悬停时可以沿高亮路径往回看。连线不代表结论已核实。</p><div class="buttons">'+
 button('trail-more','routes','查找研究线索','route')+button('trail-more','returns','查找回溯','history')+button('trail-more','videosInPath','查找视频','video')+'</div><h3>显示范围</h3><div class="buttons">'+
 [['both','所有路径'],['me','我的记录'],['ai','AI 探索']].map(([id,label])=>button('who',id,label,'',space.who===id?'btn primary':'btn')).join('')+'</div>')
};


ui['atlas-relations']=id=>{
 const {atlas}=space;
 if(space.type!=='area'||!atlas)return;
 const root=id!==''&&id!=null?space.all[+id]:null;
 const pairs=atlas.pairs.filter(pair=>!root||pair.a===root||pair.b===root);
 const material=(p,record)=>row('evidence',record.id,record.name,p.label+' · '+record.kind+' · '+date(record.at,true),'folder');
 const groups=pairs.map(({a,b,common,sources,semantic},i)=>{
  const joint=[...common].map(name=>{
   const all=atlas.concepts.get(name);
   return '<h4>同名概念</h4>'+[a,b].map(root=>material(root,all.find(p=>p.slot===root.slot).e)).join('')
  }).join('');
  const refs=[...sources.values()].map(([left,right],j)=>'<h4>同一出处　'+twoDigits(j+1)+'</h4>'+material(a,left)+material(b,right)).join('');
  const rels=semantic.map(({a,b})=>'<h4>已记录的概念关联</h4>'+material(a.slot.root,a.e)+material(b.slot.root,b.e)).join('');
  const counts=[common.size&&common.size+' 个同名概念',sources.size&&sources.size+' 个相同出处',semantic.length&&semantic.length+' 条概念关联'].filter(Boolean);
  return '<details class="sector-proof" '+(!i?'open':'')+'><summary><b style="color:'+a.c+'">'+esc(a.label)+'</b>　↔　<b style="color:'+b.c+'">'+esc(b.label)+'</b><small>'+counts.join('　·　')+'</small></summary>'+joint+rels+refs+'</details>'
 }).join('');
 showBox((root?root.label+' · ':'')+'星区关联依据','<div class="chart-evidence"><p>星群按知识归属聚合。以下分别列出同名概念、已记录的关系与同一出处，不能据此推断因果。</p>'+ (groups||'<p>目前没有找到跨领域的共同记录。</p>')+'</div>',false,true)
};

// One world coordinate system. Only the camera changes on zoom. The original
// knowledge tree also owns every collapsed branch, including high fan-out ones.
function placeAtlas(atlas,all){
 const tau=2*Math.PI,roots=atlas.roots;
 const weight=p=>.82+Math.sqrt(p.amount);
 const total=roots.reduce((v,p)=>v+weight(p),0)||1;
 let edge=-Math.PI/2;
 // The star centers and the engraved circles use exactly the same radial scale.
 const levels=all.reduce((n,p)=>Math.max(n,p.depth+1),0);
 // Keep the inner rings in world coordinates. Deeper categories add new
 // outer orbits. Only the fit-to-screen projection compresses the overview.
 const last=Math.max(1,Math.min(5,levels-1));
 const radiusAt=i=>.328+.536*(1-.79**Math.min(i,last))/(1-.79**last)+Math.max(0,i-last)*.078;
 atlas.extent=Math.max(1,(radiusAt(levels-1)-.328)/.536);
 const rings=atlas.rings=Array.from({length:levels},(_,i)=>.328+(radiusAt(i)-.328)/atlas.extent);
 atlas.maxDetail=1;
 const rows=rings.map(()=>[]);
 function place(p,lo,hi){
  const rho=rings[p.depth];
  rows[p.depth].push(p);
  p.lo=lo;p.hi=hi;p.rho=rho;p.angle=(lo+hi)/2;
  p.u=rho*Math.cos(p.angle);p.v=rho*Math.sin(p.angle);
  p.dialInk=p.c;
  const kids=p.kids,n=kids.length;
  p.bounds=[p.u,p.v,p.u,p.v];
  if(!n)return;
  const span=Math.min(1.72,hi-lo),free=n===1?hi-lo:span*.92;
  const sum=kids.reduce((v,q)=>v+q.amount**.76,0);
  const next=rings[p.depth+1];
  let cursor=p.angle-free/2;
  for(const q of kids){
   const width=free*(.24/n+.76*q.amount**.76/sum);
   place(q,cursor,cursor+width);
   cursor+=width;
   for(const i of [0,1]){
    p.bounds[i]=Math.min(p.bounds[i],q.bounds[i]);
    p.bounds[i+2]=Math.max(p.bounds[i+2],q.bounds[i+2])
   }
  }
  // Siblings share both bend radii. A common departure point and ordered
  // landings keep diagonal segments disjoint even at very high zoom.
  const gapR=next-rho,exit=rho+.24*gapR,entry=next-.24*gapR;
  const joint=(radius,angle)=>{
   const u=radius*Math.cos(angle),v=radius*Math.sin(angle);
   p.bounds[0]=Math.min(p.bounds[0],u);p.bounds[1]=Math.min(p.bounds[1],v);
   p.bounds[2]=Math.max(p.bounds[2],u);p.bounds[3]=Math.max(p.bounds[3],v);
   return {u,v}
  };
  p.fork=joint(exit,p.angle);
  // An exceptionally wide sector needs intermediate chords to avoid
  // dipping back into the previous generation's ring. Use the same
  // subdivision for all siblings so their angular order cannot reverse.
  const sweep=Math.max(p.angle-kids[0].angle,kids[n-1].angle-p.angle);
  let steps=1;
  while(steps<32&&entry*(1-Math.cos(sweep/steps))>=(entry-exit)/steps)steps++;
  for(const q of kids){
   q.bends=Array.from({length:steps},(_,i)=>{
    const t=(i+1)/steps;
    return joint(exit+(entry-exit)*t,p.angle+(q.angle-p.angle)*t)
   })
  }
  // Give siblings permanent zoom thresholds by recursively dividing the
  // available arc. Existing stars never change their positions or identities.
  const arc=q=>q.angle*next;
  const stride=p.depth===0&&n>7?32:p.depth<=1?13:10;
  const step=Math.max(1e-10,next-rho);
  function split(i,j,left,right,floor){
   if(i>j)return;
   const mid=(left+right)/2;
   let a=i,b=j;
   while(a<b){
    const k=(a+b)>>1;
    if(arc(kids[k])<mid)a=k+1;else b=k
   }
   if(a>i&&Math.abs(arc(kids[a-1])-mid)<Math.abs(arc(kids[a])-mid))a--;
   const q=kids[a],at=arc(q);
   const gap=Math.max(1e-10,Math.min(at-left,right-at));
   const pitch=q.e?Math.min(7,stride):stride;
   q.showAt=Math.max(floor,14/step,pitch/gap);
   split(i,a-1,left,at,q.showAt);
   split(a+1,j,at,right,q.showAt)
  }
  // Keep the largest lead visible even when a branch has thousands of siblings.
  const first=kids[0],a=arc(first);
  first.showAt=Math.max(14/step,Math.min(9/(span*next),1050));
  split(1,n-1,a,(p.angle+span/2)*next+Math.min(span*next*.25,.08),first.showAt);
 }
 for(const p of roots){
  const to=edge+tau*(.48/roots.length+.52*weight(p)/total);
  place(p,edge,to);edge=to;p.showAt=0
 }
 // Adjacent branches can put cousins on top of each other. Walk each
 // ring in reverse reveal order. Removing a star leaves its nearest
 // higher-priority neighbours on both sides, including across twelve o'clock.
 for(const row of rows.slice(1)){
  for(const p of row)p.showAt=Math.max(p.showAt,p.parent.showAt);
  const n=row.length;
  const order=row.map((p,i)=>({p,i})).sort((a,b)=>
   b.p.showAt-a.p.showAt||a.p.amount-b.p.amount||b.i-a.i);
  const prev=row.map((_,i)=>(i+n-1)%n),next=row.map((_,i)=>(i+1)%n);
  for(const {p,i} of order){
   const left=prev[i],right=next[i];
   if(left!==i){
    for(const q of [row[left],row[right]]){
     // Reserve the outline of each star and two pixels between outlines.
     const pitch=(p.e?4:8)+(q.e?4:8)+2;
     p.showAt=Math.max(p.showAt,pitch/Math.max(1e-10,Math.hypot(q.u-p.u,q.v-p.v)))
    }
    next[left]=right;prev[right]=left
   }
   atlas.maxDetail=Math.max(atlas.maxDetail,p.showAt)
  }
 }
 for(const p of all)if(p.kids.length)p.revealOrder=p.kids.slice().sort((a,b)=>a.showAt-b.showAt)
}

function chartHit(x,y){
 const dial=space.dial;
 if(!dial)return;
 const radius=Math.hypot(x-dial.x,y-dial.y)/dial.r;
 if(radius>.9&&radius<=1.02){
  const angle=(Math.atan2(y-dial.y,x-dial.x)+Math.PI*2.5)%(Math.PI*2)-Math.PI/2;
  return dial.items.find(p=>angle>=p.lo&&angle<p.hi)
 }
 let best,dist=Infinity;
 for(const p of space.cloudDraw||[]){
  const b=p.nameBox;
  if(b&&Math.abs(x-b.x)<=b.w/2&&Math.abs(y-b.y)<=b.h/2)return p;
  const d=Math.hypot(p.X-x,p.Y-y);
  if(d<dist&&d<p.hit){best=p;dist=d}
 }
 return best
}
const plateSize=s=>Math.min(s.w,s.h)*.477;
const plateLimit=s=>Math.max(16,2+s.atlas.rings.length*.52,Math.min(1e7,s.atlas.maxDetail*2.6/plateSize(s)));
function movePlate(s,target,duration){
 const start={x:s.x,y:s.y,k:s.cloudScale||1},at=performance.now(),el=$('#skypane');
 s.flight=null;
 if(!duration||motionOff()){
  Object.assign(s,{x:target.x,y:target.y,cloudScale:target.k});paintSky();return
 }
 s.flight=target;
 function slide(t){
  if(s.flight!==target||!el?.isConnected||s.type!=='area')return;
  const u=1-Math.pow(1-clamp((t-at)/duration,0,1),3);
  s.cloudScale=start.k+(target.k-start.k)*u;
  s.x=start.x+(target.x-start.x)*u;s.y=start.y+(target.y-start.y)*u;
  if(u<1)requestAnimationFrame(slide);else s.flight=null;
  paintSky()
 }
 requestAnimationFrame(slide)
}
function nebulaScale(s,f,x,y,smooth){
 const base=s.flight||{x:s.x,y:s.y,k:s.cloudScale||1};
 const before=base.k;
 if(s.viaCover&&before<=1&&f<1){
  s.zoomExit=(s.zoomExit||0)-Math.log(f);
  if(s.zoomExit>.28){s.zoomExit=0;cue('sky',.6);ui['sky-return']()}
  return
 }
 s.zoomExit=0;
 const after=before*f<1.000001?1:clamp(before*f,1,plateLimit(s));
 if(after===before)return;
 if(after>before){if(before<1.16&&after>=1.16)cue("jade");else if(Math.floor((after-1.16)/.43)>Math.floor((before-1.16)/.43))cue(after>3?"dive":"glass")}
 const k=after/before;
 s.overview=after===1;s.hoverKey='';s.lock='';s.cloudSelected='';
 movePlate(s,{k:after,x:after===1?0:(base.x+s.w/2-x)*k-s.w/2+x,
  y:after===1?0:(base.y+s.h/2-y)*k-s.h/2+y},smooth?135:0)
}
// Reframe the existing branch. No new dial, replacement root or focus stack.
function focusStar(p,locate=false){
 if(!p)return;
 const s=space,base=plateSize(s),current=s.cloudScale||1;
 const next=p.revealOrder?.find(q=>q.showAt>base*current||depthScale(q.depth)>current);
 const zoom=clamp(Math.max(depthScale(p.depth)+.35,p.showAt*1.4/base,locate?2:current*1.68,
    locate?0:(next?.showAt||0)*1.13/base),1,plateLimit(s));
 const radius=base*zoom;
 const lead=next||p.kids[0],dist=lead?Math.hypot(lead.u-p.u,lead.v-p.v)*radius:0;
 const reach=locate||!lead?0:dist>Math.min(s.w,s.h)*.82?1:.5;
 const target=reach===1?lead:p;
 const u=p.u+((lead?.u??p.u)-p.u)*reach,v=p.v+((lead?.v??p.v)-p.v)*reach;
 Object.assign(s,{overview:false,hoverKey:'',lock:target.key,cloudSelected:p.key,pinnedBranch:p.key});
 rememberSkyPoint(p);cue(p.e?'dive':p.depth?'glass':'jade');movePlate(s,{k:zoom,x:-u*radius,y:-v*radius},locate?0:245)
}
ui['cloud-into']=key=>{
 const p=space.atlas.byKey.get(key);
 if(p?.e)ui.star(p.i);else focusStar(p)
};
ui['cloud-info']=()=>{const p=space.last,n=p?.e?p.parent:p;if(!n)return nebulaSearch();showBox(n.label,'<p>'+n.trail.map(esc).join(' › ')+'</p><div class="buttons">'+objectTools(objectKey('area',n.key))+button('domain-library',n.d,'浏览资料','library')+button('atlas-relations',n.slot.root.i,'关联依据','link')+(domains.includes(n.label)?button('add-child','d:'+n.label,'添加子主题','add'):'')+'</div>')};
function nebulaSearch(){
 showBox('定位星群或概念','<input type="search" id="star-find" placeholder="输入领域、概念或别名"><div id="constellations"></div>');
 const input=$('#star-find'),list=$('#constellations');let n=40;
 function draw(){
  const q=input.value.trim(),hits=q?space.all.filter(p=>match(p.label,q)||(db.semantic[p.label]?.aliases||[]).some?.(a=>match(a,q))):space.atlas.roots;
  list.innerHTML=hits.slice(0,n).map(p=>row('fly',p.i,p.label,p.trail.slice(0,-1).join(' › ')||p.amount+' 个概念','locate')).join('')+(hits.length>n?button('cloud-more','','还有 '+(hits.length-n)+' 项'):'')||'<p>没有找到</p>'
 }
 ui['cloud-more']=()=>{n+=40;draw()};input.oninput=()=>{n=40;draw()};input.focus();draw()
}
function degreeCircles(dial,ctx,anchor){
 const {x,y,r,w,h,rings}=dial;
 const dist=Math.hypot(w/2-x,h/2-y),half=Math.hypot(w,h)/2+3;
 const aim=Math.atan2(h/2-y,w/2-x);
 const span=dist>half?Math.asin(half/dist):Math.PI;
 ctx.save();
 for(const [depth,rho] of rings.entries()){
  const radius=rho*r;
  if(Math.abs(radius-dist)>half)continue;
  const active=anchor?.depth===depth;
  ctx.lineWidth=active?1.35:depth===0?1.15:.95;
  ctx.strokeStyle=active?'#f1c786af':depth===0?'#dda95795':'#dbb27575';
  ctx.beginPath();ctx.arc(x,y,radius,aim-span,aim+span);ctx.stroke()
 }
 ctx.restore()
}
function celestialPlate(s,c,highlight){
 const {x,y,r,items}=s,tau=2*Math.PI;
 if(r>12000){
  c.fillStyle='#091327bd';c.fillRect(0,0,c.canvas.width,c.canvas.height);
  return
 }
 c.save();c.translate(x,y);
 const ring=(distance,ink,width=1,lo=0,hi=tau)=>{
  c.beginPath();c.arc(0,0,distance*r,lo,hi);c.strokeStyle=ink;c.lineWidth=width;c.stroke()
 };
 const tick=(angle,l,h,ink,width=.75)=>{
  const u=r*Math.cos(angle),v=r*Math.sin(angle);
  c.beginPath();c.moveTo(u*l,v*l);c.lineTo(u*h,v*h);c.strokeStyle=ink;c.lineWidth=width;c.stroke()
 };
 c.fillStyle='#081426c2';c.beginPath();c.arc(0,0,r,0,tau);c.fill();
 const mist=c.createRadialGradient(0,0,0,0,0,r);
 mist.addColorStop(0,'#030a12ce');mist.addColorStop(.46,'#1319275e');mist.addColorStop(.94,'#00030c1f');mist.addColorStop(1,'#3e27184a');
 c.fillStyle=mist;c.fill();
 for(const p of items){
  const {lo,hi}=p,ink=p.dialInk,active=highlight===p;
  c.save();c.beginPath();c.arc(0,0,r*.908,lo,hi);c.arc(0,0,r*.153,hi,lo,true);c.closePath();
  c.fillStyle=ink+(active?'29':'0d');c.fill();c.restore();
  tick(lo,.15,.985,'#e3b366af',1);
  tick(lo+.005,.91,.984,'#f3c67ba6',.8);
  const accent=highlight&&!active?.75:1;
  c.globalAlpha=accent;
  ring(.943,ink+(active?'61':'20'),r*.065,lo,hi);
  ring(.906,ink,active?3:1.5,lo+.003,hi-.003);
  ring(.974,ink+'9e',1.2,lo,hi);
  // Actual domain names are engraved along their own sector, upright on both halves.
  const a=(lo+hi)/2,chars=Array.from(short(p.label,Math.max(2,Math.floor((hi-lo)*r*.81/11)))),reverse=Math.sin(a)>0;
  const room=(hi-lo)*.89*r*.943;
  const size=Math.min(22,room/(chars.length*1.13),Math.max(10,r*.048));
  if(size>=9){
   const step=Math.min((hi-lo)*.86/chars.length,size*1.33/(r*.943));
   c.fillStyle=active?'#fff8da':ink;c.textAlign='center';c.textBaseline='middle';
   c.font='600 '+size+'px SimSun,"Songti SC",serif';
   chars.forEach((ch,k)=>{
    const th=a+(k-(chars.length-1)*.5)*step*(reverse?-1:1);
    c.save();c.translate(Math.cos(th)*r*.942,Math.sin(th)*r*.942);c.rotate(th+(reverse?-1:1)*Math.PI/2);
    c.fillText(ch,0,0);c.restore()
   })
  }else if(room>14){
   c.fillStyle=ink;c.font='bold 10px Georgia';c.textAlign='center';c.textBaseline='middle';
   c.fillText(qxNum(items.indexOf(p)+1),Math.cos(a)*r*.942,Math.sin(a)*r*.942)
  }
  c.globalAlpha=1
 }
 for(const n of [.15,.164,.197,.895,.914,.976,.989,1,1.009]){
  const major=n===1||n===.15||n===.914;
  ring(n,major?'#ffcc84ed':n>.87?'#edbc76d1':'#be995b70',major?1.4:.78)
 }
 if(db.showTerrain){
  function ticks(count,lo,high,ink,width){
   c.beginPath();
   for(let i=0;i<count;i++){
    const theta=i*tau/count,u=r*Math.cos(theta),v=r*Math.sin(theta),hi=high(i);
    c.moveTo(u*lo,v*lo);c.lineTo(u*hi,v*hi)
   }
   c.strokeStyle=ink;c.lineWidth=width;c.stroke()
  }
  const nearest=Math.hypot(Math.max(0,-x,x-s.w),Math.max(0,-y,y-s.h));
  const farthest=Math.hypot(Math.max(x,s.w-x),Math.max(y,s.h-y));
  if(nearest<=r&&farthest>=r*.978)ticks(360,.978,i=>i%10?i%5?.986:.991:1,'#e6bb74ad',.78);
  if(nearest<=r*.194&&farthest>=r*.166)ticks(112,.166,i=>i%4?.174:.194,'#ffcd87af',.75);
  for(let i=0;i<28;i++){
   const a=tau*(i+.5)/28;
   if(r>417){
    c.save();c.rotate(a);c.font='10px SimSun,serif';c.textAlign='center';c.fillStyle='#ceac75';
    c.fillText(threadStars[i],0,-r*.176);c.restore()
   }
  }
 }
 c.restore()
}
function starGlyph(c,p,hot){
 const {X:x,Y:y,radius:r,c:ink}=p;
 const main=!p.level,leaf=p.level===2;
 c.save();c.translate(x,y);
 if(hot||main||r>3.1){
  c.globalCompositeOperation='lighter';threadLight(c,0,0,(main?5.9:3.65)*r,ink);c.globalCompositeOperation='source-over'
 }
 if(main||hot){
  c.lineWidth=1.2;c.strokeStyle=ink;
  c.beginPath();c.arc(0,0,r*1.34,0,Math.PI*2);c.stroke();
  c.beginPath();c.arc(0,0,r*.98,0,Math.PI*2);c.fillStyle='#111725';c.fill();c.stroke();
  for(let i=0;i<8;i++){c.rotate(Math.PI/4);c.fillStyle=ink;c.fillRect(-.6,-r*(i%2?1.92:1.5),1.2,r*(i%2?.98:.4))}
 }
 c.fillStyle=ink;c.strokeStyle=ink;c.lineWidth=.92;
 if(!leaf&&!main&&!hot&&r>1.6){
  c.beginPath();c.arc(0,0,r+1.45,0,Math.PI*2);c.fillStyle='#050e1c';c.fill();c.stroke()
 }
 c.beginPath();c.arc(0,0,r*(main||hot?.64:1),0,Math.PI*2);c.fillStyle=ink;c.fill();
 if(r>2){c.beginPath();c.arc(0,0,r*.27,0,Math.PI*2);c.fillStyle='#fff9db';c.fill()}
 c.restore()
}
const depthScale=n=>!n?1:1.16+.43*(n-1);
function visibleTree(s,dial){
 const {x,y,r,items}=dial,dots=[],lines=[];
 const intersects=(a,b,u,v)=>a<=s.w+85&&b<=s.h+50&&u>=-85&&v>=-50;
 function visit(p){
  const [l,t,h,b]=p.bounds;
  if(!intersects(x+l*r,y+t*r,x+h*r,y+b*r))return;
  p.dx=r*p.u;p.dy=r*p.v;p.X=x+p.dx;p.Y=y+p.dy;p.nameBox=null;
  const main=!p.depth;
  p.radius=main?clamp(Math.min(r*.027,(p.hi-p.lo)*r*.079),4,11):p.e?clamp(1.65+Math.log2(1+r/500)*.62,1.6,4):clamp(3.9-.38*p.depth+Math.log2(1+r/600)*.72,2,6);
  p.hit=main?p.radius*1.7+4:Math.max(6,p.radius+4);
  p.visible=intersects(p.X,p.Y,p.X,p.Y);
  p.dist=Math.hypot(p.X-s.w/2,p.Y-s.h/2);
  if(p.visible)dots.push(p);
  const branch=[];
  const k=s.cloudScale||1;
  // Only the selected trail or the part of the dial under inspection gets detail.
  const level=depthScale(p.depth+1);
  for(const q of p.revealOrder||[]){
   if(q.showAt>r)break;
   if(k<level&&!dial.selected.has(q))continue;
   branch.push(q);q.X=x+q.u*r;q.Y=y+q.v*r;
   visit(q)
  }
  const shown=branch.length;
  if(shown)lines.push([p,branch]);
  p.folded=p.kids.length-shown;
  p.openKids=shown;
 }
 for(const p of items){
  p.X=x+p.u*r;p.Y=y+p.v*r;
  visit(p)
 }
 return {dots,lines}
}

function atlasWire(ctx,dial,a,kids,highlight){
 const {x,y,r}=dial;
 const line=p=>ctx.lineTo(x+p.u*r,y+p.v*r);
 ctx.strokeStyle=highlight?'#fff2b5':a.dialInk;
 ctx.lineJoin='bevel';
 ctx.beginPath();ctx.moveTo(a.X,a.Y);line(a.fork);
 for(const b of kids){
  ctx.moveTo(x+a.fork.u*r,y+a.fork.v*r);
  for(const bend of b.bends)line(bend);
  ctx.lineTo(b.X,b.Y)
 }
 ctx.stroke()
}
function drawLineage(ctx,dial,lines,dots,anchor){
 const chain=new Set();
 for(let u=anchor;u;u=u.parent)chain.add(u);
 const focus=dial.items.find(p=>chain.has(p));
 celestialPlate(dial,ctx,focus);
 degreeCircles(dial,ctx,anchor);
 paintAtlasMist(ctx,dial);
 ctx.save();
 if(db.showLines){
  for(const p of dial.items){
   const on=chain.has(p);
   ctx.lineWidth=on?1.85:1.12;ctx.globalAlpha=focus&&!on?(dial.pin?.15:.58):.94;
   skyLine(ctx,{X:dial.x+Math.cos(p.angle)*dial.r*.156,Y:dial.y+Math.sin(p.angle)*dial.r*.156},p,on?'#ffdf96':p.dialInk)
  }
  for(const [a,kids] of lines){
   const b=kids[0],on=kids.find(p=>chain.has(p));
   ctx.globalAlpha=dial.pin?(inPinned(a,dial.pin)?1:.14):focus&&!chain.has(a)?.54:b.depth===1?.98:.89;
   ctx.lineWidth=b.depth===1?1.45:b.e?1.06:1.31;
   atlasWire(ctx,dial,a,kids,false);
   if(on){
    ctx.globalAlpha=1;ctx.lineWidth=2.2;
    atlasWire(ctx,dial,a,[on],true)
   }
  }
 }
 for(const p of dots){
  if(!p.visible)continue;
  const main=!p.depth,hot=p===anchor;
  ctx.globalAlpha=dial.pin&&!chain.has(p)&&!inPinned(p,dial.pin)?.19:focus&&!dial.pin&&!chain.has(p)&&!chain.has(p.parent)?.84:1;
  starGlyph(ctx,{X:p.X,Y:p.Y,c:p.dialInk,radius:hot?Math.max(p.radius,4):p.radius,level:main?0:p.level},hot)
 }
 ctx.restore()
}

function ringCaptions(ctx,dial,anchor,pieces,dots,s){
 const {x,y,r}=dial,boxes=[],zoom=s.cloudScale||1;
 if(zoom<1.24)return;
 const priority=p=>(p===anchor?4000:p.key===s.lock?2000:0)+(!p.depth?550:p.folded?280:0)+(!p.e?55:0)
  +Math.log2(1+p.amount)*7-p.dist/35-p.depth*3;
 const high=p=>p.key===s.lock||p.key===s.cloudSelected;
 const candidates=dots.filter(p=>!dial.pin||dial.selected.has(p)||inPinned(p,dial.pin)||!p.depth).filter(p=>high(p)||p===anchor||!p.depth||
     (p.e?zoom>2.55||p.dist<Math.min(s.w,s.h)*.32&&zoom>1.85:
     zoom>1.36+(p.depth-1)*.29&&(!p.openKids||p.order===0||zoom>2.8)));
 candidates.sort((a,b)=>priority(b)-priority(a));
 ctx.save();
 for(const p of candidates){
  if(p.X<0||p.Y<0||p.X>s.w||p.Y>s.h||p!==anchor&&r<p.showAt*1.09)continue;
  if(!high(p)&&p!==anchor&&zoom<depthScale(p.depth)+.20)continue;
  if(boxes.length>=Math.max(7,Math.floor(s.w*s.h/26500)))break;
  const active=anchor===p,important=high(p)||active;
  if(!important&&boxes.length>=Math.min(42,Math.max(6,Math.floor(Math.min(Math.PI*r*r,s.w*s.h)/24500))))continue;
  const font=clamp(Math.round(12+Math.min(3,r/300)+(p.depth?0:1)),12,17);
  ctx.font='600 '+font+'px SimSun,"Songti SC",serif';
  const lineLimit=Math.min(important?245:zoom>2.5?210:155,s.w*.44);
  if(p.labelFont!==font){p.labelFont=font;p.labelWidth=Math.ceil(ctx.measureText(p.label).width)}
  const labelWidth=p.labelWidth;
  if(labelWidth>lineLimit*(important?2.8:1.75))continue;
  const text=p.label,contentWidth=Math.min(labelWidth+4,lineLimit);
  const bw=contentWidth+(p.folded?22:0)+14;
  const bh=Math.ceil(font*1.45)*(labelWidth+4>lineLimit?(important?3:2):1)+6;
  const sign=p.dy>0?1:-1;
  const dy=bh*.5+p.radius*(!p.depth||active?2:1)+6;
  const positions=[[0,sign*dy],[0,-sign*dy],[bw/2+12,0],[-bw/2-12,0]];
  for(const sx of [1,-1])for(const sy of [1,-1])positions.push([sx*bw*.28,sy*dy],[sx*bw*.48,sy*dy]);
  if(p.folded&&!p.openKids||important)for(const dist of [42,62,85,110]){
   for(const twist of [0,.58,-.58,1.22,-1.22,Math.PI]){
    const a=p.angle+twist;
    positions.push([Math.cos(a)*(dist+bw*.43),Math.sin(a)*dist])
   }
  }
  let box,penalty=Infinity;
  for(const [u,v] of positions){
   const bx=p.X+u,by=p.Y+v;
   if(bx<bw/2+6||bx>s.w-bw/2-6||by<bh/2+6||by>s.h-bh/2-6)continue;
   const far=Math.hypot(Math.abs(bx-x)+bw*.5,Math.abs(by-y)+bh*.5);
   const near=Math.hypot(Math.max(0,Math.abs(bx-x)-bw*.5),Math.max(0,Math.abs(by-y)-bh*.5));
   if(near<r*.185||far>r*.90&&near<r*1.016)continue;
   const gapX=important?4:zoom>1.35?19:7,gapY=important?3:zoom>1.35?15:4;
   if(boxes.some(t=>Math.abs(t.x-bx)<(t.w+bw)/2+gapX&&Math.abs(t.y-by)<(t.h+bh)/2+gapY))continue;
   if(!important&&boxes.some(t=>Math.hypot(t.x-bx,t.y-by)<(zoom>1.5?72:46)))continue;
   let score=0;
   for(const t of dots){
    const clear=t===anchor||!t.depth?Math.max(4,t.radius)*2+2:t.radius+4;
    if(Math.abs(t.X-bx)<bw/2+clear&&Math.abs(t.Y-by)<bh/2+clear){score=Infinity;break}
   }
   const gap=Math.hypot(Math.max(0,Math.abs(u)-bw/2),Math.max(0,Math.abs(v)-bh/2));
   score+=Math.max(0,gap-16)*.1;
   if(score<penalty){box={x:bx,y:by,w:bw,h:bh,gap};penalty=score}
   if(!score)break
  }
  if(!box)continue;
  boxes.push(box);p.nameBox=box;
  if(box.gap>17){
   ctx.lineWidth=.84;ctx.globalAlpha=.72;
   skyLine(ctx,p,{X:box.x,Y:box.y},p.c,[2,3])
  }
  const hint=p.folded?' · 放大展开':p.e?' · 点击查档':' · 放大查看';
  pieces.push(`<button class="starName cloud-label" ${act('cloud-into',p.key)} data-star="${p.i}" aria-label="${esc(p.label+hint)}" title="${esc(p.label)}" style="--ink:${p.c};left:${box.x}px;top:${box.y}px;font-size:${font}px;width:${bw}px"><strong>${esc(text)}</strong>${p.folded?'<span class="branch-more" aria-hidden="true">+</span>':''}</button>`)
 }
 ctx.restore()
}

function paintFields(s,ctx,preview=false){
 const {w,h}=s,items=s.atlas.roots,k=s.cloudScale||1,r=plateSize(s)*k;
 const x=w/2+s.x,y=h/2+s.y;
 s.z=k*s.home.z;
 const pin=s.atlas.byKey.get(s.pinnedBranch),selected=new Set();
 for(let p=pin;p;p=p.parent)selected.add(p);
 const dial=s.dial={x,y,r,items,rings:s.atlas.rings,w,h,pin,selected,zoom:k,atlas:s.atlas};
 if(!preview){
  const clear=$('[data-a=unpin-sky]');
  if(clear){clear.hidden=!pin;clear.title=pin?'当前高亮 · '+pin.trail.join(' › '):''}
 }
 const {dots,lines}=visibleTree(s,dial);
 s.cloudDraw=dots;
 const hot=s.hoverKey||s.lock||s.cloudSelected;
 const anchor=pin||dots.find(p=>p.key===hot);
 drawLineage(ctx,dial,lines,dots,anchor);
 if(preview)return;
 const pieces=[],size=clamp(.29*r,36,126);
 if(items.length&&x>-size&&x<w+size&&y>-size&&y<h+size){
  pieces.push(`<button class="cloud-core" ${act('sky-index')} style="left:${x}px;top:${y}px;width:${size}px;height:${size}px;font-size:${clamp(size*.235,12,25)}px" title="搜索定位">总目</button>`)
 }
 // Hover changes ink only. It must never change priority, box geometry or DOM ownership.
 ringCaptions(ctx,dial,dots.find(p=>p.key===(s.pinnedBranch||s.lock||s.cloudSelected)),pieces,dots,s);
 if(db.showTerrain)atlasRim(ctx,w,h);
 if(!items.length)pieces.push(exampleEmpty(true));
 const target=$('#skyHits'),html=pieces.join('');
 if(target.lastContent!==html){target.innerHTML=html;target.lastContent=html}
 for(const title of target.querySelectorAll('.cloud-label'))
  title.classList.toggle('active',title.dataset.id===hot);
 const closest=dots.reduce((a,b)=>a&&a.dist<b.dist?a:b,null);
 s.last=anchor||(k>1.3?closest:null);
 const legend=$('.skylegend');
 if(legend){
  const p=s.last;
  legend.textContent=p?p.trail.join(' › ')+(p.e?' · 点击查档':p.folded?' · 放大展开':''):'滚轮放大看分支 · 拖动平移 · 点击概念查档';
  legend.title=legend.textContent
 }
 $('.scaleText').textContent=Math.round(k*100)+'%';
 const minus=$('[data-a="sky-scale"][data-id="-"]');if(minus)minus.disabled=!s.viaCover&&k<=1
}

function inPinned(p,pin){
 return p.slot===pin.slot&&p.depth>=pin.depth&&p.lo>=pin.lo-1e-12&&p.hi<=pin.hi+1e-12
}
// Project the real tree once into a soft, non-interactive overview. Revealed
// nodes and labels always come from visibleTree, never from the texture.
function paintAtlasMist(ctx,dial){
 const {atlas,x,y,r,zoom}=dial;
 if(zoom>=2.7||!atlas.roots.length)return;
 const key=db.showLines?'wired':'dots';
 if(!atlas.texture||atlas.texture.key!==key){
  const sheet=document.createElement('canvas');sheet.width=sheet.height=1300;
  const g=sheet.getContext('2d');g.translate(650,650);
  const point=p=>[p.u*650,p.v*650];
  for(const p of atlas.byKey.values()){
   if(!p.parent)continue;
   const c=p.dialInk;
   if(db.showLines){
    g.strokeStyle=c;g.lineWidth=p.e?.85:1.65;g.globalAlpha=p.e?.38:.72;
    g.beginPath();g.moveTo(...point(p.parent));g.lineTo(...point(p.parent.fork));
    for(const bend of p.bends)g.lineTo(...point(bend));
    g.lineTo(...point(p));g.stroke()
   }
   g.fillStyle=c;g.globalAlpha=.27;g.beginPath();g.arc(...point(p),p.e?4:7,0,Math.PI*2);g.fill();
   g.globalAlpha=.93;g.beginPath();g.arc(...point(p),p.e?1.7:3.6,0,Math.PI*2);g.fill()
  }
  const blurred=document.createElement('canvas');blurred.width=blurred.height=sheet.width;
  const pen=blurred.getContext('2d');pen.filter='blur(1.15px)';pen.drawImage(sheet,0,0);
  atlas.texture={sheet:blurred,key}
 }
 ctx.save();
 ctx.globalAlpha=clamp((2.7-zoom)/1.7,0,1)*(dial.pin?.24:.94);
 ctx.drawImage(atlas.texture.sheet,x-r,y-r,r*2,r*2);ctx.restore()
}

const access={chat:'普通对话',research:'探索、追求相关性判断与导图研究',semantic:'语义分类与关系',memory:'整理长期记忆',personal:'在对话中引用记忆和个人追求'};
const userEdition=document.documentElement.dataset.edition==='user';
const isDesk=location.protocol==='http:'&&location.hostname==='127.0.0.1';
const dateKey=()=>new Date().toLocaleDateString('sv-SE');
function validateExtensions(data){
 const key=v=>typeof v==='string'&&/^[a-zA-Z0-9_-]{1,99}$/.test(v);
 if(!Array.isArray(data.minds??[])||!Array.isArray(data.memories??[])||!Array.isArray(data.chats??[]))return false;
 for(const m of data.minds||[]){
  if(!key(m.id)||typeof m.name!=='string'||!Array.isArray(m.nodes)||m.nodes[0]?.id!=='root'||!Array.isArray(m.journal)||!Array.isArray(m.ignored))return false;
  const ids=new Map(m.nodes.map(n=>[n.id,n]));if(ids.size!==m.nodes.length)return false;
  for(let n of m.nodes){
   if(!key(n.id)||typeof n.title!=='string'||!Array.isArray(n.proof)||![n.dx??0,n.dy??0,n.rx??0,n.ry??0].every(Number.isFinite))return false;
   for(let i=0;n.id!=='root';i++){if(i>500||!ids.has(n.parent))return false;n=ids.get(n.parent)}
   if(n.parent)return false
  }
  if(m.overview&&(!Array.isArray(m.overview.nodes)||!m.overview.nodes.every(x=>Array.isArray(x)&&key(x[0])&&Array.isArray(x[1]))||!Array.isArray(m.overview.size)||![m.overview.camera?.x,m.overview.camera?.y,m.overview.camera?.z].every(Number.isFinite)))delete m.overview;
  if(m.camera&&![m.camera.x,m.camera.y,m.camera.z].every(Number.isFinite))return false
 }
 return true
}
let serviceCaps=null;
function allocationPanel(){
 return `<div class="alloc">
 <div class="alloc-top"><strong>探索资源</strong><span id="model-ready">${serviceCaps?.vector?'本机 BGE 中文向量模型可用':'正在连接本机服务'}</span></div>
 <div class="alloc-inputs">
 <label>指定课题保底 <output id="reserve-count"></output><input type="range" name="studyReserve" min="0" max="100" step="1" required value="${db.studyReserve}"></label>
 <label>优先探索新方向 <output id="novelty-count"></output><input type="range" name="newShare" min="0" max="100" step="1" value="${liveCfg.newShare??60}"></label>
 <label>优先队列上限（条）<input type="number" name="decisionWindow" min="3" max="20" required value="${liveCfg.decisionWindow??5}"></label>
 <small id="mix-count"></small>
 <label>新增待定触发决策（条）<input type="number" name="decisionThreshold" min="1" max="150" required value="${liveCfg.decisionThreshold??50}"></label>
 <label>决策单轮调用上限（次）<input type="number" name="decisionCalls" min="1" max="24" required value="${liveCfg.decisionCalls??6}"></label>
 <label>并行探索线程<select name="studySlots">${[2,1].map(n=>option(n,'指定课题 '+n+'　·　自主探索 '+(3-n),db.studySlots)).join('')}</select></label>
 </div><div id="alloc-preview"></div><small id="alloc-live"></small>
 <p>保底为 0 时全部共享。有空位时两边可互相借用线程，正在运行的分支不会中断。</p></div>`
}
function showAllocation(){
 const f=$('#ai-settings'),el=$('#alloc-preview');if(!el||!f)return;
 const pct=clamp(Number(f.elements.studyReserve.value)||0,0,100);
 const pctNew=Number(f.elements.newShare.value),windowSize=clamp(Number(f.elements.decisionWindow.value)||5,3,20);
 const fresh=Math.round(windowSize*pctNew/100);
 $('#reserve-count').textContent=pct+'%';
 $('#novelty-count').textContent=pctNew+'%';
 $('#mix-count').textContent='前 '+windowSize+' 条优先安排 '+fresh+' 个新方向、'+(windowSize-fresh)+' 个已有方向的扩展。缺少独立候选时显示缺口，人工置顶优先。';
 const total=clamp(Number(f.elements.quota.value)||0,1,100000),part=Math.floor(total*pct/100);
 const b=serviceCaps?.budget;
 const html=`<div class="alloc-bar"><i style="width:${pct}%"></i></div><div class="alloc-key"><span>课题保底 ${part} 次</span><span>共享 ${total-part} 次</span></div>`;
 if(el.innerHTML!==html)el.innerHTML=html;
 $('#alloc-live').textContent=b?'当前可共享 '+b.shared+' 次，剩余保底 '+b.protected+' 次。已用额度含课题延伸 '+b.study+' 次、其他探索 '+b.background+' 次。':'';
 $('#model-ready').textContent=!serviceCaps?'正在连接本机服务':!b?'需重启一线千寻后台':serviceCaps.vector?'本机 BGE 中文向量模型可用':'向量模型不可用'
}
document.addEventListener('input',e=>{if(e.target.closest('#ai-settings'))showAllocation()});
async function saveBudget(v){
 const prefs={autoBrief:isDesk?v.autoBrief==='on':db.autoBrief,autoIntro:isDesk?v.autoIntro==='on':db.autoIntro,autoMind:isDesk?v.autoMind==='on':db.autoMind,quota:+v.quota,studyReserve:Number(v.studyReserve||0),studySlots:Number(v.studySlots||2)};
 if(isDesk){
  if(!serviceCaps?.budget)return toast('请先重启一线千寻后台以应用新版额度规则');
  const ok=await live('settings',{autoBrief:prefs.autoBrief&&v.semantic==='auto'&&v.research==='auto',autoIntro:prefs.autoIntro&&v.semantic==='auto'&&v.research==='auto',autoMind:prefs.autoMind&&v.semantic==='auto',block:v.research==='no',semantic:v.semantic!=='no',autoAtlas:db.atlasAuto!==false&&v.semantic!=='no',limit:prefs.quota,cfg:{...liveCfg,limit:prefs.quota,studyReserve:prefs.studyReserve,studySlots:prefs.studySlots,newShare:Number(v.newShare??60),decisionWindow:Number(v.decisionWindow||5),decisionThreshold:Number(v.decisionThreshold||50),decisionCalls:Number(v.decisionCalls||6),ai:true}});
  if(!ok?.budget)return
 }
 Object.assign(db,prefs);for(const k in access)db.permissions[k]=v[k];done('已保存权限与额度')
}
function normalize(){
 for(const k of ['books','reminders','milestones'])if(db[k]===undefined)db[k]=qxRead(k,[]);
 db.studyReserve=clamp(Math.trunc(+db.studyReserve)||0,0,100);db.studySlots=db.studySlots===1?1:2;
 for(const k of ['minds','memories','chats']){
  if(db[k]==null)continue;
  if(!Array.isArray(db[k])){isolation.push(k);db[k]=[];continue}
  db[k]=db[k].filter((v,i)=>{
   try{if(v&&typeof v==='object'&&(k==='minds'?validateExtensions({minds:[v]}):typeof v.text==='string'))return true}catch{}
   isolation.push(k+' #'+(i+1));return false
  })
 }
 if(isolation.length||storageProblem){memory=true;storageNotice()}
 db.minds??=[];db.memories??=[];db.chats??=[];db.pursuit=String(db.pursuit||'');db.semantic??={};db.versions??={};db.reviews??={};db.widget??='';db.quota=clamp(+db.quota||500,1,100000);db.permissions??={};
 for(const k in access)if(!['ask','no','auto'].includes(db.permissions[k]))db.permissions[k]=k==='memory'?'auto':'ask';
 db.noAutoMemory=Array.isArray(db.noAutoMemory)?db.noAutoMemory.filter(k=>profileKinds.includes(k)):[];
 db.usage??={};db.calls??=[];db.forgotten??=[];
 if(isDesk)fetch('/usage').then(r=>r.json()).then(r=>{db.usage[dateKey()]=Number(r.used)||0;save();updateMeter()}).catch(()=>{});
}
const countUsed=()=>db.usage[dateKey()]||0;
function updateMeter(){showAllocation();const p=$('#meter');if(p)p.textContent=countUsed()+' / '+db.quota}
const modelHint=()=>isDesk?'独立窗口 · 按 Agent 分配调用模型':'离线快照 · 仅检索已收录的文字';
function canFlash(kind,auto=false){
 if(!isDesk||db.permissions[kind]==='no')return false;
 if(typeof agentCatalog!=='undefined'&&agentCatalog?.providers?.length===0){if(!auto)toast('请先在设置中接入模型，本机资料仍可用');return false}
 return db.permissions[kind]==='auto'||(!auto&&confirm(`允许本次${access[kind]}使用${typeof resolveRole==='function'&&agentCatalog?displayAgent(kind==='chat'&&chatPick||resolveRole(agentCatalog,kind)):'已配置的模型'}？会向所选服务发送当前问题和相关摘录。${kind==='chat'?'普通对话不占共享额度。':kind==='research'?'新问题首轮不扣探索额度，后续自动延伸按模型请求计数。':'每次模型请求占用探索额度。'}取消后仅使用本机资料。`))
}
function askAccess(k,q){return db.permissions[k]==='auto'||db.permissions[k]==='ask'&&confirm(q)}
const asSources=refs=>refs.map(n=>({id:n.id,name:n.name,quote:short(n.claim,300),type:n.kind,video:n.bv,domain:n.domain}));
async function modelCall(kind,data,manual=false,override=null,room='',allowNotes=false){
 if(!isDesk||db.permissions[kind==='relevance'?'research':kind]==='no')throw Error('模型权限未开启');
 let res;
 try{res=await fetch('/model',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},body:JSON.stringify({kind,...(kind==='chat'?{progress:true,showThinking:qxRead('showThinking',false)}:{}),turn:manual?'question':'extension',limit:db.quota,data,room:room||(page==='mind'&&activeMind()?.id)||'general',allowNotes,...(override?{override}:{})}),signal:AbortSignal.timeout(kind==='chat'?400000:245000)});res=kind==='chat'&&res.headers?.get?.('content-type')?.includes('ndjson')?await readChatProgress(res,room):await res.json()}catch(e){throw Error(e.name==='TimeoutError'?'等待本机模型超时，请检查网关或降低思考强度。':e.name==='TraceInterrupted'?e.message:'无法连接本机服务，请通过启动一线千寻打开')}
 if(Number.isInteger(res.used))db.usage[dateKey()]=res.used;
 db.calls.unshift({kind,at:now(),result:res.error||[res.model||'成功',res.effort&&agentCatalog?.efforts&&Object.values(agentCatalog.efforts).find(v=>v[res.effort])?.[res.effort]].filter(Boolean).join(' · ')});db.calls=db.calls.slice(0,120);save();updateMeter();
 if(res.error||!res.value)throw Error(res.error||'服务不可用');if(kind==='chat')res.value.agentInfo={model:res.model,reported:res.reported,provider:res.provider,effort:res.effort};return res.value
}
let prefSection=isDesk?'models':'general';
function settingsPage(){
 if(isDesk&&prefSection==='ai')queueMicrotask(showAllocation);
 const home=`<section class="panel pad"><form id="personal"><h2>核心追求</h2><p>用自己的话写下长期方向。此处可见，由你授权的线索评估模型用于筛选研究线索、简报选题和成稿。方向原文不会进入平台搜索或传给撰稿角色。修改后重新评估待探索队列。AI 不能自行修改。</p>${input('我的长期方向','text',currentInterests(),true,false)}<button class="btn primary">保存追求</button></form></section>
 <section class="panel pad"><div class="hrow"><h2>长期记忆</h2>${button('memory-new','','手动记录','add')}</div>
 ${memoryPanel()}${db.memories.map(v=>`<div class="note-entry"><small>${esc([profileCategory(v),profileSource(v),v.level!=='未指定'?v.level:'',linkedAlerts(v.id).length?'有关联提醒':''].filter(Boolean).join(' · '))}</small><p>${esc(v.text)}</p><small>${esc(v.source)}　/　${esc(v.room?(roomOptions().get(v.room)||'已归档的课题'):'全局记忆')}　/　${date(v.at,true)}</small>${button('mem-active',v.id,v.disabled?'允许引用':'停用引用','','text')+button('memory-edit',v.id,'编辑','edit','text')+button('memory-drop',v.id,'删除','trash','text danger')}</div>`).join('')||'<p>还没有记忆。可以手动记录，或在对话中告诉一线千寻「记住……」。</p>'}</section>
 <section class="panel pad"><h2>地图显示</h2>${[['showTerrain','星盘纹理与路径底纹'],['showLines','知识连线']].map(([a,label])=>`<div class="setting">${label}<button role="switch" aria-checked="${!!db[a]}" ${act(a)}><i></i></button></div>`).join('')}</section>`;
 const ai=`<section class="panel pad"><div class="hrow"><h2>模型与共享额度</h2>${tag(modelHint())}</div>
 <form id="ai-settings"><div class="setting">今日已用 <strong id="meter">${countUsed()} / ${db.quota}</strong></div><label>每天可用于自动探索的模型请求次数<input type="number" min="1" max="100000" name="quota" required value="${db.quota}"></label>
 <p>问答、你新提问题的首轮检索和复核不扣次数。延伸探索、追踪与归类按模型调用计数，次日零点重置。独立旧巡游单独计数。</p>
 ${isDesk?allocationPanel():''}
 ${Object.entries(access).map(([k,label])=>`<label class="setting">${label}<select name="${k}">${[['auto','允许'],['ask','每次询问'],['no','禁止']].map(([v,s])=>option(v,s,db.permissions[k])).join('')}</select></label>`).join('')}
 ${isDesk?`<label class="setting">每天自动编写调查简报<input type="checkbox" name="autoBrief" ${db.autoBrief!==false?'checked':''}></label>
 <label class="setting">为新材料撰写导读<input type="checkbox" name="autoIntro" ${db.autoIntro!==false?'checked':''}></label>
 <small>研究和语义分类均选「允许」后生效。简报每日最多自动生成一期，每期最多 16 次，导读每批最多 8 条，共用 2 次。按自主探索的共享额度计。简报编审使用公开摘录，选题与成稿的相关性由线索评估模型结合你的长期方向、近期课题和阅读偏好判断。</small>
 <label class="setting">研究中自动归入已有路线，发现新办法再加分支<input type="checkbox" name="autoMind" ${db.autoMind!==false?'checked':''}></label><small>语义分类选「允许」时生效，按课题探索额度计数。手工图和私人笔记不会自动发送。</small>`:''}
 <p>网关可能转发至上游。仅允许时才发送相应内容。研究授权覆盖该任务后续分支和重开续查。关闭研究权限会暂停任务。删除、替换备份和修改追求由你直接操作。</p><button class="btn primary">保存权限与额度</button></form></section>
 ${isDesk?toolGrantSettings():''}
 <section class="panel pad"><h2>语义分类与关联</h2>${isDesk?`<div class="system-slot">${systemBar()}</div><label class="setting">自动维护领域和跨领域归属<input id="atlas-auto" type="checkbox" ${db.atlasAuto!==false?'checked':''}></label><small>已授权的自动分类与研究共用日额度。禁止语义分类会停止自动整理。</small>`:''}<p>知识地图 Agent 按摘录整理从大领域到具体分支的层级，复用已有分类，并核对候选关系。只有引文不能确定关系时，标为待核实。未分析部分使用本地分类。</p><div class="buttons">${button('semantic','','整理概念关系','spark')+button('revisions','','查看版本','history')}</div><p id="sem-state">${Object.keys(db.semantic).length} 个概念有 AI 分类</p></section>
 <section class="panel pad"><h2>近期请求</h2>${db.calls.slice(0,15).map(c=>`<p>${stampTime(c.at)}　${esc(access[c.kind])} · ${esc(c.result)}</p>`).join('')||'<p>暂无模型请求记录</p>'}</section>`;
 const sources=`<section class="panel pad"><h2>资料接入</h2>${userEdition&&!records.length?'':row('sources','','B 站 · 已收录 '+records.length+' 条','查看原巡游状态、字幕和语音转写')+row('compare-model','','模型摘录对照','Flash 与本地 Qwen')}
 <p>${userEdition?'':'原巡游为独立进程，关窗不会停止该旧服务。'}本空间的自动探索遵循运行条件。双击托盘图标可重新打开，右键可设置登录 Windows 时打开此空间，也可暂停、恢复或退出后台。</p>
 ${isDesk?row('desktop-conditions','','后台运行条件','关窗后继续或等待 · 电脑空闲时间')+row('web-settings','','网页搜索','Grok、Tavily、Exa、TinyFish 和 Firecrawl · 策略与使用记录')+row('provider-settings','','平台账号与原片窗口','B 站登录状态、YouTube、Reddit 和 Telegram 公开频道')+row('live-settings','','跨平台来源与读取方式','启用探索平台、海外论坛、字幕与已授权群')+row('nav','study','研究台','查看待探索和进行中的分支'):'<p>通过启动一线千寻打开跨平台研究。</p>'}</section>
 <section class="panel pad"><h2>数据备份</h2><p>记录保存在当前窗口的本机浏览器中，离线文件与独立窗口分开。个人备份包含导图、追求、对话、记忆、笔记、提醒、深度文章与重要标记。请妥善保管，不含后台研究库、用量账本或接入密钥。</p>${dataScope()}
 <div class="buttons">${isDesk?button('vault-list','','研究库快照','history'):''}${button('export','','导出个人数据','download')}${button('import','','导入备份','folder')}<input id="file" type="file" accept=".json,.gz" hidden></div></section>`;
 return head('设置','管理你与一线千寻共享的信息和操作权限。')+`<div class="buttons filters">${[['models','模型与 Agent'],['general','个人偏好'],['ai','AI 与权限'],['sources','来源与数据']].map(([k,n])=>button('pref',k,n,'','btn '+(prefSection===k?'chosen':''))).join('')}</div><div class="prefs ${prefSection==='models'?'agent-prefs':''}">${prefSection==='models'?(typeof agentSettings==='function'?agentSettings():'<section class="panel pad"><h2>模型接入</h2><p>请在右下角托盘退出旧版一线千寻后台，再重新打开一线千寻。</p></section>'):prefSection==='general'?home:prefSection==='ai'?ai:sources}</div>`
}
const memoryMark=s=>Array.from(s).reduce((v,t)=>(Math.imul(31,v)+t.codePointAt(0))|0,1);
function rememberFact(text,source,id,room='',origin='',details={}) {
 if(!text.trim()||isPrivateKey(text)){toast('请移除疑似凭据后再保存');return false}
 const i=db.memories.findIndex(v=>v.id===id),v={text,at:now(),source,id:id||uid(),room:room||db.memories[i]?.room||''};
 const old=db.memories[i];
 if(details.revision!=null&&(id&&!old||Number(details.revision)!==(old?.version||0))){toast('记忆已更新，请重新打开核对');return false}
 v.category=profileCategory(details);v.basis=profileSource(details);v.level=knowledgeLevels.includes(details.level)?details.level:'未指定';
 if(Object.hasOwn(details,'room'))v.room=details.room;
 if(old&&(old.room||'')!==v.room&&!confirm('变更会使其他会话也可能引用这条记忆。确认修改范围？'))return false;
 Object.assign(v,{version:(old?.version||0)+1,created:old?.created||old?.at||v.at,origin:origin||old?.origin||'',disabled:!!old?.disabled});
 if(i>=0){
  if(old.text===v.text&&(old.room||'')===v.room&&profileCategory(old)===v.category&&profileSource(old)===v.basis&&(old.level||'未指定')===v.level)return true;
  if(old.text!==v.text||(old.room||'')!==v.room)retireMemory(old);else db.memoryEpoch=(db.memoryEpoch||0)+1;
  db.memories[i]=v
 }
 else if(!db.memories.some(t=>eq(t.text,text)&&t.room===v.room))db.memories.unshift(v);
 return save()
}
document.addEventListener('submit',ev=>{
 const f=ev.target,v=Object.fromEntries(new FormData(f));
 if(f.id==='personal'){if(v.text===db.pursuit)return toast('没有更改');if(confirm('确认更新核心追求？')){db.pursuit=v.text.trim();db.pursuitConfigured=true;if(isDesk)pulse();done('已更新个人偏好')}}
 if(f.id==='memory-form'&&v.text.trim()){if(rememberFact(v.text.trim(),'手工编辑',f.dataset.key,v.room,'',v))done('已保存记忆')}
 if(f.id==='ai-settings')saveBudget(v);
});
ui.pref=k=>{prefSection=k;render()};
ui['memory-new']=()=>ui['memory-edit']('');
ui['memory-edit']=id=>profileEditor(id);
ui['memory-drop']=id=>memoryRemoval(id);
ui['memory-ok']=id=>removeProfile(id);
function revise(name,item){
 if(!terms.includes(name)||['__proto__','constructor','prototype'].includes(name))return;
 const old=db.semantic[name]||{domains:uniq(details(name).map(e=>e.domain)),group:districtOf(atTerm(name)),links:[],at:0};
 db.versions[name]=[old,...(db.versions[name]||[])].slice(0,2);db.semantic[name]={...item,at:now()};save()
}
let working=false;
ui.semantic=async()=>{
 if(working)return toast('仍在整理');
 if(!canFlash('semantic'))return toast('需要独立窗口和语义整理权限');
 working=true;
 let i=0;
 try{
  for(;i<evidence.length;i+=14){
   if($('#sem-state'))$('#sem-state').textContent='正在整理 '+(i+1)+' / '+evidence.length;
   const hierarchy=fieldTree().map(t=>[t.label,...Array.from(t.children.values(),v=>v.label).slice(0,9)]).slice(0,30);
   const batch=evidence.slice(i,i+14),r=await modelCall('semantic',{domains,hierarchy,sources:asSources(batch)});
   for(const n of r.items||[]){
    if(!batch.some(e=>e.name===n.name)||!n.group||!Array.isArray(n.domains))continue;
    const ds=uniq(n.domains.filter(v=>domains.includes(v)));if(!ds.length)continue;
    const path=Array.isArray(n.path)?n.path.filter(s=>typeof s==='string'&&s.length>1&&s.length<=24).slice(0,4):[];
    revise(n.name,{domains:ds,path,group:short(String(n.group),24),links:(Array.isArray(n.links)?n.links:[]).filter(l=>l&&terms.includes(l.to)&&l.to!==n.name).map(l=>({to:l.to,kind:String(l.kind),why:short(String(l.why),240)}))})
   }
  }
  toast('已整理 · '+Object.keys(db.semantic).length+' 个概念')
 }catch(e){toast(e.message)}
 finally{working=false;if(page==='settings'||page==='world')refresh()}
};
function readingExtensions(n){
 const v=db.semantic[n.name];
 return reviewBlock(n)+`<section class="relationPanel"><div class="hrow"><h3>知识关联</h3>${v?button('revisions',n.name,'版本','history','text'):tag('待独立核实','quiet')}</div><p>${esc(v?.domains.join(' · ')||n.domain)} / ${esc(v?.group||districtOf(n))}</p>
 ${v?.links?.map(l=>row('term',l.to,l.to+' · '+l.kind,'AI 推测 · '+l.why)).join('')||'<small>暂无已整理的语义关系</small>'}
 <div class="buttons">${button('add-child','c:'+n.domain+':'+n.name,'添加子主题','add','text')+button('chat-ref',n.id,'就此提问','spark','text')}</div></section>`
}
ui.revisions=name=>{
 const names=name?[name]:Object.keys(db.versions);
 showBox('知识分类版本',names.map(n=>`<h3>${esc(n)}</h3><p>当前　${esc(db.semantic[n]?.path?.join(' › ')||db.semantic[n]?.group)}</p>`+db.versions[n].map((v,i)=>row('restore-sem',JSON.stringify([n,i]),v.group+' · '+v.domains.join(' / '),v.at?date(v.at,true):'初始版本','history')).join('')).join('')||'<p>还没有可恢复的版本。</p>',false,true)
};
ui['restore-sem']=id=>{let [n,i]=JSON.parse(id);if(confirm('确认恢复此分类和关系？原文与笔记会保留。')){revise(n,db.versions[n][i]);done('版本已恢复')}};

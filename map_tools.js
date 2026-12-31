// Commands and agent proposals use the same renderer and checked commit path.
const mapWrites=['rename_map','edit_node','add_node','move_node','remove_node'];
const mapActions=[...mapWrites,'export_map','organize_map','read_map','open_map'];
const toolName=s=>String(s||'').trim().replace(/^[「『《“"'‘]+|[」』》”"'’]+$/g,'').trim();
const normalizedToolName=s=>toolName(s).normalize('NFKC').toLowerCase().replace(/\s+/g,'');
function targetMaps(text,room){
 const norm=normalizedToolName(text);
 const match=db.minds.filter(m=>[m.name,mapLabel(m),runs.get(m.id)?.topic].filter(Boolean).some(t=>norm.includes(normalizedToolName(t))));
 if(match.length)return match;
 if(mapByKey(room))return [mapByKey(room)];
 const last=chatHistory(room).slice(0,-1).findLast(v=>v.mapId);
 if(last&&mapByKey(last.mapId)&&/这张|该图|当前|刚才|这个|上面|这里/.test(text))return [mapByKey(last.mapId)];
 const ids=matchTasks(text,room);
 const hits=db.minds.filter(m=>ids.includes(m.id));
 return hits.length?hits:db.minds
}
function isPublicExcerpt(e){
 return !!e&&(!e.f||[...(e.f.support||[]),...(e.f.against||[])].every(r=>r.source!=='qq'))
}
function workbenchSnapshot(q,room,allow){
 const linked=publicJobs().find(j=>j.id===room),general=!!generalRoom(room);
 const jobs=linked?[linked]:general?publicJobs():[];
 const maps=db.minds.filter(m=>(general||m.id===room)&&(m.live||allow)).slice(0,24);
 const library=new Map(),remember=id=>{
  const e=byId[id];
  if(!permittedRecord(e)||(e.online&&!jobs.some(j=>j.id===e.online))||!library.has(id)&&library.size>=1400)return false;
  library.set(id,{ref:id,job:e.online||'',name:short(e.name,100),quote:short(e.claim,340),type:e.kind,status:short(e.f?.state,36)});
  return true
 };
 if(/依据|资料|原文|材料|原话|验证|求证|哪来|来源|证据/.test(q))
  for(const e of findEvidence(q,30))remember(e.id);
 for(const e of evidence)remember(e.id);
 return {
  personal:!!allow,notes:allow?db.notes.filter(n=>general||n.parent==='task:'+room).slice(0,150).map(n=>short(n.text,780)):[],
  maps:maps.map(m=>({id:m.id,title:short(allow||!m.displayTitle?m.name:runs.get(m.id)?.topic,150),
   nodes:editableOutline(m).filter(n=>allow||!(n.override||n.personal||n.id==='root'&&m.displayTitle)).slice(0,250)
     .map(n=>({node:n.id,parent:n.parent,title:short(n.title,180),description:short(n.desc,440),
       refs:uniq(n.leaves?.flatMap(k=>k.proof||[])||n.proof||[]).slice(0,8).filter(remember)}))})),
  library:[...library.values()],
  jobs:jobs.map(j=>({id:j.id,title:short(j.topic,90),status:taskState(j),
   queue:[],
   log:j.history.slice(-100).filter(v=>!/(?:QQ群|群聊|私聊)/i.test(v.note)).reverse().map(v=>stampTime(v.at)+' '+short(v.note,160))}))
 }
}
function localCommand(q){
 const s=q.trim().replace(/[。！!]+$/,'').replace(/^(?:(?:请|你|帮我|麻烦|给我|直接|把|将)\s*)+/,'');
 if(/^(?:现在|目前|当前)?(?:全部工具|工具箱|工具列表|(?:列出|显示|查看)(?:你的|所有|全部|可用的?|当前可用的?)?工具(?:清单|列表)?|(?:能|可以)?(?:调用|使用)?(?:有哪些|哪些|有什么|什么)(?:可用的?)?工具)[？?]*$/.test(s))return {action:'help'};
 if(/^(?:列出|查看|显示|看看|打开)?(?:我|我的|全部|所有)?(?:思维)?导图(?:列表|有哪些|清单)?[？?]*$/.test(s)&&s!=='打开思维导图')return {action:'list_maps'};
 if(/^(?:把)?(?:上一条|上条|这条|你的|刚才的)?(?:回答|回复|答复)?(?:收为笔记|记到笔记|保存为笔记|存为笔记|记成笔记)$/.test(s))return {action:'note'};
 const search=s.match(/^(?:在)?(?:本机|本地|资料库|知识库)(?:中|里)?(?:查找|检索|搜索|查|搜)\s*[：:]?\s*(.+)$/);
 if(search)return {action:'library',query:search[1]};
 if(/^(?:不要|别|如果|为什么|假设|如何|怎么|是否|比如|举例|能不能)/.test(s))return;
 let r=s.match(/^(.{0,160}?)(?:导图|这张图|课题|研究问题|中心节点|根节点|题目|标题|图名)(?:的)?(?:主标题|标题|名字|名称)?\s*(?:改成|改为|修改为|改名为?|重命名为?|换成|设为)\s*[：:]?\s*(.+)$/);
 if(r&&!/节点|分支|路线/.test(r[1]))return {action:'rename_map',title:toolName(r[2]),hint:r[1]};
 r=s.match(/^(?:修改导图标题|修改标题|导图改名|重命名导图|改标题|改名为|重命名为)\s*[：:]?\s*(.+)$/);
 if(r)return {action:'rename_map',title:toolName(r[1])};
 r=s.match(/^(?:在)?(.*?)(?:下方|下面|底下|下|里)?\s*(?:新增|添加|增加|新建|加)(?:一个|一条|个|条)?(?:子节点|节点|子项|分支|路线)\s*[：:]?\s*(.+)$/);
 if(r)return {action:'add_node',parentName:toolName(r[1].replace(/^(?:节点|路线|分支)/,'')),title:toolName(r[2])};
 r=s.match(/^(?:删除|移除)(?:节点|分支|路线)\s*[：:]?\s*(.+)$/);
 if(r)return {action:'remove_node',nodeName:toolName(r[1])};
 r=s.match(/^(?:节点|路线|分支)?(.{1,150}?)(?:节点|路线|分支)?(?:的)?(说明|描述|标题|名字|名称)?\s*(?:改名为?|重命名为?|修改为|改为|改成|移动到|移到|放到|归入)\s*(.+)$/);
 if(r&&/节点|路线|分支|^[「《“"]|改名为|移到|归入/.test(s)){
  const name=toolName(r[1]),value=toolName(r[3]);
  if(/移动到|移到|放到|归入/.test(s))return {action:'move_node',nodeName:name,parentName:toolName(value.replace(/(?:下面|下)$/,''))};
  return {action:'edit_node',nodeName:name,[/说明|描述/.test(r[2])?'desc':'title']:value}
 }
 if(/^(?:查看|展示|列出|显示|看看|读取|展开).*(?:路线|节点|导图结构|导图大纲|分支)$/.test(s))return {action:'read_map'};
 if(/^(?:导出|下载).*(?:导图|这张图)$/.test(s))return {action:'export_map'};
 if(/^(?:AI\s*)?(?:整理|重新整理).*(?:导图|这张图)$/i.test(s))return {action:'organize_map'}
}
function mapReply(text,data={}){
 return {key:uid(),via:'一线千寻 · 导图工具',text,...data}
}
function listMapReply(maps=db.minds,pick=null){
 return mapReply(maps.length?(pick?'请选择要操作的导图。尚未修改。':'共有 '+maps.length+' 张导图，点标题查看路线，或直接进入导图。'):'没有找到导图，可用「新建课题」开始研究。',{pick,mapList:maps.map(m=>m.id)})
}
function resolveBranch(list,id,name){
 if(id)return list.find(n=>n.id===id);
 if(!name||/^(根节点|中心节点|主节点|研究问题|当前导图|这张图|导图|思维导图|一级)$/.test(name))return list[0];
 const key=normalizedToolName(name),matched=list.filter(n=>normalizedToolName(n.title)===key);
 if(matched.length===1)return matched[0]
}
function toolResponse(raw,q,room,scope=null){
 if(raw.action==='note'){
  const last=chatHistory(room).slice(0,-1).findLast(v=>!v.user&&!v.failed);
  return last?{...mapReply('可以把上一条回复存为笔记。请先核对内容。'),noteDraft:last.text.slice(0,5000)}:mapReply('当前会话还没有可以保存的答复。')
 }
 if(raw.action==='list_maps')return listMapReply();
 if(raw.action==='help')return chatHelp();
 if(raw.action==='library'){
  const refs=findEvidence(raw.query,10);
  return {via:'一线千寻 · 资料库',text:refs.length?'本机找到 '+refs.length+' 条相关摘录。点击下方标题查看来源。':'没有匹配的本机资料。可换关键词或进行单次检索。',refs:refs.map(v=>v.id)}
 }
 if(!mapActions.includes(raw.action))return;
 const {action}=raw;
 const hint=raw.nodeName||raw.parentName;
 const exact=hint&&!mapByKey(room)&&!raw.id?db.minds.filter(m=>editableOutline(m).slice(1).some(n=>normalizedToolName(n.title)===normalizedToolName(hint))):[];
 const maps=raw.id?[mapByKey(raw.id)].filter(Boolean):exact.length?exact:targetMaps(raw.hint||hint||q,room);
 if(scope&&(!raw.id||maps.length!==1))return mapReply('无法确定目标导图，未执行操作。请重新选择。',{mapList:db.minds.map(m=>m.id)});
 if(maps.length!==1)return listMapReply(maps,raw);
 const m=maps[0],list=editableOutline(m),base={mapId:m.id};
 const snapshot=scope?.maps.find(k=>k.id===m.id);
 if(scope&&(!snapshot||!raw.id||scope.stamps.get(m.id)!==changeStamp(m)))return mapReply('无法确定最新的目标导图，未执行操作。请重新选择。',{mapList:db.minds.map(m=>m.id)});
 if(action==='read_map')return mapReply('《'+m.name+'》\n'+(list.slice(1,65).map(n=>(n.parent==='root'?'• ':'   ↳ ')+n.title).join('\n')||'还没有路线。'),{...base,outline:true});
 if(['organize_map','export_map','open_map'].includes(action))return mapReply('已找到《'+m.name+'》。请点击下方按钮继续。',{...base,mapAction:action});
 const adding=action==='add_node',rename=action==='rename_map',move=action==='move_node',remove=action==='remove_node';
 const n=rename?list[0]:adding?resolveBranch(list,raw.parent,raw.parentName):resolveBranch(list,raw.node,raw.nodeName);
 const dest=move&&resolveBranch(list,raw.parent,raw.parentName);
 const visible=k=>!scope||k?.id==='root'||snapshot.nodes.some(n=>n.node===k?.id&&n.title===k.title);
 if(!n||!visible(n)||!rename&&!adding&&n.id==='root'||move&&(!dest||!visible(dest)||!raw.parent&&!raw.parentName||visibleBranches(n).includes(dest))){
  return mapReply('没有唯一匹配的节点，或目标位置无效。请查看导图中的准确名称。未修改。',{...base,outline:true})
 }
 const title=move||remove?n.title:typeof raw.title==='string'?raw.title.trim():adding||rename?'':n.title;
 const desc=!move&&!remove&&!rename&&typeof raw.desc==='string'?raw.desc.trim():undefined;
 if(!remove&&(!title||title.length>180||(desc?.length||0)>5000))return mapReply('没有有效的修改内容。标题请用 1 至 180 字，说明不超过 5000 字。',base);
 const op={...mapRevision(m,n),action:adding?'add':remove?'remove':'edit',title,...(desc!==undefined?{desc}:{}),...(move?{parent:dest.anchor}:{})};
 if(!adding&&!remove&&!move&&title===op.before&&(desc===undefined||desc===n.desc))return mapReply('和当前内容相同，未修改。',base);
 const summary=remove?'移除「'+n.title+'」及其子节点，保留研究原文':adding?'在「'+n.title+'」下新增「'+title+'」':move?'把「'+n.title+'」移到「'+dest.title+'」下':(rename?'导图标题':'节点')+'「'+op.before+'」 → 「'+title+'」';
 return mapReply('待确认 · 《'+m.name+'》\n'+summary+(desc!==undefined&&!rename&&!move&&!remove?'\n说明'+(adding?'': '「'+(n.desc||'空')+'」 → ')+'「'+(desc||'空')+'」':''),{...base,pendingEdit:op})
}
function mapExtras(v,latest){
 const steps=(v.steps||[]).map(s=>'<li>'+esc(s.name)+(s.query?' · '+esc(s.query):'')+'　'+(s.error?esc(s.error):Number(s.count)+' 条')+(s.at?'　'+esc(stampTime(s.at)):'')+'</li>').join('');
 const sources=(v.readSources||[]).map(s=>{const url=webUrl(s.url,s.platform);return '<li>'+(url?goLink(url,s.title||s.platform):esc(s.title||s.platform))+'<p>'+esc(s.quote||'')+'</p></li>'}).join('');
 let html=steps?'<details class="chat-sources"><summary>工具记录 · '+v.steps.length+' 次读取</summary><ol>'+steps+'</ol>'+(sources?'<b>查阅的原始材料</b><ul>'+sources+'</ul>':'')+'</details>':'';
 const actions=[];
 if(latest&&v.noteDraft)actions.push(button('chat-note',v.key,'编辑并保存笔记','edit','btn'));
 if(latest&&v.mapList)for(const id of v.mapList){
  const m=mapByKey(id);if(!m)continue;
  actions.push(button('chat-map-pick',v.key+'|'+id,short(m.name,40),'branch','btn'));
 }
 if(v.mapId&&mapByKey(v.mapId)){
  if(latest&&v.pendingEdit?.node==='root'&&v.pendingEdit.action==='edit')html+=goalControls(mapByKey(v.mapId),true);
  if(latest&&v.pendingEdit)actions.push(button('chat-commit',v.key,v.pendingEdit.action==='remove'?'确认移除':'确认保存','ok','btn primary'),button('chat-cancel-edit',v.key,'取消','','btn'));
  if(latest&&v.mapAction==='organize_map')actions.push(button('chat-organize-map',v.mapId,'AI 整理','spark'));
  if(latest&&v.mapAction==='export_map')actions.push(button('chat-export-map',v.mapId,'导出 Markdown','download'));
  if(latest&&v.outline)actions.push(button('chat-browse',v.mapId,'编辑节点','edit','btn'));
  actions.push(button('open-map',v.mapId,'进入导图','branch','text'))
 }
 return html+(actions.length?'<div class="ctl-buttons">'+actions.join('')+'</div>':'')
}
function mapReceipt(v){
 db.chats.push({...v,at:now(),room:chatRoom,localId:uid()});
 sessionSaved();fillChat()
}
function recentTool(key){
 const v=chatHistory(chatRoom).at(-1);
 if(!talking&&key&&v?.key===key)return v;
 toast('这次操作已过期，请重新发起')
}
Object.assign(ui,{
 'chat-note':key=>{
  const v=recentTool(key);if(!v?.noteDraft)return;
  noteForm();$('#note-editor textarea').value=v.noteDraft
 },
 'chat-map-pick':key=>{
  const [k,id]=key.split('|'),v=recentTool(k);
  if(!v?.mapList?.includes(id))return;
  mapReceipt(toolResponse({...v.pick,action:v.pick?.action||'read_map',id},'',chatRoom))
 },
 'chat-commit':async key=>{
  const v=recentTool(key);if(!v?.pendingEdit)return;
  const room=chatRoom,op=v.pendingEdit;
  const sync=$('#conversation input[name="syncGoal"]')?.checked;
  const controls=$('#conversation [data-a=chat-commit]')?.parentElement;
  if(controls)controls.inert=true;
  try{
   const note=sync?await changeGoal(op):commitBranch(op);
   if(!note)return;
   delete v.pendingEdit;v.text=v.text.replace(/^待确认/,'已确认');
   drawRoomPicker();
   if(room!==chatRoom){db.chats.push({...mapReply('已保存 · '+note,{mapId:v.mapId,outline:true}),room});sessionSaved();return}
   if($('#conversation')&&chatRoom===v.mapId)$('#conversation').dataset.context=mapByKey(v.mapId).name;
   mapReceipt(mapReply('已保存 · '+note,{mapId:v.mapId,outline:true}))
   }catch(err){
   delete v.pendingEdit;v.text=v.text.replace(/^待确认/,'已失效');
   const reply=mapReply('未保存 · '+err.message,{mapId:v.mapId,outline:true});
   if(room===chatRoom)mapReceipt(reply);else{db.chats.push({...reply,room});sessionSaved()}
  }finally{if(controls)controls.inert=false}
 },
 'chat-cancel-edit':key=>{
  const v=recentTool(key);if(!v?.pendingEdit)return;
  delete v.pendingEdit;v.text=v.text.replace(/^待确认/,'已取消');mapReceipt(mapReply('已取消，导图没有变化。',{mapId:v.mapId}))
 },
 'chat-organize-map':id=>{if(mapByKey(id)){ui['open-map'](id);requestPlan()}},
 'chat-export-map':id=>{if(mapByKey(id)){ui['open-map'](id);ui[hasPlan(activeMind())?'plan-export':'map-export']()}},
 'chat-browse':id=>{
  const m=mapByKey(id);if(!m)return;
  showBox('编辑导图',editableOutline(m).map(n=>row('chat-editor',JSON.stringify([id,n.id]),n.id==='root'?m.name:n.title,n.id==='root'?'改标题或添加路线':n.parent==='root'?'一级路线':'子节点','edit')).join(''),false,true)
 },
 'chat-editor':arg=>{const [id,node]=JSON.parse(arg);branchEditor(mapByKey(id),node)},
 'chat-tools':()=>{
  const commands=[['列出我的导图','查看与编辑导图','branch'],['任务列表','管理研究任务','research'],['待探索线索','待探索线索','layers'],['探索日志','查看探索日志','time'],['还有多少探索额度','查询探索额度','list'],['把上一条回复存为笔记','回复存为笔记','edit'],['操作示例','更多对话示例','spark']];
  const options=commands.map(([q,label,icon])=>button('chat-use',q,label,icon,'btn')).join('');
  const templates=['把导图标题改成「新标题」','在「路线名称」下添加节点「新做法」','把节点「原名称」改成「新名称」','把节点「名称」移到「路线」下','删除节点「名称」','导出这张导图','整理这张导图','在资料库搜索 ','优先查 '];
  const sample=['查询课题里有哪些重复的待探索线索，按调查目的分组','找出「关键词」的评分依据、发现路径和原文','比较「线索一」和「线索二」的排名与证据','整理当前研究中还没有核实的结论','对照原始评论和字幕，找出互相矛盾的说法','把当前结论起草成一份笔记'];
  const group=(name,tools)=>'<details class="chat-sources"><summary>'+name+' · '+Object.keys(tools).length+'</summary>'+Object.entries(tools).map(([id,t])=>'<p>'+esc(t)+'　<code>'+esc(id)+'</code></p>').join('')+'</details>';
  const catalog=isDesk?'<h3>研究助手 · smolagents</h3><p>本地读取可连续执行，每轮最多 8 次。具体可用项随当前课题、授权和本地模型变化。联网按来源权限执行，改图和保存笔记先预览。</p>'+group('本机读取工具',harnessCatalog.reads)+group('可提出的操作',harnessCatalog.actions)+'<div class="chips">'+sample.map(t=>button('chat-template',t,t,'','chip')).join('')+'</div>':'';
  showBox('对话工具',catalog+'<div class="chat-tool-grid">'+options+(isDesk?button('chat-explore','','自主探索','orbit')+button('control-open','','后台管理','settings'):'')+'</div><h3>填入对话框</h3><small>替换示例中的名称。改图会先显示预览，确认后才保存。</small><div class="chips">'+templates.map(t=>button('chat-template',t,t,'','chip')).join('')+'</div>',false,true)
 },
 'chat-use':q=>{backBox();if(!talking)converse(q);else toast('请等本会话回复结束')},
 'chat-template':q=>{backBox();const t=$('#speak textarea');t.value=q;t.focus();const i=q.indexOf('「');if(i>=0)t.setSelectionRange(i+1,q.indexOf('」'))},
 'chat-explore':()=>{backBox();searchForm('','explore')}
});

 
// Scoped to this space and device. A backup cannot grant access to more tools.
function toolRule(id,rules=qxRead('chat-permits',{})){
 return ['ask','no'].includes(rules[id])?rules[id]:'auto'
}
function toolGrantSettings(){
 const rules=qxRead('chat-permits',{});
 const group=(label,tools,def)=>'<details><summary>'+label+' · '+Object.keys(tools).length+'</summary>'+
  Object.entries(tools).map(([id,name])=>'<label class="setting" title="'+esc(id)+'">'+esc(name)+
   '<select name="'+esc(id)+'">'+[['auto',def],['ask','每轮询问'],['no','禁止']].map(([v,t])=>option(v,t,toolRule(id,rules))).join('')+
   '</select></label>').join('')+'</details>';
 return '<section class="panel pad"><h2>千寻对话工具</h2><label class="setting">显示模型返回的思考过程<input type="checkbox" id="qx-thinking" '+(qxRead('showThinking',false)?'checked':'')+'></label><small>仅显示所选模型主动提供的思考字段。仅本次窗口内可见，不保存到对话、备份或后续模型上下文。工具调用进度始终显示。</small><p>只控制模型在本轮能调用的工具。只读工具的结果会交给所选模型。私人资料仍需单独授权。</p>'+
  '<form id="chat-permits">'+group('本机读取',harnessCatalog.reads,'自动读取')+group('操作建议',harnessCatalog.actions,'允许提议')+
  '<p>每轮询问会在发送前合并询问一次。允许提议后，保存、改图和联网等操作仍由你确认。这里不限制手动操作、直接口令或普通对话附带的上下文。</p>'+
  '<button type="submit" class="btn">保存工具权限</button></form></section>'
}
document.addEventListener('submit',ev=>{
 if(ev.target.id!=='chat-permits')return;
 ev.preventDefault();
 const rules=Object.fromEntries([...new FormData(ev.target)].filter(([,v])=>v==='no'||v==='ask'));
 if(qxWrite('chat-permits',rules))toast('已保存工具权限，下轮对话生效')
});
function chatToolGrants(work,article,runtime){
 const rules=qxRead('chat-permits',{}),ask=[],grants=[];
 const catalog={...harnessCatalog.reads,...(work.publicReceipt?{}:harnessCatalog.actions)};
 for(const id of Object.keys(catalog)){
  if(!work.personal&&['read_memory','read_goals','search_notes'].includes(id))continue;
  if(id==='read_search'&&!work.publicReceipt||id==='read_brief'&&!article)continue;
  if(runtime?.researchAllowed===false&&['search','launch','explore','resume','prioritize'].includes(id))continue;
  const rule=toolRule(id,rules);
  if(rule==='ask')ask.push(id);
  else if(rule==='auto')grants.push(id)
 }
 if(ask.length&&confirm('本轮允许千寻使用以下工具吗？读取结果会发送给所选模型。操作建议仍需确认。取消后仅使用其余获准工具。\n\n'+ask.map(id=>catalog[id]).join('、')))grants.push(...ask);
 return grants
}

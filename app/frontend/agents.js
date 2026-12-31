// Only endpoint metadata and model IDs enter this page. Keys never enter the personal store.
const hasAgentServer=isDesk&&document.documentElement.dataset.modelSettings==='1';
let agentCatalog=null,agentDraft=null,agentLoading=null,agentError='',roleGroup=0,agentDirty=false;
let chatPick=null,returnChat=null,writingAgents=false;
const agentValue=t=>JSON.stringify([t.provider,t.model]);
const modelName=id=>id.replace(/^buddy:deepseek-v([0-9.]+)-(flash|pro)$/i,(_,v,k)=>'DeepSeek V'+v+' '+k[0].toUpperCase()+k.slice(1));
let modelTier=0;
const resolveRole=(c,k)=>c&&({...inheritedModel(c,k),...modelPatch(c,k)?.[k]});
const agentHost=(c,t)=>c.providers.find(p=>p.id===t.provider);
const displayAgent=t=>t?.model?modelName(t.model):'尚未接入模型';
function modelLevels(c,t){
 const p=agentHost(c,t);
 const mode=p.mode==='auto'?(t.model.toLowerCase().includes('deepseek-v4')?'deepseek':'openai'):p.mode;
 return c.efforts[mode]
}
function allowedAgent(c,t){
 return t&&agentHost(c,t)?.models.includes(t.model)&&Object.hasOwn(modelLevels(c,t),t.effort)
}
function prettyAgent(c,t){
 return t?displayAgent(t)+' · '+(modelLevels(c,t)[t.effort]==='模型默认'?'默认思考':'思考'+modelLevels(c,t)[t.effort]):''
}
async function agentRequest(data){
 const res=await fetch('/agent-config',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},
  body:JSON.stringify(data),signal:AbortSignal.timeout(data.op==='listModels'?16000:8000)});
 if(!res.ok)throw Error('后台尚未更新，请退出一线千寻后台后重新打开');
 const c=await res.json();if(c.error)throw Error(c.error);return c
}
function rememberAgent(c){
 agentError='';agentCatalog=c;agentDraft=structuredClone(c);agentDirty=false;
 restoreChatModel(chatRoom)
}
function agentRedraw(){
 if(page==='settings'&&prefSection==='models'){
  const host=$('#agent-root');if(host)host.innerHTML=agentPanel()
 }
 const chat=$('#chat-models');if(chat&&!talking)chat.innerHTML=chatAgentControls()
}
async function readAgents(){
 if(!hasAgentServer||agentLoading)return agentLoading;
 agentLoading=agentRequest({op:'get'}).then(rememberAgent).catch(e=>{agentError=e.message}).finally(()=>{agentLoading=null;agentRedraw()});
 return agentLoading
}
ui['load-agents']=()=>{
 if(agentDirty&&!confirm('放弃未保存的分配并重新载入？'))return;
 agentError='';readAgents()
};
function agentOptions(c,chosen,inherit=''){
 const sel=chosen?agentValue(chosen):'';
 return (inherit?option('',inherit,sel):'')+c.providers.map(p=>`<optgroup label="${esc(p.name)}">${p.models.map(model=>{
  const label=modelName(model);
  return option(agentValue({provider:p.id,model}),label+(c.providers.length>1?' · '+p.name:''),sel)
 }).join('')}</optgroup>`).join('')
}
function levelOptions(c,t){
 return Object.entries(modelLevels(c,t)).map(([v,name])=>option(v,name,t.effort)).join('')
}
function buildChoice(c,raw,old){
 const [provider,model]=JSON.parse(raw);
 const choice={provider,model,effort:old.effort};
 if(!allowedAgent(c,choice))choice.effort='default';
 return choice
}
function agentRow(c,id,name){
 const global=id==='default',explicit=global?c.default:modelPatch(c,id)?.[id],current=resolveRole(c,id),base=inheritedModel(c,id);
 const team=c.teamFor?.[id],from=c.teams?.[team];
 const source=k=>from?.[k]?c.teamNames[team]:'默认';
 const effort=levelOptions(c,current);
 const hint=global?'未指定的角色和环节继承此项':(explicit?.model?'已指定模型':'模型来自'+source('model'))+' · '+(explicit?.effort?'已指定强度':'强度来自'+source('effort'));
 const inherited=!explicit;
 return `<div class="agent-row ${global?'primary-row':''}" data-agent="${id}">
 <div><strong>${esc(name)}</strong><small>${hint}</small>${c.teamFor?button('model-limit',id,limitSummary(c,id)||'调用限制','','text'):''}</div>
 <label><span>模型</span><select aria-label="${esc(name)}模型" class="model-select">${agentOptions(c,explicit?.model?explicit:null,global?'':'跟随'+source('model')+' · '+displayAgent(base))}</select></label>
 <label><span>思考强度</span><select aria-label="${esc(name)}思考强度" class="effort-select" ${Object.keys(modelLevels(c,current)).length===1?'disabled':''}>${global?effort:option('','跟随'+source('effort')+' · '+(modelLevels(c,current)[base.effort]||'不支持'),explicit?.effort||'')+(!explicit?.effort?effort.replace(/ selected/g,''):effort)}</select></label>
 ${global?'':`<button type="button" class="agent-reset" ${act('agent-reset',id)} ${inherited?'disabled':''} title="恢复跟随默认">${inherited?'跟随':'重置'}</button>`}</div>`
}
function agentPanel(){
 if(!hasAgentServer)return `<section class="panel pad"><h2>模型接入</h2><p>${isDesk?'当前仍是旧后台。请在系统托盘退出一线千寻后台，再打开桌面一线千寻。':'请用桌面版管理模型。离线快照不会连接模型服务。'}</p></section>`;
 if(agentError)return `<div class="panel pad" role="alert">${esc(agentError)} ${button('load-agents','','重新载入','sync')}</div>`;
 const c=agentDraft;if(!c){queueMicrotask(readAgents);return '<div class="panel pad">正在读取本机设置…</div>'}
 if(!c.providers.length)return `<section class="panel agent-panel" id="first-model">
 ${returnChat?button('return-chat','','返回对话','prev','text'):''}
 <h2>接入你的第一个模型</h2>
 <p>先填一个模型，千寻、研究主管、调查员、分析员和编辑都会使用它。以后可按角色单独调整。</p>
 <p>支持本地服务和兼容 OpenAI 的接口。保存时只写入本机，不会发起模型请求。聊天或研究时，所选服务可能收费。</p>
 <div class="buttons">${button('provider-edit','','接入模型','add','btn primary')}${button('nav','day','先体验今日','book','text')}</div>
 </section>`;
 const groups=Object.entries(c.agents),[group,roles]=groups[roleGroup];
 return `${returnChat?button('return-chat','','返回对话','prev','text'):''}
 ${document.documentElement.dataset.team==='1'?'':'<section class="panel pad"><h2>新版协作中心等待后台重启</h2><p>在系统托盘右键一线千寻，选择「退出一线千寻后台」，然后双击桌面一线千寻图标。只关窗口或刷新页面会保留旧的调度器。</p></section>'}
 <section class="panel agent-panel">
 <div class="hrow"><h2>模型接入</h2>${button('provider-edit','','添加接入','add','btn primary')}</div>
 ${c.providers.map(p=>`<div class="provider"><span class="provider-icon">${I('chip',22)}</span>
 <div><strong>${esc(p.name)}</strong><span>${p.models.length} 个模型</span><small>${esc(p.url)}　·　${p.hasKey?'已保存密钥':'无密钥'}</small></div>
 <div class="buttons">${button('provider-edit',p.id,'编辑','edit','text')}${Object.hasOwn(p,'rates')?button('model-rates',p.id,'单价','','text'):''}</div></div>`).join('')}
 <small>支持 OpenAI 兼容的 Chat Completions 接口。可从服务获取模型列表或手动填写 ID。保存时只写入本机。</small>
 </section>
 <section class="panel agent-panel">
 <div class="hrow"><h2>模型分配</h2>${c.teamFor?button('model-log','','今日模型请求','history','text'):''}<div class="agent-actions">${typeof crewButton==='function'?crewButton():''}<small>${agentDirty?'有未保存的修改':'已单独设置 '+(Object.keys(c.roles).length+Object.keys(c.teams||{}).length)+' 项'}</small>
 ${button('save-agents','','保存分配','ok','btn primary')}</div></div>
 ${agentRow(c,'default','全局默认')}
 ${c.teamFor?'<div class="agent-tabs">'+['普通 · 默认模型','进阶 · 五个角色','高级 · 工作环节'].map((name,i)=>button('model-tier',i,name,'',modelTier===i?'active':'')).join('')+'</div>':''}
 ${c.teamFor&&modelTier<2?(modelTier===1?Object.entries(c.teamNames).map(([k,v])=>agentRow(c,k,v)).join(''):'<p class="agent-help">新请求自动使用默认模型。已有单独分配的角色与工作环节继续按原设置运行。</p>'):`
 <div class="agent-tabs">${groups.map(([k,v],i)=>button('agent-tab',i,k,'',i===roleGroup?'active':'')).join('')}</div>
 <div class="agent-row row-head"><span>Agent</span><span>模型</span><span>思考强度</span></div>
 ${Object.entries(roles).map(([k,v])=>agentRow(c,k,v)).join('')}`}
 <small class="agent-help">思考强度按所选接口格式发送，实际支持范围由服务决定。选择「模型默认」会省略思考参数。模型与思考强度可分别继承。保存配置不会发起模型请求。</small>
 <div class="hrow">${button('load-agents','','重新载入本机设置','sync','text')+button('reset-agents','','全部跟随默认','','text')}</div>
 </section>`
}
function agentSettings(){
 return `<div id="agent-root">${agentPanel()}</div>`
}
function markAgentChange(){agentDirty=true;agentRedraw()}
ui['agent-tab']=i=>{roleGroup=Number(i);agentRedraw()};
ui['model-tier']=v=>{modelTier=+v;agentRedraw()};
ui['agent-reset']=id=>{delete modelPatch(agentDraft,id)[id];markAgentChange()};
ui['reset-agents']=()=>{if(confirm('让所有 Agent 重新跟随全局默认？保存分配后生效。')){agentDraft.roles={};agentDraft.teams={};markAgentChange()}};
document.addEventListener('change',e=>{
 const row=e.target.closest('[data-agent]');
 if(!row)return;
 const id=row.dataset.agent,c=agentDraft,old=resolveRole(c,id);
 const model=e.target.matches('.model-select'),value=e.target.value;
 if(id==='default')c.default=model?buildChoice(c,value,old):{...old,effort:value};
 else {
  const table=modelPatch(c,id),patch={...table[id]};
  if(model){
   delete patch.model;delete patch.provider;
   if(value){const [provider,name]=JSON.parse(value);Object.assign(patch,{provider,model:name})}
  }else if(value)patch.effort=value;else delete patch.effort;
  if(!allowedAgent(c,{...inheritedModel(c,id),...patch}))patch.effort='default';
  if(Object.keys(patch).length)table[id]=patch;else delete table[id]
 }
 markAgentChange()
});
async function commitAgents(c){
 if(writingAgents)throw Error('正在保存，请稍候');
 writingAgents=true;
 const root=$('#agent-root');if(root)root.inert=true;
 try{
  const {revision,default:main,roles,providers,teams,limits}=c;
  const fresh=await agentRequest({op:'save',revision,default:main,roles,providers,teams,limits});
  rememberAgent(fresh);agentRedraw()
 }finally{writingAgents=false;if(root)root.inert=false}
}
ui['save-agents']=async()=>{
 if(!agentDirty)return toast('当前分配已保存');
 const c=agentDraft,conflict=blockedProvider(c);if(conflict)return toast(conflict+' 的模型或思考强度不可用，请调整后保存');
 const changingService=Object.values(c.agents).some(group=>Object.keys(group).some(k=>resolveRole(c,k).provider!==resolveRole(agentCatalog,k).provider));
 if(changingService){
  const selected=uniq([c.default,...Object.keys(c.teamFor||c.roles).map(k=>resolveRole(c,k))].map(t=>agentHost(c,t).name));
  if(!confirm('新请求会按权限把资料发送给以下服务。\n'+selected.join('、')+'\n后台研究也会使用新分配。确认保存？'))return
 }
 try{await commitAgents(c);if(returnChat)chatPick=null;toast('已保存，下次请求生效')}catch(e){toast(e.message)}
};

function blockedProvider(c){
 if(!allowedAgent(c,c.default))return '全局默认';
 for(const [k,name] of Object.entries(c.teamNames||{}))if(!allowedAgent(c,resolveRole(c,k)))return name;
 for(const group of Object.values(c.agents))for(const [k,name] of Object.entries(group))
  if(!allowedAgent(c,resolveRole(c,k)))return name;
 return ''
}
ui['provider-edit']=(id,practice=false)=>{
 if(agentDirty)return toast('请先保存分配，或重新载入已保存的设置');
 const p=practice?null:agentCatalog.providers.find(x=>x.id===id);
 showBox(practice?'接入练习 · 不联网':p?'编辑模型接入':'添加模型接入',`<form id="agent-provider" data-practice="${practice?'yes':'no'}" data-id="${esc(id)}" autocomplete="off">
 <label>服务名称<input name="label" maxlength="48" value="${esc(p?.name||'')}" placeholder="例如 我的本地服务" required></label>
 <label>接口地址（Base URL）<input name="base" type="url" value="${esc(p?.url||'')}" spellcheck="false" placeholder="https://api.example.com/v1" required></label>
 <small>填写基础地址，使用 HTTPS 或本机 HTTP。请勿把密钥写入地址。</small>
 <label>API 密钥<input name="secret" type="password" autocomplete="new-password" spellcheck="false" maxlength="4096" placeholder="${p?.hasKey?'已保存，留空保持不变':'可选，本机无密钥服务留空'}"></label>
 ${p?.hasKey?'<label class="key-off"><input type="checkbox" name="clear">移除已保存的密钥，改为无密钥调用</label>':''}
 <label>接口格式<select name="mode">${[['auto','按模型 ID 选择（DeepSeek V4 或 OpenAI）'],['deepseek','DeepSeek · thinking + reasoning_effort'],['openai','OpenAI · reasoning_effort'],['plain','基础兼容 · 不传思考参数和 JSON 格式参数']].map(([k,t])=>option(k,t,p?.mode||'auto')).join('')}</select></label>
 <div class="catalog-action">
 <button class="btn" type="button" id="catalog-fetch">${I('sync',16)}获取模型</button>
 <small>${practice?'本次只读取示例列表，不需要真实密钥。':'只向上方地址请求模型列表，不发送对话或测试问题。'}</small></div>
 <small id="catalog-status" role="status" aria-live="polite"></small>
 <div id="catalog-browser" hidden><input type="search" aria-label="筛选模型" placeholder="搜索模型名称或 ID" autocomplete="off">
 <div id="catalog-options" role="group" aria-label="从服务选择模型"></div></div>
 <label>模型 ID <small>勾选后自动填入，也可手动填写，每行一个</small><textarea name="models" rows="3" required spellcheck="false" placeholder="填写服务提供的模型 ID">${esc(p?.models.join('\n')||'')}</textarea></label>
 ${practice||!agentCatalog.providers.length?'<label id="initial-choice" hidden>全局默认模型<select name="initialModel"></select></label>':''}
 <small>密钥由 Windows 加密保存，不写入个人备份。修改服务地址需要重新填写密钥或移除它。保存后可在「模型分配」中调整。</small>
 <div class="agent-warning" role="alert"></div><div class="hrow">${p&&agentCatalog.providers.length>1?button('provider-delete',id,'删除接入','trash','text danger'):'<span></span>'}
 <button class="btn primary" type="submit">保存接入</button></div></form>`);
 const f=$('#agent-provider');
 if(practice){
  f.elements.label.value='练习服务';f.elements.base.value='https://example.invalid/v1';
  for(const input of f.querySelectorAll('input,textarea,select[name=mode]'))input.disabled=true;
  f.querySelector('[type=submit]').textContent='确认练习选择';
  f.querySelector('[type=submit]').disabled=true
 }
 setupModelCatalog(f)
};
function providerProblem(f,text){const error=f.querySelector('.agent-warning');error.textContent=text;error.scrollIntoView({block:'nearest'})}
ui['provider-delete']=async id=>{
 const f=$('#agent-provider'),c=structuredClone(agentCatalog);c.providers=c.providers.filter(p=>p.id!==id);
 const role=blockedProvider(c);if(role)return providerProblem(f,role+' 仍在使用这个接入，请先修改分配');
 if(!confirm('删除此模型接入和一线千寻为它保存的密钥？'))return;
 try{await commitAgents(c);closeDialog();toast('接入已删除')}catch(e){providerProblem(f,e.message)}
};
document.addEventListener('submit',async event=>{
 const f=event.target;if(f.id!=='agent-provider')return;
 event.preventDefault();if(f.dataset.practice==='yes')return;
 const fields=f.elements,c=structuredClone(agentCatalog);
 const id=f.dataset.id||uid(),p=c.providers.find(x=>x.id===id);
 const item={id,name:fields.label.value.trim(),url:fields.base.value.trim(),mode:fields.mode.value,
  key:fields.secret.value.trim(),clearKey:!!fields.clear?.checked,
  models:uniq(fields.models.value.split(/\r?\n/).map(m=>m.trim()).filter(Boolean))};
 if(item.clearKey&&item.key)return providerProblem(f,'请取消移除密钥，或清空密钥输入框');
 const first=!c.providers.length;
 if(first){
  if(!item.models.length)return providerProblem(f,'请填写模型 ID');
  c.default={provider:id,model:item.models.includes(fields.initialModel.value)?fields.initialModel.value:item.models[0],effort:'default'}
 }
 if(p)Object.assign(p,item);else c.providers.push(item);
 const used=blockedProvider(c);if(used)return providerProblem(f,used+' 仍在使用原来的模型或强度，请先更改分配');
 if(p&&item.url!==agentCatalog.providers.find(x=>x.id===id).url&&!confirm('使用本服务的 Agent 后续会将授权资料发往新地址，原单价会被清除。确认更换？'))return;
 try{
  f.querySelector('[type=submit]').disabled=true;
  await commitAgents(c);fields.secret.value='';if(f.isConnected)closeDialog();
  if(f.dataset.realGuide==='1'){guideQuestion();return}
  toast(first?'已设为默认模型 · '+c.default.model:'已保存接入，可在 Agent 分配中选用')
 }catch(e){providerProblem(f,e.message)}
 finally{item.key='';f.querySelector('[type=submit]').disabled=false}
});
function chatAgentControls(){
 const c=agentCatalog;
 if(!c)return `<small>${esc(agentError||'正在读取本机模型设置…')}</small>${button('chat-model-settings','','模型设置','settings','text')}`;
 if(!c.providers.length)return '<small>尚未接入模型，本机资料可用</small>'+button('chat-model-settings','','接入模型','settings','text');
 const t=chatPick||resolveRole(c,'chat');
 const follow=!chatPick?'跟随日常对话 Agent':'仅当前会话，下次发送生效';
 return `<label title="${esc(follow)}"><span>模型</span><select aria-label="对话模型" id="chat-model">${agentOptions(c,t)}</select></label>
 <label><span>思考</span><select aria-label="对话思考强度" id="chat-effort" ${Object.keys(modelLevels(c,t)).length===1?'disabled':''}>${levelOptions(c,t)}</select></label>
 ${chatPick?ib('chat-inherit','','history','恢复跟随日常对话 Agent'):''}${ib('chat-model-settings','','settings','模型接入与 Agent 分配')}`
}
function restoreChatModel(room){
 const t=db.roomModels?.[room];
 chatPick=agentCatalog&&allowedAgent(agentCatalog,t)?{model:t.model,provider:t.provider,effort:t.effort}:null
}
function chatAgentBar(){
 if(!isDesk)return '';
 if(!hasAgentServer)return '<small>请退出旧版一线千寻后台后重新打开，即可切换模型。</small>';
 if(!agentCatalog&&!agentError)queueMicrotask(readAgents);
 return `<div id="chat-models">${chatAgentControls()}</div>`
}
document.addEventListener('change',e=>{
 if(!['chat-model','chat-effort'].includes(e.target.id))return;
 const prior=chatPick||resolveRole(agentCatalog,'chat');
 chatPick=e.target.id==='chat-model'?buildChoice(agentCatalog,e.target.value,prior):{...prior,effort:e.target.value};
 (db.roomModels??={})[chatRoom]=chatPick;sessionSaved();agentRedraw()
});
ui['chat-inherit']=()=>{chatPick=null;if(db.roomModels)delete db.roomModels[chatRoom];sessionSaved();agentRedraw()};
ui['chat-model-settings']=()=>{
 returnChat={page,prefSection,room:chatRoom,source:chatSource,text:$('#speak textarea')?.value||''};
 prefSection='models';navigate('settings',true)
};
ui['return-chat']=()=>{
 const r=returnChat;returnChat=null;prefSection=r.prefSection;navigate(r.page,true);chatWindow(r.text,r.source,r.room)
};
if(hasAgentServer)readAgents();


function editorModelButton(role){
 if(!hasAgentServer)return '';
 const label=role==='mind_design'?'导图模型':'简报模型';
 return button('editor-model',role,label,'settings','btn')
}
ui['editor-model']=async role=>{
 if(!agentCatalog)await readAgents();
 if(!agentCatalog?.providers?.length||agentDirty){prefSection='models';navigate('settings',true);return}
 const c=agentCatalog,t=resolveRole(c,role),name=role==='mind_design'?'导图主编':'简报主编';
 const setup=button('more-models',role,'全部角色和模型接入','settings','text');
 showBox(name+'的模型','<p>本次设置会用于以后所有'+(role==='mind_design'?'问题导图的归类和复核。':'调查简报的终审。要调整文章写作模型，请从全部角色中选择「成稿编审」。')+'</p><div class="editor-controls"><label>模型<select id="editor-model">'+agentOptions(c,c.roles[role]?.model?t:null,'跟随上级 · '+displayAgent(inheritedModel(c,role)))+'</select></label><label>思考强度<select id="editor-effort"></select></label></div><div class="buttons">'+setup+button('editor-apply',role,'保存设置','ok','btn primary')+'</div>');
 const model=$('#editor-model'),level=$('#editor-effort');
 function fill(){
  const value=model.value?buildChoice(c,model.value,t):inheritedModel(c,role);
  level.innerHTML=levelOptions(c,value);level.disabled=!model.value||Object.keys(modelLevels(c,value)).length===1
 }
 model.onchange=fill;fill()
};
ui['editor-apply']=async role=>{
 const c=structuredClone(agentCatalog),value=$('#editor-model').value;
 if(!value)delete c.roles[role];
 else c.roles[role]={...buildChoice(c,value,resolveRole(c,role)),effort:$('#editor-effort').value};
 try{await commitAgents(c);closeDialog();toast('已保存，下一次整理或写作时生效')}catch(e){toast(e.message)}
};
ui['more-models']=role=>{
 modelTier=2;roleGroup=Math.max(0,Object.values(agentCatalog.agents).findIndex(v=>Object.hasOwn(v,role)));
 prefSection='models';navigate('settings',true)
};

function inheritedModel(c,key){
 const team=c.teamFor?.[key];
 return team?{...c.default,...c.teams?.[team]}:c.default
}
function modelPatch(c,key){
 return c.teamNames?.[key]?c.teams:c.roles
}
function limitSummary(c,key){
 const limit=c.limits?.[key]||{};
 return [['parallel','并发'],['daily','每模型每日'],['context','输入字符']].filter(([k])=>limit[k]).map(([k,n])=>n+' '+limit[k]).concat([['money','每日估算'],['studyMoney','每题每日']].filter(([k])=>limit[k]).map(([k,n])=>n+' ¥'+(limit[k]/100).toFixed(2))).join(' · ')
}
ui['model-limit']=key=>{
 const c=agentDraft,values=c.limits?.[key]||{};
 const title=c.teamNames?.[key]||Object.assign({},...Object.values(c.agents))[key]||'全局';
 showBox(title+' · 调用限制','<p>按全局、角色、工作环节同时检查，任一层达到上限就停止发送。留空表示本层不限制。</p><form id="model-cap">'+
 [['parallel','同时请求数',64],['daily','每个服务下单个模型每日请求数',1000000],['context','每次输入字符数（含指令和附件编码）',10000000]].map(([k,n,max])=>'<label>'+n+'<input type="number" step="1" min="1" max="'+max+'" name="'+k+'" value="'+(values[k]||'')+'"></label>').join('')+
 [['money','每日估算上限（元）'],['studyMoney','单个课题每日估算上限（元）']].map(([k,n])=>'<label>'+n+'<input type="number" step="0.01" min="0.01" max="1000000" name="'+k+'" value="'+(values[k]?values[k]/100:'')+'"></label>').join('')+
 '<p>金额按本层跨模型合计，单题统计带课题编号的调用。用输入字节数及最大输出预留，按回执估算。未定价的请求在开启预算时会被拦截。未返回用量时保留预留金额。这里只能控制软件估算，服务商实际收费可能不同。</p>'+
 '<p>请求次数包含直接对话及失败请求，按本机自然日统计。服务账单另计。</p><button class="btn primary">应用到草稿</button></form>');
 $('#model-cap').onsubmit=e=>{
  e.preventDefault();const v={};
  for(const [k,n] of new FormData(e.target))if(n)v[k]=['money','studyMoney'].includes(k)?Math.round(Number(n)*100):Number(n);
  c.limits??={};if(Object.keys(v).length)c.limits[key]=v;else delete c.limits[key];
  closeDialog();markAgentChange()
 }
};
ui['model-rates']=id=>{
 const p=agentDraft.providers.find(x=>x.id===id);if(!p)return;
 const parts=[['input','普通输入'],['output','输出'],['cached','缓存命中']];
 showBox('单价 · '+p.name,`<form id="model-rates"><p>填写人民币元 / 百万 Token。全空表示价格未知。缓存单价留空时按普通输入计算。仅用于本机估算，单价调整不重算旧记录。</p>
 ${p.models.map((m,i)=>`<fieldset><legend>${esc(m)}</legend>
  ${parts.map(([k,label])=>`<label>${label}<input name="${k}${i}" type="number" min="0" max="100000" step="0.001" value="${p.rates?.[m]?.[k]!=null?p.rates[m][k]/1000:''}"></label>`).join('')}
  </fieldset>`).join('')}<p>本地免费服务也需明确填 0。保存分配后生效。</p><button class="btn primary">应用到草稿</button></form>`,true);
 $('#model-rates').onsubmit=ev=>{
  ev.preventDefault();
  const form=new FormData(ev.target),pairs=[];
  for(const [i,m] of p.models.entries()){
   const fields={};
   for(const [k] of parts){
    const v=form.get(k+i);if(v!=='')fields[k]=Math.round(Number(v)*1000)
   }
   if(!Object.keys(fields).length)continue;
   if(fields.input==null||fields.output==null)return toast(m+' 需要同时填写输入和输出单价');
   pairs.push([m,fields])
  }
  p.rates=Object.fromEntries(pairs);closeDialog();markAgentChange()
 }
};
ui['model-log']=async()=>{
 try{
  const {items}=await agentRequest({op:'usage'}),c=agentCatalog,labels=Object.assign({},...Object.values(c.agents));
  const count=v=>v==null?'未返回':v,money=n=>'¥'+(n/1000000).toFixed(6);
  const costs=v=>[v.priced?'已估算 '+money(v.cost):'',v.count>v.priced?(v.count-v.priced)+' 次费用未知':'',v.held!=null?'仍预留 '+money(v.held):''].filter(Boolean).join(' · ')||'费用未知';
  const summary=items.reduce((t,v)=>({count:t.count+v.count,cost:t.cost+(v.cost||0),priced:t.priced+(v.priced||0),held:t.held+(v.held||0)}),{count:0,cost:0,priced:0,held:0});
  const lane={chat:'对话 · 免探索次数',question:'首轮检索 · 免探索次数',study:'寻迹 · 课题',background:'寻迹 · 共享',roam:'巡游'};
  showBox('今日模型请求','<p>按本机日期和发送时单价估算。未返回用量的请求不加入 Token 合计，实际费用以服务商账单为准。</p>'+
   (items.length?'<p><b>'+summary.count+' 次　'+costs(summary)+'</b></p>':'')+
   (items.map(v=>`<section class="panel pad"><strong>${esc(labels[v.kind]||v.kind)} · ${esc(v.status)} ${v.count} 次</strong>
    <p>${esc([c.providers.find(p=>p.id===v.provider)?.name||'原接入',v.model,v.effort,'模型来自'+v.source].join('　'))}</p>
    <small>${esc(lane[v.lane]||'旧记录')}${v.scope?' · '+esc(runs.get(v.scope)?.topic||v.scope):''}${v.reported&&v.reported!==v.model?' · 服务返回 '+esc(v.reported):''}<br>
    输入 ${count(v.input)}　输出 ${count(v.output)}　缓存命中 ${count(v.cached)}　共 ${count(v.total)} Token（${v.known} 次有合计）<br>
    最近发送 ${esc(v.last.replace('T',' '))}　${costs(v)}</small></section>`).join('')||'<p>今天尚无新记录。</p>'),true)
 }catch(e){toast(e.message)}
};

// The textarea remains authoritative, so catalog reads never replace manually configured IDs.
function setupModelCatalog(form){
 const f=form.elements,fetchBtn=form.querySelector('#catalog-fetch'),status=form.querySelector('#catalog-status');
 const panel=form.querySelector('#catalog-browser'),filter=panel.querySelector('input'),list=panel.querySelector('#catalog-options');
 const chosen=()=>uniq(f.models.value.split(/\r?\n/).map(m=>m.trim()).filter(Boolean));
 let serial=0,available=[],max=60,partial=false;
 function sync(){
  const ids=chosen(),defaultPicker=f.initialModel;
  if(defaultPicker){
   const previous=defaultPicker.value;
   defaultPicker.innerHTML=ids.map(id=>option(id,id,previous)).join('');
   defaultPicker.parentNode.hidden=!ids.length
  }
  if(!available.length)return;
  const selected=new Set(ids);
  for(const box of list.querySelectorAll('input'))box.checked=selected.has(box.value);
  status.textContent='读取到 '+available.length+' 个模型，已选 '+ids.length+' / 120。请选择支持对话的模型。'+(partial?'服务仅返回部分可用 ID，可手动补充。':'')
 }
 function render(){
  const q=filter.value.trim().toLowerCase(),rows=available.filter(id=>id.toLowerCase().includes(q));
  list.innerHTML=rows.slice(0,max).map(id=>'<label><input type="checkbox" value="'+esc(id)+'"><span>'+esc(id)+'</span></label>').join('')||
   '<small>没有匹配的模型，可在下方手动输入。</small>';
  if(rows.length>max){
   const more=document.createElement('button');
   more.type='button';more.className='text';more.textContent='继续显示 · 余下 '+(rows.length-max)+' 个';
   more.onclick=()=>{max+=60;render()};list.append(more)
  }
  sync()
 }
 function invalidate(){
  serial++;available=[];panel.hidden=true;status.textContent='';list.replaceChildren();
  fetchBtn.disabled=false;fetchBtn.removeAttribute('aria-busy')
 }
 for(const field of [f.base,f.secret,f.clear])field?.addEventListener('input',invalidate);
 filter.addEventListener('input',()=>{max=60;render()});
 filter.addEventListener('keydown',e=>{if(e.key==='Enter')e.preventDefault()});
 f.models.addEventListener('input',sync);
 list.addEventListener('change',e=>{
  const box=e.target,ids=new Set(chosen());
  if(box.checked&&ids.size>=120){box.checked=false;status.textContent='每个服务最多选择 120 个模型，请先取消一项。';return}
  if(box.checked)ids.add(box.value);else ids.delete(box.value);
  f.models.value=[...ids].join('\n');sync()
 });
 fetchBtn.onclick=async()=>{
  if(!f.base.reportValidity())return;
  invalidate();const request=serial;
  fetchBtn.disabled=true;fetchBtn.setAttribute('aria-busy','true');status.textContent='正在读取模型列表…';
  try{
   const result=form.dataset.practice==='yes'?{models:['demo-chat','demo-reasoner','demo-writer']}:await agentRequest({op:'listModels',revision:agentCatalog.revision,id:form.dataset.id,
    url:f.base.value.trim(),key:f.secret.value.trim(),clearKey:!!f.clear?.checked});
   if(!form.isConnected||request!==serial)return;
   available=result.models;partial=result.partial;max=60;filter.value='';panel.hidden=false;render();
   panel.scrollIntoView({block:'nearest'})
  }catch(e){
   if(form.isConnected&&request===serial)status.textContent=(e.name==='TimeoutError'?'读取超时':e.message)+'。已保留手填内容。'
  }finally{if(request===serial){fetchBtn.disabled=false;fetchBtn.removeAttribute('aria-busy')}}
 };
 sync()
}

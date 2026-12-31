// The editable local profile is authoritative. Every recall builds a disposable projection.
function isPrivateKey(text){
 return /(?:\b(?:api[ _-]?key|password|secret|token|cookie|authorization|sessionid)\s*[:=：]\s*\S+|(?:密码|令牌|密钥|验证码)\s*(?:是|为|[:：=])\s*\S+|bearer\s+\S+|(?:sk-|ghp_|github_pat_|AKIA)[a-z0-9_-]{10,}|-----BEGIN .*PRIVATE KEY)/i.test(text)
}
function memoryNorm(t){return t.normalize('NFKC').toLowerCase().replace(/[\s，。！？,.!?:：]/gu,'')}
function suppressed(text,marks=db.forgotten){
 return marks.includes(memoryMark(text))||marks.includes('n:'+memoryMark(memoryNorm(text)))
}
function retireMemory(v){
 if(v.origin)for(const msg of db.chats){
  if(msg.localId===v.origin||msg.inReplyTo===v.origin)msg.excludeFromContext=true
 }
 db.forgotten=[...new Set([...db.forgotten,memoryMark(v.text),'n:'+memoryMark(memoryNorm(v.text)),
  ...(v.origin?['origin:'+v.origin]:[]),...(v.id?['retired:'+v.id+':'+(v.version||0)]:[])])];
 db.memoryEpoch=(db.memoryEpoch||0)+1;
}
function localRecall(rows,q){
 const query=memoryNorm(q),parts=[...new Set(query.match(/[a-z0-9]+|[\u3400-\u9fff]/g)||[])];
 return rows.map((r,i)=>{
  const s=memoryNorm(r.text);
  let matches=0;
  for(const p of parts)if(s.includes(p))matches++;
  return [i,s.includes(query)?100:matches>=2||parts.some(p=>p.length>=2&&s.includes(p))?matches:0]
 }).filter(t=>t[1]).sort((a,b)=>b[1]-a[1]).slice(0,5)
}
function recallable(v,room){
 return typeof v?.text==='string'&&!v.disabled&&(!v.room||v.room===room)&&!isPrivateKey(v.text)
}
async function retrieveMemories(q,room,select=()=>true){
 const rows=db.memories.filter(v=>recallable(v,room)&&select(v)).map(v=>({id:v.id,text:v.text,version:v.version,category:profileCategory(v),basis:profileSource(v),level:v.level}));
 if(!rows.length||isPrivateKey(q))return {records:[]};
 let engine='本机文字匹配',hits;
 if(isDesk&&db.useMem0!==false){
  try{
   const response=await fetch('/memory-recall',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},body:JSON.stringify({query:q.slice(0,600),rows:rows.map(v=>v.text.slice(0,1200))}),signal:AbortSignal.timeout(24500)});
   const data=await response.json();
   if(!response.ok||!Array.isArray(data.matches))throw Error();
   engine=data.engine;hits=data.matches
  }catch{engine='Mem0 不可用，已使用本机文字匹配'}
 }
 const records=(hits||localRecall(rows,q)).flatMap(([i,score])=>{
  const r=rows[i];
  if(!r||!db.memories.some(m=>m.id===r.id&&m.text===r.text&&r.version===m.version&&recallable(m,room)&&select(m)))return [];
  const exact=memoryNorm(q)&&memoryNorm(r.text).includes(memoryNorm(q));
  const match=exact?'literal':hits?'semantic':'overlap';
  return [{...r,match,score}]
 });
 return {engine,records}
}
function memoryWhy(match){
 return ({semantic:'本机语义匹配',literal:'包含查询原文',overlap:'有相同的字词'})[match]||'与本轮问题相关'
}
function memoryFootprint(v){
 if(!v.memoryUse?.engine||!Array.isArray(v.memoryUse.keys))return '';
 const rows=v.memoryUse.keys.map(([id,version])=>db.memories.find(r=>r.id===id&&(r.version||0)===version&&recallable(r,v.room))).filter(Boolean);
 return '<details class="analysis-note"><summary>'+esc(v.memoryUse.engine)+' · 本轮提供 '+v.memoryUse.keys.length+' 条记忆</summary>'+
 rows.map(r=>'<p>'+esc(r.text)+'</p><small>'+esc([r.source,profileCategory(r),profileSource(r)].join(' · '))+' · '+date(r.at,true)+' · '+memoryWhy(v.memoryUse.matches?.[v.memoryUse.keys.findIndex(([id])=>id===r.id)])+'</small>').join('')+
 (rows.length!==v.memoryUse.keys.length?'<small>已更改、停用或删除的条目不再显示。</small>':'')+'</details>'
}
function memoryPanel(){
 return '<div class="setting">本机 Mem0 语义召回<button role="switch" aria-checked="'+(isDesk&&db.useMem0!==false)+'" '+act('mem-enable')+(isDesk?'':' disabled')+'><i></i></button></div>'+
 '<p>'+(isDesk?'本机 BGE 对本次可用的记忆排序，临时索引用完即清。不可用时回退到文字匹配。':'浏览器离线版使用本机文字匹配。')+'只有允许「在对话中引用记忆和个人追求」后，相关条目才随请求发给所选对话模型。关闭单条引用不会删除原记录。</p>'+
 (db.permissions.personal==='auto'?'<div class="setting">发送前逐条确认记忆<button role="switch" aria-checked="'+!!db.reviewMemory+'" '+act('mem-review')+'><i></i></button></div>':'')+
 memoryOptions()+'<form id="memory-find" class="buttons"><input name="query" type="search" required maxlength="600" placeholder="用一句话查找全局记忆" aria-label="查找全局记忆"><button class="btn">本机查找</button></form><div id="memory-result" aria-live="polite"></div>'
}
ui['mem-enable']=()=>{db.useMem0=db.useMem0===false;db.memoryEpoch=(db.memoryEpoch||0)+1;save();refresh()};
ui['mem-active']=id=>{
 const r=db.memories.find(m=>m.id===id);if(!r)return;
 r.disabled=!r.disabled;db.memoryEpoch=(db.memoryEpoch||0)+1;save();refresh()
};
document.addEventListener('submit',async e=>{
 const form=e.target;if(form.id!=='memory-find')return;
 e.preventDefault();
 const el=$('#memory-result'),q=form.elements.query.value.trim();
 if(!q)return;
 el.textContent='正在本机查找…';
 const r=await retrieveMemories(q,'');
 if(!el.isConnected||form.elements.query.value.trim()!==q)return;
 el.innerHTML='<p>'+esc(r.engine||'本机查找')+' · '+r.records.length+' 条</p>'+r.records.map(m=>row('memory-edit',m.id,m.text,memoryWhy(m.match)+' · '+m.category+' · 编辑记忆')).join('')
});

// Authorize the exact projection after local retrieval. No message body is copied to the grant.
async function memoryGrant(profile,room,epoch,chosen){
 const none={personal:false,records:[]};
 const allowed=()=>db.permissions.personal!=='no'&&(db.memoryEpoch||0)===epoch;
 if(!allowed())return none;
 const records=profile.records;
 if(db.permissions.personal==='auto'&&!db.reviewMemory)return {personal:true,records};
 if(room!==chatRoom||!$('#conversation')||!dlg.open)return none;
 const target=typeof resolveRole==='function'&&agentCatalog?displayAgent(chosen||resolveRole(agentCatalog,'chat')):'本次对话模型';
 const panel=document.createElement('dialog');
 panel.className='qx-memory-grant';
 panel.setAttribute('aria-label','本次对话的个人资料');
 panel.innerHTML='<form method="dialog"><h2>本轮允许引用哪些资料？</h2><p>仅勾选的资料会随问题发送给 '+esc(target)+'。取消勾选不影响本机保存。</p>'+
  '<label><input type="checkbox" name="personal" checked>长期追求与相关手工导图内容</label>'+
  (profile.engine?'<small>'+esc(profile.engine)+' · '+records.length+' 条相关记忆</small>':'')+
  records.map((v,i)=>'<label><input type="checkbox" name="fact" checked value="'+i+'"><span>'+esc(v.text)+(v.match?'<br><small>'+esc(v.category)+' · '+esc(v.basis)+' · '+memoryWhy(v.match)+'</small>':'')+'</span></label>').join('')+
  '<div class="buttons"><button class="btn" value="skip" autofocus>不引用，继续对话</button><button class="btn primary" value="grant">仅引用勾选项</button></div></form>';
 panel.addEventListener('submit',e=>e.stopPropagation());
 document.body.appendChild(panel);
 try{
  await new Promise(resolve=>{panel.addEventListener('close',resolve,{once:true});panel.showModal()});
  if(panel.returnValue!=='grant'||room!==chatRoom||!allowed())return none;
  const data=new FormData(panel.querySelector('form'));
  return {personal:data.has('personal'),records:data.getAll('fact').map(i=>records[+i]).filter(Boolean)}
 }finally{panel.remove()}
}
function memoryHistory(history,granted){
 const keys=new Set(granted.map(r=>r.id));
 const hidden=new Set(db.memories.filter(r=>r.origin&&!keys.has(r.id)).map(r=>r.origin));
 const blocked=new Set(db.forgotten.filter(k=>typeof k==='string'&&k.startsWith('origin:')).map(k=>k.slice(7)));
 return history.filter(v=>!v.memoryCommand&&!v.excludeFromContext&&!hidden.has(v.localId)&&!hidden.has(v.inReplyTo)&&!blocked.has(v.localId)&&!blocked.has(v.inReplyTo)
  &&!v.memoryUse?.keys?.some(([id,version])=>!granted.some(r=>r.id===id&&(r.version||0)===version)))
 .map(v=>({role:v.user?'用户':'一线千寻',text:(v.attachments?'[上一轮附图未随本轮重发] ':'')+(v.partial?String(v.text).slice(-1600):String(v.text).slice(0,1600))}))
}
ui['mem-review']=()=>{db.reviewMemory=!db.reviewMemory;db.memoryEpoch=(db.memoryEpoch||0)+1;save();refresh()};

// A reminder is a separate record. A changed or retired source suspends delivery until reviewed.
const profileKinds=['长期目标','设备与软件','订阅权益','预算','项目','习惯与偏好','学习程度','尝试与教训','其他'];
const profileBasis=['用户自述','明确偏好','推断','待核实'];
const knowledgeLevels=['未指定','接触过','正在学习','已确认熟悉'];
function profileValue(list,v){return list.includes(v)?v:list.at(-1)}
function profileCategory(v){return profileValue(profileKinds,v?.category)}
function profileSource(v){return profileValue(profileBasis,v?.basis||(v?.source==='对话整理'?'推断':'用户自述'))}
function linkedAlerts(id){return id?qxRead('reminders',[]).filter(n=>n.memoryId===id):[]}
function alertStale(n){
 if(!n.memoryId)return false;
 const v=db.memories.find(m=>m.id===n.memoryId);
 return !v||v.disabled||v.version!==n.memoryVersion
}
function memoryOptions(){
 const disabled=new Set(db.noAutoMemory||[]);
 return '<details><summary>允许从对话整理的类别 · '+profileKinds.filter(k=>!disabled.has(k)).length+' / '+profileKinds.length+'</summary><p>只允许从本轮文字中整理。关闭类别不影响直接要求记住的内容和已存条目。推断、待核实的内容先确认。</p>'+
  profileKinds.map(k=>'<div class="setting">'+k+'<button role="switch" aria-checked="'+!disabled.has(k)+'" '+act('mem-category',k)+'><i></i></button></div>').join('')+'</details>'
}
ui['mem-category']=k=>{
 if(!profileKinds.includes(k))return;
 const off=new Set(db.noAutoMemory||[]);if(off.has(k))off.delete(k);else off.add(k);
 db.noAutoMemory=[...off];db.memoryEpoch=(db.memoryEpoch||0)+1;save();refresh()
};
function profileEditor(id){
 const v=db.memories.find(m=>m.id===id);
 if(id&&!v)return toast('这条记忆已被移除');
 const alerts=linkedAlerts(id),original=v?.origin&&db.chats.find(m=>m.localId===v.origin&&!m.excludeFromContext);
 const select=(title,key,options,value)=>'<label>'+title+'<select name="'+key+'">'+options.map(k=>option(k,k,value)).join('')+'</select></label>';
 manageForm('memory-form','长期记忆',input('内容','text',v?.text||'',true)+select('类别','category',profileKinds,profileCategory(v))+
  select('依据','basis',profileBasis,profileSource(v))+select('熟悉程度（仅本人确认）','level',knowledgeLevels,v?.level||knowledgeLevels[0])+
  '<label>可用范围<select name="room">'+option('','当前知识空间内通用',v?.room||'')+
  [...roomOptions()].map(([k,label])=>option(k,label,v?.room)).join('')+
  (v?.room&&!roomOptions().has(v.room)?option(v.room,'原会话（已归档）',v.room):'')+'</select></label>'+
  '<input type="hidden" name="revision" value="'+(v?.version||0)+'">'+
  (v?'<small>'+esc(v.source)+' · 首次记录 '+date(v.created||v.at,true)+' · 更新 '+date(v.at,true)+'</small>':'')+
  (original?'<details><summary>查看当时的用户原话</summary><p>'+esc(original.text)+'</p></details>':'')+
  (alerts.length?'<p>修改后，关联提醒需重新核对时间和依据。</p>'+alerts.map(n=>row('qx-alert',n.id,n.label,date(n.time,true))).join(''):'')+
  (id?button('mem-alert',id,'为这条记忆设提醒','time','text'):''),id)
}
function memoryRemoval(id){
 const alerts=linkedAlerts(id);
 if(!alerts.length)return removeConfirm('删除后不再将这条记忆作为对话背景。',id,'memory-ok');
 showBox('删除记忆与关联提醒','<p>以下 '+alerts.length+' 条提醒依赖这条记忆。保留为独立提醒后，原有时间、通知设置和提醒文字仍会保留。</p>'+
  alerts.map(n=>'<p>'+esc(n.label)+' · '+date(n.time,true)+'</p>').join('')+
  '<div class="buttons">'+button('back','','取消')+button('mem-unlink',id,'删除记忆，保留独立提醒')+button('mem-remove-all',id,'删除记忆和上述提醒','trash','btn danger')+'</div>',false,true);
 dlg.dataset.memoryReview=JSON.stringify(alerts)
}
function removeProfile(id,mode){
 const v=db.memories.find(m=>m.id===id);if(!v)return toast('这条记忆已移除');
 const links=linkedAlerts(id);
 if(links.length&&(!mode||dlg.dataset.memoryReview!==JSON.stringify(links)))return memoryRemoval(id);
 if(links.length)db.reminders=qxRead('reminders',[]).filter(n=>mode!=='drop'||n.memoryId!==id).map(n=>{
  if(n.memoryId===id){delete n.memoryId;delete n.memoryVersion}return n
 });
 retireMemory(v);db.forgotten.push('removed:'+id);db.memories=db.memories.filter(m=>m.id!==id);
 done('已移除记忆')
}
ui['mem-unlink']=id=>removeProfile(id,'keep');
ui['mem-remove-all']=id=>removeProfile(id,'drop');
ui['mem-alert']=id=>ui['qx-alert']('',id);
function reminderSource(n,id){
 const memoryId=n?.memoryId||id;
 const choices=db.memories.filter(m=>!m.disabled&&!isPrivateKey(m.text));
 const absent=memoryId&&!choices.some(m=>m.id===memoryId);
 return '<label>关联记忆<select name="alertMemory">'+option('','独立提醒',memoryId||'')+
  choices.map(m=>option(m.id,short(m.text,46),memoryId)).join('')+
  (absent?'<option value="!" selected>已移除或停用，请重新选择</option>':'')+'</select></label>'+
  (n&&alertStale(n)?'<p role="alert">关联记忆已变更或不可用，提醒已挂起。请重新核对时间和依据后保存。</p>':'')
}
function autoProfile(candidate,q,room,origin){
 if(!candidate||db.permissions.memory==='no'||isPrivateKey(q)||db.forgotten.includes('origin:'+origin))return;
 const legacy=typeof candidate==='string';
 const text=(legacy?candidate:typeof candidate.text==='string'?candidate.text:'').trim();
 const category=profileCategory(candidate),basis=legacy?'推断':profileSource(candidate);
 if(!text||text.length>500||isPrivateKey(text)||suppressed(text)||db.noAutoMemory?.includes(category))return;
 if(!legacy&&(typeof candidate.quote!=='string'||!candidate.quote.trim()||!q.includes(candidate.quote)))return;
 if(db.memories.some(v=>memoryNorm(v.text)===memoryNorm(text)&&(!v.room||v.room===room)))return;
 const check=legacy||basis==='推断'||basis==='待核实'||!q.includes(text)||db.permissions.memory==='ask';
 return proposeMemory(text,'对话整理',room,origin,{category,basis},check)
}

// Compare only the current room and the space-wide profile. A match is never a verdict.
async function proposeMemory(text,source,room,origin,details,check=false){
 const explicit=source==='主动告知',epoch=db.memoryEpoch||0;
 if(!text||isPrivateKey(text)||db.permissions.memory==='no')return false;
 const current=()=>!storageProblem&&!windowConflict&&epoch===(db.memoryEpoch||0)&&db.permissions.memory!=='no'&&
  (explicit||(db.permissions.personal!=='no'&&!db.noAutoMemory?.includes(details.category)&&!suppressed(text)&&!db.forgotten.includes('origin:'+origin)));
 const scope=m=>explicit||m.category===details.category||!m.category||m.category==='其他'||details.category==='其他';
 const available=db.memories.filter(m=>recallable(m,room)&&scope(m));
 if(available.some(m=>memoryNorm(m.text)===memoryNorm(text)))return true;
 if(available.length){
  const profile=await retrieveMemories(text,room,scope);
  if(!current()||room!==chatRoom||!dlg.open||!$('#conversation'))return false;
  const matches=profile.records.filter(m=>m.match==='literal'||(m.match==='semantic'?m.score>=.48:m.score>=3)).slice(0,3);
  if(matches.length){
   const prior=matches.map(m=>structuredClone(db.memories.find(v=>v.id===m.id)));
   const alerts=matches.map(m=>linkedAlerts(m.id));
   const panel=document.createElement('dialog');
   panel.className='qx-memory-grant';panel.setAttribute('aria-label','核对相似记忆');
   panel.innerHTML=`<form method="dialog"><h2 tabindex="-1" autofocus>要更新哪条记忆？</h2>
    <small>${esc(source)} · ${esc(details.basis)}${details.category?' · '+esc(details.category):''}</small><p>${esc(text)}</p>
    <p>${esc(profile.engine)} 找到相似记录。更新会替换旧内容，原有的可用范围不变。</p>
    ${prior.map((m,i)=>`<label><input type="radio" name="prior" value="${i}"><span>更新 · ${esc(m.text)}<br>
    <small>${m.room?'仅当前会话':'整个知识空间'} · ${esc(m.source)} · ${date(m.at,true)} · ${memoryWhy(matches[i].match)}</small>
    ${alerts[i].length?'<br>更新后，'+alerts[i].length+' 条关联提醒将挂起，需重新核对。':''}</span></label>`).join('')}
    <label><input type="radio" name="prior" value="add" checked>保留原记录，另存到当前会话</label>
    <div class="buttons"><button class="btn" value="cancel">不保存</button>
    <button class="btn primary" value="apply">确认保存</button></div></form>`;
   panel.addEventListener('submit',e=>e.stopPropagation());
   document.body.appendChild(panel);
   try{
    await new Promise(resolve=>{panel.addEventListener('close',resolve,{once:true});panel.showModal()});
    if(panel.returnValue!=='apply'||room!==chatRoom||!dlg.open||!$('#conversation'))return false;
    if(!current()||prior.some((m,i)=>!sameData(m,db.memories.find(v=>v.id===m.id))||!sameData(alerts[i],linkedAlerts(m.id)))){
     toast('记忆或提醒已变化，未覆盖原记录');return false
    }
    const choice=panel.querySelector('input:checked').value;
    if(choice!=='add'){
     const m=prior[Number(choice)];
     if(!m||!recallable(m,room))return false;
     return rememberFact(text,source,m.id,m.room||'',origin,
      {...details,room:m.room||'',category:details.category||profileCategory(m),revision:m.version||0})
    }
    check=false
   }finally{panel.remove()}
  }
 }
 if(check&&!confirm('保存到当前会话的长期记忆？\n'+details.category+' · '+details.basis+'\n'+text))return false;
 return current()&&rememberFact(text,source,null,room,origin,details)
}

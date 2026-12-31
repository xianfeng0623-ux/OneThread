// Reconcile independent personal edits against the last revision this window read.
let windowConflict=false,pendingImport=null;
// localStorage has no atomic read-modify-write. Two tabs can both commit revision N.
// Retain a bounded set of local parents to rebase a write absent from the winning branch.
let windowWrites=[];
const commitTrail=x=>Array.isArray(x?.writeTrail)?x.writeTrail.filter(v=>typeof v==='string').slice(-16):[];
function writeVersion(){
 const token=uid(),revision=(Number(db.revision)||0)+1;
 const writeTrail=[...commitTrail(db).slice(-15),token];
 const text=JSON.stringify({...db,revision,writeTrail});
 localStorage.setItem(key,text);
 windowWrites.push({token,base:storedText,revision});
 if(windowWrites.length>4)windowWrites.shift();
 db.revision=revision;db.writeTrail=writeTrail;storedText=text
}
function concurrentBase(remote){
 const prior=windowWrites.at(-1);
 if(!prior||remote.revision-prior.revision>=16)return;
 const trail=commitTrail(remote);
 if(trail.includes(prior.token))return;
 let start=windowWrites.length-1;
 while(start>0&&!trail.includes(windowWrites[start-1].token))start--;
 const base=windowWrites[start].base;
 return base?JSON.parse(base):defaults()
}
const sameData=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function combineWindows(old,mine,theirs){
 const result={...mine},sets=['bookmarks','read','dismissed','liked','collapsed','forgotten','milestones','newsRead'];
 function one(a,b,c){
  if(sameData(b,c)||sameData(c,a))return b;
  if(sameData(b,a))return c;
  throw Error('conflict')
 }
 function mergeRows(a,b,c,get){
  const indexed=v=>new Map(v.map((entry,i)=>[get(entry,i),entry]));
  const x=indexed(a),y=indexed(b),z=indexed(c);
  if(x.size!==a.length||y.size!==b.length||z.size!==c.length)throw Error();
  return [...new Set([...y.keys(),...z.keys()])].map(k=>one(x.get(k),y.get(k),z.get(k))).filter(v=>v!==undefined)
 }
 for(const k of new Set([...Object.keys(mine),...Object.keys(theirs),...Object.keys(old)])){
  const a=old[k],b=mine[k],c=theirs[k];
  if(k==='revision'||k==='writeTrail'){result[k]=theirs[k];continue}
  if(k==='lastGeneral'||k==='lastStudy'||k==='last'||k==='view')continue;
  if(sameData(c,a)||sameData(b,c))continue;
  if(sameData(b,a)){if(c===undefined)delete result[k];else result[k]=c;continue}
  if(sets.includes(k))result[k]=mergeRows(a||[],b||[],c||[],v=>v);
  else if(['notes','tasks','minds','topics','memories','chatRooms','userTrails','reminders','books','follows','journeys','checks','chats','events','calls'].includes(k)){
   result[k]=mergeRows(a||[],b||[],c||[],v=>v.id||v.localId||JSON.stringify(v));
   if(k==='events')result[k]=result[k].sort((x,y)=>y.at-x.at).slice(0,300)
  }else if(['usage','semantic','versions','reviews','decisions','inspections','readingPrefs'].includes(k)){
   result[k]=Object.fromEntries([...new Set([...Object.keys(a||{}),...Object.keys(b||{}),...Object.keys(c||{})])].map(p=>[p,k==='usage'?Math.max(b?.[p]||0,c?.[p]||0):one(a?.[p],b?.[p],c?.[p])]))
  }else result[k]=one(a,b,c)
 }
 return result
}
function absorbWindow(latest,state=null){
 if(latest===storedText)return true;
 try{
  if(!latest)throw Error();
  const remote=JSON.parse(latest),prior=storedText?JSON.parse(storedText):defaults();
  if(remote.restoreId!==prior.restoreId)throw Error();
  const parent=concurrentBase(remote);
   if(state)state.rebased=!!parent;
   const next=combineWindows(parent||prior,db,remote);
  if(!validState(next)||!validateExtensions(next))throw Error();
  db=next;goal=db.goal;mode=db.mode;storedText=latest;windowWrites=[];return true
 }catch{
  windowConflict=true;memory=true;storageProblem='其他窗口也修改了同一记录。可保留本窗口快照，再打开对方的版本。';return false
 }
}
window.addEventListener('storage',e=>{
 if(e.key!==key||storageProblem||isolation.length)return;
 try{
  const raw=localStorage.getItem(key);if(raw===storedText)return;
  const state={},dirty=JSON.stringify(db)!==storedText;
  if(!absorbWindow(raw,state)){storageNotice();return}
  if((dirty||state.rebased)&&JSON.stringify(db)!==raw)save();
  if(!dlg.open&&!document.activeElement?.matches('input,textarea,select')&&['notes','topics','study','trail','day'].includes(page))refresh();
  syncSaved()
 }catch{memory=true;storageNotice()}
});
function dataScope(){
 return '<details class="paper"><summary>数据在哪里 · 更换窗口前看这里</summary><dl><dt>当前浏览器与地址</dt><dd>收藏、笔记、手动研究、导图编辑、历史对话和记忆在个人备份内。离线文件、不同浏览器配置与桌面窗口可能不互通。</dd><dt>只留在本机</dt><dd>文字草稿和还原点随当前浏览器保存，不随个人备份迁移。图片仅在当前窗口临时保留。</dd><dt>一线千寻后台</dt><dd>原始资料、在线研究进度、简报、额度记录、模型配置与密钥由服务单独保存。你勾选的托盘通知另存随机标识、版本、到期与投递时间。清理浏览器数据前请先取消通知。个人备份不能用来恢复后台数据库。</dd></dl></details><div class="buttons">'+button('restore-checkpoint','','上一次导入前','history','text')+button('restore-other','','窗口冲突副本','folder','text')+'</div>'
}
// Store undo points away from localStorage, including when it is nearly full.
async function checkpoint(slot,text){
 const store=await new Promise((resolve,reject)=>{
  const q=indexedDB.open('shiwen-recovery',1);
  q.onupgradeneeded=()=>q.result.createObjectStore('copies');
  q.onerror=q.onblocked=()=>reject(Error());
  q.onsuccess=()=>resolve(q.result)
 });
 try{return await new Promise((resolve,reject)=>{
  const tx=store.transaction('copies',text?'readwrite':'readonly'),s=tx.objectStore('copies');
  const q=text?s.put({at:now(),text},slot):s.get(slot);
  tx.onabort=tx.onerror=()=>reject(Error());tx.oncomplete=()=>resolve(q.result)
 })}finally{store.close()}
}
ui['keep-both']=async()=>{
 const copy=JSON.stringify(db);
 try{
  await checkpoint('other',copy);
  if(JSON.stringify(db)!==copy)return toast('窗口仍有改动，请再试一次');
  location.reload()
 }catch{download('一线千寻窗口副本.json',copy);alert('浏览器不能保存还原点。已请求导出窗口副本，请检查下载。')}
};
for(const slot of ['checkpoint','other'])ui['restore-'+slot]=async()=>{
 try{
  const snap=await checkpoint(slot);
  if(!snap)return toast('还没有这类本机副本');
  previewPortable(snap.text,'本机快照 · '+new Date(snap.at*1000).toLocaleString('zh-CN'))
 }catch{toast('无法读取本机副本')}
};
const backupCompress=2*1024*1024,backupLimit=64*1024*1024;
function parsePortable(text){
 let raw;try{raw=JSON.parse(text)}catch{throw Error('文件损坏或不是 JSON')}
 if(!raw||raw.schema!==1)throw Error('不支持的备份版本，请选择版本 1 的个人备份');
 const state={...defaults(),...raw};
 let valid=false;
 try{valid=validState(state)&&validateExtensions(state)&&['topics','liked','collapsed'].every(k=>Array.isArray(state[k]))&&state.topics.every(t=>typeof t.name==='string'&&/^m[a-z0-9]+$/.test(t.id)&&typeof t.parent==='string')&&state.userTrails.every(t=>/^u[a-z0-9]+$/.test(t.id))&&state.tasks.every(t=>/^[a-zA-Z0-9_-]+$/.test(t.id))&&[...state.chats||[],...state.memories||[]].every(x=>typeof x.text==='string')}catch{}
 for(const k of ['books','reminders','milestones']){
  if(!(k in state))continue;
  const list=state[k],str=x=>typeof x==='string';
  if(!Array.isArray(list)||!list.every(r=>k==='milestones'?str(r):r&&str(r.id)&&(k==='reminders'?
   str(r.label)&&str(r.source)&&Number.isFinite(r.time):str(r.title)&&str(r.author)&&str(r.kind)&&str(r.body)&&Number.isFinite(r.at)&&(!r.url||/^https?:\/\//i.test(r.url)))))valid=false;
 }
 if(!Array.isArray(state.newsRead??[])||!(state.newsRead||[]).every(k=>typeof k==='string'))valid=false;
 if(!Array.isArray(state.follows??[])||!(state.follows||[]).every(validFollow))valid=false;
 if(state.books&&!state.books.every(validLongBook))valid=false;
 if(!Array.isArray(state.forgotten??[])||!(state.forgotten||[]).every(x=>Number.isInteger(x)||typeof x==='string'))valid=false;
 if(!valid)throw Error('备份中的个人记录结构损坏，原数据未修改');
 return state
}
async function backupText(file){
 const zipped=file.name.endsWith('.gz');
 if(file.size>backupLimit)throw Error('文件超过 64 MiB 读取上限');
 if(!zipped)return file.text();
 const reader=file.stream().pipeThrough(new DecompressionStream('gzip')).getReader();
 let size=0,parts=[];
 while(true){
  const {value,done}=await reader.read();if(done)break;
  if((size+=value.byteLength)>backupLimit){await reader.cancel();throw Error('解压后超过 64 MiB 上限')}
  parts.push(value)
 }
 return new Blob(parts).text()
}
async function downloadSettings(){
 try{
  const text=JSON.stringify(db);parsePortable(text);
  let file=new Blob([text]),name='一线千寻个人记录.json';
  if(file.size>backupLimit)throw Error('备份超过 64 MiB，请先归档长对话');
  if(file.size>=backupCompress&&typeof CompressionStream==='function'){
   file=await new Response(file.stream().pipeThrough(new CompressionStream('gzip'))).blob();
   name+='.gz';
   if(await backupText(new File([file],name))!==text)throw Error('压缩自检失败')
  }
  download(name,file);return true
 }catch(e){toast(e.message);return false}
}
// A restore must not silently reauthorize old memories or replay retired messages.
function preserveRetirements(state){
 const localMarks=new Set(db.forgotten||[]);
 const marks=new Set([...localMarks,...(state.forgotten||[])]);
 const excluded=new Set((db.chats||[]).filter(m=>m.excludeFromContext&&m.localId).map(m=>m.localId));
 for(const k of marks)if(typeof k==='string'&&k.startsWith('origin:'))excluded.add(k.slice(7));
 const current=new Map(db.memories.filter(m=>m.id).map(m=>[m.id,m]));
 let retired=0,corrected=0,disabled=0;
 const keep=[];
 for(const m of state.memories||[]){
  const local=current.get(m.id);
  const oldText=localMarks.has(memoryMark(m.text))||localMarks.has('n:'+memoryMark(memoryNorm(m.text)));
  const superseded=local&&(local.version||0)>(m.version||0);
  if(superseded||marks.has('removed:'+m.id)||marks.has('retired:'+m.id+':'+(m.version||0))||oldText&&(!local||local.text!==m.text)){
   if(m.origin)excluded.add(m.origin);
   if(local){keep.push({...local});corrected++}
   else retired++;
   continue
  }
  if(local?.disabled&&!m.disabled){m.disabled=true;disabled++}
  keep.push(m)
 }
 for(const msg of state.chats||[]){
  if(excluded.has(msg.localId)||excluded.has(msg.inReplyTo))msg.excludeFromContext=true
 }
 state.memories=keep;
 state.forgotten=[...marks];
 state.memoryEpoch=(db.memoryEpoch||0)+1;
 if(db.useMem0===false)state.useMem0=false;
 if(db.reviewMemory)state.reviewMemory=true;
 state.noAutoMemory=uniq([...(Array.isArray(state.noAutoMemory)?state.noAutoMemory:[]),...(db.noAutoMemory||[])]);
 return {retired,corrected,disabled}
}
function previewPortable(text,label,appendixToken=""){
 const state=parsePortable(text);
 const protectedItems=preserveRetirements(state);
 for(const k of ['books','reminders','milestones'])if(!(k in state))state[k]=qxRead(k,[]);
 state.reminders=state.reminders.map(n=>({...n,notify:false,trayToken:undefined}));
 if(!('follows' in state))state.follows=db.follows||[];
 state.trayClient=db.trayClient;
 state.view={};state.permissions=Object.fromEntries(Object.keys(access).map(k=>[k,db.permissions[k]==='no'||state.permissions?.[k]==='no'?'no':'ask']));
 if(appendixToken){
  for(const m of state.minds||[])if(!m.live&&m.track){
   m.track=false;m.journal.unshift({at:now(),note:'恢复前已开启本机追踪，等待重新开启'})
  }
  state.appendixReceipt=appendixToken
 }
 pendingImport={state,prev:storedText,appendixToken};
 const rows={minds:'导图',notes:'笔记',tasks:'手动课题',bookmarks:'收藏',topics:'主题',chats:'对话消息',memories:'记忆',books:'深度文章',follows:'关注变化',reminders:'个人提醒',milestones:'重要标记'};
 showBox('检查备份','<p>'+esc(label)+'</p>'+(appendixToken?'<p>将替换本空间的笔记、导图、任务、阅读记录、个人提醒与标记等附卷内容。聊天、长期记忆、模型与用量保持原样。本机导图追踪需重新开启，依赖缺失记忆的提醒保持挂起。</p>':'')+'<div class="review-table"><table><thead><tr><th>个人记录</th><th>当前</th><th>导入后</th></tr></thead><tbody>'+Object.keys(rows).map(k=>'<tr><th>'+rows[k]+'</th><td>'+(db[k]?.length||0)+'</td><td>'+(state[k]?.length||0)+'</td></tr>').join('')+'</tbody></table></div><p>保留当前遗忘记录，跳过已删除记忆 '+protectedItems.retired+' 条，沿用新版 '+protectedItems.corrected+' 条，保持停用 '+protectedItems.disabled+' 条。</p><p>导入后重置视图。保留已禁止的权限，其他授权改为每次询问，系统通知需重新开启。旧版缺少的提醒、文章和标记沿用当前记录。后台数据库与密钥保持原样。先自动保存本机还原点，可从设置撤销。</p>'+button('confirm-import','','确认导入','','btn primary'))
}
async function importFile(file){
 pendingImport=null;
 try{previewPortable(await backupText(file),file.name)}
 catch(e){toast(e instanceof TypeError?'文件损坏或解压失败':e.message)}
 finally{if($('#file'))$('#file').value=''}
}
async function applyPortable(){
 if(!pendingImport||memory)return toast('请先处理保存问题');
 if(roomRuns.size)return toast('请等待本轮对话结束');
 const {state,prev,appendixToken}=pendingImport,copy=JSON.stringify(db);
 if(prev!==storedText||prev!==localStorage.getItem(key))return toast('预览期间数据已变更，请重新选择备份');
 try{await checkpoint('checkpoint',copy)}catch{return toast('无法写入还原点，已取消导入')}
 if(JSON.stringify(db)!==copy||prev!==localStorage.getItem(key))return toast('记录刚刚更新，请重新检查备份');
 const prior=db;pendingImport=null;state.restoreId=uid();state.revision=db.revision;db=state;
 goal=db.goal;mode=db.mode;normalize();
 if(!save()){db=prior;goal=db.goal;mode=db.mode;storageNotice();return}
 if(appendixToken){
  try{await vaultRequest('finish-appendix',null,null,{token:appendixToken})}
  catch{alert('个人记录已保存。暂存附卷尚未清理，可在研究库快照中重试清理。')}
 }
 location.reload()
}

// Whitelist local records only. Never serialize chat, model selection or browser grants here.
const appendixLists='notes tasks minds bookmarks read dismissed liked topics collapsed userTrails journeys books milestones reminders follows newsRead forgotten'.split(' ');
const appendixObjects=['reviews','versions','inspections'];
function appendixData(){
 if(memory||storageProblem||isolation.length||roomRuns.size||mindBusy.size||!save())throw Error('请先结束对话和导图操作，并确认个人记录已经保存');
 const copy={schema:1};
 for(const k of appendixLists)copy[k]=db[k]||[];
 for(const k of appendixObjects)copy[k]=db[k]||{};
 copy.reminders=copy.reminders.map(n=>({...n,notify:false,trayToken:undefined}));
 const text=JSON.stringify(copy);
 if(new Blob([text]).size>16*1024*1024)throw Error('个人记录超过 16 MiB，请改用单独导出');
 parsePortable(text);
 return JSON.parse(text)
}
ui['vault-preview']=async token=>{
 pendingImport=null;
 try{
  const result=await vaultRequest('preview-appendix',null,null,{token});
  if(result.token!==token||!result.state||memory||!save())throw Error('无法合并附卷，请确认目标空间保存正常');
  const next={...db};
  for(const k of [...appendixLists,...appendixObjects])next[k]=result.state[k];
  previewPortable(JSON.stringify(next),'本机联合快照 · '+result.id,token)
 }catch(e){toast(e.message)}
};
ui['vault-finish']=async token=>{
 if(db.appendixReceipt!==token)return;
 try{await vaultRequest('finish-appendix',null,null,{token});ui['vault-list']()}
 catch(e){toast(e.message)}
};
async function vaultRequest(op,id,name,fields={}){
 const response=await fetch('/research-backup',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},body:JSON.stringify({op,id,name,...fields})});
 if(!response.ok)throw Error('当前后台未提供本地快照功能');
 const v=await response.json();if(v.error)throw Error(v.error);return v
}
for(const action of ['list','verify','restore','create','create-paired','restore-space'])ui['vault-'+action]=async id=>{
 let name;
 if(action==='restore-space'){
  name=prompt('恢复到全局暂停的新空间，跨课题经验授权清空。联合快照的个人附卷需在新空间另行确认导入。平台授权、模型配置和密钥不复制。请输入新空间名称。','恢复副本 '+id.slice(0,15))?.trim();
  if(!name)return
 }
 if(action==='restore'&&!confirm('仅恢复至本机独立目录，保留原库。继续？'))return;
 if(action==='create'&&!confirm('快照中可能包含个人资料、研究原文和授权的群消息，保存在本机。确认创建？'))return;
 if(action==='create-paired'&&!confirm('研究库可能含原文和已授权群消息，数据库文件未加密。个人附卷含笔记、导图、手动课题、收藏、文章、阅读记录、提醒与遗忘标记，在本机用 Windows 用户密钥加密。聊天与个人记忆内容不包括在内。确认一起保存？'))return;
 showBox('研究库快照','<p id="vault-work">正在处理，请稍候…</p>');
 const el=$('#vault-work');
 try{
  const result=await vaultRequest(action,id,name,action==='create-paired'?{personal:appendixData()}:{});
  if(!el?.isConnected)return;
  const info=result.info;
  if(!info)return showBox('研究库快照',(result.pending?(db.appendixReceipt===result.pending?button('vault-finish',result.pending,'已保存，清理暂存附卷'):button('vault-preview',result.pending,'检查并导入个人附卷','folder','btn primary')):'')+'<p>研究快照保存后台课题、调查记录、证据、暂停状态和用量账本。联合快照还在本机加密保存笔记、手改导图、收藏、阅读与提醒。聊天和个人记忆请单独导出。平台凭据、原巡游视频库和模型接入配置需另行保管。</p><p>请先暂停后台并等待任务收尾。恢复会生成独立副本，不覆盖当前库，也不启动研究。</p><small>'+esc(result.path)+'</small><div class="buttons">'+button('control-open','','后台状态','settings')+button('vault-create','','仅研究快照','add')+button('vault-create-paired','','创建联合快照','add','btn primary')+'</div>'+result.ids.map(k=>row('vault-verify',k,k.slice(0,4)+'/'+k.slice(4,6)+'/'+k.slice(6,8)+'　'+k.slice(9,11)+':'+k.slice(11,13)+':'+k.slice(13,15),'检查完整性与记录数量')).join(''));
  const a=info.files['investigation/research.sqlite'].rows,b=info.files['model-usage.sqlite'].rows;
  const extra=info.files['personal.dpapi']?.rows;
  const report=extra?'个人附卷含 '+extra.notes+' 条笔记、'+extra.minds+' 张导图、'+extra.reminders+' 条提醒。':'';
  if(result.space)return showBox('研究库已恢复',`<h3>${esc(result.space.name)}</h3>
    <p>新空间已全局暂停。共 ${a.jobs} 项研究，${a.paused} 项原本暂停，${a.docs} 条原始资料，${b.uses} 条用量记录。</p>
    <p>原空间保持不变。${extra?report+'打开新空间后，在设置的研究库快照中检查并导入个人附卷。':'个人记录可在新空间单独导入。'}运行前请核对平台授权、任务和模型费用。</p>
    <div class="buttons">${button('space-open',result.space.id,'打开新空间','folder','btn primary')}${button('spaces','','管理空间','settings')}</div>`);
  showBox(action==='restore'?'已恢复到独立目录':'完整性检查通过','<p>'+esc(info.created.replace('T',' '))+'　·　'+(a.hold?'全局暂停':'未全局暂停')+'</p><p>课题 '+a.jobs+' 项，其中暂停 '+a.paused+' 项。原始资料 '+a.docs+' 条，巡游 '+(a.roam||0)+' 条，用量记录 '+b.uses+' 条。'+report+'</p><p style="overflow-wrap:anywhere">'+esc(result.path)+'</p><div class="buttons">'+button('vault-list','','全部快照','history')+(action==='restore'?'':button('vault-restore',info.id,'恢复到新目录','folder')+button('vault-restore-space',info.id,'恢复到新空间','library','btn primary'))+'</div>')
 }catch(e){if(el.isConnected)el.textContent=e.message}
};

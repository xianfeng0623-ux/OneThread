// History, drafts and requests are keyed by room. Attachments never enter localStorage.
const chatDrafts=new Map(),roomRuns=new Map();
function generalRooms(){
 if(!Array.isArray(db.chatRooms))db.chatRooms=[{id:'general',name:'通用对话'}];
 db.chatRooms=db.chatRooms.filter(r=>r&&typeof r.name==='string'&&/^(general|chat_[a-z0-9]+)$/.test(r.id));
 if(!db.chatRooms.length)db.chatRooms.push({id:'chat_'+uid(),name:'通用对话'});
 return db.chatRooms
}
function generalRoom(id){return generalRooms().find(r=>r.id===id)}
function lastGeneral(){return generalRoom(db.lastGeneral)?.id||generalRooms()[0].id}
function switchDraft(oldRoom,nextRoom){
 const t=$('#speak textarea');
 if(t&&oldRoom!==nextRoom)chatDrafts.set(oldRoom,{text:t.value,files:chatFiles,mode:fileMode,source:chatSource});
 const d=chatDrafts.get(nextRoom);
 if(nextRoom!==oldRoom){
  chatFiles=d?.files||[];fileMode=d?.mode||'image'
 }
 if(generalRoom(nextRoom)){db.lastGeneral=nextRoom;save()}
 restoreChatModel(nextRoom);talking=roomRuns.has(nextRoom);
 return d
}
function sessionButtons(){
 return button('chat-create','','新会话','add','btn new-room')+
  (generalRoom(chatRoom)?ib('chat-manage','','edit','管理会话 · 改名或删除'):ib('chat-clean','','trash','清空当前对话'))
}
function drawRoomPicker(){
 const picker=$('.chat-room');if(picker)picker.outerHTML=roomPicker()
}
function selectChat(id){
 if(decoding){drawRoomPicker();return toast('请等图片处理完成')}
 chatWindow('','',id)
}
document.addEventListener('change',e=>{if(e.target.id==='chat-room')selectChat(e.target.value)});
document.addEventListener('input',e=>{if(e.target.matches('#speak textarea'))chatDrafts.set(chatRoom,{text:e.target.value})});
dlg.addEventListener('close',()=>{if(!dlg.open)for(const d of chatDrafts.values()){delete d.files;delete d.mode;delete d.source}});
function dropThread(id){
 for(const v of chatHistory(id))pendingPictures.delete(v.picId);
 db.chats=db.chats.filter(v=>roomOf(v)!==id);chatDrafts.delete(id);objectDrafts.delete(id);try{localStorage.removeItem('shiwen.text.1.chat:'+id)}catch{}
}
function sessionSaved(){
 save();if(memory)toast('会话变动未写入本机，请导出备份')
}
Object.assign(ui,{
 'chat-create':()=>{
  if(decoding)return toast('请等图片处理完成');
  const id='chat_'+uid();let i=1;
  while(generalRooms().some(r=>r.name==='新会话 '+i))i++;
  generalRooms().unshift({id,name:'新会话 '+i,auto:true});
  selectChat(id);sessionSaved()
 },
 'chat-manage':()=>{
  const r=generalRoom(chatRoom);if(!r)return;
  showBox('管理会话',`<form id="session-form" data-key="${r.id}">
   ${input('会话名称','title',r.name)}
   <small>${chatHistory(chatRoom).length} 条消息 · 清空或删除只影响本会话的消息，长期记忆在设置中单独管理。</small>
   <div class="branch-actions">${button('chat-clean','','清空消息','','text')+button('chat-delete','','删除会话','trash','text')}<span></span><button class="btn primary">保存</button></div>
  </form>`,false,true);
  const t=$('#session-form input');t.maxLength=60;t.select()
 },
 'chat-delete':()=>{
  const r=generalRoom(chatRoom);if(!r||$('#session-form')?.dataset.key!==chatRoom)return;
  if(talking)return toast('请等本会话回复结束');
  if(!confirm('删除会话「'+r.name+'」和其中的消息？其他会话不会受影响。'))return;
  dropThread(chatRoom);if(db.roomModels)delete db.roomModels[chatRoom];db.chatRooms=db.chatRooms.filter(x=>x.id!==chatRoom);
  selectChat(lastGeneral());sessionSaved()
 },
 'chat-clean':()=>{
  if(talking)return toast('请等本会话回复结束');
  if(!confirm('清空当前会话的消息？长期记忆单独管理。'))return;
  dropThread(chatRoom);sessionSaved();if($('#session-form'))backBox();fillChat()
 }
});
document.addEventListener('submit',e=>{
 const f=e.target;if(f.id!=='session-form')return;
 e.preventDefault();const r=generalRoom(f.dataset.key),name=f.elements.title.value.trim();
 if(!r||!name)return toast('请填写会话名称');
 r.name=name;r.auto=false;sessionSaved();backBox();drawRoomPicker()
});
function startRoomTurn(room,q){
 const state={label:'整理对话上下文',since:Date.now()};
 roomRuns.set(room,state);
 const r=generalRoom(room);
 if(r?.auto){const title=short(q.replace(/\s+/g,' '),24);let i=2;r.name=title;while(generalRooms().some(x=>x!==r&&x.name===r.name))r.name=title+' · '+i++;r.auto=false}
 chatDrafts.delete(room);talking=true;drawRoomPicker();
 state.timer=setInterval(()=>displayTurn(room),1000);
 return state
}
function displayTurn(room){
 const state=roomRuns.get(room),node=$('#chat-progress');
 if(state&&room===chatRoom&&node){
  node.textContent=state.label+' · '+Math.floor((Date.now()-state.since)/1000)+' 秒';
  renderTrace(state,node)
 }
}
function finishTurn(room){
 clearInterval(roomRuns.get(room)?.timer);roomRuns.delete(room);
 talking=roomRuns.has(chatRoom);drawRoomPicker();save();
 if(room===chatRoom){fillChat();if(memory)toast('本机无法保存本轮记录，请导出备份')}
}

// The live trace is local to this window, never part of db or a model prompt.
const answerTraces=new Map();
document.addEventListener('change',e=>{
 if(e.target.id!=='qx-thinking')return;
 const enabled=e.target.checked;
 if(!qxWrite('showThinking',enabled))return;
 if(!enabled){
  answerTraces.clear();
  for(const s of roomRuns.values())s.reasoning='';
  for(const el of $$('.model-thinking'))el.remove()
 }
});
function rememberTrace(room,id){
 const state=roomRuns.get(room);
 if(!state?.reasoning||!qxRead('showThinking',false))return;
 if(answerTraces.size>=15)answerTraces.delete(answerTraces.keys().next().value);
 answerTraces.set(id,state.reasoning)
}
function traceHTML(id){
 const v=answerTraces.get(id);
 return v&&qxRead('showThinking',false)?'<details class="analysis-note model-thinking"><summary>模型返回的思考过程 · 仅本窗口</summary><p>'+esc(v)+'</p></details>':''
}
function renderTrace(state,node){
 if(!state.events)return;
 let el=node.parentElement.querySelector('.live-trace');
 if(!el){el=document.createElement('div');el.className='live-trace';node.after(el)}
 const box=$('#conversation'),end=box&&box.scrollHeight-box.clientHeight-box.scrollTop<65;
 const desc=state.events.map(v=>'<li>'+esc(v.name)+' · '+(v.done?(v.failed?'读取失败':'已读取 '+v.count+' 条'):'读取中')+'</li>').join('');
 if(!el.firstChild)el.innerHTML='<ol></ol>';
 const list=el.querySelector('ol');if(list.dataset.rev!==String(state.rev)){list.innerHTML=desc;list.dataset.rev=state.rev}
 if(state.reasoning&&qxRead('showThinking',false)){
  let text=el.querySelector('p');
  if(!text){el.insertAdjacentHTML('beforeend','<details open class="analysis-note model-thinking"><summary>模型返回的思考过程</summary><p></p></details>');text=el.querySelector('p')}
  const atEnd=text.scrollHeight-text.clientHeight-text.scrollTop<36;
  text.textContent=state.reasoning;if(atEnd)text.scrollTop=text.scrollHeight
 }
 if(end)box.scrollTop=box.scrollHeight
}
async function readChatProgress(response,room){
 const reader=response.body.pipeThrough(new TextDecoderStream()).getReader(),s=roomRuns.get(room)||{};
 let pending='',turn=0,last=-500;
 s.events=[];s.rev=0;s.reasoning='';
 try{
  while(true){
   const {value,done}=await reader.read();if(done)break;
   pending+=value;
   const lines=pending.split('\n');pending=lines.pop();
   for(const line of lines){
    if(!line)continue;
    const v=JSON.parse(line);
    if(v.event==='result')return v.result;
    if(v.event==='model'){s.label='千寻正在分析 · 第 '+(++turn)+' 轮'}
    if(v.event==='thinking'&&qxRead('showThinking',false)){
     if(s.reasonTurn!==turn){s.reasoning+=(s.reasoning?'\n\n':'')+'第 '+turn+' 轮\n';s.reasonTurn=turn}
     s.reasoning=(s.reasoning+v.text).slice(-24000)
    }
    if(v.event==='tool'){s.events[v.index]={name:v.name};s.label='调用工具 · '+v.name;s.rev++}
    if(v.event==='read'&&s.events[v.index]){
     Object.assign(s.events[v.index],v,{done:true});s.rev++;s.label='正在核对工具结果'
    }
    if(v.event!=='thinking'||performance.now()-last>90){displayTurn(room);last=performance.now()}
   }
  }
 }finally{reader.releaseLock()}
 throw Object.assign(Error('对话传输中断，未收到最终答复，请重试。'),{name:'TraceInterrupted'})
}

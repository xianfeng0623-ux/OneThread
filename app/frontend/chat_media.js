// Attachments are session-only. Never put image data in db, localStorage or chat history.
let chatFiles=[],fileMode='image';
const pendingPictures=new Map();
function composeMedia(){
 return isDesk?`<div id="chat-media" hidden></div><input id="chat-files" hidden type="file" accept="image/png,image/jpeg,image/webp" multiple>`:''
}
function viewUploads(){
 const panel=$('#chat-media');if(!panel)return;
 panel.hidden=!chatFiles.length;
 const direct=fileMode==='image';
 panel.innerHTML=!chatFiles.length?'':`<div class="image-settings"><select id="picture-mode" aria-label="图片发送方式">${option('image','看图分析',fileMode)+option('text','本机识字',fileMode)}</select><small>${direct?'发送图片给当前模型，可分析画面和文字':'仅发送下方可编辑文字，图片留在本机'}</small></div>
 <div class="preview-grid">${chatFiles.map((f,i)=>`<div class="file-entry"><img src="${f.data}" alt="附件 ${i+1}">${direct?'<span>图片 '+(i+1)+'</span>':f.busy?'<span role="status">本机识字中…</span>':`<textarea data-pic="${f.id}" maxlength="6000" aria-label="图片 ${i+1} 识别结果" placeholder="${esc(f.error||'没识别到文字，可补写或切换看图分析')}">${esc(f.text)}</textarea>`}${ib('file-remove',f.id,'close','移除图片 '+(i+1))}</div>`).join('')}</div>`;
 panel.inert=talking
}
async function preparePicture(file){
 if(!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>20*1024*1024)throw Error('请用 20 MB 内的 PNG、JPEG 或 WebP 图片');
 const source=await createImageBitmap(file);
 try{
  const ratio=Math.min(1,2220/Math.max(source.width,source.height));
  const c=document.createElement('canvas');
  c.width=Math.max(1,Math.round(source.width*ratio));c.height=Math.max(1,Math.round(source.height*ratio));
  const ctx=c.getContext('2d',{alpha:false});ctx.fillStyle='#fff';ctx.fillRect(0,0,c.width,c.height);
  ctx.drawImage(source,0,0,c.width,c.height);
  let data=c.toDataURL('image/jpeg',.92);
  if(data.length>4450000)data=c.toDataURL('image/jpeg',.73);
  if(data.length>4450000)throw Error('附件太大，请先裁剪');
  return {id:uid(),data,busy:false,text:'',error:''}
 }finally{source.close()}
}
async function readPicture(f){
 if(f.busy||f.done)return;
 f.busy=true;viewUploads();
 try{
  const res=await fetch('/chat-ocr',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},body:JSON.stringify({image:f.data}),signal:AbortSignal.timeout(50000)});
  const v=await res.json();
  f.text=v.text||'';f.error=v.error||'';f.done=true
 }catch{f.error='本机识字失败，可改用看图分析'}
 finally{f.busy=false;if(chatFiles.includes(f)&&fileMode==='text')viewUploads()}
}
let decoding=0;
async function addPictures(files){
 if(!isDesk||talking)return;
 const room=chatRoom,batch=chatFiles;
 for(const file of files){
  if(batch.length+decoding>=4){toast('每次最多添加 4 张图片');break}
  decoding++;
  try{
   const f=await preparePicture(file);
   if(room!==chatRoom||batch!==chatFiles||!dlg.open||!$('#speak'))break;
   batch.push(f);viewUploads();
   if(fileMode==='text')readPicture(f)
  }catch(e){toast(e.message||'图片读取失败')}
  finally{decoding--}
 }
}
ui['chat-picture']=()=>{if(!talking)$('#chat-files')?.click()};
ui['chat-reuse']=key=>{
 if(talking)return;
 const images=pendingPictures.get(key);
 if(!images)return toast('图片已释放，请重新添加');
 if(images.length+chatFiles.length>4)return toast('请先移除部分图片');
 const added=images.map(data=>({data,id:uid(),busy:false,text:''}));
 chatFiles.push(...added);viewUploads();
 if(fileMode==='text')added.forEach(readPicture);
 $('#speak textarea')?.focus()
};
ui['file-remove']=key=>{if(talking)return;chatFiles=chatFiles.filter(x=>x.id!==key);viewUploads()};
document.addEventListener('change',e=>{
 if(e.target.id==='chat-files'){const batch=Array.from(e.target.files);e.target.value='';addPictures(batch)}
 if(e.target.id==='picture-mode'){fileMode=e.target.value;viewUploads();if(fileMode==='text')chatFiles.forEach(readPicture)}
});
document.addEventListener('input',e=>{
 if(e.target.dataset.pic){const f=chatFiles.find(x=>x.id===e.target.dataset.pic);if(f)f.text=e.target.value}
});
document.addEventListener('paste',e=>{
 if(!dlg.open||!$('#chat-media')||e.target.dataset.pic)return;
 const images=Array.from(e.clipboardData?.files||[]).filter(f=>f.type.startsWith('image/'));
 if(images.length){e.preventDefault();addPictures(images)}
});
for(const type of ['dragover','drop'])dlg.addEventListener(type,e=>{
 if(!$('#chat-media')||!e.dataTransfer.types.includes('Files'))return;
 e.preventDefault();if(type==='drop')addPictures(Array.from(e.dataTransfer.files))
});
dlg.addEventListener('close',()=>{if(!dlg.open){chatFiles=[];fileMode='image';pendingPictures.clear()}});
function chatText(s){
 return esc(s||'').replace(/\*\*([^\n*]{1,160})\*\*/g,'<strong>$1</strong>').replace(/`([^`\n]{1,160})`/g,'<code>$1</code>')
}
function answerBlock(v,latest=true,objectCache){
 const refs=(v.refs||[]).filter(k=>byId[k]);
 const summary=v.summary?`<details class="analysis-note" open><summary>分析摘要${v.seconds?'　·　'+v.seconds+' 秒':''}</summary><p>${chatText(v.summary)}</p></details>`:'';
 const cut={length:'达到输出上限',stream:'传输中断',format:'答复格式不完整'}[v.partial];
 const more=cut?'<div class="buttons"><small>'+esc(cut)+'，已保留收到的正文。</small>'+(latest?button('chat-continue',v.localId,'继续回答','next','btn'):'')+'</div>':'';
 const images=pendingPictures.get(v.picId);
 return `<div class="bubble ${v.user?'mine':''}"><small>${esc(v.user?'我':v.via)}${v.at?' · '+date(v.at,true):''}</small>
 ${images?`<div class="sent-images">${images.map(s=>'<img alt="本次对话图片" src="'+s+'">').join('')}${button('chat-reuse',v.picId,'再次附图','picture','text')}</div>`:''}
 ${v.attachments?'<small>'+v.attachments+' 张图片 · '+(v.imageMode==='image'?'看图分析':'本机识字')+'</small>':''}
 ${objectHistory(v,objectCache)}${memoryFootprint(v)}${traceHTML(v.localId)}${summary}<p>${chatText(v.text)}</p>${more}${mapExtras(v,latest)}${chatExtras(v,latest)}${chatBookAction(v)}
 ${refs.map(k=>button('evidence',k,byId[k].name,'link','chip')).join('')}</div>`
}


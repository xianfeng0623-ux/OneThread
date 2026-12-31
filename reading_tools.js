// Readable summaries leave source quotations and the research database intact.
function publicFinding(f){
 const refs=f.support||[],against=f.against||[],source=new Set(refs.map(x=>x.thread||x.url||x.key)).size;
 const corrected=against.length&&/自我更正|自行更正|自己改口|同一(?:位)?(?:作者|评论者|用户).{0,40}(?:改口|更正|反驳|否定)/.test(f.why||'');
 let statement=f.statement||'',why='';
 const cut=statement.match(/(?:(?:将于|预计于|拟于|计划于)\s*|(?=20\d\d[年.\/-]\d{1,2}[月.\/-]\d{1,2}日?\s*(?:下线后|停用后|到期后|终止后)))(20\d\d)[年.\/-](\d{1,2})[月.\/-](\d{1,2})日?/);
 if(cut){
  const deadline=new Date(+cut[1],+cut[2]-1,+cut[3]+1);
  if(deadline.getTime()<=Date.now()){
   statement='原文所述计划日期已过，执行情况待核实。'+statement.replace(cut[0],'原计划于'+cut[1]+'年'+Number(cut[2])+'月'+Number(cut[3])+'日');
  }
 }
 if(corrected){
  statement='原作者后来更正了先前的说法。更正原话「'+short(against[0].quote,55)+'」。原说法仅供对照，不能据此下结论。';
  why='两次表述来自同一作者。请同时查看原话和下方更正。'
 }else if(against.length)why='不同材料给出了相反说法。请先核对时间、对象和适用条件。';
 else if(!refs.length)why='还没有可核对的引文。';
 else if(source<=1&&refs.length>1)why=refs.length+' 段引文来自同一出处，仍需查找原始公告或第二份独立材料。';
 else if(source<=1)why='目前仅有一份材料，缺少独立来源印证。';
 else why=f.state==='有独立印证'?'已有独立来源支持，仍需核对适用范围。':'多份材料不一定相互独立，请对照原文。';
 return {...f,statement,why,corrected};
}
function normalizedText(s){return String(s??'').normalize('NFKC').toLowerCase().replace(/[\s‐‑‒–—−_\-·]+/gu,'')}
function textHit(s,q){
 const text=normalizedText(s),parts=String(q||'').normalize('NFKC').trim().split(/\s+/g).map(normalizedText).filter(Boolean);
 return parts.every(t=>{
  let i=text.indexOf(t);
  while(i>=0){
   // Keep decimal versions distinct, including suffixes such as 4.50.
   if(!/\d+\.\d+/.test(t)||(!(/^\d/.test(t)&&/\d/.test(text[i-1]||''))&&!(/\d$/.test(t)&&/\d/.test(text[i+t.length]||''))))return true;
   i=text.indexOf(t,i+1)
  }return false
 })
}
let selectedHit=-1;
function selectHit(i){
 const list=$$('#local-hits button');
 selectedHit=list.length?(i+list.length)%list.length:-1;
 list.forEach((el,k)=>{el.classList.toggle('hit-selected',k===selectedHit);el.setAttribute('aria-current',String(k===selectedHit))});
 if(list[selectedHit])list[selectedHit].scrollIntoView({block:'nearest'})
}
function localSearch(){localResults()}
function keySearch(e){
 if(e.isComposing||e.keyCode===229)return;
 if(['ArrowUp','ArrowDown','Enter'].includes(e.key)){
  e.preventDefault();
  if(e.key==='Enter')$$('#local-hits button')[selectedHit]?.click();
  else selectHit(selectedHit+(e.key==='ArrowUp'?-1:1))
 }
}

function draftKey(form){return 'shiwen.text.1.'+(form.id==='speak'?'chat:'+chatRoom:'note:'+(form.dataset.key||'new:'+form.elements.parent.value))}
function draftNotice(form,msg){
 const hint=form.id==='speak'?$('#chat-draft'):form.querySelector('.draft-notice');
 if(hint){hint.hidden=!msg;hint.innerHTML=msg?esc(msg)+' '+button('discard-draft',form.id,'丢弃草稿','','text'):''}
}
function keepText(form){
 const text=form.querySelector('textarea').value;
 if(form.id==='speak'&&isPrivateKey(text)){
  removeDraft(form);draftNotice(form,'疑似含有凭据，本轮文字不存草稿');return
 }
 try{
  if(text)localStorage.setItem(draftKey(form),text);else localStorage.removeItem(draftKey(form));
  draftNotice(form,text?'文字草稿已保存到本机'+(form.id==='speak'?'，图片不随草稿保存':''):'')
 }catch{draftNotice(form,'当前文字尚未保存，请先复制')}
}
function restoreText(form,preferCurrent=false){
 let prior='';try{prior=localStorage.getItem(draftKey(form))}catch{}
 if(!prior)return;
 const t=form.querySelector('textarea');
 if(preferCurrent&&t.value&&t.value!==prior){
  draftNotice(form,'另有未发送草稿，输入新内容后覆盖');
  $('#chat-draft').insertAdjacentHTML('beforeend',button('recover-chat','','恢复草稿','','text'));return
 }
 t.value=prior;draftNotice(form,'已恢复本机文字草稿')
}
function removeDraft(form){
 try{localStorage.removeItem(draftKey(form))}catch{}
 if(form.id==='speak')chatDrafts.delete(chatRoom);
 draftNotice(form,'')
}
ui['recover-chat']=()=>restoreText($('#speak'));
ui['discard-draft']=id=>{
 const form=$('#'+id);if(!form)return;
 removeDraft(form);
 if(id==='note-editor'){clearExtraDraft(form);form.reset();updateNoteFields(form)}
 form.querySelector('textarea').value=id==='speak'?'':db.notes.find(n=>n.id===form.dataset.key)?.text||'';
 form.querySelector('textarea').focus()
};
document.addEventListener('input',e=>{if(e.target.matches('#speak textarea,#note-editor textarea'))keepText(e.target.form)});
// Handle nested Escape before the browser can dismiss the entire native dialog.
dlg.addEventListener('keydown',e=>{
 if(e.key!=='Escape'||e.isComposing||e.keyCode===229||e.defaultPrevented||!modalBack.length)return;
 e.preventDefault();e.stopPropagation();if(!e.repeat)backBox()
});
dlg.addEventListener('cancel',e=>{if(modalBack.length){e.preventDefault();backBox()}});

function storageNotice(){
 let el=$('#storage-notice');
 if(!memory){el?.remove();return}
 if(!el){el=document.createElement('div');el.id='storage-notice';el.setAttribute('role','alert');document.body.append(el)}
 el.innerHTML='<b>尚未保存</b> '+esc(storageProblem||(isolation.length?'检测到 '+isolation.length+' 处异常，已隔离显示，并停止覆盖原文件。':'本机写入失败，释放空间后可重试。'))+
 button('store-export','','导出当前记录','download','text')+(isolation.length?button('store-rescue','','恢复选项','history','text'):storageProblem?(windowConflict?button('keep-both','','保留两份','history','text'):'')+button('reload','','重新载入','','text'):button('store-retry','','重试','','text'))
}
ui['store-retry']=()=>{if(save())toast('已保存到本机')};
ui['store-export']=downloadSettings;
ui['store-rescue']=()=>showBox('恢复个人记录','<p>以下记录未能读取。其余导图、对话和笔记仍可查看。</p><p>'+esc(isolation.join('、'))+'</p><p>建议先保存原件。确认后将用可读记录建立新的个人空间。</p>'+button('store-original','','下载原件','download')+button('store-confirm','','以可读记录恢复','','btn primary'));
ui['store-original']=()=>download('一线千寻原始个人记录.json',storedText||'');
ui['store-confirm']=()=>{
 if(!isolation.length||!confirm('将下载原件，用可读记录替换当前个人记录。确认继续？'))return;
 ui['store-original']();const was=isolation;isolation=[];
 if(!save()){isolation=was;storageNotice();return}
 closeDialog();toast('个人记录已恢复')
};

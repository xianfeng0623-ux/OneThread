// Manual long-form investigations stay separate from daily editions.
const longDrafts=new Map(),longBusy=new Set();
let longPreview=null;
function longStart(id=''){
 if(!isDesk)return '';
 const status=longBusy.has(id)?'写作中':longDrafts.has(id)?'审阅草稿':id?'撰写调查文章':'从研究撰写';
 return button('article-start',id,status,'book',id?'text':'btn')
}
function longReferences(refs){
 return refs.map(r=>`<details class="long-source"><summary>〔${r.id}〕 ${esc(r.side==='against'?'反面材料':'支持材料')} · ${esc(r.title)}</summary>
 <small>${esc(platforms[r.source]||r.source)}　${esc(kindName[r.kind]||r.kind)}　${esc(r.state)}${r.at?'　'+esc(publishedAt(r.at)):''}${r.part?' · P'+esc(r.part):''}${r.second!=null?' · '+esc(mm(r.second)):''}</small>
 <blockquote>${esc(r.quote)}</blockquote><div class="buttons">${/^https?:\/\//i.test(r.url)?goLink(r.url,'原始出处'):''}${byId['online'+r.finding]?button('evidence','online'+r.finding,'查看判断','book','text'):''}</div></details>`).join('')
}
function longReading(n){
 const refs=n.references||[],proof=Array.isArray(n.sections)&&n.sections.length;
 const report=n.receipt;
 return `<article class="qx-reading long-page"><header><small>ONE THREAD　 /　 典藏　 ·　 ${esc(n.kind)}</small>
 <h1>${esc(n.title)}</h1><small>${esc(n.author)}　 /　 ${esc(date(n.at,true))} ${n.id?'收录':'起草'}</small></header>
 ${report?`<p class="long-byline">${esc(report.provider)} · ${esc(report.model)} · ${esc(report.effort)}${report.reported&&report.reported!==report.model?'　服务返回 '+esc(report.reported):''}　｜　引用按成稿时保存，后续判断请查关联课题。</p>`:''}
 ${proof?n.sections.map((s,i)=>`<section><small>${qxNum(i+1)}　/　${esc(s.type)}</small><h2>${esc(s.heading)}</h2><p>${esc(s.text)}</p>${longReferences(refs.filter(r=>s.refs.includes(r.id)))}</section>`).join(''):`<p>${esc(n.body)}</p>`}
 <footer class="buttons">${n.url&&/^https?:\/\//i.test(n.url)?goLink(n.url,'打开原文'):''}${n.ref&&byId[n.ref]?button('evidence',n.ref,'查看摘录','book'):''}${n.job&&mapByKey(n.job)?button('qx-case',n.job,'关联研究','branch'):''}</footer></article>`
}
function longReview(id,replace=false){
 const d=longDrafts.get(id);
 if(!d)return toast('草稿已处理');
 showBox('审阅调查文章',`<p>尚未收录。请逐段核对措辞、原话和适用条件。关闭后可在文库重新打开，本窗口退出后草稿会清除。</p>${longReading(d)}
 <div class="buttons">${button('article-keep',id,'收录到知识库','ok','btn primary')+button('article-drop',id,'舍弃草稿','trash','text')}</div>`,true,replace?'replace':true)
}
ui['article-start']=async id=>{
 if(id&&longDrafts.has(id))return longReview(id);
 if(id&&longBusy.has(id))return toast('编辑正在写作，请稍后回文库查看');
 if(!id){
  const all=[...runs.values()].filter(j=>!j.auto);
  return showBox('选择研究档案',all.map(j=>row('article-start',j.id,boardTitle(j),longBusy.has(j.id)?'正在写作':longDrafts.has(j.id)?'草稿待审':'预览本题的公开依据','book')).join('')||'<p>还没有可用的研究档案。</p>',false,true)
 }
 if(db.permissions.research==='no'||db.permissions.semantic==='no')return toast('请先在设置中允许研究和模型处理');
 const target=dlg.querySelector('.inside');
 try{
  const [p,c]=await Promise.all([sendLive('article-preview',{id}),agentRequest({op:'get'})]);
  if(target!==dlg.querySelector('.inside'))return;
  if(!c.providers.length)return toast('请先在「设置 → 模型与 Agent」接入写作模型');
  const t=resolveRole(c,'article_write');
  const key=crypto.randomUUID();longPreview={id,p,c,t,key};
  const form=`<label>本次写作模型<select id="long-model">${agentOptions(c,t)}</select></label><label>思考强度<select id="long-effort">${levelOptions(c,t)}</select></label>
  <p>手动写作只请求一次。将研究问题、下列来源标题、原话和核实状态交给所选模型。不发私聊、个人笔记和账号信息。服务可能收费，计入服务与单题预算，不占自动探索额度。</p>
  <div class="buttons">${button('article-send',key,'确认发送并起草','spark','btn primary')}</div>`;
  showBox('写作前核对依据',`<div id="long-form" data-key="${key}"><h2>${esc(p.question)}</h2><p>可引用 ${p.sources.length} 段原文，按近期直接证据选取，最多 36 段。另有 ${p.excluded} 项因时效、权限、引文或篇幅限制未纳入。</p>
  ${p.gap?'<p role="status">'+esc(p.gap)+'</p>':form}
  <div role="status" id="long-status"></div>${longReferences(p.sources)}</div>`,true,true)
 }catch(e){toast(e.message)}
};
document.addEventListener('change',e=>{
 if(e.target.id!=='long-model'||!longPreview)return;
 const v=longPreview;
 v.t=buildChoice(v.c,e.target.value,v.t);
 $('#long-effort').innerHTML=levelOptions(v.c,v.t)
});
ui['article-send']=async key=>{
 const v=longPreview;
 if(!v||v.key!==key||$('#long-form')?.dataset.key!==key)return toast('请重新预览');
 const {id,c,p}=v;
 if(longBusy.has(id)||longDrafts.has(id))return toast('已有写作请求，请返回文库');
 const choice={...buildChoice(c,$('#long-model').value,v.t),effort:$('#long-effort').value};
 const area=$('#long-status');
 area.textContent='正在起草并检查引用。可关闭窗口内的面板，随后从文库查看。';
 longBusy.add(id);$('#long-form .buttons').remove();
 try{
  const out=await sendLive('article-write',{id,choice,revision:c.revision,stamp:p.stamp,confirm:true});
  if(!out.draft)throw Error('没有可用的稿件');
  longDrafts.set(id,out.draft);
  if(area.isConnected&&dlg.open)longReview(id,true);else toast('调查文章已起草，请到深度文章审阅')
 }catch(err){
  const msg=err.name==='TimeoutError'?'请求超时，可能已计费。请先核对用量，未自动重试。':err.message;
  if(area.isConnected&&dlg.open)area.textContent=msg;else toast(msg)
 }finally{longBusy.delete(id);if(page==='essays')refresh()}
};
ui['article-keep']=async id=>{
 const draft=longDrafts.get(id),origin=dlg.querySelector('.inside');if(!draft)return toast('稿件已经处理');
 const submit=origin?.querySelector('[data-a="article-keep"]');
 if(!submit||submit.disabled||submit.dataset.id!==id)return;
 const label=submit.innerHTML;
 submit.disabled=true;submit.textContent='核对原始依据并收录…';submit.setAttribute('aria-busy','true');
 try{
  const p=await sendLive('article-preview',{id});
  if(p.stamp!==draft.stamp)return toast('原有依据已更新，请重新核对后起草');
  if(origin!==dlg.querySelector('.inside')||longDrafts.get(id)!==draft||!dlg.open||!$('#dialog [data-a="article-keep"]'))return;
  const book={...draft,id:crypto.randomUUID(),written:draft.at,at:now()};
  if(qxWrite('books',[book,...qxShelf()])){
   longDrafts.delete(id);closeDialog();refresh();ui['qx-book'](book.id)
  }
 }catch(e){toast(e.message)}
 finally{
  if(submit.isConnected){submit.innerHTML=label;submit.disabled=false;submit.removeAttribute('aria-busy')}
 }
};
ui['article-drop']=id=>{
 if(confirm('舍弃这篇尚未收录的草稿？')){
  longDrafts.delete(id);closeDialog();refresh()
 }
};

function validLongBook(b){
 if(!b.sections&&!b.references)return true;
 if(!Array.isArray(b.references)||!Array.isArray(b.sections))return false;
 const refs=new Set(b.references.map(r=>r?.id));
 return refs.size===b.references.length&&b.references.every(r=>r&&Number.isInteger(r.id)&&typeof r.title==='string'&&typeof r.quote==='string'&&typeof r.url==='string'&&/^https?:\/\//i.test(r.url))&&
 b.sections.every(s=>s&&typeof s.heading==='string'&&typeof s.text==='string'&&typeof s.type==='string'&&Array.isArray(s.refs)&&s.refs.length&&s.refs.every(k=>refs.has(k)))
}

function originalsButton(job=''){
 return isDesk?button('long-originals',job,'从研究挑原文','book','text'):''
}
async function readOriginals(d){
 const r=await fetch('/research',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},
  body:JSON.stringify({op:'article-originals',window:windowId,windowSeq:++windowSeq,...d}),signal:AbortSignal.timeout(20000)});
 if(!r.ok)throw Error('读取失败，请检查桌面后台');
 const data=await r.json();if(data.error)throw Error(data.error);return data
}
ui['long-originals']=async id=>{
 const prior=dlg.querySelector('.inside');
 try{
  const {items}=await readOriginals({id});if(prior!==dlg.querySelector('.inside'))return;
  const known=new Set(qxShelf().map(x=>x.docId||x.url));
  const rows=items.filter(r=>!known.has(r.docId)&&!known.has(r.url));
  showBox('研究中的原文',`<p>从直接相关的公开依据中查找已有正文的文章、长帖和回答。优先显示文章，已收录的条目会隐藏。这里只展示本机可读片段，原站可能还有更多内容。</p>
  ${rows.map(x=>row('long-source',x.job+'|'+x.docId,x.title,[x.author||'未取得作者',kindName[x.section]||x.section,x.length+' 字符',x.context,'引用于 '+date(x.collected,true)].join(' · '),'book')).join('')||'<p>暂无未收录且正文达到 450 字符的材料。摘要和评论仍可在研究档案中查看。</p>'}`,true,true)
 }catch(e){toast(e.message)}
};
ui['long-source']=async key=>{
 const prior=dlg.querySelector('.inside');
 const [id,docId]=key.split('|');
 try{
  const {original:x}=await readOriginals({id,docId});if(prior!==dlg.querySelector('.inside'))return;
  showBox('核对外部原文',`<article class="qx-reading long-page"><small>${esc(platforms[x.site]||x.site)}　/　${esc(kindName[x.section]||x.section)}　/　${esc(x.author||'未取得作者')}${x.published?'　/　'+esc(publishedAt(x.published)):''}</small>
   <h1>${esc(x.title)}</h1><p class="long-byline">${esc(x.topic)}　·　${esc(x.context)}</p>
   <blockquote>${esc(x.reason)}</blockquote>
   <div class="buttons">${goLink(x.url,'原始出处')+button('long-save',key,'收录本机已有正文','book','btn primary')}</div>
   <p>${esc(x.body)}</p></article>`,true,true)
 }catch(e){toast(e.message)}
};
ui['long-save']=async key=>{
 const prior=dlg.querySelector('.inside'),[id,docId]=key.split('|');
 try{
  const {original:x}=await readOriginals({id,docId});
  if(!dlg.open||prior!==dlg.querySelector('.inside'))return;
  if(qxShelf().some(b=>b.docId===docId))return toast('已经收录');
  const book={...x,id:crypto.randomUUID(),author:x.author||'未取得作者',kind:'外部原文 · 本机已取得部分',at:now()};
  if(qxWrite('books',[book,...qxShelf()])){closeDialog();refresh();ui['qx-book'](book.id)}
 }catch(e){toast(e.message)}
};

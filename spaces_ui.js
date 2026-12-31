// Cross-space access is limited to manually selected read-only text. No local cache.
async function spaceCall(op,extra={}){
 const res=await fetch('/spaces',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},body:JSON.stringify({op,...extra}),cache:'no-store'});
 if(!res.ok)throw Error('请使用支持知识空间的新版后台');
 const answer=await res.json();
 if(answer.error)throw Error(answer.error);
 return answer
}
function displaySpaces(v){
 const name=id=>v.spaces.find(x=>x.id===id)?.name||'原空间';
 const sources=v.current==='personal'?'':button('space-sources',v.collector?'remove':'add',userEdition?(v.collector?'撤销中文社区采集':'授权中文社区采集'):v.collector?'取消使用个人采集器':'授权个人采集器','settings','text');
 const grants=v.grants.map(g=>'<div class="note-entry">'+(g.revoked?'<small>已于 '+esc(g.revoked.replace('T',' '))+' 撤销</small>':
  row('space-read',g.id,g.subject,name(g.owner)+' → '+name(g.recipient)+'　'+g.created.replace('T',' '))+(g.owner===v.current?button('space-revoke',g.id,'撤销','','text'):''))+'</div>').join('');
 showBox('知识空间','<p>当前空间　<strong>'+esc(name(v.current))+'</strong></p><p>打开空间会使用独立窗口。研究、对话、记忆、资料、模型与权限分别保存。当前窗口的后台状态保持不变。</p>'+
  '<div class="buttons">'+button('space-create','','新建空间','add','btn primary')+sources+'</div>'+
  v.spaces.filter(x=>x.id!==v.current).map(x=>row('space-open',x.id,x.name,'在独立窗口打开')).join('')+
  '<h3>只读共享</h3><p>在研究档案中选择「共享摘要」。只共享你确认的文字，不能用于自动研究、模型上下文或导出。</p>'+(grants||'<small>暂无共享记录</small>'),true)
}
ui.spaces=async()=>{
 if(!isDesk)return toast('请在桌面版中管理知识空间');
 try{displaySpaces(await spaceCall('list'))}catch(e){toast(e.message)}
};
ui['space-create']=async()=>{
 const name=prompt('新空间名称');if(!name?.trim())return;
 try{displaySpaces(await spaceCall('create',{name}))}catch(e){toast(e.message)}
};
ui['space-sources']=async id=>{
 const allow=id==='add';
 if(!confirm(allow&&userEdition?'允许本空间使用知乎、贴吧与中文论坛采集器。B 站身份单独设置，海外公开论坛无需此授权。':allow?'允许本空间在另行授权研究后使用个人采集器的 B 站、知乎、贴吧、论坛和原片窗口。可能使用已有登录并影响浏览记录，不含群聊。确认授权？':'撤销后将阻止后续采集，已获得的摘录仍在本空间保留。确认撤销？'))return;
 try{displaySpaces(await spaceCall('sources',{allow}))}catch(e){toast(e.message)}
};
ui['space-open']=async id=>{
 try{await spaceCall('open',{id});toast('已请求打开独立空间')}catch(e){toast(e.message)}
};
ui['space-read']=async id=>{
 try{
  const v=await spaceCall('read',{id});
  showBox(v.subject,'<article class="qx-reading" id="grant-copy"><small>空间共享　·　只读　·　'+esc(v.created.replace('T',' '))+'</small><p style="white-space:pre-wrap">'+esc(v.body)+'</p></article>'+button('spaces','','返回知识空间','prev'));
  const el=$('#grant-copy');
  const guard=setInterval(async()=>{
   if(!el.isConnected){clearInterval(guard);return}
   try{await spaceCall('read',{id})}catch{clearInterval(guard);if(el.isConnected){el.textContent='已撤销或无法确认授权';$('#dialog h2').textContent='只读共享'}}
  },2400)
 }catch(e){toast(e.message)}
};
ui['space-revoke']=async id=>{
 if(!confirm('撤销共享并清除共享副本？原研究会保留，无法收回对方已在软件外保存的文字。'))return;
 try{displaySpaces(await spaceCall('revoke',{id}))}catch(e){toast(e.message)}
};
ui['space-share']=async id=>{
 const m=mapByKey(id);if(!m)return;
 try{
  const v=await spaceCall('list'),targets=v.spaces.filter(x=>x.id!==v.current);
  if(!targets.length)return displaySpaces(v);
  const outline=m.solution?primaryItems(planIndex(m).root):m.nodes.filter(n=>n.parent==='root');
  const excerpt=outline.map(n=>[n.title,n.summary?.answer||n.desc].filter(Boolean).join('　')).join('\n').slice(0,12000);
  showBox('共享研究摘要','<form id="grant-form"><label>接收空间<select name="target">'+targets.map(t=>option(t.id,t.name,'')).join('')+'</select></label>'+
    input('共享标题','subject',mapLabel(m).slice(0,160))+input('请核对正文，移除个人信息','excerpt',excerpt,true)+'<p>只读共享以下标题和文字。研究库、登录、聊天和原材料不会一同分享。</p><button class="btn primary">确认共享</button></form>',true);
  const form=$('#grant-form');form.elements.excerpt.maxLength=12000;
  form.onsubmit=async e=>{
   e.preventDefault();const a=form.elements;
   if(!a.excerpt.value.trim())return toast('请输入要共享的摘要');
   form.inert=true;
   try{displaySpaces(await spaceCall('share',{id:a.target.value,subject:a.subject.value,text:a.excerpt.value}))}
   catch(err){toast(err.message);form.inert=false}
  }
 }catch(e){toast(e.message)}
};

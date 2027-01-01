const packageLabels={speech:'视频语音识别 · Whisper',memory:'长期记忆 · Mem0',semantic:'语义检索 · BGE',node:'平台连接 · Node.js'};
const componentNames={...packageLabels,core:'主程序',engine:'运行环境',libraries:'基础库',connectors:'平台采集'};
let updateToken=0;
async function updater(op,fields={}){
 const response=await fetch('/updates',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},body:JSON.stringify({op,...fields})});
 if(!response.ok)throw Error('请重新启动当前版本的后台');
 const data=await response.json();
 if(data.error&&data.stage!=='error')throw Error(data.error);
 return data
}
function updateNotice(d){
 let el=document.getElementById('app-upgrade');
 if(!d.next||d.next===d.version||['idle','restarting'].includes(d.stage)||d.options?.skip===d.next){
  el?.remove();return
 }
 if(!el){
  el=document.createElement('button');
  el.className='btn primary';el.id='app-upgrade';el.dataset.a='updates';
  document.body.append(el)
 }
 const label={downloading:'正在下载',assembling:'正在校验',ready:'更新已就绪',error:'下载中断，点此重试'};
 el.textContent=(label[d.stage]||'有新版本')+' · '+d.next
}
let updateTimer;
function scheduleUpdates(){
 if(!isDesk||document.documentElement.dataset.edition!=='user'||document.documentElement.dataset.space!=='home'||updateTimer)return;
 const refresh=async()=>{
  let delay=60000;
  try{
   const d=await updater('status');
   if(!d.available)return;
   updateNotice(d);
   if(['checking','downloading','assembling'].includes(d.stage))delay=5000
  }catch{}
  updateTimer=setTimeout(refresh,delay)
 };
 updateTimer=setTimeout(refresh,9500)
}
ui.updates=()=>showUpdates('status');
async function showUpdates(op,params={}){
 const seq=++updateToken;
 if(op==='status')showBox('版本与组件','<div id="ot-pack">正在读取本机版本…</div>');
 const box=$('#ot-pack');if(!box)return;
 const fmt=n=>n<1048576?Math.ceil(n/1024)+' KiB':(n/1048576).toFixed(1)+' MiB';
 try{
  if(op==='check')box.textContent='正在核对发行清单与签名…';
  const s=await updater(op==='poll'?'status':op,params);
  if(!box.isConnected||seq!==updateToken)return;
  const modes={manual:'仅手动检查',ask:'每天检查，下载前询问',download:'自动下载，确认后安装'};
  const {stage,options:p,choice:c}=s;
  const busy=['checking','downloading','assembling'].includes(stage);
  updateNotice(s);
  const label={stable:'正式版',beta:'测试版',dev:'开发版'}[s.channel];
  const act=(cmd,text)=>button('change-version',cmd,text,'','btn');
  box.innerHTML=`<h3>一线千寻　${esc(s.version)} · ${label}</h3>
  ${!s.available?'<p>当前构建没有启用在线更新。请使用经过校验的安装包升级。</p>':''}
  ${p.checked?'<small>最近成功检查　'+esc(new Date(p.checked*1000).toLocaleString('zh-CN',{hour12:false}))+'</small>':''}
  ${op==='save'?'<p role="status">更新设置已保存</p>':''}
  ${stage==='checking'?'<p>正在核对发行签名和文件差异，可关闭此窗口…</p>':''}
  ${stage==='checked'&&s.version===s.next?'<p>已是最新版本，可按需调整组件。</p>':''}
  ${s.next&&s.next!==s.version?'<p>发行版本　'+esc(s.next)+'</p><p>'+esc(s.notes)+'</p>':''}
  <section class="qx-components">${Object.entries(packageLabels).map(([id,title])=>`<label class="setting">
   <input type="checkbox" data-module="${id}" ${(c?c.wanted.includes(id):id in s.components)?'checked':''} ${stage==='checked'?'':'disabled'}>${title}
   <small>${id in s.components?'已安装':'未安装'}　${s.sizes?'整包 '+fmt(s.sizes[id]):''}</small></label>`).join('')}</section>
  <small>卸载可选组件会停用对应能力，已收集的资料继续保留。组件大小为压缩包体积。</small>
  ${s.fallback?.length?'<p role="alert">无法读取以下组件的文件索引，已暂停自动下载。可重新检查或确认整包下载。'+s.fallback.map(k=>esc(componentNames[k])).join('、')+'</p>':''}
  ${c?.fileCount!==undefined?'<p>文件级更新 · 新增或变更 '+c.fileCount+' 个文件，移除 '+c.deletedCount+' 个旧文件'+(c.fullComponents.length?'，另下载整包 '+c.fullComponents.map(k=>esc(componentNames[k])).join('、'):'')+'</p><small>检查时已读取 '+fmt(c.indexBytes)+' 索引。下方大小为更新内容，已缓存的部分会复用。</small>':''}
  ${c?'<p>需要下载 '+fmt(c.size)+(c.removed.length?'　移除 '+c.removed.map(k=>packageLabels[k]).join('、'):'')+'</p>':''}
  ${stage==='downloading'?'<progress max="100" value="'+s.progress+'"></progress> '+esc(componentNames[s.component]||'准备更新')+' '+s.progress+'%':''}
  ${stage==='assembling'?'<p><progress></progress> 正在组装并校验文件，可能需要几分钟，请勿退出。</p>':''}
  ${stage==='ready'?'<p>已完成校验。请保存编辑并退出其他知识空间，再重启安装。</p>':''}
  ${stage==='restarting'?'<p>正在退出后台，请关闭旧窗口，等待新版本启动。</p>':''}
  ${s.error?'<p role="alert">'+esc(s.error)+'</p>':''}
  ${s.available&&!busy&&stage!=='restarting'?`<div class="buttons">
  ${stage==='ready'?act('apply','重启并安装'):act('check','检查更新')}
  ${stage==='checked'&&(c.changed.length||c.removed.length)?act('prepare','准备所选变更'):''}
  ${stage==='checked'&&s.next!==s.version?act('skip','跳过此版本'):''}
  ${s.rollback?act('rollback','恢复上一版'):''}</div>
  <label>更新方式<select id="ot-policy">${Object.entries(modes).map(([v,t])=>option(v,t,p.mode)).join('')}</select></label>
  <label>HTTPS 镜像根地址（留空使用 GitHub）<input id="ot-mirror" value="${esc(p.mirror)}"></label>
  <small>个人空间运行时（含托盘）按设置检查。自动下载仅更新已安装的组件，重启安装前会询问。检查会访问发行源，不发送对话或研究内容。镜像需要提供相同签名的清单和组件。</small>
  ${act('save','保存更新设置')}`:''}`;
  box.onchange=e=>{if(e.target.dataset.module)showUpdates('plan',{components:checkedPackages()})};
  if(busy)setTimeout(()=>{if(seq===updateToken&&box.isConnected)showUpdates('poll')},800)
 }catch(e){if(box.isConnected){box.textContent=e.message;box.insertAdjacentHTML('beforeend',button('updates','','返回','','btn'))}}
}
function checkedPackages(){return $$('#ot-pack [data-module]:checked').map(e=>e.dataset.module)}
ui['change-version']=op=>{
 if(['apply','rollback'].includes(op)&&!confirm('即将退出当前后台并切换版本。已保存编辑并退出其他空间？'))return;
 return showUpdates(op,{components:checkedPackages(),confirmed:true,mode:$('#ot-policy').value,mirror:$('#ot-mirror').value.trim()})
};

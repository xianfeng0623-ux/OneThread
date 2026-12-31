// No keys in localStorage, chat history, snapshots or notifications.
let webReady=false;
const webNames={grok:'Grok',tavily:'Tavily',exa:'Exa',tinyfish:'TinyFish',firecrawl:'Firecrawl'};
const webModes={quick:'快速搜索',deep:'深度调查',verify:'交叉验证'};
function webOptions(current,inherit=false){
 return (inherit?'<option value="">沿用网页搜索设置</option>':'')+
 Object.entries(webModes).map(([k,v])=>option(k,v,current)).join('')
}
function singleSources(){
 return cleanScope([...(liveCfg.sites||[]).filter(k=>k!=='web'),...(webReady?['web']:[])])
}
const webUrl=(url,src)=>{
 if(src!=='web')return briefSourceUrl(url);
 try{
  const u=new URL(url);
  if(u.protocol==='https:'&&!u.port&&!u.username&&!u.password&&/^[a-z0-9.-]+\.[a-z]{2,63}$/i.test(u.hostname)&&!/\.(local|localhost|internal|lan|home|test|invalid)$/i.test(u.hostname))return u.href
 }catch{}
 return ''
};
async function webRequest(op,params={}){
 const r=await fetch('/web-search',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},body:JSON.stringify({op,...params}),signal:AbortSignal.timeout(9000)});
 if(!r.ok)throw Error('请重新打开新版一线千寻后台');
 const data=await r.json();if(data.error)throw Error(data.error);return data
}
ui['web-settings']=async()=>{
 try{
  const d=await webRequest('state');
  const order=[...d.order,...Object.keys(webNames).filter(k=>!d.order.includes(k))];
  const providers=order.map(k=>'<section class="web-source" data-provider="'+k+'"><div><label><input type="checkbox" name="enabled" '+(d.order.includes(k)?'checked':'')+'>'+webNames[k]+'</label><small>'+(d.saved.includes(k)?'已保存密钥':'未配置')+'</small>'+button('web-move','up-'+k,'上移','','text')+button('web-move','down-'+k,'下移','','text')+'</div>'+
    '<input type="password" autocomplete="new-password" name="secret" aria-label="'+webNames[k]+' API Key" placeholder="'+(d.saved.includes(k)?'留空保留原密钥':'API Key')+(k==='tavily'?'，多把用英文逗号隔开':'')+'">'+
    (d.saved.includes(k)?'<label class="ctl-check"><input type="checkbox" name="clear">清除已保存的密钥</label>':'')+
    (k==='grok'?'<details><summary>搜索模型和接口</summary><label>Grok 模型<input name="model" value="'+esc(d.model)+'"></label><label>支持 Grok 搜索的接口地址<input name="endpoint" value="'+esc(d.endpoint)+'"></label><label class="ctl-check"><input type="checkbox" name="x" '+(d.x?'checked':'')+'>同时检索 X</label></details>':'')+'</section>').join('');
  const logs=d.history.map(h=>'<div class="web-history"><b>'+esc(stampTime(h.at))+' · '+webModes[h.mode]+' · '+h.total+' 个网页'+(h.cached?' · 命中缓存':'')+'</b><br>'+h.logs.map(l=>esc(webNames[l.id]+'　'+(l.error||l.count+' 条')+(h.cached?'':' · '+l.ms+' ms · '+l.calls+' 次请求'))).join('<br>')+'</div>').join('');
  showBox('网页搜索','<form id="web-providers" autocomplete="off"><p>勾选要用的服务并填写密钥，保存后即可在「单次检索」选网页搜索。密钥仅在这台电脑上加密保存。保存不会发起测试。</p>'+
    (!d.node?'<p role="alert">找不到 Node.js，请安装 22 或更高版本。</p>':'')+
    '<label>默认策略<select name="mode">'+webOptions(d.mode)+'</select></label><small>快速按顺序尝试，成功即停。深度并行查所有已启用服务。交叉验证分开查规则、限制和实测，只有一家时发两次查询。每次请求可能产生服务费。</small>'+
    '<div id="web-order">'+providers+'</div><label>提取网页正文<select name="extract">'+option('','只取摘要',d.extract)+option('tavily','Tavily Extract',d.extract)+option('firecrawl','Firecrawl Scrape',d.extract)+'</select></label><small>提取服务会收到筛选后的公开网址并可能另行计费。摘要不会作为独立印证。相同搜索结果在本机缓存 8 分钟。</small>'+
    '<label class="ctl-check"><input type="checkbox" name="background" '+(d.background?'checked':'')+'>允许后台课题和预探索调用</label><small>还需在「跨平台来源与读取方式」中勾选网页搜索。后台与手动搜索共用上述服务。启用的服务可能收到同一公开关键词。</small>'+
    '<div role="alert" id="web-fault"></div><div class="buttons"><button type="submit" class="btn primary">保存网页搜索</button></div></form><details><summary>最近搜索 · '+d.history.length+'</summary>'+(logs||'<p>本次启动后还没有网页搜索。</p>')+'</details>',false,true)
 }catch(e){toast(e.message)}
};
ui['web-move']=value=>{
 const [dir,k]=value.split('-'),box=$$('#web-order .web-source').find(b=>b.dataset.provider===k);if(!box)return;
 if(dir==='up')box.previousElementSibling?.before(box);else box.nextElementSibling?.after(box)
};
document.addEventListener('submit',async e=>{
 const f=e.target;if(f.id!=='web-providers')return;
 e.preventDefault();
 const order=[],keys={},clear=[],data=new FormData(f);
 for(const box of f.querySelectorAll('[data-provider]')){
  const k=box.dataset.provider;if(box.querySelector('[name=enabled]').checked)order.push(k);
  keys[k]=box.querySelector('[name=secret]').value.trim();
  if(box.querySelector('[name=clear]')?.checked)clear.push(k)
 }
 const save=f.querySelector('button[type=submit]');save.disabled=true;
 try{
  const d=await webRequest('save',{order,keys,clear,mode:data.get('mode'),model:data.get('model'),endpoint:data.get('endpoint'),extract:data.get('extract'),x:data.has('x'),background:data.has('background')});
  webReady=d.node&&d.order.length>0;
  if(!f.isConnected)return;
  backBox();
  if($('#lookup-site-list')){$('#lookup-site-list').innerHTML=lookupChoices(selectedLookup());updateSourceTotals()}
  toast(webReady?'已保存，可在单次检索中选择网页搜索':'已保存，网页搜索未启用')
 }catch(err){f.querySelector('#web-fault').textContent=err.message;save.disabled=false}
});

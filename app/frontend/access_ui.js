// Credentials are only sent to the local account endpoint. They never enter personal backups.
async function sourceRequest(op,args={}){
 try{
  const r=await fetch('/source-account',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},body:JSON.stringify({op,...args}),signal:AbortSignal.timeout(34500)});
  return r.ok?await r.json():{error:'此功能需要新版一线千寻后台'}
 }catch{return {error:'未连接到来源服务'}}
}
function originalWindow(){return isDesk&&db.originalBili!=='standard'}
function openBiliLink(e){
 const a=e.target.closest('a[href]');if(!a||!originalWindow()||a.dataset.publicView||e.defaultPrevented)return;
 if(!/^https:\/\/(?:www\.)?bilibili\.com\/video\/BV[A-Za-z0-9]{10}\/?(?:[?#]|$)/.test(a.href))return;
 e.preventDefault();e.stopPropagation();
 if(a.dataset.opening)return;
 a.dataset.opening='1';const el=document.createElement('small');el.role='status';el.textContent=' 正在使用所选身份打开原片…';a.after(el);
 sourceRequest('origin',{url:a.href}).then(r=>{
  delete a.dataset.opening;el.remove();
  if(!r.opened)showBox('原片尚未打开','<p>'+esc(r.error)+'</p>'+button('provider-settings','','查看 B 站登录','settings')+' <a data-public-view="1" class="out" rel="noreferrer noopener" target="_blank" href="'+esc(a.href)+'">用普通浏览器打开</a>',false,true)
 })
}
document.addEventListener('click',openBiliLink,true);
document.addEventListener('auxclick',e=>{if(e.button===1)openBiliLink(e)},true);
const accountField=(label,name,masked=true)=>'<label>'+label+'<input type="'+(masked?'password':'text')+'" name="'+name+'" autocomplete="off" maxlength="1600" placeholder="留空保留已保存值"></label>';
const accountLabels={telegram:'Telegram',youtube:'YouTube',reddit:'Reddit'};
const accountModes={personal:'个人',dedicated:'独立',public:'公开',legacy:'沿用原环境配置'};
function sourceIdentityEditor(site,m,p){
 if(m==='legacy')return '<p>仍沿用原有环境变量。切换并保存后不再自动使用环境配置。</p>';
 const own=m!=='public',ready=p.ready[m],who=accountModes[m];
 const field=site==='telegram'?goLink('https://my.telegram.org/apps','申请 Telegram 应用')+accountField('API ID','apiId',false)+accountField('API Hash','apiHash'):
   site==='youtube'?accountField('YouTube Data API 密钥','youtubeKey'):
   accountField('联系用户名','contact',false)+accountField('Client ID','client',false)+accountField('Client Secret','secret')+accountField('Refresh Token（可选）','refresh');
 return (own?'<p>'+who+(ready?'配置已保存，实际可用性以读取结果为准。':p.app?.[m]?'应用已配置，尚需扫码登录。':'配置尚未填写。')+'</p>'+field:'')+
 '<div class="buttons"><button type="submit" class="btn primary">保存'+accountLabels[site]+'设置</button>'+
 (own&&site==='telegram'?button('tg-signin','','保存并扫码登录','link'):'')+
 (own&&(ready||p.app?.[m])?button('forget-site',site,'移除'+who+'配置','trash','text'):'')+'</div>'
}
function accountPanel(site,r){
 const p=r.profiles[site],title=accountLabels[site],m=p.mode;
 const label=k=>k==='legacy'?accountModes[k]:k==='public'?({youtube:'仅公开读取',telegram:'仅公开网页',reddit:'停用应用读取'})[site]:
    accountModes[k]+(site==='telegram'?'账号':'应用');
 const help={telegram:'仅限指定的公开广播频道，不读私聊或群组。公开网页仅预览近期内容，账号可搜索历史消息。扫码前请确认所用账号。更换账号不会更改本空间频道名单。',
 youtube:'公开搜索、简介、可用字幕与评论。应用密钥消耗对应项目额度，不能登录个人主页或取得个性化推荐。',
 reddit:'只搜索公开帖子与评论，需获准的应用。使用令牌时会关联对应账号。更换应用需重新填写密钥和令牌。'}[site];
 return `<details class="paper" data-site="${site}"><summary>${title}　${label(m)}${m==='public'||m==='legacy'?'':p.ready[m]?' · 已配置':' · 待登录'}</summary>
 <form class="source-profile" data-site="${site}" data-profile="${esc(JSON.stringify(p))}" autocomplete="off">
 <p>${help}</p><label>读取身份<select name="mode">${(m==='legacy'?['legacy']:[]).concat(['public','personal','dedicated']).map(k=>option(k,label(k),m)).join('')}</select></label>
 ${site==='telegram'?'<label>公开频道用户名，逗号分隔<input name="channels" placeholder="最多 10 个" value="'+esc(r.channels.join(', '))+'"></label>':''}
 <div class="source-fields">${sourceIdentityEditor(site,m,p)}</div><p class="profile-feedback" role="status"></p></form></details>`
}
function platformCoverage(){
 const rows=[
  ['bilibili','B 站','视频、分 P、可用字幕、评论与楼中楼。可按时间或评论定位。','公开热门、相关推荐，另可授权读取账号首页卡片'],
  ['hackernews','Hacker News','帖子与公开评论。站外原文需另行取得。','首页、按原帖查同一投稿人'],
  ['v2ex','V2EX','从近期订阅源筛选主题、读取公开回复。','热门、从最新主题筛选同一板块'],
  ['telegram','Telegram','指定公开广播频道的帖子。公开预览或登录后检索历史。'],
  ['youtube','YouTube','视频简介、可用字幕和公开顶层评论。'],
  ['reddit','Reddit','应用授权后检索公开帖子、读取讨论。'],
  ['github','GitHub','公开仓库说明、议题和回复。'],
  ['zhihu','知乎','问题、回答、文章和部分评论。'],
  ['tieba','贴吧','指定贴吧、帖子楼层和楼中楼。'],
  ['forum','中文论坛','已支持论坛的帖子与回复。'],
  ...['linuxdo','discourse','rust','arduino','julia'].map(k=>[k,platforms[k]||threadData?.forums?.[k]||k,'公开主题、正文和楼层回复。','最新讨论、同一板块']),
  ['stack','Stack Overflow','问题和回答。','热门问题、相关问题'],
  ['web','网页搜索','按已授权服务获取检索结果或正文。'],
  ['qq','QQ 群','仅获准群的检索，另行授权。']
 ];
 return `<details class="paper"><summary>平台能读到什么</summary>
 <p>这里显示当前版本的读取范围和默认来源开关。每个课题还可单独限制来源。实际是否取到原文，请看平台访问记录。</p>
 ${rows.map(([key,name,text,feed])=>{
 const mode=key==='qq'?'单独管理':Array.isArray(liveCfg?.sites)?liveCfg.sites.includes(key)?'默认已选':'默认未选':'未获取设置';
 const source={bilibili:'bili',hackernews:'hn',v2ex:'v2'}[key]||key;
 const state=threadData?.sources?.includes(source)?'已选':'未选';
 return `<section><div class="hrow"><b>${esc(name)}</b><small>${mode}</small></div><p>${esc(text)}</p><small>${feed?'巡游'+(threadData?'（'+state+'）':'')+' · '+esc(feed):'暂未接入巡游'}</small></section>`
 }).join('<hr>')}</details>`
}
const biliModes={legacy:'沿用本机采集器',public:'公开访客',personal:'个人账号',dedicated:'独立账号'};
function biliPanel(p,selected=p.mode){
 if(selected==='legacy'&&!p.legacy)selected='public';
 const opening=originalWindow()?'collector':'standard';
 const own=selected==='personal'||selected==='dedicated',ready=p.ready[selected],active=p.mode===selected;
 return `<details class="paper" id="bili-panel" data-profile="${esc(JSON.stringify(p))}"><summary>B 站　${biliModes[p.mode]} · ${p.feed?'账号首页':'公开巡游'}</summary>
 <p>设置仅用于本空间。登录后检索、读取推荐或观看原片可能影响历史记录和日常推荐。临时窗口与内嵌播放器的登录状态彼此独立。</p>
 ${p.mode==='legacy'&&!p.legacy?'<p>本空间未授权原采集器。请另选身份并保存。</p>':''}
 <label>寻迹与临时原片窗口<select id="bili-mode">${Object.keys(biliModes).filter(k=>k!=='legacy'||p.legacy).map(k=>option(k,biliModes[k],selected)).join('')}</select></label>
 ${own?`<div class="buttons">${button('bili-login','',(ready?'重新扫码':'扫码登录')+' · '+biliModes[selected],'scan')+(ready?button('bili-remove','','移除此登录','trash','text'):'')}</div>
 <label><input id="bili-feed" type="checkbox" ${active&&p.feed?'checked':''} ${ready?'':'disabled'}> 允许巡游用该账号读取首页和相关推荐</label>
 <small>开启后，首页视频的公开标题和相关视频简介可能发送给调查模型。只读取页面提供的卡片，不自动播放。页面无法读取时会给出提示。还需在探索控制中启用 B 站巡游。</small>`:
 selected==='legacy'?'<p>使用已有采集登录，巡游只读公开热门和相关推荐。</p>':'<p>不携带登录信息，部分搜索、字幕和评论可能受限。</p>'}
 <div class="buttons">${button('bili-save','','保存 B 站设置','ok','btn primary')+(active&&selected!=='public'?button('bili-check','','核对登录','history','text'):'')}</div>
 <div id="bili-qr"></div><p id="auth-status" role="status">${!active?'身份尚未切换，请保存后使用。':own?'登录有效性以实际读取为准。':''}</p>
 <label>打开原片、分 P 或评论<select id="bili-opener">${option('collector','临时 Edge 窗口 · 跟随上方已保存身份',opening)+option('standard','普通浏览器 · 使用浏览器自己的登录',opening)}</select></label></details>`
}
function replaceBili(p,selected=p.mode,message=''){
 const panel=$('#bili-panel');if(!panel)return;
 panel.outerHTML=biliPanel(p,selected);
 $('#bili-panel').open=true;$('#auth-status').textContent=message
}
async function editBili(op){
 const panel=$('#bili-panel');if(!panel||panel.dataset.busy)return;
 const p=JSON.parse(panel.dataset.profile),mode=$('#bili-mode').value,feed=!!$('#bili-feed')?.checked;
 const status=$('#auth-status'),qr=$('#bili-qr'),valid=()=>panel.isConnected&&dlg.open;
 const args={mode,revision:p.revision};
 if(op==='bili-remove'&&!confirm('移除本空间此账号的登录？已收录材料保留。移除当前身份后将切到公开访客。'))return;
 if(op==='bili-start'&&p.ready[mode]&&!confirm('扫码成功后将替换此身份的登录，并关闭此前的账号巡游授权。'))return;
 panel.dataset.busy='1';
 const controls=[...panel.querySelectorAll('select,input,button')].filter(c=>!c.disabled);
 controls.forEach(c=>c.disabled=true);
 let loginId;
 try{
  status.textContent=op==='bili-start'?'正在获取登录二维码…':'正在保存设置…';
  let r=await sourceRequest(op,{...args,feed});
  if(r.error){status.textContent=r.error;return}
  if(op!=='bili-start'){
   if(valid()&&r.bili)replaceBili(r.bili,r.bili.mode,op==='bili-remove'?'已移除本机登录。':'已保存。当前巡游使用'+(r.bili.feed?biliModes[mode]:'公开访客')+'。');
   return
  }
  loginId=r.loginId;
  if(!valid()||!loginId)return;
  const img=new Image();img.alt='B 站本机登录二维码';img.style.maxWidth='220px';img.src=r.image;
  qr.append(img);qr.insertAdjacentHTML('beforeend',button('bili-cancel','','取消扫码','close','text'));
  status.textContent='请用 B 站客户端扫码，并核对要登录的账号。';
  let cancelled=false;
  const cancel=()=>{if(cancelled||!loginId)return;cancelled=true;sourceRequest('bili-cancel',{...args,loginId});status.textContent='正在取消扫码…'};
  qr.querySelector('button').onclick=cancel;
  const watcher=new MutationObserver(()=>{if(!valid()||!panel.open)cancel()});
  watcher.observe(dlg,{attributes:true,attributeFilter:['open'],childList:true,subtree:true});
  panel.qrObserver=watcher;
  for(let i=0;i<70;i++){
   await new Promise(done=>setTimeout(done,2600));
   if(!valid()||cancelled||!panel.open){status.textContent='已取消扫码。';return}
   r=await sourceRequest('bili-poll',{...args,loginId});
   if(r.status==='success'){
    loginId=null;
    if(valid())replaceBili(r.profile,mode,r.profile.mode===mode?'登录已更新，账号巡游需要重新授权。':'登录已保存。请点击保存 B 站设置切换身份。');
    return
   }
   if(r.error||r.status==='expired'){status.textContent=r.error||'二维码已过期，请重新扫码。';return}
   if(r.status==='scanned')status.textContent='请在 B 站客户端确认登录。'
  }
  status.textContent='二维码已过期，请重新扫码。'
 }finally{
  panel.qrObserver?.disconnect();delete panel.qrObserver;
  if(loginId)sourceRequest('bili-cancel',{...args,loginId});
  qr.replaceChildren();delete panel.dataset.busy;controls.forEach(c=>c.disabled=false)
 }
}
ui['bili-save']=()=>editBili('bili-profile');
ui['bili-remove']=()=>editBili('bili-remove');
ui['bili-login']=()=>editBili('bili-start');
ui['linuxdo-guest']=async()=>{
 const btn=$('[data-a="linuxdo-guest"]');
 if(!btn||btn.disabled)return;
 btn.disabled=true;btn.textContent='正在打开 Edge…';
 const r=await sourceRequest('linuxdo-guest');
 btn.disabled=false;btn.textContent='打开 LINUX DO 访客窗口';
 toast(r.error||r.message||'请重新启动后台后再试')
};
function displayAccounts(r,back=true){
 showBox('平台账号与原片窗口',`<p>每个平台单独保存。账号配置由当前 Windows 用户加密保存在本机，不发送给模型。读取授权不包括点赞、关注、评论或发消息。</p>
 ${platformCoverage()}
 <details><summary>LINUX DO · 公开讨论与站点验证</summary><p>可检索主题、楼层和回复，巡游最新讨论及同一板块。遇到访问验证时，打开独立的 Edge 访客窗口，手动完成验证并保持窗口开启。请勿登录。关闭窗口即结束本次访客会话，之后只尝试公开接口。</p>
 <p>在探索控制中勾选 LINUX DO 后才参与相应的自动探索。网站限流时请稍后重试。</p>${button('linuxdo-guest','','打开 LINUX DO 访客窗口','open','btn')}</details>
 ${r.bili?biliPanel(r.bili):""}
 ${Object.keys(accountLabels).map(k=>accountPanel(k,r)).join('')}
 <small>切换身份后请保存。未保存的账号输入会在切换时清空。已发出的访问无法撤回。启用来源和查看平台访问记录可在探索控制中操作。</small>
 <div class="buttons">${button('platform-log','0','平台访问记录','history')+button('back','','返回')}</div>`,false,back)
}
ui['provider-settings']=async()=>{
 const target=dlg.querySelector('.inside'),r=await sourceRequest('state');if(target!==dlg.querySelector('.inside'))return;
 if(!r.profiles)return toast(r.error||'需要新版一线千寻后台');
 displayAccounts(r)
};
document.addEventListener('change',e=>{
 if(e.target.id==='bili-mode')return replaceBili(JSON.parse($('#bili-panel').dataset.profile),e.target.value);
 if(e.target.id==='bili-opener'){db.originalBili=e.target.value;save()}
 if(!e.target.matches('.source-profile select[name=mode]'))return;
 const f=e.target.form;
 f.querySelector('.source-fields').innerHTML=sourceIdentityEditor(f.dataset.site,e.target.value,JSON.parse(f.dataset.profile));
 f.querySelector('.profile-feedback').textContent='选择尚未保存'
});
ui['bili-check']=async()=>{
 const el=$('#auth-status');el.textContent='正在核对所选 B 站身份…';
 const r=await sourceRequest('bili');
 el.textContent=r.public?'当前为公开访客':r.authenticated?'已确认登录 · '+date(now(),true):r.error||'尚未确认登录，请检查账号或重新扫码'
};
async function storeProfile(site,remove=false){
 const f=$('.source-profile[data-site="'+site+'"]');if(!f||f.dataset.busy)return;
 const d=Object.fromEntries(new FormData(f)),msg=f.querySelector('.profile-feedback');
 d.site=site;d.revision=JSON.parse(f.dataset.profile).revision;
 f.dataset.busy='1';msg.textContent='正在保存…';
 const controls=f.querySelectorAll('select,input,button');controls.forEach(x=>x.disabled=true);
 const r=await sourceRequest(remove?'remove-profile':'profile',d);
 if(!f.isConnected)return;
 controls.forEach(x=>x.disabled=false);delete f.dataset.busy;
 if(!r.profiles){msg.textContent=r.error||'未能确认保存结果';return}
 const panel=f.closest('details');panel.outerHTML=accountPanel(site,r);
 const updated=$('.source-profile[data-site="'+site+'"]');updated.closest('details').open=true;
 updated.querySelector('.profile-feedback').textContent=remove?'已移除所选配置，已收录内容保留。':'设置已保存在本机。';
 return r.profiles[site]
}
ui['forget-site']=site=>{
 if(confirm('仅移除所选身份的本机配置？如正在使用该身份，将改为公开方式或停止应用读取。'))return storeProfile(site,true)
};
document.addEventListener('submit',e=>{
 if(!e.target.matches('.source-profile'))return;
 e.preventDefault();storeProfile(e.target.dataset.site)
});
ui['tg-signin']=async()=>{
 const p=await storeProfile('telegram');if(!p)return;
 showBox('连接 Telegram · '+accountModes[p.mode]+'账号','<div id="tg-link" role="status">正在请求扫码…</div>'+button('back','','返回'),false,true);
 const el=$('#tg-link');let r=await sourceRequest('tg-start',{mode:p.mode,revision:p.revision});
 const loginId=r.loginId;el.dataset.loginId=loginId||'';
 for(let i=0;i<95&&el.isConnected&&dlg.open;i++){
   if(!r.password||!$('#tg-password'))el.innerHTML='<p>'+esc(r.error||r.state)+'</p>'+(r.image?'<img alt="Telegram 本机登录二维码" style="max-width:100%" src="data:image/png;base64,'+r.image+'">':'')+(r.password?'<input id="tg-password" type="password" autocomplete="off" aria-label="两步验证密码">'+button('tg-pass','','完成验证'):'');
   if(r.done||r.error){
     if(r.done){const updated=await sourceRequest('state');if(el.isConnected&&dlg.open&&updated.profiles){backBox();displayAccounts(updated,'replace');toast(r.state)}}
     return
   }
   await new Promise(ok=>setTimeout(ok,2000));
   if(!el.isConnected||!dlg.open)break;
   r=await sourceRequest('tg-status',{loginId})
 }
 if(loginId)await sourceRequest('tg-cancel',{loginId});
 if(el.isConnected&&dlg.open)el.textContent='登录已超时，请返回重试。'
};
ui['tg-pass']=async()=>{
 const el=$('#tg-password');if(!el?.value)return;
 const req=sourceRequest('tg-verify',{loginId:$('#tg-link').dataset.loginId,password:el.value});el.value='';el.disabled=true;await req
};
ui['platform-preset']=mode=>{
 for(const box of $$('#live-options input[name=sites]')){
  if(mode==='undo')box.checked=liveCfg.sites.includes(box.value);
  else if(openSites.includes(box.value))box.checked=true
 }
 updateSourceTotals();toast('已调整勾选，保存后才会应用到后台任务')
};


// Only retain the controls that belong to an unfinished source selection.
// Neither account forms nor sign-in dialogs pass through this snapshot.
function captureSourceForm(){
 const form=$('#live-options,#chat-launcher');
 if(!form)return null;
 return {form:form.id,fields:Array.from(form.querySelectorAll('input:not([type=password]),select'),x=>[x.name,x.type,x.value,x.checked])}
}
function restoreSourceForm(snapshot){
 if(!snapshot)return;
 const f=document.getElementById(snapshot.form);
 if(!f)return;
 const selected=[];
 for(const [i,x] of [...f.querySelectorAll('input:not([type=password]),select')].entries()){
  const a=snapshot.fields[i];
  if(!a||x.name!==a[0]||x.type!==a[1])continue;
  if(x.type==='checkbox'){x.checked=a[3];if(x.name==='lookup'&&x.checked)selected.push(x.value)}
  else x.value=a[2]
 }
 if(f.id==='chat-launcher'&&$('#lookup-site-list'))$('#lookup-site-list').innerHTML=lookupChoices(selected);
 updateSourceTotals();inspectAccountScope()
}
const openSites=[...(userEdition?[]:['youtube']),'v2ex','stack','hackernews','linuxdo','discourse','rust','arduino','julia'];
const lookupGroups=[
 ['国内社区',['bilibili','zhihu','tieba','forum','v2ex']],
 ['代码与讨论',['github','stack','hackernews','linuxdo','discourse','rust','arduino','julia']],
 ['视频与社区',['youtube','reddit','telegram']],['互联网',['web']]
];
function cleanScope(keys){
 return Array.isArray(keys)?[...new Set(keys.filter(k=>typeof k==='string'&&Object.hasOwn(platforms,k)&&k!=='qq'))]:[]
}
function defaultScope(room){
 const remembered=cleanScope(generalRoom(room)?.lookupSites);
 if(remembered.length)return remembered;
 const all=cleanScope(liveCfg.sites),standard=all.filter(k=>['bilibili','zhihu','tieba'].includes(k));
 return standard.length?standard:all.slice(0,2)
}
function lookupChoices(selected){
 const enabled=singleSources();
 return lookupGroups.map(([title,group])=>{
  const keys=group.filter(k=>Object.hasOwn(platforms,k));
  if(!keys.length)return '';
  return '<fieldset><legend>'+esc(title)+'</legend><div class="lookup-group">'+keys.map(k=>{
   const on=enabled.includes(k),want=selected.includes(k);
   return '<label class="'+(!on?(want?'scope-needed':'scope-off'):'')+'"><input type="checkbox" name="lookup" value="'+esc(k)+'" '+(on?'':'disabled ')+(want?'checked ':'')+'><span>'+esc(platforms[k])+(on?'':'<small>'+(want?'待启用':'未启用')+'</small>')+'</span></label>'
  }).join('')+'</div></fieldset>'
 }).join('')
}
function selectedLookup(){return $$('#chat-launcher input[name=lookup]:checked').map(x=>x.value)}
function lookupPicker(scope){
 const remembered=generalRoom(chatRoom)?.lookupSites;
 return '<div class="lookup-tools">'+button('pick-lookup','enabled','全选已启用','','text')+button('pick-lookup','usual','会话默认','','text')+button('pick-lookup','none','清空','','text')+
 '<small id="lookup-total" role="status"></small></div><div id="lookup-site-list">'+lookupChoices(scope)+'</div>'+
 '<div id="lookup-advice" class="lookup-advice" role="status"></div>'+
 (generalRoom(chatRoom)?'<label class="scope-remember"><input type="checkbox" id="keep-lookup">设为本会话默认来源</label>':'')+
 (cleanScope(remembered).length?'<small>当前默认　'+esc(cleanScope(remembered).map(k=>platforms[k]).join('、'))+' '+button('reset-lookup','','恢复初始选择','','text')+'</small>':'')+
 '<div class="lookup-tools">'+button('web-settings','','网页搜索设置','settings','text')+button('configure-lookup','','管理检索来源','settings','text')+button('provider-settings','','账号与频道','link','text')+'</div>'
}
ui['pick-lookup']=key=>{
 const all=singleSources(),keys=key==='enabled'?all:key==='usual'?defaultScope(chatRoom):[];
 for(const b of $$('#chat-launcher input[name=lookup]'))b.checked=keys.includes(b.value);
 updateSourceTotals()
};
ui['reset-lookup']=()=>{
 const r=generalRoom(chatRoom);if(!r)return;
 delete r.lookupSites;sessionSaved();
 const block=$('#lookup-scope');block.innerHTML=lookupPicker(defaultScope(chatRoom));updateSourceTotals()
};
ui['configure-lookup']=()=>{
 const wanted=selectedLookup();
 ui['live-settings']();
 const f=$('#live-options');if(!f)return;
 f.dataset.returnSearch='1';
 for(const box of f.querySelectorAll('input[name=sites]'))if(wanted.includes(box.value))box.checked=true;
 updateSourceTotals()
};
const cachedAccountInfo=new WeakMap();
async function inspectAccountScope(){
 const f=$('#live-options,#chat-launcher');
 if(!isDesk||!f||!f.querySelector('.lookup-advice'))return;
 const info=await sourceRequest('state');
 if(!f.isConnected)return;
 cachedAccountInfo.set(f,info);updateSourceTotals()
}
function updateSourceTotals(){
 const f=$('#live-options,#chat-launcher');
 if(!f)return;
 const single=f.id==='chat-launcher';
 const area=f.querySelector('.lookup-advice');if(!area)return;
 const boxes=Array.from(f.querySelectorAll(single?'input[name=lookup]':'input[name=sites]'));
 const selected=boxes.filter(b=>b.checked),on=selected.filter(b=>!b.disabled).map(b=>b.value),off=selected.filter(b=>b.disabled).map(b=>b.value);
 const total=f.querySelector('#lookup-total');if(total)total.textContent='已选 '+on.length+' / '+boxes.filter(b=>!b.disabled).length;
 const notes=[],state=cachedAccountInfo.get(f);
 if(single&&$('#web-strategy'))$('#web-strategy').hidden=!on.includes('web');
 if(off.includes('web'))notes.push('请先在网页搜索设置中配置搜索服务。');
 if(on.includes('web'))notes.push(single?'已启用的搜索服务可能收到关键词，费用由各服务计收。':'还需要在网页搜索设置中授权后台调用。');
 if(off.some(k=>k!=='web'))notes.push(off.filter(k=>k!=='web').map(k=>platforms[k]).join('、')+' 尚未启用。可点「管理检索来源」确认，或清空后重新选。');
 if(!single){
  const old=cleanScope(liveCfg.sites),newly=on.filter(k=>!old.includes(k)),removed=old.filter(k=>!on.includes(k));
  notes.push('已选 '+on.length+' 个来源，保存后影响所有后台课题。');
  if(newly.length)notes.push('将启用　'+newly.map(k=>platforms[k]).join('、'));
  if(removed.length)notes.push('将停用　'+removed.map(k=>platforms[k]).join('、'))
 }
 if(state&&!state.error){
  if(on.includes('telegram'))notes.push(!state.channels?.length?'Telegram 还没有指定公开频道，请在「账号与频道」填写。':'Telegram 已指定 '+state.channels.length+' 个公开频道 · '+(state.tg?'使用已保存的会话':'公开预览'));
  if(on.includes('reddit')&&!state.reddit)notes.push('Reddit 缺少 API 应用配置，可在「账号与频道」填写。');
  if(on.includes('youtube')&&state.youtube)notes.push('YouTube 将使用已配置的 Data API 配额。')
 }
 area.textContent=notes.join('\n');area.hidden=!notes.length;
 const submit=f.querySelector('[data-a="chat-run"]');if(single&&submit)submit.disabled=!!off.length||!on.length
}
document.addEventListener('change',ev=>{if(ev.target.matches('#chat-launcher input[name=lookup],#live-options input[name=sites]'))updateSourceTotals()});
document.addEventListener('keydown',ev=>{
 if(ev.key==='Enter'&&!ev.isComposing&&ev.keyCode!==229&&ev.target.id==='query-word'&&$('#lookup-scope')){
  ev.preventDefault();$('#chat-launcher [data-a="chat-run"]')?.click()
 }
});

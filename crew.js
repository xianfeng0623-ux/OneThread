// The shared view contains reports. A role's notebook is displayed separately.
const crewReady=isDesk&&document.documentElement.dataset.team==='1';
const crewButton=(id='')=>crewReady?button('team',id,'协作中心','layers','btn team-link'):'';
const crewTime=t=>new Date(t*1000).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false});
const crewStatus={paused:'已暂停',ready:'待执行',running:'执行中',waiting:'等待重试',done:'已答复',failed:'未完成',cancelled:'已取消'};
let crew=null,crewSeq=0;
function teamTitle(id,scope){
 if(id)return runs.get(id)?.topic||'研究课题';
 if(scope==='atlas')return '知识地图';
 if(scope==='editorial')return '简报与导读';
 const [k,room]=scope.split(':');
 return (k==='talk'?'对话 · ':'本机研究 · ')+(roomOptions().get(room)||short(room,12))
}
async function fetchTeam(op='team',params={},quiet=false){
 const current=crew;if(current?.writing)return;
 const seq=++crewSeq;
 if(!current||!crewReady)return;
 current.writing=op!=='team';
 try{
  const res=await fetch('/research',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},body:JSON.stringify({op,window:windowId,id:current.id,scope:current.scope,...params}),signal:AbortSignal.timeout(10000)});
  if(!res.ok)throw Error('暂时无法读取协作记录');
  const value=await res.json();if(value.error)throw Error(value.error);
  if(seq!==crewSeq||current!==crew||!$('#crew-panel'))return;
  $('#crew-note').textContent='';current.data=value;
  if(op==='team-start')current.filter=value.teamFor?.[params.role]||'';
  if(!quiet||JSON.stringify(value)!==current.stamp)paintTeam();
  current.stamp=JSON.stringify(value);
  if(op!=='team')$('#crew-note').textContent=({'team-reuse':params.enable?'已允许同角色跨课题参考':'已撤销这条经验的跨课题授权','team-follow':'已在原会话中追加问题','team-pause':'会话已暂停','team-resume':'会话已恢复排队','team-start':'任务已加入队列','team-pin':'笔记已保存','team-forget':'已清除本角色记忆','team-stop':'任务已取消','team-config':'已保存协作设置'})[op]||'已更新'
 }catch(e){
  if(seq!==crewSeq||!$('#crew-panel'))return;
  $('#crew-note').textContent=e.message
 }finally{current.writing=false}
}
function crewRefs(ids){
 return (ids||[]).map(id=>byId['online'+id]).filter(Boolean).map(e=>button('evidence',e.id,short(e.name,18),'book','chip')).join('')
}
function crewPage(){
 const c=crew,d=c.data,p=d.progress,n=k=>d.names[k]||({system:'调度器',user:'我'})[k]||k;
 const groups=c.id?['进展','任务','消息','角色记忆','协作设置']:['角色记忆','协作设置'];
 if(!groups.includes(c.tab))c.tab=groups[0];
 const active=d.tasks.filter(t=>['running','ready','waiting'].includes(t.status));
 const menu=[...Array.from(runs.values(),j=>option('j:'+j.id,short(j.topic,49),'j:'+c.id)),
  ...uniq(['atlas',...d.spaces]).map(scope=>option('s:'+scope,teamTitle('',scope),c.id?'':'s:'+c.scope))].join('');
 let html='';
 if(c.tab==='进展'){
  const cards=d.reports.slice(-5).reverse();
  const unresolved=uniq([...p.conflicts,...cards.flatMap(r=>r.gaps)]);
  const list=arr=>arr.map(t=>`<span class="crew-topic">${esc(t)}</span>`).join('');
  html=`<div class="team-metrics">${[[p.round,'探索轮次'],[new Set([...Object.keys(d.roles),...d.tasks.map(t=>t.role)].map(r=>d.teamFor?.[r]||r)).size,'参与角色'],[active.length+(d.paths||[]).filter(t=>t.status!=='paused').length,'待办与执行中'],[d.messages.length,'近期消息']].map(([v,t])=>`<div><b>${v}</b><small>${t}</small></div>`).join('')}</div>
  <div class="hrow"><h3>研究进展</h3>${button('crew-tab','任务','查看工作会话','arrow','text')}</div>
  <p>${esc(p.question)}</p>${crewGaps(runs.get(c.id),d,n)}
  ${active.length?`<div class="crew-current">${active.slice(0,4).map(t=>`<p><b>${esc(n(t.role))}</b> · ${esc(t.goal)}</p>`).join('')}</div>`:''}
  ${p.verified?.length?'<h3>已有独立印证</h3>'+crewRefs(p.verified.map(f=>f.id)):''}
  ${p.unconfirmed?.length?'<h3>还需核实的记录</h3>'+crewRefs(p.unconfirmed.map(f=>f.id)):''}
  <h3>协作结论</h3><small>以下是角色的研究意见，点击引用核对原文。</small>
  ${cards.map(r=>`<article class="crew-item"><small>${esc(n(r.role))}　·　${crewTime(r.at)}</small><p>${esc(r.text)}</p>${crewRefs(r.refs)}</article>`).join('')||'<p class="crew-empty">还没有协作答复。继续研究后，出现相关线索时团队会按额度跟进。</p>'}
  ${unresolved.length?`<h3>待解决与分歧</h3>${unresolved.map(g=>`<p>· ${esc(g)}</p>`).join('')}`:''}
  <h3>待查方向</h3>${list(p.ready.map(r=>r.name))||'<small>暂无通过筛选的待查分支</small>'}
  <h3>最近查过</h3>${list(p.explored)||'<small>还没有完成的分支</small>'}`
 }else if(c.tab==='任务'){
  const can=d.enabled&&d.policy.enabled&&d.delegated<d.policy.limit;
  html=`<div class="crew-intro"><div><b>本组已分配 ${d.delegated} / ${d.policy.limit} 项</b>
  <small>${can?'可指定一个角色，也可以交给总管分工。':!d.policy.enabled?'自动派工已关闭。':!d.enabled?'课题当前没有运行。恢复研究后可以继续派工。':'本组派工名额已用完，继续研究后更新。'}</small></div>
  ${can?button('crew-assign','','分配任务','add','btn primary'):''}</div>
  ${sessionRows(d,can,n)}`
 }else if(c.tab==='消息'){
  html=`<small>展示交付的任务、建议和答复，不展示角色的个人笔记。</small>
  ${d.messages.slice().reverse().map(m=>`<article class="crew-item">
   <small>${crewTime(m.at)}　·　${({reply:'答复',note:'建议',task:'派工'})[m.kind]}</small>
   <h3>${esc(n(m.sender))} → ${esc(n(m.to))}</h3><p>${esc(m.text)}</p></article>`).join('')||'<p class="crew-empty">团队还没有往来消息</p>'}`
 }else if(c.tab==='角色记忆'){
  const available=c.id?Object.keys(d.names).filter(k=>!['chat','research','relevance'].includes(k)):c.scope==='editorial'?Object.keys(d.names).filter(k=>k.startsWith('brief_')||['mind_titles','mind_proof'].includes(k)):c.scope==='atlas'?['atlas','atlas_check','atlas_cross','atlas_split','semantic']:c.scope.startsWith('talk:')?['chat']:['research','relevance','mind_design','mind_sort','mind_audit','mind_align','mind_explain','mind_review','mind_titles','mind_proof','mind_headlines'];
  const keys=uniq([...Object.keys(d.roles),...available]);
  if(!c.role)c.role=keys[0];
  const b=d.roles[c.role]||{memory:[],recent:[],calls:0};
  const destination=r=>{
   if(r.reuse){
    const target=r.reuse.target?d.destinations?.find(t=>t.id===r.reuse.target&&t.stamp===r.reuse.targetKey)?.topic||'原接收课题已变更或不可用':'本空间当前及以后的获准课题';
    return '<small>'+esc(target)+' · '+esc(r.reusable&&d.policy.enabled?'同角色可复用':'已暂停复用')+' · '+date(r.reuse.at,true)+'</small>'+button('crew-reuse',r.id,'撤销复用','','text')
   }
   if(!r.canReuse)return '';
   const possible=(d.destinations||[]).filter(t=>r.sources?.every(site=>t.sites.includes(site)));
   return `<label>可参考这条经验的课题<select data-recipient="${esc(r.id)}">${possible.map(t=>option(t.id,t.topic,possible[0]?.id)).join('')}
    ${option('','本空间当前及以后所有获准课题',possible.length?'*':'')}</select></label>${button('crew-reuse',r.id,'允许同角色跨课题复用','','text')}`
  };
  const memo=r=>`<article class="crew-item"><small>${date(r.at,true)}　${esc(r.focus)}</small><p>${esc(r.note)}</p>
   ${destination(r)}</article>`;
  html=`<label>查看角色<select id="crew-role">${keys.map(k=>option(k,n(k)+(d.roles[k]?' · '+d.roles[k].calls+' 次工作':''),c.role)).join('')}</select></label>
  <p><small>近期上下文按会话隔离。长期笔记默认留在当前课题或会话。可逐条允许同一知识空间内的同角色跨课题参考工作经验。团队仍可查看已提交的答复。</small></p>
  ${button('crew-grants','','本空间的跨课题授权','layers','text')}
  <div id="crew-borrowed">${crewReceipt(b.borrowed,d.names)}</div>
  <form id="crew-pin"><label>固定笔记<textarea name="text" maxlength="260" rows="2" placeholder="下次处理此课题时，这个角色需要记住什么？">${esc(b.pin||'')}</textarea></label>
  <div class="hrow">${b.calls||b.pin?button('crew-forget','','清除本角色记忆','trash','text danger'):'<span></span>'}<button class="btn primary">保存笔记</button></div></form>
  <h3>长期笔记 · ${b.memory.length}</h3>${b.memory.map(memo).join('')||'<small>还没有长期笔记</small>'}
  <h3>最近工作</h3>${b.recent.slice().reverse().map(memo).join('')||'<small>还没有工作记录</small>'}`
 }else{
  html=`<form id="crew-config"><h3>全局协作规则</h3>
  <label class="setting">允许研究中的角色自主派工与回信<input type="checkbox" name="enabled" ${d.policy.enabled?'checked':''}></label>
  <label>每组研究最多分配多少项任务<input type="number" required min="1" max="18" name="limit" value="${d.policy.limit}"></label>
  <p>出现已筛选的后续线索后，总管会检查进展。通常每新增 5 轮有效研究再检查一次。单个任务最多转派两项，额外的协作模型请求占用已有探索额度，重试也计数。</p>
  <p>关闭协作会暂停派工与协作任务，原有的资料检索、交叉核验和角色笔记继续工作。需要暂停全部研究时请使用「暂停后台」。</p>
  <p>团队共享已授权的公开资料和工作答复。对话记录和私人群聊不会作为团队消息转发。</p>
  <button class="btn primary">保存协作设置</button></form>`
 }
 return `<div class="crew-top"><select id="crew-scope" aria-label="协作空间">${menu}</select>${ib('crew-refresh','','sync','刷新协作记录')}</div>
 <div class="agent-tabs crew-tabs">${groups.map(k=>button('crew-tab',k,k==='任务'?'工作会话':k,'',k===c.tab?'active':'')).join('')}</div><div class="crew-body">${html}</div>`
}
function crewReceipt(record,names){
 if(!record)return '';
 return `<details><summary>最近一次参考其他课题 · ${date(record.at,true)} · ${record.count} 条</summary>
  ${record.items.map(it=>`<article class="crew-item"><small>${esc(teamTitle(it.job)+' · '+(names[it.role]||it.role))} · ${date(it.at,true)}</small><h3>${esc(it.focus)}</h3><p>${esc(it.note)}</p></article>`).join('')}
  ${record.count>record.items.length?'<p>有经验已移除或不再授权，内容已隐藏。</p>':''}</details>`
}
async function recheckBorrowed(){
 const c=crew,el=$('#crew-borrowed'),role=c?.role;
 if(!c?.id||!el||!dlg.open||!c.data.roles[role]?.borrowed||c.checking)return;
 c.checking=true;
 try{
  const res=await fetch('/research',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},
    body:JSON.stringify({op:'team-receipt',window:windowId,id:c.id,role}),signal:AbortSignal.timeout(5000)});
  const data=await res.json();
  if(!res.ok||data.error)throw Error();
  if(!el.isConnected||!dlg.open||crew!==c||c.role!==role)return;
  const opened=el.querySelector('details')?.open;
  c.data.roles[role].borrowed=data.borrowed;
  el.innerHTML=crewReceipt(data.borrowed,c.data.names);
  if(opened&&el.firstElementChild)el.firstElementChild.open=true
 }catch{
  if(el.isConnected&&c===crew&&c.role===role){
   el.textContent='无法确认跨课题授权，已隐藏引用内容。';
   delete c.data.roles[role].borrowed
  }
 }finally{c.checking=false}
}
function paintTeam(){
 const panel=$('#crew-panel');if(!panel||!crew?.data)return;
 const scroll=dlg.scrollTop,open=new Set([...panel.querySelectorAll('details[data-work][open]')].map(x=>x.dataset.work));
 panel.innerHTML=crewPage();
 for(const el of panel.querySelectorAll('details[data-work]'))el.open=open.has(el.dataset.work);
 dlg.scrollTop=scroll
}
ui.team=id=>{
 crew={id:id||runs.keys().next().value||'',scope:'atlas',tab:'进展',role:''};
 showBox('协作中心','<div id="crew-note" role="status"></div><div id="crew-panel">读取本机研究记录…</div>',true,true);
 fetchTeam()
};
ui['crew-tab']=tab=>{crew.tab=tab;paintTeam();dlg.scrollTop=0};
ui['crew-refresh']=()=>fetchTeam();
ui['crew-stop']=task=>{if(confirm('取消这项工作？已发送的模型请求可能仍会计数。'))fetchTeam('team-stop',{task})};
ui['crew-reuse']=entry=>{
 const role=crew.role,row=crew.data.roles[role]?.memory.find(r=>r.id===entry);
 if(!row||!row.reuse&&!row.canReuse)return toast('笔记已变化，请刷新');
 const enable=!row.reuse,name=crew.data.teams[crew.data.teamFor[role]];
 const target=enable?document.querySelector('[data-recipient="'+CSS.escape(entry)+'"]')?.value:'';
 if(target===undefined)return toast('请刷新后重新选择课题');
 const recipient=crew.data.destinations?.find(t=>t.id===target);
 if(target&&!recipient)return toast('接收课题已变更，请刷新');
 const scope=target?'仅「'+recipient.topic+'」的':'本空间当前及以后所有获准课题的';
 const prompt=enable?'允许'+scope+'「'+name+'」参考以下经验？匹配后，主题和笔记会发给相应工作环节的模型。请确认其中不含私人信息。只要原笔记移除或所需来源不再授权，就停止复用。':'撤销后不再跨课题提供这条经验。已经发出的请求、已经形成的研究记录会保留。';
 if(confirm(prompt+'\n\n'+row.focus+'\n'+row.note))
  fetchTeam('team-reuse',{role,entry,enable,target,targetKey:recipient?.stamp,revision:row.revision,token:row.reuse?.token||''})
};
ui['crew-forget']=()=>{if(confirm('清除这个角色在当前空间的近期记录、长期笔记和固定笔记？已经发出的消息和共享证据会保留。'))fetchTeam('team-forget',{role:crew.role})};
ui['crew-assign']=task=>{
 const d=crew.data,previous=d.tasks.find(t=>t.id===task);
 const groups=Object.entries(d.teams||{}).map(([k,name])=>{
  const choices=d.workers.filter(r=>d.teamFor[r]===k);
  return choices.length?'<optgroup label="'+esc(name)+'">'+choices.map(r=>option(r,name+' · '+d.names[r],previous?.role||(crew.filter?d.workers.find(x=>d.teamFor[x]===crew.filter):'director'))).join('')+'</optgroup>':''
 }).join('');
 $('.crew-body').innerHTML=`<form id="crew-assign" data-previous="${esc(previous?.id||'')}">${previous?'<p>继续追问　'+esc(previous.goal)+'</p>':''}<label>交给<select name="role" ${previous?'disabled':''}>${groups||d.workers.map(k=>option(k,d.names[k],'director')).join('')}</select></label>
 <label>要解决的问题<textarea name="goal" rows="4" required maxlength="180" placeholder="写明需要核对的公开问题。不要填写账号、密钥或私人信息。"></textarea></label>
 <small>这是后续研究，会使用当前课题的探索额度。</small><div class="hrow">${button('crew-tab','任务','取消')}<button type="submit" class="btn primary">提交任务</button></div></form>`;
 $('#crew-assign textarea').focus()
};
document.addEventListener('change',e=>{
 if(e.target.id==='crew-scope'){
  const key=e.target.value;crew.id=key.startsWith('j:')?key.slice(2):'';crew.scope=crew.id?'atlas':key.slice(2);
  crew.filter='';crew.role='';crew.tab=crew.id?'进展':'角色记忆';crew.data=null;$('#crew-panel').textContent='读取本机研究记录…';fetchTeam()
 }
 if(e.target.id==='crew-role'){crew.role=e.target.value;paintTeam();recheckBorrowed()}
});
document.addEventListener('submit',e=>{
 const f=e.target;
 if(!['crew-pin','crew-assign','crew-config'].includes(f.id))return;
 e.preventDefault();const fields=f.elements;
 if(f.id==='crew-pin')fetchTeam('team-pin',{role:crew.role,text:fields.text.value.trim()});
 if(f.id==='crew-assign')fetchTeam(f.dataset.previous?'team-follow':'team-start',{task:f.dataset.previous,goal:fields.goal.value.trim(),role:fields.role.value});
 if(f.id==='crew-config')fetchTeam('team-config',{enabled:fields.enabled.checked,limit:Number(fields.limit.value)})
});
if(crewReady)setInterval(()=>{
 if(!document.hidden&&$('#crew-borrowed'))recheckBorrowed();
 if(dlg.open&&$('#crew-panel')&&crew?.data&&!document.hidden&&!$('.crew-body form')&&!$('#crew-panel button:focus-visible')&&!$('#crew-panel select:focus'))fetchTeam('team',{},true)
},6500);

function sessionRows(d,can,n){
 const sessions=new Map();
 for(const t of d.tasks){
  const key=t.session||t.id;
  if(!sessions.has(key))sessions.set(key,[]);
  sessions.get(key).push(t)
 }
 const paths=d.paths||[];
 const items=Array.from(sessions,([key,turns])=>({key,turns,t:turns.at(-1)}));
 const teamOf=t=>d.teamFor?.[t.role]||'';
 const priority={running:0,ready:1,waiting:2,paused:3,failed:4};
 const tabs=[['','全部'],...Object.entries(d.teams||{})];
 const menu=tabs.map(([k,label])=>button('crew-filter',k,label+' '+(items.filter(x=>!k||teamOf(x.t)===k).length+(!k||k==='investigator'?paths.length:0)),'',k===(crew.filter||'')?'btn primary':'btn')).join('');
 const filtered=items.filter(({t})=>!crew.filter||teamOf(t)===crew.filter)
  .sort((a,b)=>(priority[a.t.status]??5)-(priority[b.t.status]??5)||b.t.at-a.t.at);
 const routeRows=!crew.filter||crew.filter==='investigator'?paths.map(p=>{
  const k=crew.id+'|'+p.id,meter=d.usage?.[p.session];
  return `<article class="crew-item session-row" data-status="${p.status}">
   <div class="hrow"><b>调查员　<small>寻迹 · ${esc(p.session.slice(-6).toUpperCase())}</small></b><span class="crew-topic">${esc(crewStatus[p.status])}</span></div>
   <p>${esc(p.label)}</p><small>${esc(p.hint)}${p.lastRole?' · 上次处理　'+esc(n(p.lastRole)):''}${meter?' · '+meter.calls+' 次请求':''}</small>
   <small>${p.query?'检索　'+esc(p.query):''}</small>
   <div class="buttons">${button('route-info',k,'查看线索','book','text')}${p.status==='paused'?button('qx-release',k,'解除暂停','','text'):button('qx-hold',k,'暂停线索','','text')}${button('qx-route-ask',k,'问千寻','spark','text')}</div>
  </article>`
 }).join(''):'';
 const rows=filtered.map(({key,turns,t})=>{
  const current=['ready','waiting','running'].includes(t.status),paused=t.status==='paused',last=t.events?.at(-1);
  const controls=[
   current?button('crew-pause',t.id,'暂停会话','','text'):paused&&d.enabled&&d.policy.enabled?button('crew-resume',t.id,'恢复会话','','text'):'',
   current||paused?button('crew-stop',t.id,'结束','','text danger'):'',
   can&&t.status==='done'?button('crew-follow',t.id,'继续追问','add','text'):''
  ].join('');
  const meter=d.usage?.[key];
  const usage=meter?meter.calls+' 次请求 · '+(meter.reported===meter.calls?meter.tokens+' tokens':meter.reported?'已知 '+meter.tokens+' tokens，部分未回报':'用量未回报'):'暂无请求回执';
  return `<article class="crew-item session-row" data-status="${t.status}">
  <div class="hrow"><b>${esc(d.teams?.[teamOf(t)]||n(t.role))}　<small>${esc(n(t.role))} · ${esc(key.slice(-6).toUpperCase())} · 第 ${t.turn||1} 轮</small></b><span class="crew-topic">${esc(crewStatus[t.status]||t.status)}</span></div>
  <p>${esc(t.goal)}</p>
  ${t.report?`<p class="crew-result">${esc(t.report)}</p>${crewRefs(t.refs)}`:''}
  ${t.gaps?.length?'<p>待核实　'+esc(t.gaps.join('、'))+'</p>':''}
  ${t.subscribers?.length?'<small>这份调查同时答复 '+(t.subscribers.length+1)+' 个请求</small>':''}
  ${t.leads?.length?'<small>送入相关性筛选 · '+t.leads.length+' 条新线索</small>':''}
  ${t.error?'<p>'+esc(t.error)+'</p>':''}
  ${current&&last?'<small>'+esc(last.label)+'　'+crewTime(last.at)+'</small>':''}
  <div class="hrow"><small>${esc(n(t.sender))}指派 · ${crewTime(t.at)} · 优先级 ${t.priority} · ${t.scope==='world'?'全局':'课题'}</small><div class="buttons">${controls}</div></div>
  <details data-work="${esc(key)}"><summary>工作记录　·　${usage}</summary>${turns.map(v=>`<p>第 ${v.turn||1} 轮　${esc(v.goal)}</p>
   ${v!==t&&v.report?'<p>'+esc(v.report)+'</p>'+crewRefs(v.refs):''}
   ${(v.events||[]).map(r=>'<small>'+crewTime(r.at)+'　'+esc(r.label)+(r.query?'　'+esc(r.category+' · '+r.query):'')+(r.count!=null?' · '+r.count+' 条':'')+'</small>').join('')}`).join('')}</details>
  </article>`
 }).join('');
 return '<div class="buttons crew-filters">'+menu+'</div><small>会话独立处理。暂停后，在途请求可能仍计费，迟到的结果不写入。恢复会话不会重启暂停的课题。</small>'+(routeRows+rows||'<p class="crew-empty">当前筛选下还没有会话。</p>')
}
ui['crew-filter']=key=>{crew.filter=key;paintTeam()};
ui['crew-pause']=task=>fetchTeam('team-pause',{task});
ui['crew-resume']=task=>fetchTeam('team-resume',{task});
ui['crew-follow']=task=>ui['crew-assign'](task);

ui['crew-grants']=async()=>{
 const panel=document.createElement('dialog');
 panel.className='qx-memory-grant';
 panel.setAttribute('aria-label','跨课题授权');
 panel.innerHTML='<h2>跨课题授权</h2><p>授权限本知识空间内的同一角色。撤销后保留原笔记和已完成的研究。</p><div aria-live="polite">正在读取…</div><div class="buttons"><button class="btn" type="button">关闭</button></div>';
 const list=panel.querySelector('div');
 const owner=crew;
 let timer,loading=false,revoked=false;
 const hide=()=>{list.textContent='重新核对授权后显示。'};
 const sync=async row=>{
  if(loading||!panel.open)return;
  loading=true;
  try{
   const body=row?{op:'team-grant-revoke',id:row.id,role:row.role,entry:row.entry,token:row.token,revision:row.revision}:{op:'team-grants'};
   const res=await fetch('/research',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},body:JSON.stringify({...body,window:windowId}),signal:AbortSignal.timeout(8000)});
   const data=await res.json();
   if(!res.ok||data.error||!Array.isArray(data.grants))throw Error(data.error||'无法确认授权，请刷新重试');
   if(row)revoked=true;
   if(!panel.open||document.hidden)return;
   if(!row&&list.dataset.current===JSON.stringify(data.grants.map(r=>[r.token,r.active,r.scope]))&&list.querySelector('article'))return;
   list.dataset.current=JSON.stringify(data.grants.map(r=>[r.token,r.active,r.scope]));
   list.replaceChildren();
   if(!data.grants.length)list.textContent='本空间没有跨课题的经验授权。';
   for(const grant of data.grants){
    const entry=document.createElement('article');entry.className='crew-item';
    entry.innerHTML=`<small>${date(grant.at,true)} · ${esc(grant.name)} · ${grant.active?'已授权':'已暂停'}</small>
     <h3>${esc(grant.topic)}</h3><p>接收范围　${esc(grant.scope)}</p>
     ${grant.active?'<p>'+esc(grant.focus)+'　'+esc(grant.note)+'</p>':'<small>授权条件已变化，笔记内容已隐藏。</small>'}
     <button type="button" class="text danger">撤销授权</button>`;
    entry.querySelector('button').onclick=()=>{
     if(!loading&&confirm('撤销「'+grant.topic+'」的这条经验授权？已经发出的请求无法撤回。'))sync(grant)
    };
    list.append(entry)
   }
  }catch(e){list.textContent=e.message||'无法核对授权，内容已隐藏。'}
  finally{loading=false}
 };
 const visible=()=>{if(document.hidden)hide();else sync()};
 document.addEventListener('visibilitychange',visible);
 panel.querySelector('button').onclick=()=>panel.close();
 panel.onclose=()=>{
  clearInterval(timer);document.removeEventListener('visibilitychange',visible);panel.remove();
  if(revoked&&crew===owner&&dlg.open&&$('#crew-panel')){
   const input=$('#crew-pin textarea'),draft=input?.value,role=crew.role;
   fetchTeam().then(()=>{if(input&&crew===owner&&crew.role===role&&$('#crew-pin textarea'))$('#crew-pin textarea').value=draft})
  }
 };
 document.body.append(panel);panel.showModal();timer=setInterval(()=>{if(!document.hidden)sync()},6500);
 await sync()
};

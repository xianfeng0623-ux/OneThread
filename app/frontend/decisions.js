// The status summary reads the same job snapshot as the desktop controls.
function resultsPanel(j){
 const labels=uniq(['有独立印证','部分印证','存在分歧','待独立核实',...j.findings.map(f=>f.state)]);
 const latest=j.reads.slice().reverse().find(x=>x.error);
 const message=!j.findings.length?'没有形成可引用的判断':j.findings.some(f=>f.against?.length)?'有反面材料，需要重新核对':'查看最新判断与缺口';
 return '<section class="paper"><h3>'+message+'</h3><div class="buttons">'+labels.map(s=>button('fact-list',JSON.stringify([j.id,s]),s+' '+j.findings.filter(f=>f.state===s).length,'','chip')).join('')+'</div>'+
 (latest?'<small>最近一次未完整读取　'+esc(readAdvice(j,latest))+'</small>':'')+
 '<div class="buttons">'+button('job-diff',j.id,'上次以来的变化','history','text')+button('review-three',j.id,'下一步查什么','compass','text')+button('study-policy',j.id,'方向与停止条件','settings','text')+'</div>'+
 '<small>'+esc(limitLine(j))+'</small></section>'
}
function limitLine(j){
 const p=j.limits||{};
 return '本题探索调用 '+(p.total||0)+' 次（从启用计数起）　'+(p.calls?'本轮剩余 '+Math.max(0,p.calls-p.used)+' 次':'未设单题次数上限')+(p.until?'　截至 '+date(p.until,true):'')+(p.quiet?'　连续无新增 '+p.idle+'/'+p.quiet:'')+(p.sources?'　新增独立出处 '+p.added+'/'+p.sources:'')
}
function readAdvice(j,x){
 const r=j.routes.find(v=>v.id===x.route);
 const action=/LOGIN|AUTH|登录|账号|配置/.test(x.error)?'核对平台授权或配置':/冷却|429|403|限流/.test(x.error)?'等待平台恢复，避免重复请求':/字幕/.test(x.error)?'核对原片、转写授权与可用字幕':'查看来源与网络状态';
 return (x.error||'未返回材料，原因未知')+' · '+action+' · '+(r?.status==='waiting'&&r.delay?'预计 '+date(r.delay,true)+' 重试':'没有确定的重试时间')+' · 读取本身不扣模型次数，筛选另计'
}
ui['fact-list']=value=>{
 const [id,state]=JSON.parse(value),j=runs.get(id);
 showBox(state,j.findings.filter(f=>f.state===state).map(f=>row('evidence','online'+f.id,f.name,short(f.statement,108)+'　'+(f.why||'核对独立来源及适用条件'))).join('')||'<p>还没有这类结论。</p>',false,true)
};
function changeRows(j){
 const last=db.inspections?.['check:'+j.id]||0;
 const rows={'新增':[],'被修正':[],'时效待查':[],'待决定':[]};
 for(const f of j.findings){
  if(factChange(f)<=last)continue;
  const type=f.pending||f.against?.length?'待决定':factDue(f)?'时效待查':f.corrected||f.versions?.length?'被修正':f.statement.includes('日期已过')?'时效待查':'新增';
  rows[type].push(f)
 }
 return {rows,last}
}
ui['job-diff']=id=>{
 const j=runs.get(id),{rows,last}=changeRows(j);
 showBox('研究变化','<p>'+(last?'自 '+date(last,true)+' 确认阅读以来':'首次查看，显示当前已保留的记录')+'。预览不会改变研究。</p>'+
 Object.entries(rows).map(([name,items])=>'<details class="paper" '+(items.length?'open':'')+'><summary>'+name+' · '+items.length+'</summary>'+items.map(f=>row('evidence','online'+f.id,f.name,date(factChange(f),true)+' · '+f.statement+(f.versions?.[0]?'　上次判断　'+f.versions[0].statement:''))).join('')+'</details>').join('')+
 button('job-mark',JSON.stringify([id,now()]),'将本页标为已看','ok','btn primary'),true,true)
};
ui['job-mark']=value=>{const [id,time]=JSON.parse(value);(db.inspections??={})['check:'+id]=time;save();backBox()};
ui['review-three']=id=>{
 const j=runs.get(id),items=j.routes.filter(b=>['ready','waiting'].includes(b.status)&&!b.hidden&&!(db.inspections?.['skip:'+id]||[]).includes(b.id)).sort((a,b)=>(b.rating?.priority||0)-(a.rating?.priority||0)).slice(0,3);
 const boxes=items.map(b=>{
  const k=id+'|'+b.id;
  return '<section class="paper">'+row('route-info',k,b.label,b.rating?.notes?.join(' · ')||b.why||b.hint)+
  '<p>待核实　'+esc(b.q)+'<br>可用来源　'+esc(j.cfg.sites.map(s=>platforms[s]||s).join('、'))+'</p>'+button('priority-check',k,'优先查这条','arrow','btn')+button('gap-skip',k,'略过这条推荐','','text')+'</section>'
 });
 showBox('优先复查','<p>按探索优先级选取，略过推荐会保留原队列。</p>'+(boxes.join('')||'<p>暂无可选线索。</p>')+button('gap-reset',id,'恢复略过的推荐','','text')+button('ctl-queue',id,'查看完整队列','list'),false,true)
};
ui['gap-skip']=v=>{const [id,route]=v.split('|');((db.inspections??={})['skip:'+id]??=[]).push(route);save();modalBack.pop();ui['review-three'](id)};
ui['gap-reset']=id=>{(db.inspections??={})['skip:'+id]=[];save();modalBack.pop();ui['review-three'](id)};
ui['priority-check']=value=>{if(confirm('将优先探索这条线索并继续此课题。延伸检索会使用共享次数。'))ui.priority(value)};
function studyStop(j){
 const p=j.limits||{};
 if(j.stopReason)return j.stopReason;
 if(p.until&&p.until<=now())return '已到本题截止时间';
 if(p.calls&&p.used>=p.calls)return '本题探索次数已用完';
 if(p.quiet&&p.idle>=p.quiet)return '连续多轮没有新增判断';
 if(p.sources&&p.added>=p.sources)return '新增出处已达目标';
 return ''
}
ui['study-budget']=id=>{
 const j=runs.get(id),b=serviceCaps?.budget,reason=j&&studyStop(j);
 const failure=j?.routes.find(r=>r.status==='waiting'&&r.hint)?.hint;
 const status=reason||failure||guideIssue(j);
 const today=b?'今日已用 '+b.used+' / '+b.limit+' 次，剩余 '+b.remaining+' 次。其中 '+b.protected+' 次保留给指定课题。':'尚未读到今日额度，请检查后台连接。';
 showBox('研究额度与条件','<div class="study-limits">'+
  (status?'<p class="guide-issue" role="status">'+esc(status)+'</p>':'')+
  (j?'<strong>'+esc(j.topic)+'</strong>'+row('study-policy',id,'本题次数与停止条件',limitLine(j)):'<p>新课题默认使用每日寻迹额度。开始后可在导图底部单独设置本题次数和截止时间。</p>')+
  row('qx-config','','每日寻迹次数与运行时段',today)+
  row('usage-view','','研究权限与保底比例','研究权限 · '+({no:'禁止',ask:'每次询问',auto:'允许'}[db.permissions.research]||'未设置')+'。首轮不扣寻迹次数，模型服务仍可能收费。')+
  row('budget-models','','模型请求与费用上限','查看全局、角色和工作环节的每日请求数、每题费用。服务商余额或限流需在服务商处核对。')+
  row('live-settings','','检索来源',(liveCfg.sites||[]).map(k=>platforms[k]||k).join('、')||'选择至少一个来源')+
  button('budget-control','','打开探索控制','compass')+(j&&j.status!=='quota'?jobAction(j,'继续本题'):'')+'</div>')
};
ui['budget-control']=()=>{navigate('journey');if(guidePreparing)guideSetupBar()};
ui['budget-models']=async()=>{
 if(!agentCatalog)await readAgents();
 if(!agentCatalog)return toast(agentError||'无法读取模型设置');
 const c=agentDraft,keys=uniq(['default',...Object.keys(c.limits||{})]);
 const titles={...Object.assign({},...Object.values(c.agents)),...c.teamNames,default:'全局默认'};
 showBox('模型请求与费用上限','<p>按全局、角色和具体工作环节分别检查。修改后点「应用到草稿」，再点「保存分配」。</p>'+
 keys.map(k=>row('budget-edit',k,titles[k]||k,limitSummary(c,k)||'当前未设上限')).join('')+button('research-models','','全部模型设置','settings'))
};
ui['budget-edit']=k=>{ui['research-models']();$('#agent-root .primary-row')?.scrollIntoView({block:'center'});ui['model-limit'](k)};
ui['study-policy']=id=>{
 const j=runs.get(id),p=j.limits||{};
 const num=(title,k,max)=>'<label>'+title+'<input type="number" min="1" max="'+max+'" step="1" name="'+k+'" value="'+(p[k]||'')+'" placeholder="不限制"></label>';
 const time=p.until&&p.until>now()?new Date((p.until-new Date(p.until*1000).getTimezoneOffset()*60)*1000).toISOString().slice(0,16):'';
 manageForm('policy-form','本题探索设置','<b>'+esc(j.topic)+'</b><p>'+esc(limitLine(j))+'</p><label>优先方向<select name="mode">'+[['normal','综合排序'],['fill','直接补缺'],['alternative','潜在替代'],['world','自由探索']].map(([k,s])=>option(k,s,p.mode)).join('')+'</select></label>'+
 input('排除含这些词的线索，逗号分隔。仅本机匹配','exclude',(p.exclude||[]).join('，'),false,false)+
 (studyStop(j)?'<p class="guide-issue">'+esc(studyStop(j))+'。保存后重新计数，过期的截止时间已清空。请核对后保存，再手动继续。</p>':'')+
 '<h3>满足任一条件后暂停</h3><div class="costgrid">'+num('新增独立出处','sources',5000)+num('连续无新增判断的轮数','quiet',2000)+num('本题自动探索次数','calls',100000)+'<label>截止时间<input name="until" type="datetime-local" value="'+time+'"></label></div><small>从保存时重新计数。只统计经整条结论核对且去重的独立出处，首次提问和首轮检索不扣次数。运行中的请求可能返回，达到条件后停止新派工。修改条件不会自动恢复课题。</small>',id,'保存本题设置')
};
document.addEventListener('submit',async e=>{
 const f=e.target;if(f.id!=='policy-form')return;
 const d=Object.fromEntries(new FormData(f)),id=f.dataset.key;
 const result=await live('study-policy',{id,policy:{mode:d.mode,exclude:d.exclude.split(/[,，]/).map(s=>s.trim()).filter(Boolean),quiet:+d.quiet,calls:+d.calls,sources:+d.sources,until:d.until?Math.floor(new Date(d.until).getTime()/1000):0}});
 if(result?.jobs){closeDialog();showJob(id,false);toast('已保存，暂停的课题需手动继续')}
});
function crewGaps(j,d,n){
 if(!j||!d.tasks?.length)return '';
 const clusters=new Map();
 for(const t of d.tasks){
  const k=t.gapKey||normalizedText(t.goal);
  if(!clusters.has(k))clusters.set(k,[]);
  clusters.get(k).push(t)
 }
 return '<details class="paper"><summary>按待核实问题查看 · '+clusters.size+'</summary>'+[...clusters.values()].map(ts=>{
  const t=ts.at(-1),names=uniq(ts.map(t=>n(t.role)));
  const state=j.status==='paused'?'课题已暂停':t.status==='ready'?'尚未调度':t.status==='done'&&!t.refs?.length?'已读，缺少原文':crewStatus[t.status];
  const links=uniq(ts.flatMap(x=>x.refs||[]));
  const gaps=uniq(ts.flatMap(x=>x.gaps||[]));
  return '<h3>'+esc(t.goal)+'</h3><p>主责　'+esc(names.join('、'))+'　·　'+esc(state)+'</p>'+crewRefs(links)+'<small>未决　'+esc(gaps.join('、')||'暂无已记录的分歧')+'<br>可查　'+esc(j.cfg.sites.map(k=>platforms[k]||k).join('、'))+'<br>结束条件　'+esc(limitLine(j))+'</small>'
 }).join('')+'</details>'
}
function conversationScope(){
 const related=db.tasks.find(t=>t.id===chatRoom||db.minds.find(m=>m.id===chatRoom)?.taskId===t.id);
 const job=runs.get(chatRoom),msgs=chatHistory(chatRoom),pins=msgs.filter(x=>x.fixed);
 const name=roomOptions().get(chatRoom)||'当前会话';
 const refs=roomRefs(chatRoom);
 const notes=related?db.notes.filter(x=>x.parent==='task:'+related.id):[];
 const pos=related?pendingCriteria(related).filter(c=>!c.covered):[];
 return '<p>'+esc(name)+'</p><small>本机历史 '+msgs.length+' 条，模型参考最近 14 条有效消息，每条最多 1,600 字。可额外固定最多 3 条。更早内容保留在本机，图片不随历史发送。</small>'+
 '<div class="buttons">'+button('export-dialogue','','导出本会话','download','text')+button('pin-dialogue','','固定关键判断 '+pins.length,'saved','text')+'</div>'+
 (related?'<h3>本题进展</h3><p>'+related.refs.length+' 条依据 · '+notes.length+' 条本机记录 · '+pos.length+' 项条件待核查</p>'+pos.map(x=>'<p>'+esc(x.c)+'</p>').join('')+button('task',related.id,'查看本题','research'):'')+
 (job?resultsPanel(job):'')+'<h3>本题可引用的公开依据</h3>'+(refs.map(n=>row('evidence',n.id,refTitle(n),short(n.claim,88))).join('')||'<small>无固定材料，提问时按问题检索。</small>')+
 (notes.length?'<h3>私人材料 · 默认不发送</h3><small>选择某条可将内容作为本轮草稿，在输入框检查后手动发送。</small>'+notes.map(n=>row('use-private',n.id,n.type||'记录',short(n.text,65))).join(''):'')
}
ui['room-scope']=()=>showBox('本次对话参考什么',conversationScope(),false,true);
ui['pin-dialogue']=()=>showBox('固定关键判断','<p>固定内容会随本会话的后续提问发送给模型。</p>'+chatHistory(chatRoom).map((m,i)=>row('pin-chat',i,m.fixed?'已固定 · 取消固定':'固定这条',short(m.text,120))).reverse().join(''),false,true);
ui['pin-chat']=i=>{
 const msg=chatHistory(chatRoom)[i];if(!msg)return;
 if(!msg.fixed&&chatHistory(chatRoom).filter(x=>x.fixed).length>=3)return toast('最多固定三条');
 msg.fixed=!msg.fixed;save();backBox();backBox();ui['room-scope']()
};
ui['export-dialogue']=()=>download('一线千寻对话.md',chatHistory(chatRoom).map(v=>(v.user?'我':'一线千寻')+'　'+date(v.at,true)+'\n\n'+v.text+webMarkdown(v)).join('\n\n---\n\n'));
ui['use-private']=id=>{
 const t=db.notes.find(n=>n.id===id);if(!t)return;
 backBox();const ta=$('#speak textarea');if(!ta)return;
 const text=ta.value+'\n我的私人记录（仅供参考）\n'+t.text;
 if(text.length>6000)return toast('当前草稿空间不足，请手工摘录');
 ta.value=text;ta.dispatchEvent(new Event('input',{bubbles:true}));ta.focus()
};
function recentContext(room){
 const all=chatHistory(room).filter(v=>!v.failed),tail=all.slice(-14);
 return [...all.filter(v=>v.fixed&&!tail.includes(v)).slice(0,3),...tail]
}
function roomSummary(){
 const t=db.tasks.find(t=>t.id===chatRoom);
 return button('room-scope','',t?'本题进展 · '+t.refs.length+' 条依据 · '+db.notes.filter(n=>n.parent==='task:'+t.id).length+' 条记录':'上下文与历史','book','text')
}


ui['start-question']=()=>showBox('从一个问题开始','<form id="question-type"><label>问题<input required maxlength="90" name="prompt" placeholder="输入要解决的问题"></label><label>希望得到什么<select name="start">'+
 (isDesk?'<option value="search">单次检索 · 回到对话核对公开原文</option><option value="launch">持续研究 · 生成思维导图并跟进</option><option value="explore">自主探索 · 只丰富知识地图</option>':'')+
 '<option value="mind">本机导图 · 选择是否联网</option><option value="manual">手动研究 · 先整理自己的依据</option></select></label><p>下一步确认范围和来源，此处不发起检索。</p><button class="btn primary">下一步</button></form>');
document.addEventListener('submit',event=>{
 if(event.target.id!=='question-type')return;
 event.preventDefault();const f=event.target.elements,q=f.prompt.value.trim(),t=f.start.value;if(!q)return;
 closeDialog();
 if(t==='manual')return editTask({title:q});
 if(t==='mind'){draftMind=q;mindId='';navigate('mind');const local=$('#mind-start [name=localOnly]')||$('#local-scope')?.parentNode.querySelector('[name=localOnly]');if(local&&!local.checked)local.click();return}
 chatWindow();searchForm(q,t,t==='launch')
});


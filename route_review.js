// AI revisions are shared research results. Personal route locks and decisions belong to this workspace.
function routeNames(plan,key){
 const p=plan?.paths?.[key],g=p&&plan.groups.find(g=>g.id===p[0]);
 return g?[g.name,g.sections?.[p[1]]||'']:null
}
function routeMoves(m,next){
 const list=[];
 for(const n of m.nodes.slice(1)){
  const before=routeNames(m.solution,n.id),after=routeNames(next,n.id);
  if(!before||n.manual||m.buckets?.[n.id])continue;
  if(JSON.stringify(before)!==JSON.stringify(after))list.push({id:n.id,title:n.title,before,after})
 }
 return list
}
function receiveRoutes(m,next,prior){
 if(next?.version===m.serverVersion||!next?.version)return false;
 const restoring=next.version===m.requestedRestore;
 delete m.requestedRestore;
 m.serverVersion=next.version;
 if(m.solution&&m.solution.version!==next.version&&!restoring){
  const moves=routeMoves(m,next);
  if(moves.length||m.proposal){
   m.proposal=next;return true
  }
 }
 delete m.proposal;
 const first=!m.solution;
 acceptPlan(m,next);
 if((first||restoring)&&Array.isArray(prior))m.solutionVersions=prior.slice(0,2);
 return true
}
function withLocks(m,groups){
 if(!m.buckets)return groups;
 const out=groups.map(g=>({...g,sections:{...g.sections}}));
 for(const [id,path] of Object.entries(m.buckets)){
  if(!Array.isArray(path)||!path[0]||!m.nodes.some(n=>n.id===id))continue;
  let g=out.find(g=>g.name===path[0]);
  if(!g){g={id:Math.max(0,...out.map(g=>g.id))+1,name:path[0],sections:{},scope:'保留的手动归类',candidate:true};out.push(g)}
  if(path[1]&&!Object.values(g.sections).includes(path[1]))g.sections[Math.max(0,...Object.keys(g.sections).map(Number).filter(Number.isInteger))+1]=path[1]
 }
 return out
}
ui['review-moves']=()=>{
 const m=activeMind(),next=m.proposal;if(!next)return toast('暂无待审的整理');
 const moves=routeMoves(m,next);
 const path=a=>a?.filter(Boolean).join(' › ')||'移出路线，保留材料';
 showBox('核对整理建议','<p>'+date(next.at,true)+' · '+moves.length+' 张已有材料拟调整归属。勾选接受，未选的保留原归属并锁定。采用新版会同时更新说明、新路线和新增材料，已有手工归类优先。</p>'+
 '<div class="panel pad"><b>新版路线</b><p>'+esc(next.groups.map(g=>g.name).join(' · '))+'</p></div>'+
 '<div class="buttons">'+button('apply-moves',next.version,'采用勾选项及新版说明','ok','btn primary')+button('decline-moves',next.version,'保留当前版')+button('close','','稍后处理','','text')+'</div>'+
 moves.map(v=>'<label class="review-move"><input type="checkbox" checked data-route-change="'+esc(v.id)+'"> <span><b>'+esc(v.title)+'</b><br>'+esc(path(v.before))+' → '+esc(path(v.after))+'</span></label>').join(''),true)
};
ui['apply-moves']=version=>{
 const m=activeMind(),p=m.proposal;if(!p||String(p.version)!==version)return toast('整理已更新，请重新核对');
 const skipped=new Set($$('[data-route-change]:not(:checked)').map(e=>e.dataset.routeChange));
 mapSnapshot(m);m.buckets??={};
 for(const v of routeMoves(m,p))if(skipped.has(v.id))m.buckets[v.id]=v.before;
 acceptPlan(m,p);delete m.proposal;views.delete(m.id);closeDialog();save();mindPage();toast('已更新，原版保存在整理记录里')
};
ui['decline-moves']=version=>{
 const m=activeMind();if(!m.proposal||String(m.proposal.version)!==version)return toast('整理已更新，请重新核对');
 delete m.proposal;closeDialog();save();mindPage();toast('这个窗口保留原版，研究材料未删除')
};
function planCounts(){
 const {m,ordered,root}=currentView();
 const types=[['records','路线与条件'],['lead','待查线索'],['context','旁支参考']];
 return '<p>根问题 1 张 · '+primaryItems(root).length+' 条路线 · '+comparisonRows(m).length+' 个方案 · '+ordered.length+' 张材料。相同做法收在同一路线，比较材料可以支撑多项，以下按归属只计一次。</p><div class="buttons">'+types.map(([k,label])=>button('plan-filter',k,label+' '+ordered.filter(n=>(n.extra||'records')===k).length,'','btn')).join('')+button('plan-filter','all','全部')+'</div>'
}
ui['plan-filter']=key=>{
 const field=$('#plan-search');if(!field)return;
 if(key==='all'){field.value='';field.oninput();return}
 const {ordered,index}=currentView();field.value='';
 $('#solution-list').innerHTML=ordered.filter(n=>(n.extra||'records')===key).map(n=>row('plan-detail',n.id,n.title,(index.get(n.parent)?.title||'')+' · '+n.kind)).join('')||empty('此类暂无材料')
};
ui['plan-menu']=()=>{
 const tools=$$('.solution-top > div:last-child button,.solution-nav > div:last-child button').filter(el=>el.dataset.a!=='plan-menu');
 showBox('导图工具','<div class="buttons">'+tools.map(el=>button('tool-forward',JSON.stringify([el.dataset.a,el.dataset.id||'']),el.textContent.trim()||el.title||el.getAttribute('aria-label'),'','btn')).join('')+'</div>')
};
ui['tool-forward']=raw=>{
 const [a,id]=JSON.parse(raw);
 closeDialog();$$('.solution-top button,.solution-nav button').find(n=>n.dataset.a===a&&(n.dataset.id||'')===id)?.click()
};
function compareMatrix(d,conditions,choices){
 const chosen=choices.filter(v=>d.selected?.includes(v.n.id));
 if(chosen.length<2)return '<p>选择 2～3 项并排查看。材料未说明的条件按未知处理。</p>';
 const tr=(name,fn)=>'<tr><th>'+esc(name)+'</th>'+chosen.map(v=>'<td>'+fn(v)+'</td>').join('')+'</tr>';
 return '<div class="matrix-wrap"><table>'+tr('方案',v=>'<b>'+esc(v.n.title)+'</b>')+tr('适用性',v=>esc(v.out))+
 tr('证据',v=>esc(v.n.evidence?.kind||'待核实'))+conditions.map((c,i)=>tr(c.support,v=>'<b>'+esc(v.tests[i].mark)+'</b><br>'+esc(v.tests[i].reason))).join('')+
 tr('适用说明',v=>esc(v.n.desc||'未知'))+tr('溯源',v=>button('plan-detail',v.n.id,'查看材料','book','text'))+'</table></div>'
}
ui['compare-pick']=id=>{
 const d=comparisonData(activeMind());d.selected??=[];
 if(d.selected.includes(id))d.selected=d.selected.filter(k=>k!==id);
 else if(d.selected.length<3)d.selected.push(id);else return toast('最多同时比较三项');
 redrawChoice()
};
ui['compare-enable']=id=>{
 const d=comparisonData(activeMind()),c=d.sets[d.slot].find(x=>x.id===id);
 if(c){c.off=!c.off;redrawChoice()}
};


// Comparison decisions stay on the current map and goal. Evidence revisions invalidate old manual verdicts.
function comparisonStamp(n){
 const raw=[n.title,n.summary?.answer,n.desc,...n.leaves.map(a=>[a.id,a.desc,a.proof?.map(id=>byId[id]?.f?.statement)])];
 let hash=0;for(const c of JSON.stringify(raw))hash=(Math.imul(hash,31)+c.charCodeAt(0))|0;
 return String(hash)
}
function assessOptions(rows,cs,d){
 return rows.map(n=>{
  const tests=cs.map(c=>checkCondition(c,n,d)),must=tests.filter((v,i)=>!cs[i].soft);
  const out=must.some(t=>t.mark==='冲突')?'先放下':must.length&&must.every(t=>t.mark==='支持')?'材料支持':'待核实';
  const score=tests.reduce((a,v,i)=>a+(cs[i].soft?(v.mark==='支持'?1:v.mark==='冲突'?-1:0):0),0);
  return {n,out,tests,score}
 }).sort((a,b)=>['材料支持','待核实','先放下'].indexOf(a.out)-['材料支持','待核实','先放下'].indexOf(b.out)||b.score-a.score)
}
function choiceSummary(m,details=false){
 const d=comparisonData(m),cs=d.sets[d.slot].filter(c=>!c.off),rows=comparisonRows(m);
 if(!cs.length)return details?'<p>尚未选用条件。先对照适用范围，再核实原文。</p>'+button('compare-map','','设置取舍条件','layers'):'';
 const list=assessOptions(rows,cs,d);
 const groups=['材料支持','待核实','先放下'].map(label=>({label,items:list.filter(x=>x.out===label)}));
 if(!details)return groups.map(({label,items})=>label+' '+items.length).join(' · ');
 return '<section class="paper"><h3>条件 '+(d.slot?'B':'A')+' 下的取舍</h3><p>'+esc(cs.map(c=>(c.soft?'偏好 · ':'必需 · ')+c.support).join('、'))+'</p>'+
 groups.map(({label,items})=>'<details><summary>'+label+'　'+items.length+'</summary>'+items.map(({n,tests})=>row('plan-detail',n.id,n.title,tests.map((v,k)=>cs[k].support+' · '+v.mark).join('　'))).join('')+'</details>').join('')+
 button('compare-map','','调整条件与比较','layers','text')+'<small>只按现有文字和手动判断初筛。偏好只影响排序。</small></section>'
}
function conditionStrip(d){
 return '<div class="criterion-list">'+d.sets[d.slot].map(c=>'<div class="buttons">'+button('compare-enable',c.id,(c.off?'已停用 · ':'生效 · ')+c.support+(c.reject?' / 排除「'+c.reject+'」':''),'','chip')+
 button('condition-strength',c.id,c.soft?'偏好':'必需','swap','text')+ib('compare-delete',c.id,'trash','删除条件 '+c.support)+'</div>').join('')+'</div>'
}
function redrawChoice(){
 save();if(page==='mind'&&activeMind()&&$('.answer-board'))mindPage();compareDialog(true)
}
ui['condition-strength']=id=>{
 const d=comparisonData(activeMind()),c=d.sets[d.slot].find(x=>x.id===id);if(!c)return;
 c.soft=!c.soft;redrawChoice()
};
function evidenceNoticeLinks(f,m){
 const id='online'+f.id;
 const notes=db.notes.filter(t=>t.parent===id),tasks=db.tasks.filter(t=>t.refs.includes(id)),briefs=[];
 for(const issue of articleView().items)for(const story of issue.stories)for(const src of [story,...reportsFor(story)])if(Object.hasOwn(src.refs||{},id))briefs.push(src);
 const count=notes.length+tasks.length+briefs.length;
 return count?'<details><summary>引用此材料的记录 · '+count+'</summary>'+
 notes.map(n=>row('edit-note',n.id,n.type||'随记',short(n.text,62))).join('')+tasks.map(t=>row('task',t.id,t.title,opts[t.status])).join('')+
 briefs.map(b=>row('brief-open',b.key,b.title,b.text)).join('')+'</details>':''
}
function resolvedNotice(d,f,stamp){
 const choice=d.resolved?.[f.id];
 return choice?.stamp===stamp?choice:null
}
function decideNotice(d,f,stamp,assigned){
 const choice=resolvedNotice(d,f,stamp);
 return (choice?'<p>'+esc(choice.kind)+' · '+date(choice.at,true)+'　'+esc(choice.why)+'</p>':'')+
 button('notice-choice',f.id,choice?'修改处理结果':'处理这条更新','edit','text')+evidenceNoticeLinks(f)
}
ui['notice-choice']=id=>{
 const {m,...tree}=currentView(),d=comparisonData(m),item=newerEvidence(m,tree).entries.find(e=>e.f.id===id);
 if(!item)return toast('这条材料已发生变化');
 const {f,stamp,assigned}=item,prior=resolvedNotice(d,f,stamp);
 manageForm('notice-form','处理后续材料','<h3>'+esc(f.name)+'</h3><p>'+esc(f.statement)+'</p><blockquote>'+esc(f.support[0].quote)+'</blockquote>'+
  '<label>处理方式<select name="choice">'+['保留待查','无关，驳回本次提醒','作为补充依据','作为限制或反证'].map(k=>option(k,k,prior?.kind)).join('')+'</select></label>'+
  '<label>关联做法<select name="target">'+option('','不指定做法')+comparisonRows(m).map(n=>option(n.id,n.title,prior?.target||assigned?.id)).join('')+'</select></label>'+
  input('处理理由（仅本机）','why',prior?.why||'',true,false)+'<small>只在此导图关联原话，不覆盖原判断或移动卡片。同一说法有实质变化时会重新提醒。</small>',id,'保存处理结果');
 $('#notice-form').dataset.stamp=stamp;
 $('#notice-form').dataset.map=m.id
};
document.addEventListener('submit',ev=>{
 const form=ev.target;if(form.id!=='notice-form')return;ev.preventDefault();
 const {m,...tree}=currentView(),d=comparisonData(m),id=form.dataset.key,item=newerEvidence(m,tree).entries.find(e=>e.f.id===id);
 if(!item||m.id!==form.dataset.map||form.dataset.stamp!==item.stamp)return toast('判断有变化，请重新打开材料');
 const fd=new FormData(form),kind=fd.get('choice'),target=fd.get('target'),n=tree.index.get(target);
 if(kind.startsWith('作为')&&!n)return toast('请选择要关联的做法');
 const old=d.resolved?.[id];
 (d.resolved??={})[id]={kind,target,title:n?.title||'',why:fd.get('why').trim(),at:now(),stamp:item.stamp};
 if(old)(d.decisions??=[]).unshift({...old,id});
 d.seen[id]=item.stamp;save();closeDialog();mindPage();toast('已记录，原有方案和原文保持不变')
});
function manuallyLinked(m,n){
 const d=comparisonData(m);
 const rows=Object.entries(d.resolved||{}).filter(([k,r])=>r.target===n.id&&r.title===n.title&&r.kind.startsWith('作为')&&byId['online'+k]);
 if(!rows.length)return '';
 return '<section class="paper"><b>我关联的后续材料</b>'+rows.map(([k,r])=>{
  const f=byId['online'+k].f;
  return row('evidence','online'+k,r.kind+' · '+f.name,(r.stamp===noticeStamp(f)?'':'内容已变，请重新核实 · ')+r.why+'　'+date(r.at,true))
 }).join('')+'</section>'
}
function noticeStamp(f){
 return ['v2',f.statement,f.state,f.pending?.statement||'',...(factDue(f)?['时效待查']:[]),...(f.life?.revision?[f.life.revision]:[]),...[...(f.support||[]),...(f.against||[])].map(x=>[x.url,x.quote].join(' ')).sort()].join('|')
}


function proofTotals(records){
 const refs=uniq(records.flatMap(r=>r.source?.proof||[])).map(k=>byId[k]).filter(Boolean);
 if(!refs.length)return '';
 const total=new Set(refs.map(sourceID)).size;
 const latest=Math.max(...refs.map(r=>r.at||0));
 return '<small>'+refs.length+' 个片段 · '+total+' 个出处（未判定彼此独立） · 最近收录 '+date(latest,true)+'</small>'
}


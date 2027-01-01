// Local evidence carried across reading, study, maps, and conversations.
let studySeed=null;
function refTitle(n){return (n.time!=null?mm(n.time)+' · ':'')+n.name}
function articleRefs(key){
 const found=articleByKey(key);if(!found)return [];
 const ids=uniq([found.story,found.parent,...found.sequence].flatMap(x=>Object.keys(x.refs||{})));
 return ids.map(id=>byId[id]).filter(Boolean)
}
function relatedRefs(n){
 const linked=[];
 for(const issue of articleView().items)for(const story of issue.stories){
  const all=articleRefs(story.key);if(all.includes(n))linked.push(...all)
 }
 return uniq([...linked,...evidence.filter(r=>r.bv===n.bv&&r.time!=null)]).filter(r=>r.id!==n.id)
}
function referenceChecks(entries,chosen=[]){
 if(!entries.length)return '';
 return '<details open class="carry-list"><summary>选用已有出处 · '+entries.length+'</summary>'+entries.map(n=>'<label><input name="carry" type="checkbox" value="'+esc(n.id)+'" '+(chosen.includes(n.id)?'checked':'')+'><span>'+esc(refTitle(n))+'<small>'+esc(short(n.claim,100))+'</small></span></label>').join('')+'</details>'
}
ui['brief-task']=key=>{
 const found=articleByKey(key);if(!found)return;
 const entries=articleRefs(key);
 editTask({title:found.story.title,briefKey:key,entries})
};
function seedFromTask(id){
 const t=db.tasks.find(t=>t.id===id);if(!t)return;
 const linked=db.minds.find(m=>m.taskId===id);
 if(linked)return ui['open-map'](linked.id);
 studySeed={task:id,refs:t.refs,brief:t.briefKey};
 draftMind=t.title;navigate('mind');$('#mind-start input')?.focus()
}
function linkedStudy(m){
 const task=db.tasks.find(t=>t.id===m.taskId);
 const ids=uniq([...(task?.refs||[]),...(m.carriedRefs||[])]).filter(k=>byId[k]&&!m.excludedRefs?.includes(k));
 return {task,ids}
}
function carryTools(m){
 const {task,ids}=linkedStudy(m);if(!task&&!ids.length&&!m.briefKey)return '';
 return button('carry-open',m.id,'关联材料 '+ids.length,'book','text')
}
ui['carry-open']=id=>{
 const m=db.minds.find(x=>x.id===id);if(!m)return;
 const {task,ids}=linkedStudy(m);
 showBox('关联材料',(task?'<h3>'+esc(task.title)+'</h3><p>'+esc(task.desc)+'</p>'+pendingCriteria(task).map(v=>'<p>'+esc(v.c)+' · '+v.reason+'</p>').join('')+button('task',task.id,'研究台','research'):'')+
 (m.briefKey?button('brief-open',m.briefKey,'原简报','book'):'')+
 button('study-talk',id,'带着出处对话','spark')+
 '<p>仅关联已有材料。私人笔记和待验证条件留在本机，不自动放进对话。</p>'+
 ids.map(k=>row('evidence',k,refTitle(byId[k]),byId[k].claim)).join('')+
 (task?'<h3>本机实践记录</h3>'+noteList('task:'+task.id):''),true,true)
};
ui['study-talk']=id=>chatWindow('','',id);
function roomRefs(id){
 const m=db.minds.find(m=>m.id===id),t=db.tasks.find(t=>t.id===id);
 return (m?linkedStudy(m).ids:t?.refs||[]).map(k=>byId[k]).filter(Boolean).filter(isPublicExcerpt).slice(0,10)
}
function seedPanel(){
 if(!studySeed)return '';
 return '<section class="panel pad"><div class="hrow"><b>沿用已有材料</b>'+button('drop-seed','','解除关联','','text')+'</div><small>引用保留在本机。联网研究仅用下方问题起步，不附带笔记。</small>'+referenceChecks(studySeed.refs.map(k=>byId[k]).filter(Boolean),studySeed.refs)+'</section>'
}
ui['drop-seed']=()=>{studySeed=null;mindPage()};
function localOnlyPanel(){
 return '<div class="local-options"><label><input type="checkbox" name="localOnly" form="mind-start"> 只查本机资料</label><label hidden id="local-judge"><input type="checkbox" name="localJudge" form="mind-start"> 允许模型复核候选摘录</label><small id="local-scope">联网研究会把问题交给配置的研究模型，并在获准的平台检索。</small></div>'
}
document.addEventListener('change',e=>{
 if(!['localOnly','localJudge'].includes(e.target.name)||!$('#mind-start'))return;
 const f=$('#mind-start').elements;$('#local-judge').hidden=!f.localOnly.checked;
 if(f.studyCalls){f.studyCalls.disabled=f.localOnly.checked;f.studyCalls.parentElement.hidden=f.localOnly.checked}
 $('#local-scope').textContent=!f.localOnly.checked?'联网研究会把问题交给配置的研究模型，并在获准的平台检索。':f.localJudge.checked?'最多调用一次相关性复核模型，发送问题及最多 22 条候选公开摘录。配置的网关可能转发。':'仅在本机进行文字和本地向量筛选，本次不调用外部模型。'
});
function comparisonRows(m){
 const {root}=planIndex(m);
 return primaryItems(root).flatMap(g=>{
  const kids=primaryItems(g).filter(n=>n.category);
  return kids.length?kids:[g]
 })
}
function comparisonData(m){
 const k=m.goalId||'original';
 return (m.comparisons??={})[k]??={slot:0,sets:[[],[]],verdicts:{},seen:{},pending:{}}
}
function compareCopy(n){return [n.title,n.desc,n.summary?.answer,...n.leaves.map(a=>a.desc)].filter(Boolean).join('。')}
function checkCondition(c,n,d){
 const entry=d.verdicts[n.id+'|'+c.id];
 if(entry&&entry.title===n.title&&entry.stamp===comparisonStamp(n))return entry;
 const chunks=compareCopy(n).split(/[。！？；\n]/).filter(Boolean);
 const include=chunks.find(x=>normalizedText(x).includes(normalizedText(c.support)));
 const exclude=(c.reject||'').split(/[、|，,]/).map(normalizedText).filter(Boolean);
 const deny=exclude.length&&chunks.find(x=>exclude.some(k=>normalizedText(x).includes(k)));
 const reason=deny||include;
 const mark=deny&&!include?'冲突':include&&!deny&&!/(不支持|尚未|未见|不能|无法|未确认|不确定|待核|不提供|不含|没有|未知|不保证|并非|并不)/.test(include)?'支持':'未知';
 return {mark,reason:reason?short(reason,115):'现有说明没有匹配依据'}
}
function compareDialog(preserve=false){
 const m=activeMind(),d=comparisonData(m),cs=d.sets[d.slot].filter(c=>!c.off),rows=comparisonRows(m);
 const pos=preserve?dlg.scrollTop:0;
 const choices=assessOptions(rows,cs,d);
 const counts=['材料支持','待核实','先放下'].map(t=>t+' '+choices.filter(v=>v.out===t).length).join('　');
 showBox('按条件比较','<div class="buttons">'+[0,1].map(i=>button('compare-slot',String(i),'条件 '+(i?'B':'A'),'','btn '+(i===d.slot?'chosen':''))).join('')+button('compare-reset','','清空本组','','text')+'</div>'+
 '<p>按卡片原话初筛，不更改导图。支持只表示文字匹配，不代表已经独立确认。可以逐项改判。点条件开关，点「必需」切换为只影响排序的偏好。</p>'+
 '<form id="compare-add"><input name="support" required maxlength="36" placeholder="想要的条件，如长期可用"><input name="reject" maxlength="36" placeholder="冲突词，可用逗号分隔"><button class="btn primary">添加</button></form>'+
 conditionStrip(d)+compareMatrix(d,cs,choices)+
 '<h3>'+counts+'</h3><div class="candidate-grid">'+choices.map(({n,out,tests})=>'<section class="panel pad">'+tag(out)+button('compare-pick',n.id,d.selected?.includes(n.id)?'取消并排':'并排比较','','text')+'<h3>'+esc(n.title)+'</h3>'+tests.map((t,i)=>'<label>'+esc(cs[i].support)+'<select aria-label="'+esc(n.title+' · '+cs[i].support)+'" data-verdict="'+esc(n.id+'|'+cs[i].id)+'">'+['自动判断','支持','冲突','未知'].map(v=>option(v,v,t.manual?t.mark:'自动判断')).join('')+'</select></label><b>'+esc(t.mark)+'</b>　'+esc(t.reason)+'<br>').join('')+
 (cs.length?'':'<p>'+esc(short(n.desc||n.summary?.answer,105))+'</p>')+button('plan-detail',n.id,'查看依据','book','text')+'</section>').join('')+'</div>',true,!preserve);
 dlg.scrollTop=pos
}
ui['compare-map']=()=>compareDialog();
ui['compare-slot']=slot=>{comparisonData(activeMind()).slot=Number(slot);redrawChoice()};
ui['compare-reset']=()=>{const d=comparisonData(activeMind());d.sets[d.slot]=[];redrawChoice()};
ui['compare-delete']=id=>{const d=comparisonData(activeMind());d.sets[d.slot]=d.sets[d.slot].filter(c=>c.id!==id);redrawChoice()};
document.addEventListener('submit',e=>{
 if(e.target.id!=='compare-add')return;
 e.preventDefault();const f=e.target.elements,d=comparisonData(activeMind()),support=f.support.value.trim();
 if(!support)return;
 d.sets[d.slot].push({id:uid(),support,reject:f.reject.value.trim()});redrawChoice()
});
document.addEventListener('change',e=>{
 const k=e.target.dataset.verdict;if(!k)return;
 const m=activeMind(),d=comparisonData(m),n=planIndex(m).index.get(k.split('|')[0]);if(!n)return;
 if(e.target.value==='自动判断')delete d.verdicts[k];
 else d.verdicts[k]={title:n.title,stamp:comparisonStamp(n),mark:e.target.value,manual:true,reason:'你的本机判断'};
 redrawChoice()
});


// Match only materials added since the last approved outline. This layer never rearranges cards.
function newerEvidence(m,tree){
 const study=runs.get(m.id),index=new Map(),entries=[];
 if(!study||!m.solution?.at)return {index,entries,unread:0};
 const dirs=primaryItems(tree.root),targets=dirs.flatMap(g=>primaryItems(g).filter(k=>k.category));
 const sets=targets.map(n=>{
  const title=n.category||n.title;
  const words=(title.normalize('NFKC').toLowerCase().match(/[a-z][a-z0-9.+_-]*|[\u4e00-\u9fff]{2,}/g)||[]).filter(x=>x.length>=3&&!['api','app','token','免费层','赠送额度','注册赠额','免费额度','中转额度','订阅内模型额度'].includes(x));
  return {n,words}
 });
 const known=m.solution.seen||{},d=comparisonData(m);
 const recent=study.findings.filter(f=>f.relevance==='direct'&&f.support?.length&&((!known[f.id]&&f.at>m.solution.at)||f.pending||factDue(f)||f.life?.changed>m.solution.at));
 const routes=new Map(study.routes.map(b=>[b.id,b]));
 const groups=new Map();
 for(const f of recent){
  const b=routes.get(f.route);
  const key=b?.bridge?f.route:f.id;
  if(!groups.has(key))groups.set(key,[]);
  groups.get(key).push(f)
 }
 for(const group of groups.values()){
  const text=normalizedText(group.map(x=>x.name+' '+x.statement).join(' '));
  const matches=sets.map(({n,words})=>[n,words.filter(w=>text.includes(normalizedText(w))).reduce((s,w)=>s+w.length,0)]).sort((a,b)=>b[1]-a[1]);
  const top=matches[0],guess=top&&top[1]>=4&&top[1]>(matches[1]?.[1]||0)?top[0]:null;
  for(const f of group){
   const stamp=noticeStamp(f),prior=[f.at,f.statement,f.state,f.pending?.at||'',...(f.against||[]).map(x=>x.key)].join('|');
   if(d.seen[f.id]===prior)d.seen[f.id]=stamp;
   const linked=targets.filter(t=>t.leaves.some(v=>v.id===f.id||v.proof?.includes('online'+f.id)));
   if(!linked.length)linked.push(...dirs.filter(t=>t.leaves.some(v=>v.id===f.id||v.proof?.includes('online'+f.id))));
   const assigned=linked[0]||guess;
   const row={f,assigned,linked,stamp,fresh:d.seen[f.id]!==stamp};
   entries.push(row);
   if(assigned)for(const id of new Set((linked.length?linked:[assigned]).flatMap(n=>[n.id,n.parent]))){
    if(!index.has(id))index.set(id,[]);index.get(id).push(row)
   }
  }
 }
 return {index,entries,unread:entries.filter(x=>x.fresh).length}
}
function changePanel(id=''){
 const {m,...tree}=currentView(),updates=newerEvidence(m,tree),d=comparisonData(m),cs=d.sets[d.slot].filter(c=>!c.off);
 const records=id?updates.index.get(id)||[]:updates.entries;
 const rejected=v=>resolvedNotice(d,v.f,v.stamp)?.kind.startsWith('无关');
 const parts=records.slice().sort((a,b)=>Number(!!rejected(a))-Number(!!rejected(b))||Number(b.fresh)-Number(a.fresh)).map(({f,assigned,linked,stamp,fresh})=>{
  const hints=cs.filter(c=>[c.support,c.reject].some(k=>k&&match(f.statement,k))).map(c=>c.support);
  const flag=factState(f);
  d.seen[f.id]=stamp;
  return (resolvedNotice(d,f,stamp)?.kind.startsWith('无关')?'<details class="paper"><summary>已驳回 · '+esc(f.name)+'</summary>':'')+'<div class="panel pad"><small>'+date(factChange(f),true)+' · '+esc(linked.length?'已引用 · '+linked.map(n=>n.title).join('、'):assigned?'可能关联 · '+assigned.title:'尚未匹配方案 · 待审')+(fresh?' · 新材料':'')+'</small><h3>'+esc(f.name)+'</h3>'+
   (hints.length?'<p>涉及条件　'+esc(hints.join('、'))+'</p>':'')+
   tag(flag)+'<p>'+esc(f.statement)+'</p><blockquote>'+esc(f.support[0].quote)+'</blockquote>'+decideNotice(d,f,stamp,assigned)+
   button('evidence','online'+f.id,'核对原话','book','text')+button('change-pending',f.id,d.pending[f.id]?'移出待验证':'加入待验证','add','text')+'</div>'+(resolvedNotice(d,f,stamp)?.kind.startsWith('无关')?'</details>':'')
 });
 if(records.length){save();mindPage()}
 showBox('后续材料 · '+records.length,'<p>按同一回溯任务和名称匹配。新线索可能补充或挑战原判断，尚未改动导图。</p>'+parts.join('')+(records.length?'':'<p>上次整理后尚无新的直接依据。</p>'),true,true)
}
ui['change-list']=id=>changePanel(id);
ui['change-pending']=id=>{
 const m=activeMind(),d=comparisonData(m),f=runs.get(m.id)?.findings.find(x=>x.id===id);if(!f)return;
 if(d.pending[id]){
  const note=db.notes.find(t=>t.id===d.pending[id]);if(note){note.type='随记';note.result=note.result||'已移出待验证，原记录保留'}delete d.pending[id]
 }else{
  const k=uid();d.pending[id]=k;db.notes.unshift({id:k,parent:'online'+id,at:now(),type:'待核实',text:'复查「'+m.name+'」 · '+f.statement})
 }
 save();const el=$$('#dialog [data-a="change-pending"]').find(x=>x.dataset.id===id);if(el)el.textContent=d.pending[id]?'移出待验证':'加入待验证'
};

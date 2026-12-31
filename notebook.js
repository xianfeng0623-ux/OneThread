// Notes are private by default. Keep the quoted source separate from interpretation.
const noteKinds=['随记','个人判断','反例','实践结果','待核实'];
const practiceFields={environment:'环境与版本',operation:'实际操作',expected:'预期',actual:'实际结果',boundary:'适用范围',retry:'下次重试条件'};
let noteFilter='';
function noteApplies(n){return !noteFilter||n.type===noteFilter||noteFilter==='due'&&n.due&&n.due<=dateKey()&&!n.result}
function noteFilters(){
 return '<div class="buttons filters">'+['',...noteKinds,'due'].map(k=>button('note-filter',k,k==='due'?'到期未复查':k||'所有类型','','btn '+(k===noteFilter?'chosen':''))).join('')+'</div>'
}
ui['note-filter']=k=>{noteFilter=k;refresh()};
function noteDetails(n){
 const data=Object.entries(practiceFields).filter(([k])=>n[k]).map(([k,name])=>'<dt>'+name+'</dt><dd>'+esc(n[k])+'</dd>').join('');
 const past=(n.past||[]).map(p=>'<p>'+date(p.at,true)+' · '+esc(p.text)+'<br>'+esc(p.result||'')+'</p>').join('');
 return (n.webOrigin?originLabel(n.webOrigin):'')+(n.excerpt?'<blockquote>'+esc(n.excerpt)+'</blockquote>':'')+
 (n.type==='实践结果'?tag(n.outcome||'未实测','quiet')+'<small>　限个人记录的环境，换设备需重新验证。</small>':'')+
 (data?'<details class="paper"><summary>环境与重试条件</summary><dl>'+data+'</dl></details>':'')+
 (n.due?'<p>复查日 '+esc(n.due)+' · '+(n.result?'已记录结果':n.due<=dateKey()?'已到期':'待复查')+'</p>':'')+
 (n.result?'<p>复查结果　'+esc(n.result)+'</p>':'')+(past?'<details><summary>原判断与历次复查</summary>'+past+'</details>':'')
}
function noteForm(parent='',id='',type='',excerpt='',origin=null){
 const t=db.notes.find(n=>n.id===id)||{};
 parent=t.parent||parent;
 const n=byId[parent],task=db.tasks.find(x=>'task:'+x.id===parent),selected=t.type||type||(task?'实践结果':'随记');
 const header=(t.webOrigin||origin)?originLabel(t.webOrigin||origin):n||task?'<div class="note-anchor">'+button(n?'evidence':'task',n?.id||task.id,n?.name||task.title,'link','text')+
 (n?'<details open><summary>'+esc(labelRecord(n))+' · '+date(n.at,true)+'</summary><blockquote>'+esc(n.claim)+'</blockquote></details>':'')+'</div>':'';
 manageForm('note-editor',t.id?'编辑笔记':'记录想法',header+'<small hidden class="draft-notice"></small><label>类型<select name="type">'+noteKinds.map(v=>option(v,v,selected)).join('')+'</select></label>'+
 input('我的记录','text',t.text,true)+'<input name="parent" type="hidden" value="'+esc(parent)+'">'+
 (excerpt||t.excerpt?input('引用原句','excerpt',t.excerpt||excerpt,true,false):'')+
 '<div id="note-practice"><label>验证进度<select name="outcome">'+['未实测','仅核对材料','实测成功','实测失败','结果不确定'].map(v=>option(v,v,t.outcome)).join('')+'</select></label>'+
 Object.entries(practiceFields).map(([key,name])=>input(name,key,t[key],false,false)).join('')+'</div>'+
 '<details class="paper" id="note-check"><summary>安排复查与记录结果</summary><label>复查日<input type="date" name="due" value="'+esc(t.due)+'"></label>'+input('这次核实了什么','result',t.result,true,false)+'</details>'+
 (t.id?noteDetails({...t,webOrigin:null,excerpt:null}):''),id);
 const f=$('#note-editor');
 if(t.webOrigin||origin)f.dataset.webOrigin=JSON.stringify(t.webOrigin||origin);
 restoreText(f);restoreExtraDraft(f);
 f.elements.type.onchange=()=>updateNoteFields(f);updateNoteFields(f)
}
function updateNoteFields(f){
 const type=f.elements.type.value;
 f.querySelector('#note-practice').hidden=type!=='实践结果';
 if(['待核实','反例'].includes(type)||f.elements.due.value)f.querySelector('#note-check').open=true
}
function readNotebookEntry(form,k,f){
 const old=db.notes.find(n=>n.id===k),item={...f,id:k||uid(),at:now(),past:old?.past||[]};
 if(form.dataset.webOrigin)item.webOrigin=JSON.parse(form.dataset.webOrigin);
 if(old&&(old.text!==f.text||old.result!==f.result||old.outcome!==f.outcome))item.past=[{text:old.text,result:old.result,at:old.at},...item.past];
 if(f.type!=='实践结果')for(const name of ['outcome',...Object.keys(practiceFields)])delete item[name];
 noteFilter='';return item
}
function restoreExtraDraft(form){
 try{const saved=JSON.parse(localStorage.getItem(draftKey(form)+'.meta')||'{}');
  for(const [key,value] of Object.entries(saved))if(form.elements[key]&&key!=='parent'&&key!=='text')form.elements[key].value=value
 }catch{}
}
function clearExtraDraft(f){try{localStorage.removeItem(draftKey(f)+'.meta')}catch{}}
document.addEventListener('input',e=>{
 const f=e.target.closest('#note-editor');if(!f)return;
 const fields=Object.fromEntries(new FormData(f));delete fields.text;delete fields.parent;
 try{localStorage.setItem(draftKey(f)+'.meta',JSON.stringify(fields))}catch{draftNotice(f,'本机空间不足，附加字段未保存')}
});
function refActions(n){
 const tasks=db.tasks.filter(t=>t.refs.includes(n.id));
 return '<div class="buttons">'+button('counter-note',n.id,'用选中原话写反例','edit','text')+button('topic-from-ref',n.id,'建立主题','folder','text')+button('study-relations',n.id,'理解关系','branch','text')+'</div>'+
 tasks.map(t=>row('task',t.id,'已关联 · '+t.title,opts[t.status])).join('')
}
let lastQuote='';
document.addEventListener('selectionchange',()=>{
 const s=getSelection();
 if(s?.toString().trim()&&s.anchorNode?.parentElement?.closest('blockquote,.context-lines'))lastQuote=s.toString().trim().slice(0,900)
});
ui['counter-note']=id=>{
 const n=byId[id];if(!n)return;
 const q=lastQuote&&[n.claim,n.body,...(n.f?.support||[]).map(r=>r.quote)].some(v=>v?.includes(lastQuote))?lastQuote:n.claim;
 noteForm(id,'','反例',q);lastQuote=''
};
function criteria(t){
 const parts=s=>String(s||'').split(/\n+/).map(s=>s.trim()).filter(Boolean);
 return uniq([...parts(t.accept).map(x=>'满足 · '+x),...parts(t.reject).map(x=>'排除 · '+x)])
}
const proofKinds=['待核实','支持','限制','反例','背景'];
function refAssignment(t,n){
 const p=t.proofs?.[n.id]||{};
 return '<div class="proof-assignment" data-proof="'+esc(n.id)+'"><label>对应条件<select name="criterion">'+option('','题目整体',p.criterion)+criteria(t).map(c=>option(c,c,p.criterion)).join('')+'</select></label>'+
 '<label>证据作用<select name="role">'+proofKinds.map(c=>option(c,c,p.role)).join('')+'</select></label></div>'
}
document.addEventListener('change',e=>{
 const parent=e.target.closest('.proof-assignment');if(!parent)return;
 const t=db.tasks.find(x=>x.id===activeTask);if(!t)return;
 (t.proofs??={})[parent.dataset.proof]={criterion:parent.querySelector('[name=criterion]').value,role:parent.querySelector('[name=role]').value};
 save();refresh()
});
function pendingCriteria(t){
 return criteria(t).map(c=>{
  const matches=t.refs.filter(id=>byId[id]&&t.proofs?.[id]?.criterion===c),roles=matches.map(id=>t.proofs[id].role);
  const covered=roles.includes('支持')&&!roles.some(v=>v==='反例'||v==='限制');
  return {c,matches,covered,reason:roles.includes('反例')?'有反例，需查适用范围':roles.includes('限制')?'核实限制':covered?'有支持材料，待实践':'缺少支持'}
 }).sort((a,b)=>Number(a.covered)-Number(b.covered)||a.matches.length-b.matches.length)
}
function taskSummary(t,refs){
 const checklist=pendingCriteria(t);
 const sourceCount=new Set(refs.map(sourceID)).size;
 const records=db.notes.filter(n=>n.parent==='task:'+t.id);
 const failures=db.notes.filter(n=>n.outcome==='实测失败'&&(records.includes(n)||t.refs.includes(n.parent)||match(n.text,t.title)));
 const tests=records.filter(n=>/^实测/.test(n.outcome||''));
 const advice=sourceCount===1&&refs.length>=3?'已有 '+refs.length+' 个片段来自同一出处。请在目标设备或环境复现，记录版本、预期和实际结果，或找第二个出处交叉核对。':checklist.find(x=>!x.covered)?.c||nextStep[t.goal];
 return '<div class="hint"><b>下一步</b>　'+esc(advice)+'<br><small>'+records.length+' 条本机记录 · '+tests.length+' 次实际运行</small></div>'+
 failures.map(n=>row('edit-note',n.id,'曾经失败 · '+(n.environment||'未填环境'),n.retry||n.text)).join('')+
 checklist.map(c=>'<details '+(c.covered?'':'open')+' class="paper"><summary>'+esc(c.c)+'　'+c.reason+'</summary>'+c.matches.map(id=>row('evidence',id,refTitle(byId[id]),t.proofs[id].role)).join('')+'</details>').join('')+
 '<div class="buttons">'+button('save-journey',t.id,'保存探索路径','route','text')+button('topic-from-task',t.id,'建立主题','folder','text')+'</div>'
}
function recommendationReason(t,n){
 const key=pendingCriteria(t).find(x=>!x.covered&&textOverlap(x.c,n.name+n.claim)>0);
 return key?'可核对 '+key.c:t.refs.some(id=>byId[id]&&sourceID(byId[id])===sourceID(n))?'补同一来源的上下文':t.briefKey&&articleRefs(t.briefKey).includes(n)?'来自同一份调查':'命中问题中的词，需核实'
}
function textOverlap(a,b){
 const pairs=String(a).toLowerCase().match(/[a-z0-9.]+|[\u4e00-\u9fff]+/g)||[];
 return uniq(pairs.flatMap(w=>/^[a-z]/.test(w)?[w]:Array.from({length:w.length-1},(_,i)=>w.slice(i,i+2)))).filter(w=>String(b).toLowerCase().includes(w)).length
}
function prioritizedRefs(n){
 const otherTasks=db.tasks.filter(t=>t.refs.includes(n.id)),article=new Set(relatedRefs(n));
 return evidence.filter(e=>e.id!==n.id).map(e=>{
  const same=sourceID(e)===sourceID(n),related=otherTasks.some(t=>t.refs.includes(e.id))||article.has(e)||e.name===n.name;
  return [e,(related?(same?70:100):same?42:0)+textOverlap(n.name+n.claim.slice(0,45),e.name+e.claim)]
 }).sort((a,b)=>b[1]-a[1]).map(a=>a[0])
}


function journeyList(){
 return (db.journeys||[]).map(j=>row('journey',j.id,j.name,date(j.at,true)+' · '+j.steps.length+' 步')).join('')
}
ui['save-journey']=id=>{
 const t=db.tasks.find(t=>t.id===id);if(!t)return;
 const steps=t.refs.map(k=>byId[k]).filter(Boolean);
 if(!steps.length)return toast('先关联至少一条材料');
 const prev=(db.journeys||[]).find(j=>j.task===id);
 manageForm('journey-form','保存这次探索',input('路径标题','name',prev?.name||short(t.title,68))+
 steps.map((n,i)=>{
  const s=prev?.steps.find(v=>v.id===n.id);
  return '<section class="paper"><label><input type="checkbox" name="pick" value="'+esc(n.id)+'" checked> '+esc(refTitle(n))+'</label><blockquote>'+esc(n.claim)+'</blockquote>'+
   '<select aria-label="这一步的性质" name="role'+i+'">'+['浏览','推断','证据','亲自验证'].map(v=>option(v,v,s?.role||'证据')).join('')+'</select>'+
   input('为什么从这里转向下一步','why'+i,s?.why||t.proofs?.[n.id]?.criterion||'',false,false)+input('当时的判断','thought'+i,s?.thought||'',false,false)+'</section>'
 }).join('')+input('最终判断与还缺的验证','final',prev?.final||t.desc,true,false)+'<small>只保存勾选的步骤。不额外记录日常浏览历史。</small>',id,'保存路径')
};
document.addEventListener('submit',e=>{
 const f=e.target;if(f.id!=='journey-form')return;
 const d=new FormData(f),selected=d.getAll('pick'),t=db.tasks.find(t=>t.id===f.dataset.key);
 if(!selected.length||!t||!d.get('name').trim())return toast('请输入标题并勾选路径');
 const steps=t.refs.map(k=>byId[k]).filter(Boolean).map((n,i)=>({id:n.id,label:refTitle(n),quote:n.claim,why:d.get('why'+i),role:d.get('role'+i),thought:d.get('thought'+i)})).filter(v=>selected.includes(v.id));
 (db.journeys??=[]).unshift({id:uid(),at:now(),task:t.id,name:d.get('name'),steps,final:d.get('final'),status:opts[t.status]});done('已保存，可在探索记录中回放')
});
ui.journey=id=>{
 const j=db.journeys.find(v=>v.id===id);if(!j)return;
 showBox(j.name,'<p>'+date(j.at,true)+' · '+esc(j.status)+'</p>'+j.steps.map((s,i)=>'<section class="paper step-'+['浏览','推断','证据','亲自验证'].indexOf(s.role)+'">'+tag((i+1)+'　'+s.role)+row('evidence',s.id,s.label,s.quote)+'<p>'+esc(s.thought||'当时未写判断')+'</p><small>'+esc(s.why||'未记录转向理由')+'</small></section>').join('')+'<p>'+esc(j.final)+'</p><h3>如果不看其中一步，结论会不同吗？</h3>'+button('task',j.task,'回到课题','prev')+button('add-note','task:'+j.task,'写复盘','edit'),true,true)
};
ui['example-toggle']=()=>{db.hideExample=!db.hideExample;save();refresh()};
function chooseCollection({task='',ref='',map='',topic=''}={}){
 const old=db.topics.find(t=>t.id===topic);
 const refs=uniq([old?.ref,...(old?.refs||[]),ref].filter(Boolean));
 const tasks=uniq([...(old?.tasks||[]),task].filter(Boolean));
 const maps=uniq([...(old?.maps||[]),map].filter(Boolean));
 const title=old?.name||db.tasks.find(t=>t.id===task)?.title||byId[ref]?.name||db.minds.find(m=>m.id===map)?.name||'';
 const choices=(name,items,ids)=>items.map(([id,nameOf])=>'<label><input type="checkbox" name="'+name+'" value="'+esc(id)+'" '+(ids.includes(id)?'checked':'')+'> '+esc(nameOf)+'</label>').join('');
 const options=db.minds.flatMap(m=>[[m.id,mapLabel(m)],...primaryItems(planIndex(m).root).map(n=>[m.id+'|'+n.id,mapLabel(m)+' › '+n.title])]);
 manageForm('collection-form',old?'调整主题关联':'围绕目标建立主题',
 input('我想做到什么','name',short(title,160))+input('预期结果或关注点','detail',old?.detail,true,false)+
 '<details class="paper" open><summary>从研究和路线选择</summary>'+choices('tasks',db.tasks.map(x=>[x.id,x.title]),tasks)+choices('maps',options,maps)+'</details>'+
 '<details class="paper"><summary>关联领域与原话 · 可跨领域</summary>'+choices('fields',fieldNames().map(x=>[x,x]),old?.fields||[])+
 '<input id="topic-filter" type="search" placeholder="筛选摘录"><div id="topic-items">'+choices('refs',[...evidence].sort((a,b)=>Number(refs.includes(b.id))-Number(refs.includes(a.id))||textOverlap(title,b.name+b.claim)-textOverlap(title,a.name+a.claim)).map(n=>[n.id,refTitle(n)+' · '+short(n.claim,42)]),refs)+'</div></details>'+
 '<small>只保存关联，已有课题、原文和导图保持原位置。未选择分类时保存为个人主题。</small>',topic,'确认保存')
}
ui['topic-from-task']=task=>chooseCollection({task});
ui['topic-from-ref']=ref=>chooseCollection({ref});
ui['topic-recent']=()=>chooseCollection({map:[...db.minds].sort((a,b)=>b.at-a.at)[0]?.id,task:[...db.tasks].sort((a,b)=>b.at-a.at)[0]?.id});
ui['topic-links']=topic=>chooseCollection({topic});
document.addEventListener('input',e=>{if(e.target.id==='topic-filter')for(const l of $$('#topic-items label'))l.hidden=!match(l.textContent,e.target.value)});
document.addEventListener('submit',e=>{
 const f=e.target;if(f.id!=='collection-form')return;
 const d=new FormData(f),name=d.get('name').trim();if(!name)return;
 const old=db.topics.find(v=>v.id===f.dataset.key);
 const refs=d.getAll('refs'),fields=d.getAll('fields'),domain=fields[0]||byId[refs[0]]?.domain||'个人主题';
 const t={id:old?.id||'m'+uid(),parent:old?.parent||'d:'+domain,domain,fields,refs,ref:refs[0]||'',tasks:d.getAll('tasks'),maps:d.getAll('maps'),name,detail:d.get('detail'),at:now()};
 if(old)Object.assign(old,t);else db.topics.unshift(t);
 done('已保存主题');openPersonalTopic(t.id)
});
function topicOverview(t){
 const refs=(t.refs||[]).map(k=>byId[k]).filter(Boolean),tasks=db.tasks.filter(k=>t.tasks?.includes(k.id));
 const failures=db.notes.filter(n=>n.outcome==='实测失败'&&(tasks.some(v=>'task:'+v.id===n.parent)||t.refs?.includes(n.parent)));
 const routes=(t.maps||[]).map(id=>{
  const [k,g]=id.split('|'),m=db.minds.find(m=>m.id===k);if(!m)return '<p>原导图已移除</p>';
  const tree=planIndex(m),target=tree.index.get(g),updates=newerEvidence(m,tree);
  return row('open-map',k,target?.title||mapLabel(m),(g&&!target?'路线已更新 · ':'')+updates.unread+' 条新材料 · '+mapLabel(m))
 });
 return button('topic-links',t.id,'调整研究与路线','link')+'<p>'+esc(t.fields?.join(' · '))+'</p>'+
 (tasks.length||routes.length?'<h3>当前方案与变化</h3>'+tasks.map(x=>row('task',x.id,x.title,opts[x.status])).join('')+routes.join(''):'')+
 tasks.flatMap(pendingCriteria).filter(x=>!x.covered).map(x=>'<p>待查　'+esc(x.c)+'</p>').join('')+failures.map(x=>row('edit-note',x.id,'曾经失败 · '+x.text,x.retry||x.environment)).join('')+refs.filter(n=>n.id!==t.ref).map(n=>noteSnippet(n)).join('')
}
ui['study-relations']=id=>{
 const n=byId[id];if(!n)return;
 const peers=prioritizedRefs(n),state=db.inspections?.[id]||{};
 showBox('理解与验证','<h2>'+esc(n.name)+'</h2><p>学习情况只保存在本机。同片出现仅说明内容相关。</p>'+
 '<div class="buttons">'+['看过','能解释','已验证','曾失败'].map(k=>button('learn-state',JSON.stringify([id,k]),k,state[k]?'ok':'','btn '+(state[k]?'chosen':''))).join('')+'</div>'+
 '<label>对照概念<select id="peer-node">'+peers.map(x=>option(x.id,refTitle(x))).join('')+'</select></label><div class="buttons">'+['需要先懂什么','能否替换','容易混淆的地方'].map(k=>button('pair-role',JSON.stringify([n.id,k]),k,'','text')).join('')+'</div><div id="pair-result"></div>',false,true)
};
ui['learn-state']=value=>{
 const [id,k]=JSON.parse(value),d=(db.inspections??={})[id]??={};d[k]=!d[k];save();
 const el=$$('#dialog [data-a="learn-state"]').find(x=>x.dataset.id===value);el?.classList.toggle('chosen',d[k]);if(el)el.textContent=(d[k]?'✓ ':'')+k
};
ui['pair-role']=value=>{
 const [id,k]=JSON.parse(value),n=byId[id],p=byId[$('#peer-node').value];if(!p)return;
 const link=db.semantic[n.name]?.links?.find(x=>x.to===p.name);
 const reason=link?link.kind+' · '+link.why:(sourceID(n)===sourceID(p)?'同一出处提到这两个概念。':'两个概念来自不同出处。')+'现有材料尚不足以确认先后依赖或替代关系。';
 $('#pair-result').innerHTML='<h3>'+esc(k)+'</h3><p>'+esc(reason)+'</p>'+[n,p].map(x=>row('evidence',x.id,refTitle(x),short(x.question||x.claim,120))).join('')+'<small>个人理解状态与实际环境验证分别记录。</small>'
};


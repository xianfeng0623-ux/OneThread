// Publication, collection, verification and applicability are different clocks.
function factDue(f){
 const l=f?.life||{};
 return l.status==='待复查'||[l.reviewAt,l.expires].some(t=>t>0&&t<=now())
}
function factChange(f){
 const l=f?.life||{};
 return Math.max(f?.at||0,f?.pending?.at||0,l.changed||0,...[l.reviewAt,l.expires].filter(t=>t>0&&t<=now()))
}
function factState(f){
 const l=f.life||{};
 const label=f.pending?'分歧待确认':f.state;
 return [label,l.starts>now()?'尚未生效':'',factDue(f)?'时效待查':''].filter(Boolean).join(' · ')
}
function factImpact(f){
 const names=[];
 for(const m of db.minds){
  const matches=m.nodes.filter(n=>n.proof?.includes('online'+f.id));
  if(!matches.length)continue;
  const plans=m.solution?primaryItems(planIndex(m).root).filter(g=>g.leaves.some(n=>matches.includes(n)||matches.some(k=>k.id===n.id||k.id===n.source?.id))).map(g=>g.title):[];
  names.push(row('open-map',m.id,mapLabel(m),plans.length?uniq(plans).join('、'):uniq(matches.map(n=>n.title)).join('、')))
 }
 return names.length?'<h3>引用这份材料的研究</h3>'+names.join(''):''
}
function lifeDetail(n){
 const f=n.f,l=f.life||{};
 const rows=[['首次记录',l.first||f.at],['最近复核',l.checked],['生效',l.starts],['失效',l.expires],['建议复查',l.reviewAt]];
 return `<details class="fact-life paper" ${factDue(f)||f.pending?'open':''}>
 <summary>时效与复核　·　${esc(factState(f))}</summary>
 <p>${esc(l.category||'一般资料')}　·　${l.manual?'用户设置':'本机复查建议'}</p>
 ${l.condition?'<blockquote>适用条件原话　'+esc(l.condition)+'</blockquote>':''}
 <div class="fact-dates">${rows.map(([name,v])=>'<small>'+name+'　'+(v?date(v,true):'未记录')+'</small>').join('')}</div>
 ${l.changed?'<p>'+date(l.changed,true)+'　'+esc(l.by)+' · '+esc(l.reason)+'</p>':''}
 <small>复查日期只用于安排核对。计划日期已过仍需查看实际执行情况。</small>
 <div class="buttons">${isDesk&&f.lifeKey?button('fact-clock',n.id,'设置复查','time','text'):''}${l.revision?button('fact-journal',n.id,'变化记录 · '+l.revision,'history','text'):''}</div>
 ${factImpact(f)}</details>`
}
function factLocal(t){
 if(!t)return '';
 const d=new Date(t*1000);
 return new Date(d-d.getTimezoneOffset()*60000).toISOString().slice(0,16)
}
ui['fact-clock']=id=>{
 const n=byId[id],f=n.f,l=f.life||{};
 const choices=['一般资料','原理','价格与权益','产品与服务','限时活动'];
 const field=(label,k)=>'<label>'+label+'<input type="datetime-local" name="'+k+'" value="'+factLocal(l[k])+'"></label>';
 showBox('设置复查',`<form id="fact-clock" data-evidence="${esc(id)}" data-revision="${esc(f.lifeKey)}">
 <h3>${esc(f.name)}</h3><p>${esc(f.statement)}</p>
 <label>资料类型<select name="category">${choices.map(k=>option(k,k,l.category||choices[0])).join('')}</select></label>
 ${field('生效时间','starts')+field('失效时间','expires')+field('建议复查时间','reviewAt')}
 <p>按本机时间填写，未知请留空。仅在课题已开启追踪时调整下一轮复查顺序，暂停的课题保持暂停。</p>
 <button type="submit" class="btn primary">保存复查安排</button></form>`,false,true)
};
document.addEventListener('submit',async e=>{
 const form=e.target;if(form.id!=='fact-clock')return;
 e.preventDefault();
 const n=byId[form.dataset.evidence];if(!n)return toast('请重新打开当前依据');
 const values=new FormData(form),payload={id:n.online,finding:n.f.id,choice:'schedule',expected:form.dataset.revision,category:values.get('category')};
 for(const k of ['starts','expires','reviewAt'])payload[k]=values.get(k)?Math.floor(Date.parse(values.get(k))/1000):0;
 if(payload.expires&&payload.starts>=payload.expires)return toast('失效时间必须晚于生效时间');
 form.inert=true;
 try{
  const reply=await live('review',payload);
  if(!reply?.jobs||!form.isConnected)return;
  modalBack.pop();liveEvidence(byId[n.id],false,true);toast('已保存，课题运行状态保持不变')
 }finally{form.inert=false}
});
ui['fact-journal']=async id=>{
 const n=byId[id],mark=$('.fact-life');if(!n)return;
 try{
  const {records}=await sendLive('fact-history',{id:n.online,finding:n.f.id});
  if(!mark?.isConnected)return;
  const body=(label,o)=>o?'<details><summary>'+label+' · '+esc(o.state)+'</summary><p>'+esc(o.statement)+'</p>'+
   (o.support||[]).map(refCard).join('')+(o.against?.length?'<h3>相反材料</h3>'+o.against.map(refCard).join(''):'')+'</details>':'';
  showBox('变化记录','<h3>'+esc(n.name)+'</h3>'+records.map(r=>'<section class="fact-life paper"><small>'+date(r.at,true)+'　'+esc(r.actor)+'</small><p>'+esc(r.reason)+'</p>'+
   body('此前',r.before)+body('当时的候选',r.candidate)+body('处理后',r.after)+(r.details?.reviewAt?'<small>建议复查　'+date(r.details.reviewAt,true)+'</small>':'')+'</section>').join(''),true,true)
 }catch(err){toast(err.message)}
};

// One global queue and one independent queue per user question.
let decisionState=null, boardScope='world',boardTab='flow',boardLimit=16;
const boardTitle=j=>mapByKey(j.id)?.displayTitle?mapByKey(j.id).name:questionLabel(j.topic);
function openBoard(id){
 boardScope=id&&runs.has(id)&&!runs.get(id).auto?id:'world';boardTab='flow';boardLimit=16;
 showBox('探索中心','<section id="explore-board"></section>',true,true);paintBoard()
}
function paintBoard(){
 const root=$('#explore-board');if(!root||!dlg.open)return;
 if(!decisionState){root.innerHTML='<p>等待新版后台连接</p>';return}
 const jobs=publicJobs(),questions=jobs.filter(j=>!j.auto);
 if(boardScope!=='world'&&!questions.some(j=>j.id===boardScope))boardScope='world';
 const world=boardScope==='world', info=decisionState.queues[boardScope]||{},session=decisionState.active[boardScope];
 const selected=world?jobs:questions.filter(j=>j.id===boardScope);
 const all=selected.flatMap(j=>j.routes.filter(b=>b.ref?.source!=='qq'&&b.status!=='ignored'&&(world?(j.auto||b.scope==='world'):b.scope!=='world')).map(b=>({j,b})));
 const pending=all.filter(x=>x.b.status==='pending'),fresh=pending.filter(x=>!x.b.seenByDecision&&x.j.status==='running').length;
 const running=all.filter(x=>x.b.status==='running'),ready=all.filter(x=>['ready','waiting'].includes(x.b.status)).sort((x,y)=>Number(x.b.status==='waiting')-Number(y.b.status==='waiting')||leadOrder(x.b,y.b));
 const dropped=all.filter(x=>x.b.decision==='discard'),saved=all.filter(x=>x.b.status==='archive'&&x.b.decision!=='discard').reverse(),review=all.filter(x=>x.b.status==='review');
 const tabs=[['flow','探索队列'],['saved','暂存 '+saved.length],['dropped','已丢弃 '+dropped.length],['log','决策记录'],['talk','与决策官对话'],['space','共享工作区']];
 const status=controlState?.paused?'后台已暂停':session?'正在决策':!decisionState.enabled?'协作已关闭':!selected.length?'尚未建立课题':!selected.some(j=>j.status==='running')?selected.some(j=>j.status==='quota')?'等待额度':'当前未运行':info.notice||(!fresh&&pending.length?'等待新信息':'等待新线索');
 const render=({j,b},i)=>{
  const d=b.director,key=j.id+'|'+b.id,run=b.status==='running',next=b.status==='ready',saved=b.status==='archive';
  const actions=b.ref&&!run&&!b.heldByPolicy&&['ready','pending','archive'].includes(b.status)?[
   ...(next?[['up','上移'],['down','下移']]:[]),
   ...(saved?[['restore','放回待定']]:[['pin','置顶'],['defer','暂存']]),
   ...(!j.auto&&['search','preview'].includes(b.stage)?[['transfer',world?'转回问题':'转到全局']]:[])
  ].map(([a,l])=>button('board-edit',a+'|'+key,l,'','text')).join(''):'';
  return '<article class="b-card"><button class="b-link" '+act('route-info',key)+'><small>'+esc([b.manual?'手动优先':run?'探索中':next?'准备探索':leadState(b),j.status!=='running'?taskState(j):'',world?short(boardTitle(j),24):'',b.started&&run?stampTime(b.started/1e6):b.created?stampTime(b.created/1e6):''].filter(Boolean).join(' · '))+'</small><strong>'+(next?'#'+(i+1)+'　':'')+esc(b.label)+'</strong>'+(b.q!==b.label?'<small>检索　'+esc(b.q)+'</small>':'')+'<span>'+esc(short(run||saved?b.hint:d?.why||(b.status==='pending'?b.ref?.quote:'')||b.hint||b.why||'',102))+'</span>'+(d?.opens?'<small>下一步　'+esc(d.opens)+'</small>':'')+'</button><div>'+actions+'</div></article>'
 };
 const col=(title,items,empty)=>'<section><h3>'+title+' <span>'+items.length+'</span></h3>'+(items.slice(0,boardLimit).map(render).join('')||'<p>'+empty+'</p>')+(items.length>boardLimit?button('board-more','','显示更多','','text'):'')+'</section>';
 let body='';
 if(boardTab==='flow')body='<div class="b-cols">'+col('正在探索',running,'暂无执行中的线索')+col('准备探索',ready,'等待安排')+col('待定',pending,'等待初筛结果')+'</div>'+(review.length?'<details><summary>等待初筛 · '+review.length+'</summary>'+review.slice(0,boardLimit).map(render).join('')+(review.length>boardLimit?button('board-more','','显示更多','','text'):'')+'</details>':'');
 if(boardTab==='dropped')body=col('已丢弃 · 仅留出处',dropped,'没有被丢弃的线索');
 if(boardTab==='saved')body=col('暂存与归档',saved,'还没有暂存的线索');
 if(boardTab==='log')body=(info.history||[]).slice().reverse().map(r=>'<section class="paper"><strong>'+stampTime(r.at)+'　'+esc(r.reason)+'</strong><p>比较 '+r.count+' 条 · 选出 '+r.selected.length+' 条 · 转入全局 '+r.moved.length+' 条 · 暂存 '+r.deferred.length+' 条 · 丢弃 '+(r.discarded?.length||0)+' 条 · 模型请求 '+r.calls+' 次</p><p>'+(r.mix?'前 '+r.mix.size+' 条 · 新方向 '+r.mix.actual+' / '+r.mix.open+'　扩展 '+r.mix.extended+' / '+r.mix.extend+'　':'')+esc(r.memory)+'</p>'+r.selected.map((v,i)=>row('route-info',v.job+'|'+v.id,(i+1)+'　'+(v.lane==='open'?'新方向 · ':v.lane==='extend'?'扩展 · ':'')+v.term,v.why+' '+v.opens)).join('')+'<details><summary>调用记录和去向</summary>'+r.events.map(v=>'<p>'+stampTime(v.at)+'　'+esc(v.text)+'</p>').join('')+(r.discarded||[]).map(x=>'<p>丢弃　'+esc(x.term+' · '+x.why)+'</p>').join('')+'<p>转入全局　'+esc(r.moved.join('、')||'无')+'</p><p>暂存　'+esc(r.deferred.join('、')||'无')+'</p></details></section>').join('')||'<p>还没有完成的决策。额度恢复后会按规则调度。</p>';
 if(boardTab==='talk')body='<p>对话仅解释和讨论，不会改动队列。用「给决策官留言」保存以后决策要遵循的要求。</p>'+(info.messages||[]).map(x=>'<article class="b-card"><small>'+stampTime(x.at)+'</small><strong>　'+esc(x.question)+'</strong><p>'+esc(x.answer)+'</p></article>').join('')+'<div class="b-controls"><input type="text" id="ask-decision" style="flex:1" maxlength="1200" placeholder="为什么选择这条线索？">'+button('decision-send','','发送','spark','btn primary')+'</div>';
 if(boardTab==='space')body=selected.map(j=>'<h3>'+esc(boardTitle(j))+'</h3>'+button('team',j.id,'查看角色、消息和协作任务','layers','text')+(j.sharedWork||[]).map(v=>'<article class="b-card"><strong>'+esc(v.kind+' · '+v.name)+'</strong><p>'+esc(v.quote||v.state||'')+'</p><small>'+esc([v.role,v.state].filter(Boolean).join(' · '))+'</small></article>').join('')).join('')||'<p>暂无共享成果</p>';
 const html='<div class="b-controls">'+button('board-scope','world','全局探索','orbit','btn '+(world?'chosen':''))+'<select id="board-topic" aria-label="选择问题探索"><option value="">问题探索</option>'+questions.map(j=>'<option value="'+esc(j.id)+'" '+(j.id===boardScope?'selected':'')+'>'+esc(boardTitle(j))+'</option>').join('')+'</select>'+button('board-force','','立即决策','spark','btn')+button('board-feedback','','给决策官留言','edit','text')+button('usage-view','','探索设置','settings','text')+'</div>'+
 '<div class="b-summary"><strong>研究决策官 · '+esc(status)+'</strong><span>新增待定 '+fresh+' / '+decisionState.threshold+'　·　单轮上限 '+decisionState.calls+' 次</span><small>准备和执行队列均为空时立即审阅。未变化的待定项不会反复扣费。暂停与等待额度的任务保留位置。</small>'+
 (session?'<p>'+stampTime(session.start)+'　'+esc(session.events.at(-1)?.text||'读取线索')+'　·　已请求 '+session.calls+' 次</p>':'')+(info.feedback?'<small>我的要求　'+esc(info.feedback)+'</small>':'')+'</div>'+
 '<div class="buttons">'+tabs.map(([k,t])=>button('board-tab',k,t,'',boardTab===k?'btn chosen':'text')).join('')+button('queue',world?'world':'map|'+boardScope,'搜索线索库','search','text')+'</div>'+body;
 if(root.last!==html){const expanded=[...root.querySelectorAll('details')].map(x=>x.open);const draft=$('#ask-decision')?.value;root.innerHTML=html;root.last=html;if(draft&&$('#ask-decision'))$('#ask-decision').value=draft;root.querySelectorAll('details').forEach((x,i)=>x.open=!!expanded[i])}
}
document.addEventListener('change',e=>{if(e.target.id==='board-topic'&&e.target.value)ui['board-scope'](e.target.value)});
ui['explore-center']=id=>openBoard(id);
ui['board-scope']=k=>{boardScope=k;boardLimit=16;paintBoard()};
ui['board-tab']=k=>{boardTab=k;boardLimit=16;paintBoard()};
ui['board-more']=()=>{boardLimit+=40;paintBoard()};
async function boardCommand(action,params={}){
 const ok=await live('decision',{action,scope:boardScope,...params});
 if(ok){paintBoard();toast(action==='force'?'已请求重新决策':'已保存')}
}
ui['board-edit']=key=>{const [action,id,route]=key.split('|');boardCommand(action,{id,route})};
ui['board-force']=()=>boardCommand('force');
ui['board-feedback']=()=>{const text=prompt('下次决策时要注意什么？留空可清除上次要求。',decisionState.queues[boardScope]?.feedback||'');if(text!==null)boardCommand('feedback',{text})};


async function lookupLocal(payload){
 const r=await fetch('/local-search',{method:'POST',headers:{'Content-Type':'application/json','X-Shiwen':'1'},body:JSON.stringify(payload)});
 if(!r.ok)throw Error('搜索服务不可用');
 const data=await r.json();if(data.error)throw Error(data.error);return data
}
function queueVectorSearch(input,q,rows){
 input.loading=q;const version=input.version=(input.version||0)+1;
 clearTimeout(input.delay);
 input.delay=setTimeout(async()=>{
  const current=()=>input.isConnected&&input.value.trim()===q&&version===input.version;
  const matches=new Map();let ok=true;
  try{
   for(let i=0;i<rows.length;i+=600){
    if(!current()){if(input.loading===q)input.loading='';return}
    const data=await lookupLocal({query:q,unified:true,rows:rows.slice(i,i+600)});
    if(!data.vector)ok=false;
    data.items.forEach((hit,k)=>matches.set(hit.id,{match:hit.match,rank:hit.match==='关联证据或路径'?1:14-k/5}))
   }
  }catch{ok=false}
  if(input.loading===q)input.loading='';
  if(!current())return;
  input.vectorKey=q;input.vectorHits=matches;
  input.vectorNote=ok?'本机检索 · 关键词、BGE 语义与关联路径':'本机关键词可用，语义匹配未完成';
  const prev=selectedHit;localResults(false);
  if(prev>0&&prev<$$('#local-hits button').length)selectHit(prev)
 },420)
}
ui['rank-studies']=async()=>{
 const input=$('#search-field'),q=input?.value.trim(),area=$('#ranked-studies');
 if(!q||!area||area.dataset.busy===q||db.permissions.semantic==='no')return;
 if(!confirm('将本次检索词和最多 30 条公开研究记录交给配置的模型重排。请确保检索词不含私人信息。本机笔记和对话不会发送。'))return;
 area.dataset.busy=q;area.textContent='正在重排公开研究结果…';
 try{
  const out=await lookupLocal({query:q,rerank:true});
  if(!input.isConnected||q!==input.value.trim())return;
  area.innerHTML='<h3>'+(out.ranked?'AI 重排 · 公开研究':'本机匹配 · 未进行模型重排')+'</h3>'+out.items.slice(0,10).map(v=>row(v.route?'route-info':'explore-center',v.route?v.job+'|'+v.route:v.job,v.name,v.match+' · '+short(v.quote,78))).join('')+(out.items.length?'':'<small>公开研究记录中无匹配</small>')
 }catch{if(q===input.value.trim())area.textContent='重排未完成，本机结果仍可用。'}
 finally{if(area.dataset.busy===q)area.dataset.busy=''}
}


ui['decision-send']=async()=>{
 const input=$('#ask-decision'),text=input?.value.trim();if(!text||input.disabled)return;
 input.disabled=true;const scope=boardScope;
 try{
  const response=await sendLive('decision-talk',{scope,text});
  if(response?.answer){input.value='';await live('sync');if(boardScope===scope)$('#ask-decision')?.focus()}
 }catch(e){toast(e.message)}finally{input.disabled=false}
};


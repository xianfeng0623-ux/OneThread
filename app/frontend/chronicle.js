// Replay is a read-only projection. Never dispatch a historical command.
let chronicle=null;
const clockSeconds=v=>Number.isFinite(+v)?(+v>=1e14?+v/1e6:+v>=1e11?+v/1e3:+v):0;
function eventSeries(s){
 const entries=[],missing=[],stars=new Set(qxRead('milestones',[]));
 const add=(p,v,kind,label=p.label,key=p.key,marked=false)=>{
  const at=clockSeconds(v);
  if(!at||at>now()+60){missing.push(key);return}
  entries.push({at,key,p:p.key,kind,label,marked:marked||stars.has(key)})
 };
 for(const p of s.all){
  if(s.soloKeys&&!s.soloKeys.has(p.key))continue;
  if(p.cluster){
   for(const r of p.cluster)add(p,r.created,'发现线索',r.label,p.study+'|'+r.id)
  }else if(p.record){
   add(p,p.record.created,p.bridge?'建立回溯':'发现线索');
   if(p.record.started)add(p,p.record.started,'记录的开查时间')
  }else if(p.e)add(p,p.e.at,'收录证据',p.label,p.key,!!(p.e.f?.versions?.length||p.e.f?.against?.length));
  else if(p.roam)add(p,p.roam.at,'巡游发现');
  else if(p.video)add(p,p.video.at,'视频记录');
  else if(p.personal!=null)add(p,p.added,'个人记录');
  else if(p.mind)add(p,mapByKey(p.mind)?.at,'导图更新')
 }
 entries.sort((a,b)=>a.at-b.at);
 return {entries,unknown:missing.length}
}
function markKey(k){return qxRead('milestones',[]).includes(k)}
ui['trace-mark']=key=>{
 const saved=qxRead('milestones',[]),was=saved.includes(key);
 if(!qxWrite('milestones',was?saved.filter(k=>k!==key):[...saved,key]))return;
 for(const el of $$('[data-a="trace-mark"]'))if(el.dataset.id===key)el.textContent=was?'标记重要':'取消重要标记';
 if(page==='world'&&space.type==='path'){space.milestones=new Set(qxRead('milestones',[]));requestSky()}
 toast(was?'已移除标记':'已加入重要发现')
};
function stopReplay(redraw=true){
 if(!chronicle)return;
 const state=chronicle;
 clearTimeout(state.timer);cancelAnimationFrame(state.camera);chronicle=null;
 $('#trace-clock')?.remove();
 if(redraw&&page==='world'&&space.type==='path'){
  Object.assign(space,state.view);
  layoutSky();paintSky()
 }
}
function timeFrame(advance=false){
 const h=chronicle;
 if(!h)return;
 const e=h.entries[h.cursor],node=space.traces.nodes.get(e.p);
 const el=$('#trace-clock');
 if(!el||!el.isConnected||page!=='world'||space.type!=='path'){stopReplay(false);return}
 const forward=advance&&h.live&&h.last<h.cursor;
 if(!forward)h.live=new Set();
 for(let i=forward?h.last+1:0;i<=h.cursor;i++){
  let p=space.traces.nodes.get(h.entries[i].p);
  while(p&&!h.live.has(p.key)){
   h.live.add(p.key);
   if(advance&&p.parent)beginWire(p);
   p=trailParent(p)
  }
 }
 h.last=h.cursor;
 if(advance&&node){beginWire(node);cue(e.marked?'news':'step',1+(h.cursor%4)*.055)}
 el.querySelector('small').textContent=(h.cursor+1)+' / '+h.entries.length+'　按留存时间回放'+(h.unknown?' · '+h.unknown+' 项缺少时间':'');
 el.querySelector('input').value=h.cursor;
 el.querySelector('output').textContent=date(e.at,true)+'　'+e.kind+' · '+e.label;
 el.querySelector('output').title=el.querySelector('output').textContent;
 space.hoverKey='';space.pathFocus=node?.key||'';
 paintSky();
 if(advance||h.scrub)followTrail(h,node)
}
ui['trace-clock']=()=>{
 if(chronicle)return stopReplay();
 const {entries,unknown}=eventSeries(space);
 if(!entries.length)return toast('暂无带时间的探索记录');
 chronicle={entries,unknown,follow:qxRead('followTrail',true),speed:clamp(+qxRead('trailSpeed',1)||1,.25,4),cursor:entries.length-1,view:threadView()};
 const el=document.createElement('div');el.id='trace-clock';
 el.innerHTML='<div><output></output><small>按留存时间回放 · 祖先节点仅作定位 · '+unknown+' 项缺少时间</small></div><input type="range" aria-label="调查时间轴" min="0" max="'+(entries.length-1)+'" value="'+(entries.length-1)+'">'+button('trace-play','','播放','','text')+button('trace-period','','研究回顾','','text')+button('trace-clock','','回到实时','','text');
 el.querySelector('input').insertAdjacentHTML('afterend',button('trace-follow','',chronicle.follow?'镜头跟随中':'跟随镜头','','text'));
 el.querySelector('[data-a=trace-follow]').setAttribute('aria-pressed',String(chronicle.follow));
 const rate=document.createElement('label');rate.className='trace-speed';
 rate.title='播放速度 · 0.25× 至 4×，双击滑杆恢复 1×';
 rate.innerHTML='倍速<output>'+chronicle.speed+'×</output><input type="range" aria-label="播放速度" min=".25" max="4" step=".25" value="'+chronicle.speed+'">';
 el.querySelector('[data-a=trace-play]').after(rate);
 const speedInput=rate.querySelector('input');
 speedInput.ondblclick=()=>{speedInput.value='1';speedInput.dispatchEvent(new Event('input'))};
 speedInput.oninput=e=>{
  const h=chronicle;if(!h)return;
  h.speed=Number(e.target.value);rate.querySelector('output').textContent=h.speed+'×';
  qxWrite('trailSpeed',h.speed);
  if(h.timer){
   const fraction=clamp((performance.now()-h.since)/h.delay,0,1);
   h.schedule(h.duration*(1-fraction))
  }
 };
 $('#skypane').append(el);
 el.querySelector('input').oninput=e=>{chronicle.cursor=+e.target.value;pauseReplay();chronicle.scrub=true;timeFrame();chronicle.scrub=false};
 for(const k of ['pointerdown','pointermove','wheel','keydown'])el.addEventListener(k,e=>e.stopPropagation());
 timeFrame()
};
function pauseReplay(){
 const h=chronicle;if(!h)return;
 clearTimeout(h.timer);h.timer=null;
 const el=$('#trace-clock [data-a="trace-play"]');
 if(el){el.textContent=h.cursor===h.entries.length-1?'重播':'播放';el.setAttribute('aria-pressed','false')}
}
ui['trace-play']=()=>{
 const h=chronicle;if(!h)return;
 if(h.timer){pauseReplay();cancelAnimationFrame(h.camera);cue('pause');return}
 if(h.entries.length===1)return toast('只有一条带时间的记录，暂无下一步');
 if(h.cursor>=h.entries.length-1)h.cursor=0;
 timeFrame();followTrail(h,space.traces.nodes.get(h.entries[h.cursor].p));
 const control=$('#trace-clock [data-a="trace-play"]');
 if(!control)return;
 control.textContent='暂停';control.setAttribute('aria-pressed','true');cue('play');
 const tick=()=>{
  if(h!==chronicle)return;
  if(document.hidden||dlg.open||page!=='world'||!control.isConnected)return pauseReplay();
  // Keep simultaneous discoveries individually inspectable; accelerate dense bursts.
  if(h.cursor>=h.entries.length-1)return pauseReplay();
  h.cursor++;
  timeFrame(true);
  if(h.cursor>=h.entries.length-1)return pauseReplay();
  h.schedule(h.entries[h.cursor+1].at===h.entries[h.cursor].at?380:850)
 };
 h.schedule=duration=>{
  clearTimeout(h.timer);h.duration=duration;h.delay=Math.max(20,duration/h.speed);h.since=performance.now();
  h.timer=setTimeout(tick,h.delay)
 };
 h.schedule(650)
};
document.addEventListener('visibilitychange',()=>{if(document.hidden)pauseReplay()});
ui['trace-period']=()=>{
 pauseReplay();
 const {entries,unknown}=chronicle||eventSeries(space);
 const period=t=>{const d=new Date(t*1000);return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')};
 const months=[...new Set([period(now()),...entries.map(e=>period(e.at))])].sort().reverse();
 const options=[...months,...new Set(months.map(k=>k.slice(0,4)))];
 showBox('个人研究回顾','<label>按月或按年<select id="review-period">'+options.map(k=>'<option value="'+k+'">'+k+(k.length===4?' 年度':' 月度')+'</option>').join('')+'</select></label><div id="review-period-body"></div>',true);
 const picker=$('#review-period');
 const show=()=>{
  const events=entries.filter(e=>period(e.at).startsWith(picker.value));
  const origins=new Set(events.map(e=>trailChain(space.traces.nodes.get(e.p))[0]?.key).filter(Boolean));
  const tally=new Map();for(const e of events)tally.set(e.kind,(tally.get(e.kind)||0)+1);
  const marked=events.filter(e=>e.marked&&!['记录的开查时间'].includes(e.kind));
  const link=e=>row('trace-seek',e.key,e.label,date(e.at,true)+' · '+e.kind);
  $('#review-period-body').innerHTML='<h3>'+origins.size+' 个起点 · '+events.length+' 条记录</h3><p>'+[...tally].map(([k,v])=>k+' '+v).join('　')+'</p><h3>重要发现与判断变化</h3>'+(marked.map(link).join('')||'<p>没有个人标记或带修订、反证的材料。</p>')+'<details><summary>按时间查看全部记录</summary>'+events.map(link).join('')+'</details><small>根据当前路径与现存档案统计。缺少时间的 '+unknown+' 项未计入。原文收录时间和调查完成时间分别记录，历史状态可能缺失。</small>'
 };
 picker.onchange=show;show()
};
ui['trace-seek']=key=>{
 closeDialog();if(!chronicle)ui['trace-clock']();
 if(!chronicle)return;
 const i=chronicle.entries.findIndex(e=>e.key===key);
 if(i>=0){chronicle.cursor=i;pauseReplay();timeFrame();pickTrail(space.traces.nodes.get(chronicle.entries[i].p),false)}
};
ui['trace-resume']=()=>{closeDialog();stopReplay()};

function traceScope(s){
 const seed=s.traces?.nodes.get(s.soloKey);
 if(!seed){s.soloKey='';s.soloKeys=null;return}
 const keys=new Set(),todo=[seed];
 while(todo.length){
  const n=todo.pop();if(!n||keys.has(n.key))continue;
  keys.add(n.key);for(const child of n.next)todo.push(child);
  for(const ref of n.refs||[])if(trailParent(ref)===n)todo.push(ref)
 }
 for(const ancestor of trailChain(seed))keys.add(ancestor.key);
 s.soloKeys=keys
}
function traceChoice(key){
 const s=space;
 if(!s.traces.nodes.has(key)&&key)return;
 const old=chronicle,at=old?.entries[old.cursor],wasPlaying=!!old?.timer;
 const current={lock:s.lock,x:s.x,y:s.y,z:s.z,overview:s.overview,pathFocus:s.pathFocus};
 if(old)stopReplay(false);
 if(key&&!s.soloKey)s.beforeSolo=old?Object.fromEntries(Object.keys(current).map(k=>[k,old.view[k]])):current;
 s.soloKey=key;traceScope(s);
 if(key)pickTrail(s.traces.nodes.get(key),false);
 else{Object.assign(s,s.beforeSolo||s.home);s.beforeSolo=null;s.hoverKey='';paintSky()}
 if(old){
  const resumeView=threadView();
  ui['trace-clock']();
  if(!chronicle)return;
  chronicle.view=resumeView;
  const exact=chronicle.entries.findIndex(e=>e.key===at.key&&e.at===at.at&&e.kind===at.kind);
  const idx=exact>=0?exact:chronicle.entries.findLastIndex(e=>e.at<=at.at);
  chronicle.cursor=Math.max(0,idx);pauseReplay();timeFrame();
  if(wasPlaying&&chronicle.cursor<chronicle.entries.length-1)ui['trace-play']()
 }
}
ui['trace-solo']=()=>{
 const s=space;
 if(s.soloKey)return traceChoice('');
 const key=s.pathFocus||(s.traces.nodes.get(s.last?.key)===s.last?s.last?.key:'');
 if(key&&s.traces.nodes.has(key))return traceChoice(key);
 showBox('只看一条探索路径','<p>选择起点，或返回星图点击任一分支后再选「只看这条」。</p>'+
   [...s.traces.roots,...s.traces.videosInPath].map(p=>row('trace-only',p.key,p.label,'查看这条路径与它的时间轴')).join(''))
};
ui['trace-only']=key=>{closeDialog();traceChoice(key)};
ui['trace-follow']=()=>{
 if(!chronicle)return;
 const on=chronicle.follow=!chronicle.follow;
 qxWrite('followTrail',on);cancelAnimationFrame(chronicle.camera);
 const el=$('[data-a=trace-follow]');el.setAttribute('aria-pressed',String(on));el.textContent=on?'镜头跟随中':'跟随镜头';
 if(on)followTrail(chronicle,space.traces.nodes.get(chronicle.entries[chronicle.cursor].p))
};
function followTrail(h,node){
 if(!node||!h.follow||!node.onPath)return;
 const s=space,{w,h:H}=s,height=Math.max(60,H-($('#trace-clock')?.offsetHeight||60)-26);
 const parent=trailParent(node),origin=parent?.onPath&&h.live.has(parent.key)?parent:node;
 const spanX=Math.abs(node.x-origin.x),spanY=Math.abs(node.y-origin.y);
 const fit=Math.min(w*.66/Math.max(.01,spanX),height*.61/Math.max(.01,spanY));
 const target=clamp(Math.min(fit,Math.max(s.home.z*1.8,(node.reveal||0)*1.35,
   node.room?Math.min(w,height)*.68/node.room:s.home.z*2.6)),s.minZoom,Math.min(96,s.home.z*15));
 const cx=node.x*.59+origin.x*.41,cy=node.y*.59+origin.y*.41;
 let prev=performance.now(),progress=0;
 const zoom=s.z,x=w/2-s.x/zoom,y=H/2-s.y/zoom;
 cancelAnimationFrame(h.camera);s.overview=false;
 const dist=Math.hypot(cx-x,cy-y);
 const wide=Math.max(s.minZoom,Math.min(zoom,target,Math.min(w,H)*1.55/(dist||1)));
 function frameAt(t){
  if(chronicle!==h||!h.follow)return;
  progress+=Math.max(0,t-prev)*h.speed/320;prev=t;
  let a=motionOff()?1:clamp(progress,0,1);a=a*a*(3-2*a);
  s.z=Math.exp((1-a)**2*Math.log(zoom)+2*a*(1-a)*Math.log(wide)+a*a*Math.log(target));
  s.x=(w/2-x-(cx-x)*a)*s.z;
  s.y=(H/2-y-(cy-y)*a)*s.z-(H-height)*.5*a;
  paintSky();
  if(a<1)h.camera=requestAnimationFrame(frameAt)
 }
 h.camera=requestAnimationFrame(frameAt)
}

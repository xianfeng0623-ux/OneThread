// Guided practice reuses the application's controls and transient example records.
// The only persisted value is a checkpoint. No simulated research enters the user's library.
let lesson=null;
const lessonSteps=[
 ['探索路径','点击「探索路径」。我们从一条求助评论开始，沿着原话追查。','.front-tools [data-id=path]'],
 ['发现线索','点击金框中的「电脑突然没有声音」，查看最初那条评论。','.path-name[data-key="example:0"]'],
 ['查上下文','什么时候开始没声音的？打开「接入 HDMI」，看上一条回复。','[data-a=demo-next][data-id="1"]'],
 ['核对设置','换线与故障同时发生，不能证明线坏了。查看「默认播放设备」。','[data-a=demo-next][data-id="3"]'],
 ['找对照证据','保持连接，只换播放设备。打开「保持连接换输出」，看结果。','[data-a=demo-next][data-id="5"]'],
 ['判断原因','读完这条原话，哪种解释更有依据？','.walk-answers'],
 ['追到知识库','路径记下调查经过。点击「看知识星盘」，在同一批证据里找概念。','[data-a=demo-sky][data-id=area]'],
 ['定位概念','星盘按领域组织。可以滚轮缩放、拖动平移。点击圆心「总目」找出证据。','.cloud-core'],
 ['查找档案','输入「播放」，然后点击搜索结果「默认播放设备」。','#star-find'],
 ['打开档案','缩放只负责定位。点「默认播放设备」星点或名字，查阅原话。','.cloud-label[title="默认播放设备"]'],
 ['转入研究','同一句话也可以成为研究的证据。点击下方按钮，把问题带到调查桌。','[data-a=walk-study]'],
 ['提出问题','示例问题已填好。点「开始研究」整理刚才的材料。练习不会建立真实课题。','#mind-start button[type=submit],#mind-start button.primary'],
 ['读懂导图','左边是问题，右边是不同的判断。点「选回电脑扬声器」对照依据。','[data-a=walk-proof]'],
 ['核对答案','保留了显示器连接，只切换输出就恢复了。点击「返回今日」，看看怎样回到自己的工作区。','[data-a=walk-day]'],
 ['今日','这里看每日简报、个人提醒与研究变化。点击左栏的「设置」，练习接入模型。','#side .navitem[data-id=settings]'],
 ['添加服务','点击「接入模型」或「添加接入」。本次使用练习地址，无需输入密钥。','[data-a=provider-edit][data-id=""]'],
 ['获取模型','点击「获取模型」。实际接入时填写服务商给的地址和密钥，不支持列表时可手填 ID。','#catalog-fetch'],
 ['选择模型','勾选 demo-chat 和 demo-reasoner。只把你要用的模型加入列表。','#catalog-options'],
 ['设置默认','在全局默认模型里选择 demo-reasoner。以后五个角色都会继承它，也可单独分配。','select[name=initialModel]'],
 ['选择来源','点击「平台与并发」，练习指定公开论坛。寻迹负责主动搜索，巡游负责从推荐中发现新方向。','.qx-settings [data-a=live-settings]'],
 ['启用论坛','勾选 Python 论坛。这里的勾选仅供练习，正式使用需保存来源并授权。','#live-options input[value=discourse]'],
 ['完成调查','示例结束。练习内容和设置都未写入。接入自己的模型后，就能从主界面提出第一个研究问题。','']
];
function clearLessonCue(){
 clearTimeout(lesson?.timer);
 $('#walk-coach')?.remove();$$('.walk-focus').forEach(t=>t.classList.remove('walk-focus'))
}
function endLesson(next='home',complete=false){
 if(!lesson)return;
 clearLessonCue();
 const saved=lesson;
 lesson=null;delete document.body.dataset.lesson;
 if(complete){qxWrite('walkPosition',0);qxWrite('guided',true)}
 closeDialog();space.exampleView=false;delete space.demoBefore;delete space.fromTour;
 draftMind=saved.draft;threadBack.splice(0,threadBack.length,...saved.history);
 threadRestoring=true;
 try{
  if(next==='models'){prefSection='models';navigate('settings')}
  else navigate(next)
 }finally{threadRestoring=false}
 if(!complete)toast('已暂停，可在主界面继续导引')
}
function lessonCue(i){
 clearLessonCue();
 const state=lesson;state.i=i;qxWrite('walkPosition',i);
 const [title,hint,selector]=lessonSteps[i];
 if(i===18){
  const picker=$('[name=initialModel]');
  picker.insertBefore(new Option('请选择默认模型','',true,true),picker.firstChild);
  picker.value='';
  for(const el of $$('#catalog-browser input, #catalog-fetch'))el.disabled=true
 }
 const inside=dlg.open,box=document.createElement('aside');
 box.id='walk-coach';box.dataset.step=i;box.setAttribute('aria-live','polite');
 box.innerHTML='<div class="walk-index">实操导引　'+(i+1)+' / '+lessonSteps.length+'　·　离线练习</div><b>'+title+'</b><p>'+hint+'</p>'+
 '<div class="buttons">'+(i?button('walk-prev','','上一步','prev','text'):'')+
 (i<21?button('walk-skip','','跳过此步','','text')+button('walk-exit','','稍后继续','','text'):button('walk-finish','models','接入自己的模型','settings','btn primary')+button('walk-finish','day','进入今日','dawn','btn'))+'</div>';
 if(inside)dlg.querySelector('.inside').prepend(box);else document.body.append(box);
 let old=null;
 function locate(){
  if(lesson!==state||state.i!==i||!box.isConnected)return;
  let t=selector?$(selector):null;
  if(i===8)t=$$('#constellations [data-a=fly]').find(e=>e.textContent.includes('默认播放设备'))||t;
  if(t!==old){
   old?.classList.remove('walk-focus');old=t;
   if(t){
    t.classList.add('walk-focus');
    if(inside||i===11||i===15||i===19)t.scrollIntoView({block:'nearest',inline:'nearest'});
   }
  }
  if(!inside&&t){
   const r=t.getBoundingClientRect();
   box.classList.toggle('walk-top',r.bottom>innerHeight-box.offsetHeight-35&&r.right>innerWidth-box.offsetWidth-40)
  }
  state.timer=setTimeout(locate,170)
 }
 locate()
}
function practiceMind(){
 const m={orientation:'right',nodes:[
  {id:'root',title:'接上显示器后为什么没有声音？',parent:'',desc:'研究问题'},
  {id:'solution',parent:'root',title:'选回电脑扬声器',desc:'对照实验支持 · 查看依据'},
  {id:'other',parent:'root',title:'扬声器损坏',desc:'与测试结果不符 · 查看反证'}
 ]};
 watch?.disconnect();screen.className='workbench';
 screen.innerHTML='<div class="board-top"><b>示例研究　／　电脑没有声音</b></div><div id="board"><div id="sheet"></div></div><div class="mind-bottom">离线练习 · 不会写入我的导图</div>';
 const board=$('#board'),sheet=$('#sheet');
 function paint(){
  const coords=treeCoordinates(m);fitBoard(m,coords,true);
  const root=coords[0].n.id==='root'?coords[0]:coords.find(p=>p.n.id==='root');
  sheet.innerHTML=caseLines(root,coords.filter(p=>p!==root).map(p=>cluePath(root,p,false)).join(''))+
   coords.map(p=>'<div class="thought '+(p===root?'origin':'')+'" style="left:'+p.x+'px;top:'+p.y+'px;'+cluePalette(p.branch,p===root)+'" '+
   (p===root?'':'tabindex="0" role="button" '+act(p.n.id==='solution'?'walk-proof':'walk-counter'))+'>'+casePin(p,p.branch)+'<div><span>'+(p===root?'研究问题':'判断')+'</span></div><b>'+p.n.title+'</b><small>'+p.n.desc+'</small></div>').join('');
  const {x,y,z}=m.camera;sheet.style.transform='translate('+x+'px,'+y+'px) scale('+z+')'
 }
 paint();watch=new ResizeObserver(paint);watch.observe(board)
}
function practiceForm(stage){
 ui['provider-edit']('',true);
 const f=$('#agent-provider');
 if(!f)return;
 if(stage>=17){
  $('#catalog-fetch').onclick();
  if(stage===18){
   for(const box of $$('#catalog-options input').slice(0,2)){box.checked=true;box.dispatchEvent(new Event('change',{bubbles:true}))}
  }
 }
}
function lessonGo(i){
 if(!lesson)return;
 clearLessonCue();closeDialog();
 if(i<0)i=0;
 if(!isDesk&&i>=15)i=21;
 threadRestoring=true;
 try{
  if(i===0)navigate('home');
  if(i>=1&&i<=6){
   if(page!=='world'||!space.exampleView||space.type!=='path')openSpace('path','',false,false,false,true);
   if(i>=2)exampleFile(exampleCase[[0,0,0,1,3,5,7][i]]);
   if(i===5)$('#dialog .case-tour').innerHTML='<blockquote>'+exampleCase[5].quote+'</blockquote><div class="buttons walk-answers">'+button('walk-answer','output','输出设备切换')+button('walk-answer','broken','扬声器损坏')+'</div><p id="walk-feedback" role="status"></p>'
  }else if(i>=7&&i<=10){
   if(page!=='world'||!space.exampleView||space.type!=='area')openSpace('area','',false,false,false,true);
   if(i===8)ui['sky-index']();
   if(i===9){const p=space.all.find(n=>n.e?.demo===3);if(p)ui.fly(p.i)}
   if(i===10){exampleFile(exampleCase[3]);$('#dialog .case-tour').insertAdjacentHTML('beforeend',button('walk-study','','进入研究','branch','btn primary'))}
  }else if(i>=11&&i<=13){
   space.exampleView=false;navigate('mind');
   if(i===11){
    const f=$('#mind-start');f.elements.question.value='接上显示器后为什么没有声音？';f.elements.question.readOnly=true;
    f.querySelector('button.primary').type='submit'
   }else{
    practiceMind();
    if(i===13)showBox('结论依据','<blockquote>'+exampleCase[5].quote+'</blockquote><p>'+exampleCase[7].why+'</p>'+button('walk-day','','返回今日','dawn','btn primary'))
   }
  }else if(i===14)navigate('day');
  else if(i>=15&&i<=20){
   prefSection='models';navigate('settings');
   if(i>=16&&i<=18)practiceForm(i);
   if(i===20){
    if(!liveConnected)return lessonGo(21);
    ui['live-settings']();
    const f=$('#live-options');f.querySelector('input[value=discourse]').checked=false;
    for(const control of f.querySelectorAll('input:not([value=discourse]),textarea,select'))control.disabled=true;
    f.querySelector('[type=submit]')?.setAttribute('disabled','')
   }
  }else if(i===21)navigate('day')
 }finally{threadRestoring=false}
 lessonCue(i)
}
ui['walk-start']=id=>{
 if(agentDirty)return toast('请先保存或重新载入模型分配，再开始练习');
 lesson={history:threadBack.slice(),draft:draftMind};document.body.dataset.lesson='active';
 const n=qxRead('walkPosition',0);
 lessonGo(id==='resume'&&Number.isInteger(n)&&lessonSteps[n]?n:0)
};
function lessonEvent(e){
 if(!lesson)return;
 const i=lesson.i,el=e.target;
 const halt=()=>{e.preventDefault();e.stopImmediatePropagation()};
 const b=el.closest('[data-a]'),a=b?.dataset.a,k=b?.dataset.id;
 if(e.type==='keydown'){
  if(e.key==='Escape'){halt();endLesson();return}
  if(e.key==='Enter'&&el.matches('[data-a=walk-proof]')){halt();lessonGo(13);return}
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){halt();return}
  if(e.ctrlKey||e.altKey||e.metaKey)return;
  if(el.matches('input,select,textarea,button'))return;
  if(e.key==='Enter'||e.key===' ')halt();
  return
 }
 if(e.type==='submit'){halt();if(i===11&&el.id==='mind-start')lessonGo(12);return}
 if(e.type==='change'){
  if(i===17&&el.closest('#catalog-options')&&['demo-chat','demo-reasoner'].every(v=>$('#catalog-options input[value="'+v+'"]')?.checked))
   setTimeout(()=>{if(lesson?.i===17)lessonCue(18)},0);
  if(i===18&&el.name==='initialModel'&&el.value==='demo-reasoner')lessonGo(19);
  if(i===20&&el.value==='discourse'&&el.checked)lessonGo(21);
  return
 }
 if(i===8&&el.id==='star-find'||(i===17||i===18)&&el.closest('#catalog-browser,select[name=initialModel]')||i===20&&el.closest('label')?.querySelector('input[value=discourse]'))return;
 if(i===16&&el.closest('#catalog-fetch')){setTimeout(()=>{if(lesson?.i===16)lessonCue(17)});return}
 if(i===11&&el.closest('#mind-start input[name=question]'))return;
 halt();
 if(a==='walk-prev')return lessonGo(i-1);
 if(a==='walk-skip')return lessonGo(i+1);
 if(a==='walk-exit'||a==='close'||a==='demo-sky'&&k==='exit')return endLesson();
 if(a==='walk-finish')return endLesson(k,true);
 if(i===5&&a==='walk-answer'&&k==='broken'){$('#walk-feedback').textContent='硬件没换，声音却恢复了。再想想，刚才改变的是哪个设置？';return}
 if(i===12&&a==='walk-counter')return toast('同一只扬声器还能正常播放。再看另一条判断。');
 if(i===8&&a==='fly'&&space.all[+k]?.e?.demo===3)return lessonGo(9);
 if(i===1&&el.id==='skypane'){
  const r=el.getBoundingClientRect();
  if(trailHit(e.clientX-r.left,e.clientY-r.top)?.key==='example:0')return lessonGo(2)
 }
 if(i===9&&el.id==='skypane'){
  const r=el.getBoundingClientRect();
  if(chartHit(e.clientX-r.left,e.clientY-r.top)?.e?.demo===3)return lessonGo(10)
 }
 if(i!==8&&lessonSteps[i][2]&&el.closest(lessonSteps[i][2]))return lessonGo(i+1);
 if(i===1&&a==='demo-next'&&k==='0')return lessonGo(2);
 if(i===9&&a==='sky-scale')return ui['sky-scale'](k);
 if(i===14&&a==='menu')return runAction('menu','');
 if(a==='desk-enter'||a==='nav'){endLesson();runAction(a,k);return}
 if(i===5)return;
 const target=$('.walk-focus');
 if(target)target.scrollIntoView({block:'nearest'});
 else if(i===1||i===7||i===9)return lessonGo(i);
 if(target&&!motionOff())target.animate([{filter:'brightness(1.65)'},{filter:'brightness(1)'}],{duration:480})
}
for(const type of ['click','change','submit','keydown'])document.addEventListener(type,lessonEvent,true);

// Live onboarding owns only the ID of the study it creates. It never restores
// a paused job or keeps credentials outside the regular provider form.
let guideTick=0;
const tourState=()=>qxRead('realTour',null);
function startFirstGuide(){
 if(!hasAgentServer||!document.documentElement.dataset.edition||location.hash||location.search)return;
 const first=firstWelcome&&!qxRead('experience','')&&!db.minds.length;
 if(!first&&(!tourState()||qxRead('experience','')==='pro'))return;
 setTimeout(()=>{
  if(dlg.open||lesson)return;
  if(tourState()?.id)guideBar();
  else if(first&&page==='home')ui['choose-mode']()
 },motionOff()?20:1640)
}
ui['choose-mode']=()=>{
 if(!hasAgentServer)return ui['walk-start']('resume');
 showBox('欢迎来到一线千寻','<div class="mode-choice"><small>循一线，寻万象　／　选择使用方式</small>'+
 row('real-start','','新手模式','接入自己的模型，提一个真实问题，跟随千寻找线索、暂停、查看知识库与今日。')+
 row('pro-start','','高级模式','直接进入工作空间，自行选择模型、来源和权限。')+
 '<small>可在「设置 › 使用引导」重新选择。选择模式本身不会发出模型请求。</small></div>')
};
function hideGuide(){clearInterval(guideTick);$('#real-guide')?.remove()}
ui['pro-start']=()=>{qxWrite('experience','pro');hideGuide();closeDialog();firstWelcome=false;navigate('home',true)};
ui['real-start']=async()=>{
 if(!hasAgentServer)return toast('请在桌面版打开真实引导');
 qxWrite('experience','beginner');
 if(tourState()?.id){closeDialog();return ui['guide-return']()}
 if(!agentCatalog)await readAgents();
 if(!agentCatalog)return toast(agentError||'无法读取模型设置');
 const ready=allowedAgent(agentCatalog,agentCatalog.default);
 showBox('第一步　接入模型','<div class="mode-choice"><p>准备好服务商提供的 API Key 和接口地址。获取列表后勾选模型，或直接填写模型 ID。首次保存会将所选模型设为默认。</p>'+
 '<small>密钥由 Windows 在本机加密。获取模型只联系你填写的服务，发起真实研究后可能产生费用。</small>'+
 row('guide-key','','添加模型接入','填写接口地址、API Key 并选择模型')+
 (ready?row('guide-question','','使用已接入的模型',prettyAgent(agentCatalog,agentCatalog.default)):'')+
 row('guide-models','','模型与权限设置','检查各角色的模型、预算与授权')+'</div>')
};
ui['guide-key']=()=>{
 if(agentDirty)return toast('请先保存模型分配');
 ui['provider-edit']('');
 const form=$('#agent-provider');if(form)form.dataset.realGuide='1'
};
ui['guide-models']=()=>{closeDialog();prefSection='models';navigate('settings');guideSetupBar()};
function guideSetupBar(){
 hideGuide();
 const el=document.createElement('aside');el.id='real-guide';
 el.innerHTML='<b>接入完成后继续</b>'+button('guide-question','','提出问题','next','btn')+button('guide-hide','','稍后','','text');
 document.body.append(el)
}
ui['guide-question']=()=>guideQuestion();
async function guideQuestion(){
 if(!agentCatalog)await readAgents();
 if(!agentCatalog||!allowedAgent(agentCatalog,agentCatalog.default))return ui['real-start']();
 await live('poll');hideGuide();
 const enabled=liveCfg.sites||[],models=uniq(['plan','mine','audit','decision_agent'].map(k=>resolveRole(agentCatalog,k)?.model).filter(Boolean));
 showBox('第二步　提出你的问题','<form id="real-question"><label>你想查清什么？<textarea name="topic" rows="3" maxlength="90" minlength="3" placeholder="输入一个可以公开检索的真实问题" required></textarea></label>'+
 '<p>研究模型　'+esc(models.join('、')||agentCatalog.default.model)+'</p>'+
 '<small>当前来源　'+esc(enabled.map(k=>platforms[k]||k).join('、')||'尚未设置')+'</small><div class="buttons">'+button('guide-sites','','选择平台','settings','text')+button('guide-models','','修改模型','settings','text')+'</div>'+
 '<label>本题后续探索次数上限<input type="number" min="1" max="30" name="calls" value="6" required></label><p>提交后会将问题和衍生检索词发往所选平台，授权材料交给模型。首轮不计入探索次数，服务商仍可能收费。后续达到上限或十分钟后自动暂停，不开启定期追踪。已发出的请求可能继续完成。</p>'+
 '<div role="alert"></div><button type="submit" class="btn primary">开始真实研究</button></form>');
}
ui['guide-sites']=()=>{closeDialog();guideSetupBar();ui['live-settings']()};
document.addEventListener('submit',async e=>{
 const form=e.target;if(form.id!=='real-question')return;
 e.preventDefault();
 const err=form.querySelector('[role=alert]'),topic=form.elements.topic.value.trim(),send=form.querySelector('[type=submit]');
 if(send.disabled)return;
 if(!serviceCaps?.realGuide){err.textContent='请先重启新版后台，确认能够限制本次研究的用量。';return}
 if(background?.paused){err.textContent='后台已暂停，请在探索控制中确认是否恢复。';return}
 if(!liveCfg.sites?.length||topic.length<3){err.textContent='请检查问题与启用的来源。';return}
 if(!allowJob())return;
 send.disabled=true;const id=uid();
 try{
  const res=await live('launch',{id,topic,fromChat:true,track:false,auto:false,guideCalls:Number(form.elements.calls.value),cfg:{...liveCfg,ai:true,limit:db.quota}});
  if(!res||!runs.has(id)){err.textContent=linkFault||'未收到创建回执，请查看研究列表。';return}
  qxWrite('realTour',{id,step:'path'});cue('launch');
  if(form.isConnected)closeDialog();
  ui['guide-return']()
 }finally{send.disabled=false}
});
function guideBar(){
 hideGuide();
 const el=document.createElement('aside');el.id='real-guide';el.setAttribute('aria-label','新手引导');
 document.body.append(el);
 const draw=()=>{
  const t=tourState(),j=runs.get(t?.id);
  if(!t?.id)return hideGuide();
  const active=j&&['running','queued','waiting','quota'].includes(j.status);
  const title={path:'03　观察探索路径',library:'04　查看知识库',today:'05　查看今日'}[t.step];
  const caption=!j?'等待读取课题进度':t.step==='path'?((j.hint||j.status)+' · '+j.routes.length+' 条路线 · '+j.findings.length+' 项发现。'+(active?'可以点击星点查看原话，再暂停本题。':'调查已停止，已保留资料。')):
   t.step==='library'?(j.findings.length?'当前课题已有 '+j.findings.length+' 项发现。放大星群，点击概念看出处。':'本题尚无可归档的发现。知识库保留已有资料，后续可以继续追查。'):
   '查看真实的提醒、简报和研究变化。没有新内容时，不会生成示例。';
  const actions=t.step==='path'?button('guide-return','','定位本题','locate','text')+
   (active?button('guide-pause','','暂停本题','pause','btn primary'):j?button('guide-library','','去知识库','next','btn primary'):''):
   t.step==='library'?button('guide-today','','去今日','next','btn primary'):button('guide-finish','','完成引导','ok','btn primary');
  const html='<strong>'+title+'</strong><p>'+esc(short(caption,125))+'</p><div class="buttons">'+actions+button('guide-hide','','收起','','text')+'</div>';
  if(html!==el.last&&!el.matches(':active')){const focus=el.contains(document.activeElement)&&document.activeElement.dataset.a;el.innerHTML=html;el.last=html;if(focus)el.querySelector('[data-a="'+focus+'"]')?.focus({preventScroll:true})}
 };
 draw();guideTick=setInterval(draw,1200)
}
ui['guide-return']=()=>{
 const t=tourState();if(!t?.id)return;
 if(t.step==='library')return ui['guide-library']();
 if(t.step==='today')return ui['guide-today']();
 space.who='both';openSpace('path');const node=space.traces.studies.find(n=>n.study===t.id)||space.all.find(n=>n.study===t.id);
 if(node)traceChoice(node.key);guideBar()
};
ui['guide-pause']=async()=>{
 const id=tourState()?.id,j=runs.get(id);if(!j)return;
 const res=await live('pause',{id,expected:j.status,fromChat:true});
 if(!res||runs.get(id)?.status!=='paused')return toast(linkFault||'还没有收到暂停回执');
 cue('pause');guideBar()
};
ui['guide-library']=()=>{
 const t=tourState(),j=runs.get(t?.id);if(!j)return;
 if(['running','queued','waiting','quota'].includes(j.status))return toast('请先暂停本题');
 qxWrite('realTour',{...t,step:'library'});openSpace('area');
 const ids=new Set(j.findings.map(f=>'online'+f.id));
 const result=space.all.find(p=>p.e&&ids.has(p.e.id));
 if(result)focusStar(result,true);guideBar()
};
ui['guide-today']=()=>{qxWrite('realTour',{...tourState(),step:'today'});ui['desk-enter']('today');guideBar()};
ui['guide-hide']=()=>{hideGuide();toast('已收起引导，任务状态不变。可从设置中的使用引导继续。')};
ui['guide-finish']=()=>{qxWrite('realTour',null);qxWrite('guided',true);firstWelcome=false;hideGuide();cue('guide');toast('引导已完成，研究档案已保留')};

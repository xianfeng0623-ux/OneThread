// Short, locally synthesized cues. No network, media permission or system mixer changes.
const cueNames={ui:'界面',sky:'星盘',paper:'档案与翻页',start:'启动',finish:'调查完成',news:'重要发现',play:'时间轴播放',pause:'时间轴暂停',step:'路径延伸',send:'发送提问',reply:'收到回答',mark:'标记发现',guide:'导引完成',ambient:'环境声'};
const soundPrefs={mode:'soft',volume:38,effects:100,motion:'standard',quiet:true,focus:true,levels:{},scenes:{},...qxRead('sound',{})};
let instrument,master,effectBus,bed,bedKey='',lastCue=-Infinity,liveCues=0;
function motionOff(){return soundPrefs.motion==='off'||matchMedia('(prefers-reduced-motion: reduce)').matches}
function sceneName(){return threadGroup()==='settings'?'settings':page==='home'?'home':threadGroup()}
function quietNow(){
 const h=new Date().getHours();
 return soundPrefs.mode==='mute'||!soundPrefs.volume||document.hidden||
  (soundPrefs.quiet&&(h>=22||h<7))||(soundPrefs.focus&&['essays'].includes(page))
}
function cueLevel(t){return soundPrefs.mode==='custom'?(soundPrefs.levels[t]??60)/100:soundPrefs.mode==='soft'?.38:.76}
function stopCues(){
 effectBus?.disconnect();effectBus=null;master?.disconnect();master=null;bed?.stop();bed=null;bedKey=''
}
function mixer(){
 if(quietNow()){stopCues();return false}
 try{
  if(!instrument)instrument=new AudioContext();
  if(instrument.state==='suspended'&&navigator.userActivation?.isActive)instrument.resume().catch(()=>{});
  if(instrument.state!=='running')return false;
  if(!master){
   master=instrument.createGain();master.connect(instrument.destination);
   effectBus=instrument.createGain();effectBus.connect(master);
   master.gain.value=soundPrefs.volume/100;
   effectBus.gain.value=soundPrefs.effects/100
  }
  return true
 }catch{return false}
}
function noiseSource(seconds,damping){
 const c=instrument,source=c.createBufferSource(),buf=c.createBuffer(1,Math.round(c.sampleRate*seconds),c.sampleRate);
 const raw=buf.getChannelData(0);
 let sample=0;
 for(let i=0;i<raw.length;i++){sample=(sample*damping+(Math.random()-.5)*(1-damping));raw[i]=sample*Math.sin(Math.PI*Math.min(1,i/300,(raw.length-i)/300)/2)}
 source.buffer=buf;return source
}
function ambientTrack(){
 document.documentElement.dataset.motion=motionOff()?'off':soundPrefs.motion;
 const track=soundPrefs.scenes[sceneName()]||'';
 if(quietNow()){stopCues();return}
 if(track===bedKey)return;
 bed?.stop();bed=null;bedKey='';
 if(!track||!mixer())return;
 bed=noiseSource(4,track==='rain'?.58:.982);bed.loop=true;
 const gain=instrument.createGain();gain.gain.value=cueLevel('ambient')*(track==='rain'?.13:.47);
 bed.connect(gain).connect(master);bed.start();bedKey=track
}
function cue(type,pitch=1){
 const tick=performance.now();
 if(!soundPrefs.effects||tick-lastCue<145||liveCues>=3||!cueLevel(type)||!mixer())return;
 if(!Object.hasOwn(cueNames,type))return;
 lastCue=tick;liveCues++;
 if(soundScores[type]){
  try{playScore(soundScores[type],cueLevel(type),pitch)}catch{liveCues--}
  return
 }
 const c=instrument,t=c.currentTime,dur={ui:.086,sky:.42,paper:.13,start:1.1,finish:.58,news:.94,play:.33,pause:.21,step:.17,send:.15,reply:.42,mark:.49,guide:.72,ambient:.36}[type]||.2;
 const freq={ui:530,sky:698,paper:144,start:392,finish:523,news:784,play:392,pause:493.88,step:622.25,send:440,reply:523.25,mark:659.25,guide:392,ambient:220}[type]*pitch;
 const ratios=({paper:[0],ui:[1],step:[1,2],send:[1,1.33],reply:[1,1.25,1.5],play:[1,1.5],pause:[1,.75],mark:[1,1.5,2],guide:[1,1.25,1.5,2],ambient:[0]})[type]||[1,1.5,2.01];
 ratios.forEach((r,i)=>{
  const src=r?c.createOscillator():noiseSource(dur,.74),g=c.createGain(),start=t+i*(['play','pause','reply','guide','mark'].includes(type)?.075:.025);
  if(r){src.frequency.value=freq*r;if(type==='step')src.frequency.exponentialRampToValueAtTime(freq*r*1.13,start+dur)}
  g.gain.setValueAtTime(.0001,start);g.gain.exponentialRampToValueAtTime(cueLevel(type)*(type==='step'?.049:r?.112:.48)/(i+1),start+.008);g.gain.exponentialRampToValueAtTime(.0001,start+dur);
  src.connect(g).connect(effectBus);src.start(start);src.stop(start+dur+.02);
  if(!i)src.onended=()=>liveCues--
 })
}
const soundScenes={home:'封面',today:'今日',world:'探索',library:'知识库',cases:'研究'};
function volumeSliders(){
 return [['volume','主音量'],['effects','音效音量']].map(([key,title])=>{
  const value=soundPrefs[key];
  return '<label class="qx-volume">'+title+'<input type="range" aria-label="'+title+'" min="0" max="100" data-mix="'+key+'" value="'+value+'" aria-valuetext="'+value+'%"><output>'+value+'%</output></label>'
 }).join('')+button('audio-sample','effects','试听音效','','text')
}
document.addEventListener('input',e=>{
 const key=e.target.dataset?.mix;
 if(key!=='volume'&&key!=='effects')return;
 const v=+e.target.value;
 soundPrefs[key]=v;
 for(const el of $$('[data-mix="'+key+'"]')){
  el.value=v;el.setAttribute('aria-valuetext',v+'%');el.nextElementSibling.textContent=v+'%'
 }
 qxWrite('sound',soundPrefs);
 const gain=(key==='volume'?master:effectBus)?.gain;
 if(gain)gain.setTargetAtTime(v/100,instrument.currentTime,.009);
 if(key==='volume'&&(!v||!master))ambientTrack()
});
ui['desk-audio']=()=>{
 const p=soundPrefs;
 function choice(label,id,options,value){return '<label>'+label+'<select data-choice="'+id+'">'+Object.entries(options).map(([k,t])=>'<option value="'+k+'" '+(k===value?'selected':'')+'>'+t+'</option>').join('')+'</select></label>'}
 function level(k,v,name){return '<label>'+name+'<input type="range" min="0" max="100" data-level="'+k+'" value="'+v+'"><output>'+v+'</output>'+button('audio-sample',k,'试听','','text')+'</label>'}
 showBox('声音与动效','<div class="sound-rack">'+choice('声音方案','mode',{mute:'静音',soft:'克制',rich:'沉浸',custom:'自定义'},p.mode)+volumeSliders()+'<small>主音量控制全部声音。音效音量只影响交互和提示音，调到 0% 仍可保留环境声。</small>'+
 '<details '+(p.mode==='custom'?'open':'')+'><summary>分项音量</summary><small>单独调整会切换到自定义方案。</small>'+Object.entries(cueNames).map(([k,n])=>level(k,p.levels[k]??60,n)).join('')+'</details>'+
 '<details><summary>各场景环境声</summary>'+Object.entries(soundScenes).map(([k,n])=>choice(n,k,{'':'关闭',rain:'雨夜',study:'书房'},p.scenes[k]||'')).join('')+'</details>'+
 choice('动效','motion',{off:'精简',standard:'标准',rich:'沉浸'},p.motion)+
 [['quiet','夜间静音（22:00 至 07:00）'],['focus','深度阅读时静音']].map(([k,t])=>'<label>'+t+'<input type="checkbox" data-check="'+k+'" '+(p[k]?'checked':'')+'></label>').join('')+'<small>自动保存。窗口隐藏时静音，尊重系统减少动态效果设置。</small></div>');
 $('.sound-rack').oninput=e=>{
  const a=e.target,{choice:k,level:l,check:b}=a.dataset;
  if(l){a.nextElementSibling.textContent=a.value;p.levels[l]=+a.value;p.mode='custom';$('[data-choice="mode"]').value=p.mode}
  else if(k){if(k in soundScenes)p.scenes[k]=a.value;else p[k]=a.value}
  else if(b)p[b]=a.checked;else return;
  qxWrite('sound',p);stopCues();ambientTrack()
 }
};
ui['audio-sample']=k=>{if(quietNow())return toast('当前处于静音或免打扰时段');if(!soundPrefs.effects)return toast('音效音量为 0%，请先调高');cue(k==='effects'?'today':k)};
document.addEventListener('visibilitychange',ambientTrack);
setInterval(ambientTrack,30000);
let layerLockUntil=0,layerDir=0;
function guardLayer(sign){
 layerDir=sign;layerLockUntil=performance.now()+240
}
function gateMetrics(w,h){
 const narrow=w<690;
 return {x:w*(narrow?.81:.737),y:h*(narrow?.365:.466),r:Math.min(w*(narrow?.26:.188),h*.29)}
}
let gateListeners;
function attachGate(canvas){
 gateListeners?.abort();
 gateListeners=new AbortController();
 const {signal}=gateListeners;
 const leaf=$('.thread-leaf'),gate=document.createElement('button');
 gate.id='dial-gate';gate.innerHTML='<span>向下滚动进入知识地图 · 向上进入今日</span>';gate.setAttribute('aria-label','进入知识地图，可使用滚轮、回车或加号');
 screen.append(gate);
 let t=0,target=0,raf=0,stars,notch=0;
 function enter(){
  if(!gate.isConnected)return;
  guardLayer(1);cue('atlas');openSpace('area','',false,true,true);
  $('#skypane')?.focus({preventScroll:true})
 }
 gate.onclick=enter;
 function update(){
  raf=0;if(!gate.isConnected)return;
  const w=canvas.clientWidth,h=canvas.clientHeight,{x,y,r}=gateMetrics(w,h);
  t+=.32*(target-t);
  if(Math.abs(target-t)<.008)t=target;
  if(t>=1)return enter();
  const v=t*t*(3-2*t),dx=(w/2-x)*v,dy=(h/2+10-y)*v;
  screen.classList.toggle('entering',t>0);
  canvas.style.transformOrigin=x+'px '+y+'px';
  canvas.style.transform='translate('+dx+'px,'+dy+'px) scale('+(1+v*(Math.min(w,h-143)*.477/r-1))+')';
  leaf.style.opacity=Math.max(0,1-2*v);leaf.inert=!!t;
  if(t&&!stars){
   stars=document.createElement('canvas');stars.id='gate-stars';stars.style.width=w+'px';stars.style.height=h+'px';
   const d=Math.min(devicePixelRatio,2);
   stars.width=w*d;stars.height=h*d;
   const ctx=stars.getContext('2d');ctx.scale(d,d);
   const mock={w,h:h-143,all:[],links:[],x:0,y:0,cloudScale:1};
   plotFields(mock,chartPoint(mock));ctx.translate(0,81);paintFields(mock,ctx,true);
   screen.append(stars)
  }
  if(stars)stars.style.opacity=v;
  if(!t){stars?.remove();stars=null}
  if(target!==t)raf=requestAnimationFrame(update)
 }
 function advance(delta){
  if(document.body.dataset.lesson)return;
  if(motionOff()&&delta>0)return enter();
  target=clamp(target+delta,0,1);
  const mark=Math.floor(target*3);
  if(mark!==notch&&target<.95)cue('sky',.48+target*.25);
  notch=mark;
  if(!raf)raf=requestAnimationFrame(update)
 }
 function wheel(e){
  if(!gate.isConnected){screen.removeEventListener('wheel',wheel);return}
  if(dlg.open||!e.deltaY)return;
  if(document.body.dataset.lesson||e.ctrlKey||e.target.closest('textarea,input,select'))return;
  if(!target&&!t&&e.deltaY<0){e.preventDefault();guardLayer(1);cue('today');return ui['desk-enter']('today')}
  e.preventDefault();advance(clamp(e.deltaY*(e.deltaMode?28:e.ctrlKey?6:1)/330,-.46,.46))
 }
 screen.addEventListener('wheel',wheel,{passive:false,signal});
 signal.addEventListener('abort',()=>cancelAnimationFrame(raf),{once:true});
 gate.onkeydown=e=>{if(['+','='].includes(e.key))advance(.36)};
 function keydown(e){
  if(!gate.isConnected){document.removeEventListener('keydown',keydown);return}
  if(!t||dlg.open)return;
  if(e.key==='Escape')advance(-1);if(e.key==='-')advance(-.36);
  if(e.key==='+'||e.key==='=')advance(.36)
 }
 document.addEventListener('keydown',keydown,{signal});
 return (w,h)=>{
  const {x,y,r}=gateMetrics(w,h);
  Object.assign(gate.style,{left:x+'px',top:y+'px',width:r*2+'px',height:r*2+'px'});
  if(t){target=0;stars?.remove();stars=null}
 }
}

function skipHomeChoice(){
 return '<label class="skip-front"><input type="checkbox" data-skip-home '+(qxRead('skipHome',false)?'checked':'')+'>以后启动时跳过主界面</label>'
}
document.addEventListener('change',e=>{
 if(!e.target.matches('[data-skip-home]'))return;
 const on=e.target.checked;
 if(!qxWrite('skipHome',on)){e.target.checked=!on;return}
 for(const box of $$('[data-skip-home]'))box.checked=on;
 toast(on?'下次启动直接进入今日，点击左上角标志可返回主界面':'下次启动将展示主界面')
});
function tourScene(i){
 const quote=n=>'<blockquote><small>原话　／　'+exampleCase[n].name+'</small>'+esc(exampleCase[n].quote)+'</blockquote>';
 const fork=(a,b)=>'<div class="tour-branches"><b>'+a+'</b>'+I('next',16)+'<b>'+b+'</b></div>';
 return [
  ()=>quote(0)+'<p>一条评论就是调查的起点。先找出发生了什么变化，再判断原因。</p>',
  ()=>quote(1)+quote(2)+'<p>在「探索」里沿星点查看上下文。灰星代表待定，发光表示调查有了进展，结论还需核对证据。</p>',
  ()=>quote(5)+'<p>这次只改变了声音输出。你觉得哪种解释更符合这条证据？</p><div class="buttons">'+button('tour-answer','output','输出设备切换','ok')+button('tour-answer','speaker','扬声器损坏')+'</div><p id="tour-feedback" role="status"></p>',
  ()=>fork('保持显示器连接','切回电脑扬声器')+'<p>这一次，系统把声音送到了没有扬声器的显示器。换回电脑扬声器后恢复。如果仍然无声，就需要另查驱动或应用音量。</p><p>打开「研究」可以把方案放在导图上比较，点方案查依据，也能指定下一步调查。</p>',
  ()=>fork('探索 · 怎么发现的','知识库 · 它是什么')+'<p>在星盘上滚轮放大，拖动平移，点星看档案，按 0 回到全图。按 Ctrl + K 能找回已有资料。</p><div class="buttons">'+button('tour-map','path','体验示例路径','route')+button('tour-map','area','试用示例星盘','compass')+'</div>',
  ()=>fork('接口地址与密钥','获取模型')+'<p>在「设置 → 模型与 Agent」添加服务。点击「获取模型」后勾选想用的对话模型，或手动填写 ID。首次保存前可指定全局默认。</p><p>五个角色会继承默认模型。要单独设置，在「模型分配」切换到「进阶 · 五个角色」，修改下拉框后点「保存分配」。</p>',
  ()=>fork('寻迹 · 沿问题调查','巡游 · 从推荐发现')+'<p>在「设置 → 平台与并发」选择来源。两种探索各有额度，分别暂停。聊天和首轮直接检索不扣探索次数，模型服务仍可能收费。</p><p>点击顶部后台状态可看队列与暂停任务。关闭窗口是否继续由「运行条件」决定，完全退出请使用系统托盘。</p>',
  ()=>'<p>打开「今日」看简报、研究变化和个人提醒。普通聊天不会自动建题，想持续追踪时再到「研究」提出问题。</p><p>示例没有写入个人资料。随时可以从「设置 → 使用引导」重看教程。</p><div class="buttons">'+(isDesk?button('tour-finish','models','接入自己的模型','settings'):'')+button('tour-finish','cases','提出问题','research')+'</div>'
 ][i]()
}
const tourTitles=['发现线索','还原语境','核对证据','得到答案','同一份证据，两种看法','给千寻接入模型','选择调查来源与额度','开始自己的调查'];
ui['desk-tour']=id=>{
 const i=Number(id);
 if(!tourTitles[i])return;
 const last=i===tourTitles.length-1;
 qxWrite('tourStep',i);
 const progress=tourTitles.map((t,n)=>'<button type="button" '+act('desk-tour',n)+' title="'+esc(t)+'" aria-label="'+esc(t)+'" class="'+(i>=n?'reached':'')+'" '+(n===i?'aria-current="step"':'')+'></button>').join('');
 showBox('循一线，寻万象','<div class="case-tour"><div class="tour-progress">'+progress+'</div><small>新手教程　／　0'+(i+1)+'　共 08 步　·　虚构案例，不联网、不扣额度</small><h2>'+tourTitles[i]+'</h2><div class="tour-scene">'+tourScene(i)+'</div><div class="buttons tour-nav">'+
 (i?button('desk-tour',i-1,'上一步','prev','text'):'')+button(last?'tour-finish':'desk-tour',last?'today':i+1,last?'进入今日':['查看评论上下文','对照测试','查看结论','认识星盘','接入说明','设置探索','下一步'][i],'next','btn primary')+button('close','','稍后继续','','text')+'</div></div>');
 dlg.querySelector('.tour-nav .primary').focus({preventScroll:true})
};
ui['tour-answer']=id=>{
 $('#tour-feedback').textContent=id==='output'?'对。硬件没有变化，只换了输出目标，声音就恢复了。':'再看原话。如果扬声器损坏，仅切换输出设备通常无法恢复声音。';
 for(const b of $$('#dialog [data-a=tour-answer]'))b.setAttribute('aria-pressed',String(b.dataset.id===id))
};
ui['tour-map']=type=>{space.fromTour=true;ui['demo-sky'](type)};
ui['tour-finish']=id=>{
 qxWrite('tourStep',0);qxWrite('guided',true);closeDialog();
 if(id==='models'){prefSection='models';navigate('settings');return}
 ui['desk-enter'](id)
};
// The example is read only. The normal plotting functions receive temporary records,
// never a synthetic job, source, publication date or personal memory.
const exampleCase=[
 ['声音技术','输出设备','电脑突然没有声音','接上新显示器后，电脑自带的扬声器就没声音了。','评论只描述了现象，先找出变化发生的时间。'],
 ['连接技术','音视频接口','接入 HDMI','我昨天刚换了 HDMI 线，之前一直用旧接口。','先核对连接变化。HDMI 可以同时传输音频和视频。',0],
 ['声音技术','播放测试','拔线后有声音','拔掉这根线，原来的扬声器就又能用了。','在本次测试中，扬声器本身仍能工作。',0],
 ['操作系统','设备设置','默认播放设备','声音设置里的输出设备现在显示为外接显示器。','系统当前把声音发给了显示器。接下来只改输出目标，保留连接。',1],
 ['硬件设备','显示器','内置扬声器','这台显示器没有内置扬声器，也没接外置音箱。','显示器能接收信号，但在这套配置中没有设备播放它。',3],
 ['调查方法','对照实验','保持连接换输出','线还插着，只把输出设备切回了电脑扬声器，声音就恢复了。','只改变一个条件，支持这次故障由输出设备切换引起。',3],
 ['调查方法','反证','排除硬件故障','拔掉显示器之后，同一段录音可以正常播放。','硬件完全损坏无法解释这一观察，仍不能排除间歇性故障。',2],
 ['操作系统','设备设置','选回电脑扬声器','我重新插拔后又确认了一次，选回电脑扬声器就能播放。','本例的解决办法是选回电脑扬声器。如果仍然无声，再检查应用音量和驱动。',5],
 ['声音技术','音量控制','应用静音','切换前后都用了同一个播放器，没有改音量。','应用静音的解释较弱，不能推广到其他故障。',2],
 ['硬件设备','扬声器','外置音箱','没有外接音箱，平时只用电脑自己的扬声器。','核对用户实际设备，避免建议切换到不存在的音箱。',4],
 ['连接技术','信号传输','数字音频','画面一直正常，但显示器没有播放出声音。','传输图像成功不能单独证明已经选对声音输出。',1]
].map(([domain,group,name,quote,why,parent],i)=>({id:'example:'+i,domain,group,name,quote,why,parent,demo:i}));
function exampleEmpty(area){
 return '<div class="trail-empty demo-empty"><strong>'+(area?'还没有入库的概念':'从一个问题开始追查')+'</strong><div class="buttons">'+
 button('demo-sky',area?'area':'path',area?'体验示例星盘':'体验示例调查','compass','btn primary')+
 (area?button('nav','library','添加资料','library'):button('desk-enter','cases','提出问题','research'))+'</div></div>'
}
ui['demo-sky']=type=>{
 closeDialog();
 if(type==='exit'){
  if(space.fromTour){delete space.fromTour;delete space.demoBefore;space.exampleView=false;navigate('home');return ui['desk-tour'](4)}
  const old=space.demoBefore,kind=space.type;
  delete space.demoBefore;
  if(old){Object.assign(space,old,{exampleView:false,all:[],hoverKey:''});return navigate('world',true)}
  return openSpace(kind,'',false,false)
 }
 if(!space.exampleView)space.demoBefore=page==='world'?threadView():null;
 openSpace(type,'',false,false,false,true)
};
function exampleFile(e){
 const next=exampleCase.filter(a=>a.parent===e.demo);
 showBox('演示档案 · '+e.name,'<div class="case-tour"><small>虚构示例　／　'+e.domain+' › '+e.group+'</small><blockquote>'+e.quote+'</blockquote><p>'+e.why+'</p>'+
 (next.length?'<h3>继续追查</h3>'+next.map(a=>row('demo-next',a.demo,a.name,a.group)).join(''):'')+
 '<div class="buttons">'+button('demo-next',7,'查看本案结论','book')+button('demo-sky',space.type==='area'?'path':'area',space.type==='area'?'看发现顺序':'看知识星盘','compass')+button('demo-sky','exit','退出示例','prev','text')+'</div></div>')
}
ui['demo-next']=key=>{const e=exampleCase[+key];if(e)exampleFile(e)};

// Local foley. Times are seconds, frequencies are in Hz. A sequence shares one voice limit.
const soundScores=Object.create(null);
function playScore(score,level,pitch){
 const ctx=instrument,base=ctx.currentTime+.006;
 let end=0;
 function layer(offset,duration,from,to,volume,noise=false,left=0,right=left){
  const at=base+offset,stop=at+duration;
  end=Math.max(end,offset+duration);
  const src=noise?noiseSource(duration,.12):ctx.createOscillator(),env=ctx.createGain();
  const filter=noise?ctx.createBiquadFilter():src;
  if(noise){src.connect(filter);filter.type='bandpass';filter.Q.value=.84}
  filter.frequency.setValueAtTime(from*pitch,at);
  filter.frequency.exponentialRampToValueAtTime(to*pitch,stop);
  const peak=volume*level;
  env.gain.setValueAtTime(.00001,at);
  env.gain.linearRampToValueAtTime(peak,at+Math.min(duration*.24,noise?.024:.004));
  env.gain.exponentialRampToValueAtTime(.00001,stop);
  filter.connect(env);
  if((left||right)&&ctx.createStereoPanner){
   const pan=ctx.createStereoPanner();pan.pan.setValueAtTime(left,at);
   pan.pan.linearRampToValueAtTime(right,stop);env.connect(pan).connect(effectBus)
  }else env.connect(effectBus);
  src.start(at);src.stop(stop+.01)
 }
 const chime=(t,h,d=.55,v=.102)=>{for(const [ratio,amp,len] of [[1,1,1],[2.03,.34,.73],[3.78,.15,.52]])layer(t,d*len,h*ratio,h*ratio,v*amp)};
 const tap=(t,f=350)=>{layer(t,.075,f*1.8,f,.089);layer(t,.057,2300,620,.39,true)};
 const pageTurn=(t=0,d=.29,reverse=false)=>{
  layer(t,d,reverse?920:3800,reverse?3800:920,.28,true);
  layer(t+d*.27,d*.72,730,2450,.24,true);
  layer(t+d*.52,d*.37,1450,760,.19,true)
 };
 const motor=(t,up=true)=>{layer(t,.35,up?74:177,up?196:65,.16);layer(t,.31,up?650:1600,up?1600:380,.23,true);tap(t+.155,up?440:225)};
 const rise=t=>[587,784,1046].forEach((h,i)=>chime(t+i*.112,h,i===2?.97:.38,.082));
 score({layer,chime,tap,pageTurn,motor,rise});
 setTimeout(()=>{liveCues=Math.max(0,liveCues-1)},1000*end+30)
}
function registerSound(key,label,fn){cueNames[key]=label;soundScores[key]=fn}
registerSound('trail','进入探索路径',({motor,chime,tap})=>{tap(0);motor(.03);chime(.2,705,.49)});
registerSound('step','发现节点',({chime,tap})=>{tap(0,860);chime(.01,1140,.35,.064)});
registerSound('join','建立关联',({layer})=>[392,587].forEach((h,i)=>{layer(i*.118,.38,h*1.04,h,.103);layer(i*.118,.15,h*2,h*2,.051)}));
registerSound('along','沿线追查',({layer})=>{layer(0,.37,510,1950,.22,true,-.84,.84);layer(.014,.3,344,689,.064,false,-.85,.86)});
registerSound('news','重要关联',({rise})=>rise(0));
registerSound('mark','标记线索',({tap,chime})=>{tap(0,142);chime(.03,959,.2,.062)});
registerSound('atlas','进入知识星盘',({chime,pageTurn,tap})=>{pageTurn(0,.25);tap(.1,136);chime(.12,294,1.9,.15);chime(.13,1190,.86,.035)});
registerSound('jade','展开领域',({chime})=>chime(0,882,.81));
registerSound('glass','展开下级',({chime})=>{chime(0,1175,.24,.053);chime(.083,1568,.29,.044)});
registerSound('dive','深入节点',({layer})=>layer(0,.21,185,795,.077));
registerSound('launch','开始调查',({motor,chime})=>{motor(0);chime(.165,880,.53)});
registerSound('file','抽取档案',({pageTurn,tap})=>{pageTurn(0,.38,true);tap(.13,322)});
registerSound('fileNew','建立档案',({pageTurn,tap})=>{pageTurn();tap(.17,155);tap(.21,390)});
registerSound('folder','打开档案',({pageTurn,tap})=>{tap(0,196);pageTurn(.055,.48);pageTurn(.16)});
registerSound('tracking','开始追踪',({motor})=>motor(0));
registerSound('untrack','停止追踪',({motor})=>motor(0,false));
registerSound('pin','图钉落位',({pageTurn,tap,chime})=>{pageTurn(0,.135);tap(.05,255);chime(.06,1360,.2,.046)});
registerSound('unfold','展开卡片',({pageTurn,tap})=>{pageTurn(0,.24,true);tap(.12)});
registerSound('fold','收起卡片',({pageTurn,tap})=>{pageTurn(0,.16);tap(.08,221)});
registerSound('link','连接路线',({layer,tap})=>{layer(0,.19,350,1120,.088);tap(.113,640)});
registerSound('unlink','解除连接',({layer,tap})=>{tap(0,492);layer(.023,.22,660,220,.082)});
registerSound('snap','节点落位',({tap})=>tap(0,226));
registerSound('branch','新增分支',({layer,pageTurn})=>{pageTurn(0,.15);for(const i of [-1,1])layer(.033,.28,550,550+i*150,.059,false,0,i*.72)});
registerSound('spread','全部展开',({pageTurn,tap})=>[0,.084,.17].forEach((t,i)=>{pageTurn(t,.16);tap(t+.04,290+i*86)}));
registerSound('layout','布局切换',({motor,tap})=>{motor(0);tap(.21);tap(.255,260)});
registerSound('pencil','编辑',({layer})=>[0,.059,.13].forEach(t=>layer(t,.085,4210,2010,.2,true)));
registerSound('pages','翻阅记录',({pageTurn})=>[0,.122,.253].forEach(t=>pageTurn(t,.25)));
registerSound('stamp','确认印章',({tap,layer})=>{tap(0,148);layer(.011,.19,164,87,.14);tap(.057,267)});
registerSound('doubt','分歧标记',({tap})=>{tap(0,306);tap(.093,188)});
registerSound('rewind','回溯',({pageTurn,layer})=>{pageTurn(0,.3,true);pageTurn(.14,.24,true);layer(0,.375,650,220,.069)});
registerSound('organize','AI 整理',({motor,tap})=>{motor(0);[0,.074,.149].forEach((t,i)=>tap(t+.2,315+90*i))});
registerSound('compare','条件比较',({chime})=>{chime(0,490,.28);chime(.114,659,.28)});
registerSound('material','新材料',({pageTurn,chime})=>{pageTurn(0,.31,true);chime(.12,989,.38)});
registerSound('sorted','整理完成',({pageTurn,chime})=>{pageTurn();chime(.123,660,.36)});
registerSound('finish','调查完成',({tap,pageTurn,chime})=>{pageTurn();tap(.171,152);chime(.178,330,.75)});
registerSound('failed','请求失败',({layer})=>layer(0,.39,220,131,.12));
registerSound('empty','暂无新内容',({chime})=>chime(0,325,.56,.063));
registerSound('notice','新线索与提醒',({chime})=>{chime(0,853,.33,.077);chime(.12,1016,.46,.07)});
registerSound('today','今日报时与报刊展开',({chime,pageTurn,tap})=>{chime(0,620,.54);pageTurn(.05,.49,true);pageTurn(.32,.48);tap(.49,320)});
registerSound('drawer','本机资料库',({layer,tap})=>{layer(0,.42,460,1030,.35,true);tap(.2,160)});
registerSound('knob','设置旋钮',({tap})=>{tap(0,460);tap(.043,352)});
registerSound('bookmark','书签定位',({tap,pageTurn})=>{pageTurn(0,.175);tap(.066,510)});
registerSound('edition','简报生成',({pageTurn,rise})=>{pageTurn();rise(.117)});
registerSound('paper','档案与翻页',({pageTurn})=>pageTurn());

function scaleCue(a,b){
 if([.25,.5,1,1.5,2].some(t=>(a<t)!==(b<t)))cue('snap',b>a?1.18:.88)
}
const actionSounds={
 'plan-back':'fold','plan-dir':'folder','change-list':'material','plan-put':'link','return-subject':'file',
 'save':'bookmark','locate-term':'dive','remove-branch':'unlink','article-keep':'bookmark',
 'sources':'drawer','recalls':'rewind','trail-focus':'along','trail-back':'rewind',
 'trace-mark':'mark','walk-finish':'guide','trace-solo':'along','trace-only':'along','trace-seek':'along',
 'sky-home':'sky','sky-reset':'sky','open-map':'file','qx-case':'folder','plan-detail':'unfold',
 'plan-drill':'unfold','plan-history':'pages','plan-restore':'rewind','map-undo':'rewind','plan-child':'paper',
 'node-edit':'pencil','plan-edit':'pencil','node-info':'pages','map-all':'spread','map-compact':'fold',
 'set-layout':'layout','organize-map':'organize','outline':'spread','compare-map':'compare','plan-updates':'material',
 'node-run':'along','map-run':'along','job-resume':'tracking','route-info':'file','evidence':'file',
 'desk-news':'notice','qx-alert':'notice','qx-book':'bookmark','add-note':'pencil',
 'brief-open':'unfold','brief-archive':'pages','brief-pick':'paper','brief-proof':'pages','brief-cite':'file',
 'brief-write':'organize','feed-pref':'knob','edition-tools':'knob','proof-jump':'bookmark','reader':'paper',
 'article-start':'paper','spaces':'stamp','thread-back':'rewind','guide-library':'atlas','guide-today':'today'
};
document.addEventListener('click',e=>{
 const el=e.target.closest('[data-a]');if(!el||el.disabled||el.getAttribute('aria-disabled')==='true')return;
 const {a,id}=el.dataset;
 if(['desk-enter','nav','qx-tab'].includes(a)){
  const tabs={world:'trail',archive:'atlas',library:a==='qx-tab'?'drawer':'atlas',cases:'file',mind:'file',notes:'paper',settings:'knob',today:'today',day:'today',home:'sky'};
  return cue(tabs[id]||'ui')
 }
 if(a==='thread-sky')return cue(id==='path'?'trail':'atlas');
 if(a==='edition-tab')return cue('paper',id==='report'?1:id==='today'?1.17:.87);
 if(a==='brief-open'&&el.textContent.includes('读本期'))return cue('folder');
 if(a==='map-all'&&activeMind()?.overview)return cue('fold');
 if(a==='close'&&$('#dialog [data-series]'))return cue('fold');
 if(actionSounds[a])cue(actionSounds[a])
},true);
document.addEventListener('toggle',e=>{
 if(e.target.matches?.('details.paragraph-proof'))cue(e.target.open?'unfold':'fold')
},true);

const ui=Object.create(null);
const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s));
const esc=v=>String(v??'').replace(/[&<>"']/g,t=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[t]));
const key='shiwen.personal.1';
const opts=['待研究','进行中','待验证','已完成'];
const signals=[
 /免费|额度|成本|开源|本地|价格|资源|显存|替代|性能|效率|硬件/,
 /行业|趋势|发展|变化|历史|社会|经济|政策|技术|演化|生态|趋势/,
 /分析|比较|框架|验证|推理|方法|策略|思考|检索|模型|图谱|结构|关系/,
 /产品|收入|需求|客户|服务|创业|商业|交易|开发|翻译|自动化|市场/
];
const classify=s=>{const i=signals.findIndex(r=>r.test(s));return i<0?1:i};
const nextStep=[
 '固定任务和质量标准，记录费用、用时和失败次数。',
 '找到两份可核对日期和版本的来源，比较它们各自描述的条件。',
 '把判断写成可以检验的命题，找一个反例，再回头核对原文。',
 '先确认真实使用场景，再做一个最小样例并记录反馈。'
];
function scoreContext(){
 const weights=signals.map(()=>1);const preferences=db.pursuit?.split(/[，,。 \n]+/).filter(x=>x.length>1)||[];
 for(const id of db.bookmarks){let b=byId[id];if(b)weights[classify(b.name+b.ask)]+=.2}
 for(const task of db.tasks)if(task.status!==3)weights[task.goal]+=.25;
 return {preferences,weights}
}
function score(e,{preferences,weights}=scoreContext()){
 const t=[e.name,e.ask,e.question,e.claim].join(" ");
 return preferences.filter(p=>t.includes(p)).length*2+signals.reduce((sum,r,i)=>sum+(r.test(t)?Math.min(3,weights[i]):0),0)+(e.question?.length?1.5:0)
}
const trail=[
 ['DSH','示例从 DSH 出发，接着了解怎样降低模型开销。','最初接触',0],
 ['免费 Token','能否给自己的工具找到可持续的低成本推理服务？','个人问题',0],
 ['免费模型插件','发现了免费模型插件，又开始好奇它为什么能提供服务。','新的线索',0],
 ['号池','在了解插件的过程中接触了账号管理相关的名词，具体依赖尚未证实。','原理分支',2],
 ['WorkBuddy','从模型插件走到了 AI 编程助手。可以从产品政策和行业变化两个方向继续查。','产品分支',1],
 ['账号注册机','这个名字出现在示例中。记录其语境，后续可以从服务治理和授权条件理解相关现象。','待查概念',2],
 ['机会成本','如果免费要花掉周末，应该怎样衡量代价？','延伸假设',2],
 ['成本比较服务','自己的麻烦是否值得做成一个别人会用的产品？','机会假设',3]
];
const palette=['#80e1be','#93c7fb','#d7b5ff','#f5c288','#ff9c9c','#ece49a'];
const videos=Object.fromEntries(records.map(v=>[v.bv,v]));
function stable(v,n){
 const txt=[n.engine,n.name,n.url,n.claim].join('|');let h=0;for(let i=0;i<txt.length;i++)h=(Math.imul(31,h)+txt.charCodeAt(i))|0;
 return v.bv+'-'+n.engine+'-'+(h>>>0).toString(36)
}
const evidence=records.flatMap(v=>v.notes.map((n,i)=>({...n,id:stable(v,n),bv:v.bv,at:v.at})));
const byId=Object.assign(Object.create(null),Object.fromEntries(evidence.map(e=>[e.id,e])));
const terms=[...new Set(evidence.map(n=>n.name))];
const firstDomains=['人工智能','声音技术','生命科学','工程制造','天文探索'];
const domains=[...new Set(evidence.map(n=>n.domain))].sort((a,b)=>(firstDomains.indexOf(a)+1||100)-(firstDomains.indexOf(b)+1||100));
const atTerm=n=>evidence.find(i=>i.name===n);
const details=n=>evidence.filter(i=>i.name===n);
const logoAt=domain=>({'人工智能':'chip','声音技术':'layers','天文探索':'orbit','生命科学':'branch','工程制造':'layers'}[domain]||'book');
const twoDigits=n=>String(n).padStart(2,'0');
function calendarDay(sec,year=true){
 const d=new Date(Number(sec)*1000);
 return (year?d.getFullYear()+'/':'')+twoDigits(d.getMonth()+1)+'/'+twoDigits(d.getDate())
}
function date(sec,year=false){
 if(typeof sec==='string'&&/^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}$/.test(sec))return sec+'（具体时间未知）';
 if(!(Number(sec)>0)||!Number.isFinite(Number(sec)))return '时间未知';
 const d=new Date(Number(sec)*1000);
 return calendarDay(sec,year)+' '+twoDigits(d.getHours())+':'+twoDigits(d.getMinutes())
}
const now=()=>Math.floor(Date.now()/1000),mm=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0');
const uid=()=>Date.now().toString(36)+Math.random().toString(36).slice(2,6);
const defaults=()=>({schema:1,layout:'mind',collapsed:[],topics:[],liked:[],view:{},theme:'light',mode:1,goal:0,showTerrain:true,showLines:true,feed:'all',
 bookmarks:[],read:[],notes:[],events:[],dismissed:[],tasks:[],
 cost:[0,3,10,50,1,20,50],userTrails:[],last:'',filter:'全部',model:'全部'});
let db=defaults(),memory=false;
function validState(x){
 const arr=(a,fn)=>Array.isArray(a)&&a.every(fn),str=x=>typeof x==='string',idx=x=>Number.isInteger(x)&&x>=0&&x<4;
 return x&&x.schema===1&&idx(x.goal)&&idx(x.mode)&&['light','dark'].includes(x.theme)&&
 arr(x.cost,n=>Number.isFinite(n)&&n>=0)&&x.cost.length===7&&['bookmarks','read','dismissed'].every(k=>arr(x[k],str))&&arr(x.tasks,t=>t&&str(t.title)&&str(t.desc)&&idx(t.goal)&&idx(t.status)&&str(t.id)&&arr(t.refs,str))&&arr(x.notes,t=>t&&str(t.text)&&str(t.id)&&str(t.parent))&&arr(x.events,t=>t&&str(t.label))&&arr(x.userTrails,t=>t&&str(t.id)&&str(t.name)&&str(t.parent)&&idx(t.goal))&&['all','sub','asr','com','none'].includes(x.feed)&&['全部','Flash','Qwen','研究模型','原文'].includes(x.model)
}
let storedText=null,storageProblem='',isolation=[];
try{
 storedText=localStorage.getItem(key);
 if(storedText!=null){
  const raw=JSON.parse(storedText);
  if(!validState(raw)){
   if(raw?.schema!==1)throw Error();
   for(const k of Object.keys(defaults())){
    if(validState({...defaults(),[k]:raw[k]}))continue;
    isolation.push(k);
    raw[k]=Array.isArray(raw[k])?raw[k].filter(v=>validState({...defaults(),[k]:[v]})):defaults()[k];
    if(!validState({...defaults(),[k]:raw[k]}))raw[k]=defaults()[k]
   }
  }
  db={...db,...raw}
 }
}catch{memory=true;storageProblem='现有数据暂时无法读取，原记录已保护。'}
let page='day',goal=db.goal,mode=db.mode||1,focus=null,activeTask='',researchTab='全部',sort='new',query='',domain='',dayIdx=0,frame=0,modalBack=[],filterNotes=false,libraryOffset=0;
const screen=$('#screen'),dlg=$('#dialog');
const isToday=t=>calendarDay(t)===calendarDay(now());
const nav=[['today','今日','dawn'],['cases','研究','research'],['journey','探索控制','compass'],['archive','知识星盘','library'],['world','探索路径','compass'],['home','首页','home'],['day','每日简报','dawn'],['essays','深度文章','book'],['mind','思维导图','branch'],['study','研究台','research'],['topics','我的主题','folder'],['trail','探索记录','route'],['library','知识库','library'],['notes','收藏与笔记','saved'],['settings','设置','settings']];
function save(){
 db.goal=goal;db.mode=mode;
 try{
  if(storageProblem||isolation.length)throw Error();
  if(!absorbWindow(localStorage.getItem(key)))throw Error();
  writeVersion();memory=false;
  if(db.trayClient)queueMicrotask(()=>syncTray())
 }catch{memory=true}
 if(typeof storageNotice==='function')storageNotice();
 return !memory
}
function log(label){db.events.unshift({label,at:now()});db.events=db.events.slice(0,300);save()}
let toastTime;
function toast(t){let el=$('#toast');el.textContent=memory?'尚未保存到本机，请重试或导出备份':t;el.classList.add('active');clearTimeout(toastTime);toastTime=setTimeout(()=>el.classList.remove('active'),2850)}
const act=(a,id='')=>`data-a="${a}" data-id="${esc(id)}"`;
const button=(a,id,label,icon='',cls='btn')=>`<button type="button" ${act(a,id)} class="${cls}">${icon?I(icon,16):''}${esc(label)}</button>`;
const ib=(a,id,icon,label,cls='ib')=>`<button type="button" ${act(a,id)} aria-label="${esc(label)}" title="${esc(label)}" class="${cls}">${I(icon,18)}</button>`;
const tag=(x,cls='')=>`<span class="tag ${cls}">${esc(x)}</span>`;
const head=(t,s='',action='')=>`<div class="pagehead"><div><h1>${esc(t)}</h1>${s?`<p>${esc(s)}</p>`:''}</div>${action}</div>`;
const empty=(text,actions='')=>`<section class="empty">${I('compass',34)}<p>${esc(text)}</p>${actions}</section>`;
const chip=(n)=>`<button class="chip" ${act('term',n)}>${esc(n)}</button>`;
const goLink=(url,label)=>`<a class="out" href="${esc(url)}" target="_blank" rel="noreferrer noopener">${esc(label)} ${I('go',14)}</a>`;
const isSaved=id=>db.bookmarks.includes(id);
const toggleSave=id=>ib('save',id,'saved',isSaved(id)?'移出收藏':'收藏','ib save '+(isSaved(id)?'on':''));
const rowsOf=(word,items,n)=>`<div class="hrow"><h3>${word}</h3>${n??''}</div><div class="chips">${items}</div>`;
const labels=['平台字幕','语音转写','评论与简介','未提取'];
const match=textHit;
const sortedNotes=()=>[...evidence].sort((a,b)=>b.at-a.at);
const trailLabel=id=>id.startsWith('u')?db.userTrails.find(x=>x.id===id)?.name:trail[+id]?.[0];
const markRead=e=>{if(e&&!db.read.includes(e.id)){db.read.push(e.id);save()}};

function headers(){
 document.documentElement.dataset.theme=threadTheme();document.body.dataset.page=page;
 const read=new Set(db.read);
 const unseen=cards(true).reduce((n,x)=>n+Number(!read.has(x.id)),0);
 const selected=page==='home'?'home':threadGroup();const item=([id,t,icon])=>`<button title="${t}" aria-label="${t}" class="navitem ${id===selected?'sel':''}" ${act('desk-enter',id)} ${id===selected?'aria-current="page"':''}>${I(icon,19)}<span>${t}</span>${id==='today'&&unseen?`<b title="今日未读 ${unseen} 条">${unseen}</b>`:''}</button>`;
 $('#side').innerHTML=`<button aria-label="一线千寻 · 首页" title="一线千寻 · 首页" class="brand" ${page==='home'?'aria-current="page"':''} ${act('nav','home')}>${logo}<span>一线千寻<small>ONE THREAD</small></span></button>
 <nav class="navbody" aria-label="工作空间">${[['today','今日','dawn'],['world','探索','compass'],['library','知识库','library'],['cases','研究','branch']].map(item).join('')}</nav>
 <div class="navbottom"><button aria-label="资料来源与收录范围" title="资料来源与收录范围" class="dock" ${act('sources')}><span class="signal"></span><span>${location.protocol==='file:'?'本地资料快照':'本机资料库'}<small>${records.length} 条视频 · ${evidence.length} 条摘录</small></span>${I('next',13)}</button>
 ${item(nav.at(-1))}<div class="profile"><button class="avatar" ${act('spaces')} title="管理知识空间" aria-label="管理知识空间">我</button><button class="space-switch" ${act('spaces')} title="管理知识空间">${esc(document.documentElement.dataset.spaceName||'我的空间')}<small>${memory?'临时存储':'保存在此浏览器'}</small></button>${ib('theme','',threadTheme()==='dark'?'sun':'moon','切换明暗模式')}</div></div>`;
 const name=page==='world'?(space.type==='area'?'知识库':'探索'):page==='day'?'今日':page==='mind'?'研究':nav.find(n=>n[0]===page)[1];document.title='一线千寻 · '+name+(document.documentElement.dataset.spaceName?' · '+document.documentElement.dataset.spaceName:'');
 $('#bar').innerHTML=`${ib('menu','','menu','打开导航','ib menu')}${threadBack.length?ib('thread-back','','prev','返回上次阅读位置'):''}<strong>${name}</strong>${sectionTools()}<button aria-label="搜索 · Ctrl K" title="检索概念、资料与研究" class="lookup" ${act('search')}>${I('search')}<span>检索概念、资料与研究</span><kbd>Ctrl K</kbd></button>${headerControl()}${button('chat','', '与千寻对话','spark','btn primary ai-call')}`;
}
function navigate(id,keep=false){
 if(id==='today')id='day';
 if(id==='cases')return enterResearch();
 if(id==='study'&&!keep)id='mind';
 if(id==='archive')return threadSky('area');
 if(!keep&&id==='world')return threadSky('path');

 if(!threadRestoring&&(id!==page||id==='mind'&&!keep&&mindId))threadRemember();
 if(!nav.some(n=>n[0]===id))return;
 if(page==='library')libraryOffset=screen.scrollTop;
 clearInterval(ticker);ticker=null;watch?.disconnect();
 closeDialog();document.body.classList.remove('open','full','sheet','hide-panel');$('#shade').hidden=true;
 if(id==='world'&&!keep){skyOrigin=null;space.type='path';space.who='both';space.requested='';space.pathFocus='';space.includeExample=false;space.steps=[];space.hoverKey='';space.targetName='';space.targetId=''}
 if(id==='world'&&!keep)Object.assign(space,{z:1,x:0,y:0,overview:true,lock:''});if(id==='mind'&&!keep)mindId='';
 if(!keep){focus=null;activeTask='';researchTab='全部';filterNotes=false}
 page=id;screen.scrollTop=0;render();if(id==='library'&&!keep)screen.scrollTop=libraryOffset;
}
function render(){
 gateListeners?.abort();watch?.disconnect();libraryObserver?.disconnect();
 if(libraryBatch&&page!=='library')libraryBatch.rows=[];
 stopReplay(false);ambientTrack();headers();screen.className=page==='world'?'world':page==='mind'&&activeMind()?'workbench':'scroll';
 if(page==='journey')screen.innerHTML='<div class="qx-page">'+threadJourney()+liveHub()+'</div>';
 else if(page==='home')threadHome();
 else if(page==='world')world();
 else if(page==='mind')mindPage();
 else screen.innerHTML='<div class="wrap">'+({day:dailyPage,essays:essayPage,study:studyPage,topics:topicsPage,trail:pathPage,library:libraryPage,notes:notesPage,settings:settingsPage})[page]()+'</div>';
 if(page==='library')bindAtlasIndex();
 if(page==='settings')screen.insertAdjacentHTML('afterbegin',threadSettings());
}
function showBox(title,content,wide=false,back=false){
 if(dlg.open&&back&&back!=='replace')modalBack.push([dlg.innerHTML,dlg.className,dlg.scrollTop,$('#speak textarea')?.value,$$('#dialog button,input,textarea,select').indexOf(document.activeElement),$('#search-field')?.value,captureSourceForm(),captureReceiptView(),$('#queue-filter')?.value]);
 else if(!back)modalBack=[];
 dlg.className=wide?'wide':'';
 dlg.innerHTML=`<div class="dialoghead">${modalBack.length?ib('back','','prev','返回'):''}<h2>${esc(title)}</h2>${ib('close','','close','关闭')}</div><div class="inside">${content}</div>`;
 if(!dlg.open)dlg.showModal();dlg.scrollTop=0;
}
function closeDialog(){if(dlg.open)dlg.close();modalBack=[]}
function backBox(){
 const history=modalBack.pop();
 if(!history){closeDialog();return}
 dlg.className=history[1];dlg.innerHTML=history[0];dlg.scrollTop=history[2];syncSaved();
 restoreSourceForm(history[6]);
 if($('#queue-filter')&&history[8]!=null)$('#queue-filter').value=history[8];
 if($('#search-field')&&history[5]!=null){$('#search-field').value=history[5];searchResults()}
 if($('#note-editor')){const f=$('#note-editor');restoreText(f);restoreExtraDraft(f);f.elements.type.onchange=()=>updateNoteFields(f);updateNoteFields(f)}
 $$('#dialog button,input,textarea,select')[history[4]]?.focus({preventScroll:true});dlg.scrollTop=history[2];
 if($('#control-center'))syncControl();
 if($('#conversation')){if(history[3]!=null)$('#speak textarea').value=history[3];viewUploads();fillChat();restoreReceiptView(history[7]);syncControl();if(typeof agentRedraw==='function')agentRedraw()}
}
function syncSaved(){$$('[data-a="save"]').forEach(b=>{let s=isSaved(b.dataset.id);b.classList.toggle('on',s);b.title=s?'移出收藏':'收藏';b.setAttribute('aria-label',b.title)})}

// Daily reading uses the local publication time. Do not infer the date of an event from it.
let editionMode='daily',archiveScope='all',archiveSite='',archiveOffset=0,previousAreas=new Set();
function contestedEntry(n){return !!(n.f?.against?.length||/分歧|争议/.test(n.f?.state||'')||db.reviews[n.id]?.[0]?.state===3)}
function editionArea(n){return displayPaths(n)[0]?.[0]||n.domain}
function issueIdentity(n){return normalizedText(n.name)+'|'+(contestedEntry(n)?'challenge':'regular')}
function artworkFor(n){
 const s=n.domain||n.name||n.title||'';
 if(/工程|制造|交通/.test(s))return 0;
 if(/声音|通信|翻译/.test(s))return 1;
 if(/生命|自然|环境/.test(s))return 2;
 if(/天文|宇宙/.test(s))return 3;
 if(/经济|计费|商业/.test(s))return 4;
 return [...s].reduce((h,c)=>(h*31+c.codePointAt(0))%5,0)
}
function editionMatches(all,today){
 if(editionMode==='focus'){const id=recentSubject()?.id,t=db.tasks.find(t=>t.id===id);return all.filter(n=>n.online===id||t?.refs?.includes(n.id))}
 if(editionMode==='challenge')return all.filter(contestedEntry);
 if(editionMode==='area')return all.filter(n=>!previousAreas.has(editionArea(n)));
 if(editionMode==='unknown'){
  const recent=new Set([...db.liked,...db.read.map(k=>byId[k]).filter(Boolean).map(editionArea),...all.filter(n=>n.online&&db.minds.some(m=>m.id===n.online)).map(editionArea)]);
  return all.filter(n=>!recent.has(editionArea(n))&&!db.read.includes(n.id)).sort((a,b)=>Number(previousAreas.has(editionArea(a)))-Number(previousAreas.has(editionArea(b))))
 }
 return today
}
function dailySummary(all,today){
 const unread=today.filter(n=>!db.read.includes(n.id)),disputed=all.filter(contestedEntry);
 const x=articleView().current;
 const counter=(key,label)=>button('reading-stat',key,label,'','text');
 return '<div class="today-stats buttons">'+counter('today','今日收录 '+today.length)+counter('unread','今日未读 '+unread.length)+counter('daily','今日推荐 '+Math.min(5,new Set(homeList(today).map(issueIdentity)).size))+(disputed.length?counter('challenge','全库有分歧 '+disputed.length):'')+(x?counter('report','本期简报 '+x.stories.length+' 篇'):'')+(livePreferences().length?button('feedback-list','','推荐调整 '+livePreferences().length,'','text'):'')+(db.dismissed.length?counter('hidden','已隐藏 '+db.dismissed.length):'')+'</div>'
}
function dailyDirections(){
 const modes=[['daily','今天'],['focus','专注课题'],['area','换主题'],['challenge','找反例'],['unknown','陌生领域']];
 return '<div class="buttons reading-modes">'+modes.map(([k,t])=>button('reading-mode',k,t,'',k===editionMode?'btn chosen':'text')).join('')+'</div>'
}
function summaryKind(e){
 const m=e.online&&db.minds.find(m=>m.id===e.online);
 const origin=editionMode==='unknown'?'意外发现 · 未读领域':contestedEntry(e)?'影响判断 · 有分歧':m?'跟进 · '+short(mapLabel(m),19):db.liked.includes(editionArea(e))?'已关注领域':'探索发现';
 return (isToday(e.at)?'':'旧库重发现 · ')+origin
}
function archiveControls(all){
 const choices=[['all','全部'],['today','今天'],['unread','今日未读'],['notread','全部未读'],['week','近 7 天'],['challenge','有分歧'],['hidden','已隐藏']];
 return '<div class="buttons reading-modes">'+choices.map(([k,t])=>button('reading-stat',k,t,'',k===archiveScope?'btn chosen':'text')).join('')+'<select id="archive-site" aria-label="筛选平台">'+option('','所有平台',archiveSite)+uniq(all.map(platformOf)).map(k=>option(k,platforms[k]||k,archiveSite)).join('')+'</select>'+button('reset-archive','','清除筛选','','text')+'</div><small>每条视频或研究记录选取一条代表摘录。同一说法的分歧另列。时间为收录时间。</small>'
}
function archiveMatches(all){
 const pool=archiveScope==='hidden'?db.dismissed.map(id=>byId[id]).filter(Boolean):all;
 return pool.filter(e=>(!archiveSite||platformOf(e)===archiveSite)&&({today:isToday(e.at),notread:!db.read.includes(e.id),unread:isToday(e.at)&&!db.read.includes(e.id),week:e.at>=now()-604800,challenge:contestedEntry(e)}[archiveScope]??true))
}
function setArchiveScope(k,site){
 if(archive&&archiveScope==='all'&&!archiveSite)archiveOffset=screen.scrollTop;
 archive=true;archiveScope=k;archiveSite=site;issueTab='archive';render();screen.scrollTop=k==='all'&&!site?archiveOffset:0
}
ui['reset-archive']=()=>setArchiveScope('all','');
ui['reading-stat']=k=>{
 if(k==='daily'||k==='report'){editionMode='daily';issueTab=k==='daily'?'today':'report';archive=false;render();screen.scrollTop=0;return}
 setArchiveScope(k,archive?archiveSite:'')
};
ui['reading-mode']=k=>{
 previousAreas=new Set(ensureIssue().picks.map(editionArea));
 editionMode=k;issue=newIssue();render();screen.scrollTop=0
};
ui['restore-entry']=id=>{db.dismissed=db.dismissed.filter(k=>k!==id);done('已恢复这条推荐')};
document.addEventListener('change',ev=>{if(ev.target.id==='archive-site')setArchiveScope(archiveScope,ev.target.value)});
function editionHistory(){
 const {items,current}=articleView();
 showBox('往期简报',items.map((x,i)=>{
  const prior=items[i+1],titles=new Set(prior?.stories.map(s=>s.title)),extra=x.stories.filter(s=>!titles.has(s.title));
  return row('brief-pick',x.id,(x.id===current.id?'正在阅读 · ':'')+date(x.at,true)+' · 第 '+(items.length-i)+' 版 · '+x.stories.length+' 篇',(prior?'相比前版新增或改题 '+extra.length+' 篇 · ':'')+(extra[0]||x.stories[0]).title)
 }).join(''))
}
function supplementNotice(found){
 const {parent,story,sequence}=found;
 if(parent!==story)return row('brief-open',parent.key,'回到原稿',parent.title,'prev');
 if(!sequence.length)return '';
 const next=sequence[0];
 return '<aside class="panel pad"><b>已有后续调查 · '+esc(sourceDay(next))+'</b>'+row('brief-open',next.key,next.title,next.text,'book')+'</aside>'
}


function approveLocalReview(question,query,refs){
 if(dlg.open)return Promise.resolve(false);
 return new Promise(resolve=>{
  const sources=asSources(refs);
  showBox('复核前确认发送范围','<p>问题　'+esc(question)+'</p>'+(question!==query?'<p>'+esc(query)+'</p>':'')+
  '<p>将向配置的模型发送以下 '+refs.length+' 条候选的标题、原话、来源类型、领域和记录编号。关闭窗口则只保留本机结果。</p><div class="buttons">'+button('close','','仅用本机')+'<button type="button" class="btn primary" id="approve-sources">发送这些材料复核</button></div>'+
  sources.map(e=>'<details><summary>'+esc(e.name+' · '+e.type)+'</summary><p>'+esc(e.quote)+'</p><small>'+esc([e.id,e.video,e.domain].join(' · '))+'</small></details>').join(''),true);
  const yes=$('#approve-sources');
  let sent=false;
  const observer=new MutationObserver(()=>{if(!dlg.contains(yes)||!dlg.open){observer.disconnect();resolve(sent)}});
  observer.observe(dlg,{childList:true,attributes:true,attributeFilter:['open']});
  yes.onclick=()=>{sent=true;closeDialog()}
 })
}


// Feedback changes only the home recommendations. The original remains available in the archive.
function dailyPreferenceKey(n,kind){
 if(kind==='object')return 'object:'+normalizedText(n.name);
 if(kind==='source')return 'source:'+platformOf(n);
 return 'item:'+n.id
}
function homeAllowed(n){
 return !['source','item'].some(k=>(db.readingPrefs?.[dailyPreferenceKey(n,k)]?.until||0)>now())
}
function reduceTopic(n){return (db.readingPrefs?.[dailyPreferenceKey(n,'object')]?.until||0)>now()}
function homeList(list){
 return list.filter(homeAllowed).sort((x,y)=>Number(reduceTopic(x))-Number(reduceTopic(y))||Number(db.read.includes(x.id))-Number(db.read.includes(y.id)))
}
function livePreferences(){return Object.entries(db.readingPrefs||{}).filter(([,r])=>r?.until>now()&&r.title)}
ui['entry-feedback']=id=>{
 const n=byId[id];if(!n)return;
 const label=platforms[platformOf(n)]||platformOf(n);
 showBox('调整推荐','<h3>'+esc(n.name)+'</h3><p>只影响首页推荐，资料库和研究内容保留。</p>'+
 [['item','隐藏这一条','随时可以恢复'],['object','这周少看同名对象','同名摘录往后排 7 天'],['source','暂时少看 '+label,'24 小时内不从这个平台推荐'],['read','只是读过','标为已读，其他内容优先']].map(([k,t,sub])=>row('set-feedback',JSON.stringify([id,k]),t,sub)).join('')+
 button('feedback-list','','管理推荐调整','settings','text'),false,true)
};
ui['set-feedback']=value=>{
 const [id,k]=JSON.parse(value),n=byId[id];if(!n)return;
 if(k==='read')markRead(n);
 else{
  const until=k==='item'?8640000000:now()+86400*(k==='object'?7:1);
  (db.readingPrefs??={})[dailyPreferenceKey(n,k)]={id,at:now(),until,title:k==='source'?'暂时隐藏 · '+(platforms[platformOf(n)]||platformOf(n)):k==='object'?'少看 · '+n.name:'隐藏 · '+n.name}
 }
 closeDialog();save();refresh();toast(k==='read'?'已标为读过':'已调整推荐，可从首页逐条恢复')
};
ui['feedback-list']=()=>{
 const prefs=livePreferences();
 showBox('推荐调整',prefs.map(([k,r])=>row('undo-feedback',k,r.title,r.until===8640000000?'点此恢复':date(r.until,true)+' 到期 · 点此提前恢复','history')).join('')||'<p>暂无调整。</p>')
};
ui['undo-feedback']=k=>{
 if(!db.readingPrefs?.[k])return;
 delete db.readingPrefs[k];save();closeDialog();refresh();toast('已恢复推荐')
};
ui['edition-tools']=()=>showBox('简报编辑','<p>整理公开材料时使用你在设置中指定的模型。开始前可核对消耗。</p><div class="buttons">'+button('brief-write','',desk.busy?'正在编审…':desk.issues.length?'编写简报':'生成调查简报','spark','btn primary')+editorModelButton('brief_finish')+'</div>');
function reviewReason(n){
 const f=n.f;
 if(f?.corrected)return '作者更正';
 if(f?.pending||contestedEntry(n))return '存在分歧';
 if(f?.versions?.length)return '判断更新';
 if(f?.statement?.includes('日期已过'))return '时间已过';
 const raw=f?.statement||n.claim||'';
 for(const m of raw.matchAll(/(20\d\d)[年./-](\d{1,2})[月./-](\d{1,2})日?.{0,5}(?:到期|截止|下线)/g)){
  const span=new Date(+m[1],+m[2]-1,+m[3]+1).getTime()/1000-now();if(span>0&&span<86400*8)return '七天内到期'
 }
 return ''
}
function readingLaunch(all,current){
 const last=recentSubject(),alerts=reviewQueue(all);
 const first=alerts[0],open=last?button('return-subject','','继续上次研究','prev','text'):'';
 if(!first&&!open)return '';
 return '<div class="daily-review">'+(first?'<button '+act('quick-review')+'><b>值得复查 · '+alerts.length+'</b>　'+esc(reviewReason(first))+'　'+esc(short(first.name,30))+'</button>':'<span></span>')+open+'</div>'
}
function recentSubject(){
 const m=db.minds.find(t=>t.id===db.lastStudy),t=db.tasks.find(t=>t.id===db.lastStudy);
 if(m||t)return {a:m?'open-map':'task',id:db.lastStudy};
 return [...db.tasks.map(t=>({a:'task',id:t.id,at:t.at})),...db.minds.map(t=>({a:'open-map',id:t.id,at:t.at}))].sort((x,y)=>y.at-x.at)[0]
}
ui['return-subject']=()=>{
 const x=recentSubject();if(!x)return;
 if(x.a==='task')return openTask(x.id);
 ui['open-map'](x.id)
};
ui['quick-review']=()=>showBox('值得复查',reviewQueue(cards()).map(n=>row('evidence',n.id,reviewReason(n)+' · '+n.name,date(n.at,true)+' · '+short(n.f?.statement||n.claim,92),'book')).join(''),true);
function storyScope(story){
 const statement=String(story.text||'')+' '+(story.paragraphs||[]).map(v=>v.text).join(' ');
 const sample=statement.match(/(?:\d{1,3}(?:,\d{3})+|\d+)\s*(?:行|台设备|个文件|次测试|个样本|份样本|个案例)/)?.[0];
 return sample&&!story.title.includes(sample)?'样本 '+sample.replace(/(\d)([行台个份次])/,'$1 $2')+' · '+story.title:story.title
}
function appliedSteps(found){
 const sequence=[found.parent,...found.sequence];
 if(found.story!==found.parent||sequence.length<2)return '';
 const cards=articleRefs(found.parent.key).filter(n=>n.time!=null);
 if(!cards.length)return '';
 return '<section class="paper related-steps"><b>原稿与后续调查共同涉及的环节</b><p>按原片时间定位。片段不能证明在你的设备上已生效，环境与版本仍需核实。</p>'+
 cards.sort((a,b)=>a.time-b.time).map(n=>row('evidence',n.id,refTitle(n),short(n.claim,96),'book')).join('')+'</section>'
}


function reviewQueue(all){
 const priority=n=>['作者更正','存在分歧','七天内到期','时间已过','判断更新'].indexOf(reviewReason(n));
 return all.filter(n=>homeAllowed(n)&&reviewReason(n)).sort((a,b)=>Number(db.read.includes(a.id))-Number(db.read.includes(b.id))||priority(a)-priority(b)||b.at-a.at)
}


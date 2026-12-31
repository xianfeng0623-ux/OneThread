const short=(s,n=42)=>String(s||'').length>n?String(s).slice(0,n)+'…':String(s||'');
const uniq=a=>Array.from(new Set(a)),termNames=d=>uniq(evidence.filter(n=>n.domain===d).map(e=>e.name));
const gaps=()=>evidence.filter(n=>n.ask&&!db.dismissed.includes(n.id)&&!db.tasks.some(t=>t.title===n.ask));
const childrenOf=id=>db.topics.filter(t=>t.parent===id);
let ticker=null,watch,archive=false;
function row(a,id,name,sub='',icon='next'){
 return `<button type="button" class="jump" ${act(a,id)}><div><strong>${esc(name)}</strong>${sub?`<small>${esc(sub)}</small>`:''}</div>${I(icon,16)}</button>`
}
function customParent(id){
 if(id==='d:个人主题')return {id,key:id,domain:'个人主题',name:'个人主题',depth:1};
 const t=db.topics.find(x=>x.id===id);if(t)return {id,key:id,name:t.name,domain:t.domain,depth:1};
 const d=domains.find(d=>id==='d:'+d||id.startsWith('c:'+d+':'));
 if(d)return {id,key:id,domain:d,name:id.startsWith('d:')?d:id.slice(d.length+3),depth:1}
}
function openPersonalTopic(id){
 const t=db.topics.find(x=>x.id===id);if(!t)return;
 showBox(t.name,`<p>${esc(t.domain)} · ${esc(customParent(t.parent)?.name||'个人主题')}</p><h2>${esc(t.detail)}</h2>${topicOverview(t)}${byId[t.ref]?noteSnippet(byId[t.ref]):''}${childrenOf(id).map(c=>row('custom',c.id,c.name,c.detail)).join('')}<div class="buttons">${button('add-child',id,'添加子主题','add')+button('edit-child',id,'编辑','edit')+button('topic-task',id,'新建课题','research')+button('drop-child',id,'移除','trash','btn danger')}</div>`,false,true)
}
// Pagination lives in this window. Regular UI repainting must not consume a batch.
const issueKey='shiwen.day.batches';
// A running desktop from the preceding release can serve new JS before it restarts.
const previousHost=location.protocol==='http:'&&!document.documentElement.dataset.ui;
let issue,checkingDay=false;
function newIssue(old={}){
 return {day:dateKey(),seen:new Set(old.seen||[]),prior:new Set(old.prior||[]),batch:old.batch||0,top:new Set(),picks:[],feedback:''}
}
function ensureIssue(){
 if(!issue){
  let old;
  try{old=JSON.parse(sessionStorage.getItem(issueKey))}catch{}
  issue=newIssue(old?.day===dateKey()&&Array.isArray(old.seen)&&Array.isArray(old.prior)&&Number.isSafeInteger(old.batch)?old:undefined)
 }
 if(issue.day!==dateKey())issue=newIssue();
 return issue
}
function chooseDigest(list){
 const state=ensureIssue(),pick=[],origins=new Set(),names=new Set(),areas=new Set(),publishers=new Set();
 const priority=n=>state.top.has(n.id)?0:state.prior.has(issueIdentity(n))?3:state.seen.has(issueIdentity(n))?2:1;
 const bins=[[],[],[],[]];
 for(const n of list)bins[priority(n)].push(n);
 for(const bin of bins)for(const pass of [0,1,2,3])for(const n of bin){
  if(pick.length>=5)break;
  const origin=n.f?.support?.[0]?.url||n.bv,area=displayPaths(n)[0]?.[0]||n.domain;
  if(names.has(issueIdentity(n))||pass<2&&areas.has(area)||pass<3&&origins.has(origin)||pass===0&&publishers.has(platformOf(n)))continue;
  pick.push(n);publishers.add(platformOf(n));origins.add(origin);names.add(issueIdentity(n));areas.add(area)
 }
 state.picks=pick;
 // Prepare the next set for both the in-app button and browser reload.
 const seen=new Set([...state.seen,...names]);
 const more=list.some(e=>!names.has(issueIdentity(e)));
 const next={day:state.day,seen:list.every(n=>seen.has(issueIdentity(n)))?[]:[...seen],prior:[...names],batch:state.batch+Number(more)};
 state.next=next;state.more=more;
 try{sessionStorage.setItem(issueKey,JSON.stringify(next))}catch{}
 return pick
}
function nextDigest(message=''){
 const state=ensureIssue();
 if(state.more)issue=newIssue(state.next);
 issue.feedback=message||(state.more?'已换一批':'今天的主题已全部展示');
 refresh();screen.scrollTop=0
}
ui['digest-next']=()=>{if(!checkingDay)nextDigest()};
function dayButtons(){
 const state=ensureIssue();
 return `<div class="digest-tools">${editButton()}${isDesk?button('digest-sync','',checkingDay?'同步中…':'刷新','sync','btn'):''}${state.more?button('digest-next','','换一批','swap','btn'):''}${button('feed-pref','','阅读偏好','settings','text')}</div>`
}
ui['digest-sync']=async()=>{
 if(checkingDay||!isDesk)return;
 const state=ensureIssue(),known=new Set(cards().filter(n=>isToday(n.at)).map(n=>n.id));
 checkingDay=true;state.feedback='正在同步本机资料库和研究结果…';refresh();
 const [catalog,jobs]=await Promise.allSettled([readCatalog(),live(previousHost?'poll':'sync')]);
 checkingDay=false;
 const errors=[];
 if(catalog.status==='rejected')errors.push('视频库');
 if(!jobs.value?.jobs)errors.push('研究库');
 const current=ensureIssue(),fresh=cards().filter(n=>isToday(n.at)&&!known.has(n.id));
 const clock=new Date().toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false});
 const prefix=errors.length?errors.join('、')+'同步失败，已保留原内容':clock+' 已同步';
 current.feedback=prefix;
 if(fresh.length){
  current.top=new Set(fresh.map(n=>n.id));current.feedback+=' · 新增 '+fresh.length+' 条摘录';
 }else if(!errors.length){
  current.feedback+=' · 暂无新增';
  if(current.more&&page==='day'&&!archive&&!dlg.open)return nextDigest(current.feedback+'，已换一批')
 }
 if(page==='day'&&!dlg.open)refresh()
};
function checkDay(){
 if(page==='day'&&issue&&issue.day!==dateKey()&&!dlg.open)refresh()
}
setInterval(checkDay,30000);
document.addEventListener('visibilitychange',checkDay);
// Keep published material separate from raw quotes and editable research cards.
let desk={id:null,issues:[],followups:{},profiles:{},status:'',busy:false},issueTab='report',viewIssue='';
function syncEdition(v){
 if(!v)return false;
 if(desk.id&&v.id&&String(v.id)<String(desk.id))return false;
 const changed=v.id!==desk.id||v.status!==desk.status||v.busy!==desk.busy;
 if(desk.busy&&!v.busy&&page==='day'){
  const published=v.issues?.[0]?.id;
  cue(published&&published!==desk.issues[0]?.id?'edition':/失败|异常/.test(v.status||'')?'failed':v.id!==desk.id?'material':'empty')
 }
 desk={...desk,...v};
 if(changed&&dlg.open){
  const panel=$('#dialog [data-series]');
  if(panel){
   const found=articleByKey(panel.dataset.series);
   if(found)panel.outerHTML=seriesPanel(found)
  }
  const box=$('#dialog [data-intro]');
  if(box&&byId[box.dataset.intro])box.outerHTML=entryIntro(byId[box.dataset.intro])
 }
 return changed
}
function storyAvailable(story){
 return Object.keys(story.refs).every(k=>byId[k]&&!db.dismissed.includes(k))
}
function articleView(){
 const items=desk.issues.map(v=>({...v,stories:v.stories.filter(storyAvailable)})).filter(v=>v.stories.length);
 return {items,current:items.find(v=>v.id===viewIssue)||items[0]}
}
function reportsFor(story){return (desk.followups?.[story.key]||[]).filter(storyAvailable)}
function articleByKey(key){
 for(const issue of articleView().items){
  for(const parent of issue.stories){
   const sequence=reportsFor(parent);
   const story=parent.key===key?parent:sequence.find(s=>s.key===key);
   if(story)return {issue,parent,story,sequence}
  }
 }
}
function sourceDay(s){
 const times=Object.keys(s.refs||{}).map(k=>Number(byId[k]?.at)).filter(t=>t>0).sort((a,b)=>a-b);
 if(!times.length)return (s.day||'日期未知')+' 采集，具体时间未知';
 const first=date(times[0],true),last=date(times.at(-1),true);
 return (first===last?first:first+' 至 '+last)+' 收录'
}
function seriesPanel({parent,story,sequence}){
 const more=story===parent;
 const items=more?sequence.map(s=>row('brief-open',s.key,s.title,sourceDay(s)+' · '+(s.origins===1?'同一出处的不同片段':s.origins+' 个出处'),'book')).join(''):row('brief-open',parent.key,'回看原稿',parent.title,'prev');
 const action=more&&isDesk?button('brief-more',parent.key,desk.busy?'编审中…':'查找补充资料','spark','text'):'';
 return `<section class="brief-series" data-series="${esc(story.key)}"><div><b>${more?'补充调查':'原调查'}</b>${action}</div>${items}${more&&!sequence.length?'<small>从已采集的公开摘录中追查原稿没说清的条件。</small>':''}<small role="status">${more?esc(desk.status):''}</small></section>`
}
ui['brief-more']=key=>{
 if(desk.busy)return toast(desk.status||'正在编审');
 if(db.permissions.research==='no'||db.permissions.semantic==='no')return toast('请先在设置里允许研究和语义整理');
 if(confirm('在已采集的公开材料里查找补充证据，最多用 6 次共享额度。没有新线索时不调用模型。通过核对后附在原稿下方，保留原稿。'))return live('brief-write',{id:'follow:'+key})
};
function entryIntro(n){
 const intro=mapIntro(n)||desk.profiles[n.id];
 const contents=intro?`<div class="entry-copy"><small>一线千寻导读 · ${esc(n.f?.state||'以原始材料为准')}</small><h3>${esc(intro.title)}</h3><p>${esc(intro.text)}</p></div>`:isDesk&&desk.id!==null&&db.permissions.semantic!=='no'&&db.permissions.research!=='no'?button('intro-write',n.id,desk.busy?'正在编写…':'请 AI 写一段导读','spark','text'):'';
 return '<section data-intro="'+esc(n.id)+'">'+contents+'</section>'
}
function mapIntro(n){
 if(!n.online||!n.f)return null;
 const m=db.minds.find(x=>x.id===n.online),copy=m?.solution?.copy?.[n.f.id];
 return copy&&nodeBy(m,n.f.id)&&!nodeBy(m,n.f.id)?.manual?{title:copy.headline,text:copy.answer}:null
}
function editorialTabs(){
 const selected=archive?'archive':issueTab==='report'&&articleView().current?'report':'today';
 return '<div class="seg edition-tabs">'+[['report','调查简报'],['today','今日摘录'],['archive','全部摘录']].filter(([k])=>k!=='report'||articleView().current).map(([k,t])=>button('edition-tab',k,t,'',selected===k?'picked':'')).join('')+'</div>'
}
ui['brief-directions']=()=>{closeDialog();prefSection='general';navigate('settings',true)};
function editButton(){
 return isDesk&&desk.id!==null?button('edition-tools','',desk.busy?'正在编审…':'编辑','edit','btn'):''
}
function reportGrid(){
 const {items,current}=articleView();
 const colors=['#285e4b','#353867','#a3462d','#153957','#594572'];
 const entries=current.stories.map((story,i)=>{
  const id=Object.keys(story.refs)[0],count=Object.keys(story.refs).length;
  return `<article class="digest-card investigation" style="--tint:${colors[artworkFor(story)]}">
   <button class="digest-main" ${act('brief-open',story.key)}>${pressNumber(i)}
   <div class="digest-copy"><span>${esc(story.angle||story.domain)}　·　${esc(story.angle?story.domain:'调查 '+String(i+1).padStart(2,'0'))}</span><h2>${esc(storyScope(story))}</h2><p>${esc(story.text)}</p></div></button>
   <div class="digest-meta"><button class="digest-proof" ${act('brief-proof',story.key)}>看依据 · ${count} 条材料</button>　${esc(story.evidenceNote||(story.origins===1?'尚待独立核实':story.origins+' 个出处'))}</div>
   <footer>${button('brief-open',story.key,'阅读全文','book','')+(reportsFor(story).length?button('brief-open',reportsFor(story)[0].key,'补充调查','next',''):'')+ib('locate-term',byId[id].name,'locate','地图定位')+toggleSave(id)}</footer></article>`
 }).join('');
 const info='第 '+(items.length-items.indexOf(current))+' 版　·　'+date(current.at,true)+' 成稿';
 return `<div class="digest-intro"><div><h1>调查简报</h1><span>${esc(info)}</span></div><div class="digest-tools">${button('brief-open',current.stories[0].key,'读本期','book','btn primary')}${items.length>1?button('brief-archive','','往期简报','history','btn'):''}${editButton()}${button('feed-pref','','阅读偏好','settings','text')}</div></div>
 <div class="issue-feedback" role="status">${esc(desk.status)}${current.day!==dateKey()?'　当前展示往期简报。':''}</div><section class="digest-grid report-grid reports-${current.stories.length}">${entries}</section>`
}
ui['edition-tab']=tab=>{issueTab=tab;archive=tab==='archive';render()};
ui['brief-archive']=editionHistory;
ui['brief-pick']=id=>{closeDialog();viewIssue=id;archive=false;issueTab='report';render()};
function proofSource(n,mark){
 const norm=s=>String(s||'').replace(/\s+/g,' ').trim();
 if(!n.online)return norm(n.body).includes(norm(mark.quote))?{source:'bilibili',kind:n.kind,title:videos[n.bv]?.title,url:n.url,second:n.time}:null;
 const list=[n.f?.support,n.f?.against].flatMap(group=>(group||[]).slice(0,2).filter(x=>x.quote));
 const matches=q=>norm(q.quote).includes(norm(mark.quote))||norm(q.text||'').includes(norm(mark.quote));
 if(Number.isInteger(mark.index)&&list[mark.index]&&matches(list[mark.index]))return list[mark.index];
 const matched=list.filter(matches);
 if(matched.length===1)return matched[0];
 return null
}
function briefSourceUrl(raw){
 try{
  const u=new URL(raw);
  if(u.protocol!=='https:'||u.username||u.password||!/(^|\.)(bilibili\.com|b23\.tv|zhihu\.com|baidu\.com|github\.com|youtube\.com|youtu\.be|reddit\.com|news\.ycombinator\.com|stackoverflow\.com|linux\.do|discuss\.python\.org|users\.rust-lang\.org|forum\.arduino\.cc|discourse\.julialang\.org|v2ex\.com|t\.me|forums\.opensuse\.org|100ask\.net|flarum\.org)$/i.test(u.hostname))return '';
  for(const k of [...u.searchParams.keys()])if(!['p','t','v','pid','cid','comment','reply','rpid','id','lc'].includes(k.toLowerCase()))u.searchParams.delete(k);
  if(u.hash&&!/^#(?:reply|r|comment|post|issuecomment)[_-]?\d+$/i.test(u.hash))u.hash='';
  return u.href
 }catch{return ''}
}
function briefQuotes(story,p,position,k){
 const marks=story.citations?.[position]||desk.citations?.[story.key]?.[position];
 return marks?.[k]||(p.anchors?.[k]?[{quote:p.anchors[k]}]:[])
}
function labelSource(q){
 return q?[platforms[q.source]||q.source,kindName[q.kind]||q.kind,q.second!=null?mm(q.second):''].filter(Boolean).join(' · '):'原存摘录 · 出处待核对'
}
function articleMarkdown(story){
 const plain=s=>String(s||'').replace(/\s+/g,' ').replace(/[\\`*_[\]<>!#|]/g,c=>'\\'+c);
 const lines=['# '+plain(storyScope(story)),sourceDay(story)+'　·　'+plain(story.domain),'**'+plain(story.text)+'**'];
 const notes=[];
 for(const [position,p] of story.paragraphs.entries()){
  let refs='';
  for(const k of p.refs){
   const n=byId[k],arr=briefQuotes(story,p,position,k);
   for(const mark of arr.length?arr:[{quote:n.claim,original:true}]){
    const q=proofSource(n,mark),url=webUrl(q?.url,q?.source),meta=story.sources?.[k];
    const index=notes.length+1;
    const name=plain(q?.title||n.name),link=url?'['+name+'](<'+url+'>)':name;
    notes.push('[^'+index+']: '+(meta?meta.role+' · '+date(n.at,true)+' 收录 · ':'')+plain(labelSource(q))+' · '+link+'  \n    '+(mark.original?'材料摘要　':'原话　')+plain(mark.quote));
    refs+='[^'+index+']'
   }
  }
  lines.push(plain(p.text)+refs)
 }
 return [...lines,'## 出处与原话','引文编号对应片段。多个片段可能来自同一出处。',...notes].join('\n\n')+'\n'
}
ui['brief-export']=key=>{
 const item=articleByKey(key)?.story;if(!item)return toast('当前资料已变化，请重新打开简报');
 const name=item.title.replace(/[\\/:*?"<>|\x00-\x1f]/g,'').slice(0,42);
 download('一线千寻-'+item.day+'-'+name+'.md',articleMarkdown(item))
};
function proofFigures(k,number,origin,marks){
 const n=byId[k],groups=new Map();
 for(const mark of marks){
  const item=proofSource(n,mark);
  const group=item?JSON.stringify([item.source,item.kind,item.key,item.title,item.url,item.second]):'unknown';
  if(!groups.has(group))groups.set(group,{item,quotes:[]});
  groups.get(group).quotes.push(mark.quote)
 }
 return [...groups.values()].map(({item:q,quotes})=>{
  const kind=labelSource(q);
  const label=origin(k)+kind;
  const url=webUrl(q?.url,q?.source),go=url?goLink(url,'原始出处'):'';
  const fid='proof-'+uid();
   return `<figure id="${fid}" data-ref="${number}" tabindex="-1"><small>${number}　${esc(label)} · ${date(n.at,true)} 收录</small><blockquote>${quotes.map(esc).join('<br>…<br>')}</blockquote><figcaption>${button('brief-cite',k,short(n.name,32),'book','text')}${go}${button('proof-note',fid,'留下判断','edit','text')}</figcaption></figure>`
 }).join('')
}
ui['proof-jump']=token=>{
 const [pos,num]=token.split('.').map(Number);
 const block=$('#dialog .paragraph-proof[data-pos="'+pos+'"]');
 if(!block)return;
 block.open=true;
 const first=block.querySelector('figure[data-ref="'+num+'"]');
 if(!first)return;
 for(const box of $$('#dialog .paragraph-proof figure'))box.classList.toggle('quoted',box.parentElement===block&&box.dataset.ref===String(num));
 first.focus({preventScroll:true});first.scrollIntoView({block:'center'})
};
ui['brief-open']=key=>readBrief(key,false);
ui['brief-proof']=key=>{
 const story=articleByKey(key)?.story;
 if(!story)return toast('这篇文章的材料已更新');
 readBrief(key,false);
 const first=$('#dialog .paragraph-proof figure');
 if(first)return ui['proof-jump'](first.closest('details').dataset.pos+'.'+first.dataset.ref);
 const id=Object.keys(story.refs).find(k=>byId[k]);
 if(id)ui['brief-cite'](id);else toast('这篇文章暂时没有可读取的依据')
};
ui['proof-note']=fid=>{
 const figure=document.getElementById(fid);
 const id=figure?.querySelector('[data-a="brief-cite"]')?.dataset.id;
 if(!id||!byId[id])return toast('请重新打开对应的材料');
 const quote=figure.querySelector('blockquote').innerText.trim();
 noteForm(id,'','个人判断',quote);
 $('#note-editor [name="text"]')?.focus({preventScroll:true})
};
ui['related-article']=key=>readBrief(key,true);
function readBrief(key,back){
 const found=articleByKey(key);if(!found)return toast('这篇文章的材料已更新');
 const {issue,parent,story}=found;
 const origin=k=>story.sources?.[k]?story.sources[k].role+' · ':'';
 const keys=Object.keys(story.refs);
 const body=story.paragraphs.map((p,position)=>{
  const linked=story.audited&&p.anchors;
  const text='<p>'+esc(p.text)+p.refs.map(k=>{
   const num=keys.indexOf(k)+1;
   return button(linked?'proof-jump':'brief-cite',linked?position+'.'+num:k,String(num),'','brief-ref')
  }).join('')+'</p>';
  if(!linked)return text+amountHints(p.text,p.refs.flatMap(k=>byId[k]?.f?.support||[]));
  const evidence=p.refs.filter(k=>p.anchors[k]).map(k=>[k,briefQuotes(story,p,position,k)]);
  const quotes=evidence.map(([k,group])=>proofFigures(k,keys.indexOf(k)+1,origin,group)).join('');
  const count=evidence.reduce((n,[,group])=>n+group.length,0);
  return text+amountHints(p.text,evidence.flatMap(([k,group])=>group.map(mark=>proofSource(byId[k],mark)).filter(Boolean)))+(quotes?'<details class="paragraph-proof" data-pos="'+position+'"><summary aria-label="第 '+(position+1)+' 段对照原话">对照原话 · '+count+' 处</summary>'+quotes+'</details>':'')
 }).join('');
 const links=keys.map((k,i)=>row('brief-cite',k,(i+1)+'　'+byId[k].name,origin(k)+byId[k].kind+' · '+short(byId[k].f?.statement||byId[k].claim,85),'book')).join('');
 const i=issue.stories.indexOf(parent);
 const pager=`<div class="brief-controls">${i?button('brief-open',issue.stories[i-1].key,'上一篇','prev','text'):'<span></span>'}<small>${i+1} / ${issue.stories.length}</small>${issue.stories[i+1]?button('brief-open',issue.stories[i+1].key,'下一篇','next','text'):'<span></span>'}</div>`;
 const follow=`<div class="buttons brief-follow">${button('brief-ask',key,'带着材料追问','spark','btn primary')+button('brief-task',key,'加入研究台','research','btn')+button('brief-study',key,'用这个问题建图','branch','btn')+button('brief-export',key,'导出含引文的文章','download','text')}</div>`;
 showBox(parent===story?'每日简报':'简报补充',`<article class="brief-body bulletin">${issueHeadline(story,issue,i,parent!==story)}<small class="story-credit"><span>${esc(sourceDay(story))}</span><span>${esc(story.domain)}</span><span>${story.audited?'已核对引文，事实仍需核实':'AI 撰写与审校'}</span>${story.evidenceNote?'<span>'+esc(story.evidenceNote)+'</span>':''}<span>${story.origins===1?'单一出处':story.origins+' 个出处'}</span></small><p class="lead">${esc(story.text)}</p>${supplementNotice(found)}${appliedSteps(found)}${body}${seriesPanel(found)}${linksToStudies(story)}${follow}${pager}<h3>查看调查材料</h3><small>${story.origins===1?'以下摘录来自同一出处。':'编号对应下方材料。不同出处可能转述同一消息。'}逐段核对只确认引文相符。涉及限时活动、价格或资格的说法，以提供方当前规则为准。</small>${links}</article>`,true,back)
 resumeReading('brief:'+key);
};
ui['brief-ask']=key=>{
 const item=articleByKey(key)?.story;if(!item)return;
 const ids=Object.keys(item.refs).filter(id=>byId[id]);if(!ids.length)return toast('这篇简报的材料已变化');
 chatWindow('关于《'+item.title+'》，哪些判断有原文支持，哪些还需要核实？',ids[0],'brief-'+key,item)
};
ui['brief-study']=key=>{
 const item=articleByKey(key)?.story;if(!item)return;
 studySeed={brief:key,refs:articleRefs(key).map(n=>n.id)};draftMind=(item.title+' 请核查这篇简报提到的说法和适用条件。'+item.text).slice(0,160);navigate('mind');$('#mind-start input')?.focus()
};
ui['brief-cite']=k=>{if(byId[k])evidenceBox(k,false,true)};
async function requestWriting(op,id){
 if(desk.busy)return toast(desk.status||'正在编审');
 if(db.permissions.research==='no'||db.permissions.semantic==='no')return toast('请先在设置里允许研究和语义整理');
 const report=op==='brief-write';
 if(report&&id!=='unpublished'&&id!=='all'&&desk.issues.length){
  showBox('编写简报','<p>结合长期方向和近期研究，从最近一天的公开摘录中选出一至三个值得读的问题。与往期重复、缺少依据或难以读懂的稿件会被退回。没有合适内容时保留原稿。每期最多用 16 次共享额度。</p>'+row('brief-source','unpublished','从往期未用的来源选题','排除往期用过的来源，没有新来源时不调用模型。','spark')+row('brief-source','all','从当天全部材料重新选题','重新检查全部可见摘录，优先挑出能补充旧判断的新事实。','history'));
  return
 }
 if(!report||!id){if(!confirm(report?'结合长期方向和近期课题，从最近一天的公开摘录中选题。逐段核实后复审成稿，最多使用 16 次共享额度。保留往期简报。':'只发送这条公开材料给撰稿和审稿角色，使用 2 次共享额度。'))return}
 const result=await live(op,{id});
 if(result?.editorial){if(report){issueTab='report';viewIssue='';archive=false}toast(result.editorial.status||'已开始编审')}
}
ui['brief-source']=id=>{closeDialog();requestWriting('brief-write',id)};
ui['brief-write']=()=>requestWriting('brief-write','');
ui['intro-write']=id=>requestWriting('intro-write',id);
function dailyPage(){
 ensureIssue();
 const all=cards(),today=all.filter(n=>isToday(n.at));
 const list=archive?archiveMatches(all):homeList(editionMatches(all,today));
 const summary=dailySummary(all,today);
 const mast=urgentInsert()+pressMast()+summary+`<div class="edition-label issue"><b class="press-index">本期目录　／　INDEX</b>${editionUpdates()}${editorialTabs()}</div>`+(archive?'':readingLaunch(all,articleView().current));
 if(!archive&&issueTab==='report'&&articleView().current)return mast+reportGrid();
 if(archive)return mast+`<section class="digest-archive"><div class="hrow"><h2>全部摘录 · ${list.length}</h2>${button('feed-pref','','阅读偏好','settings','text')}</div>${archiveControls(all)}${list.map((e,i)=>`<article class="brief"><div class="rank">${String(i+1).padStart(2,'0')}</div><div><button class="note-main" ${act('evidence',e.id)}><small>${date(e.at,true)} · ${esc(labelRecord(e))} · ${esc(e.f?.state||'待核实')}</small><h3>${esc(e.name)}</h3><p>${esc(short(e.f?.statement||e.claim,110))}</p></button><div class="buttons">${button('reader',e.id,'原文','book','text')+button('locate-term',e.name,'地图','locate','text')+(archiveScope==='hidden'?button('restore-entry',e.id,'恢复这条','','text'):button('skip',e.id,'隐藏','','text subtle'))}</div></div>${toggleSave(e.id)}</article>`).join('')||empty('暂无可显示的摘录')}</section>`;
 const pick=chooseDigest(list);
 const colors=['#285e4b','#353867','#a3462d','#153957','#594572'];
 const entries=pick.map((e,i)=>{
  const art=artworkFor(e);
  const area=displayPaths(e)[0]?.[0]||e.domain;
  const story=e.f?.statement||e.claim;
  const rawSpeech=!e.f&&/字幕|转写/.test(e.kind)&&/然后|这个|就是|那个|呢|啊|呃/.test(story);
  const title=rawSpeech&&e.question?e.question:e.name;
  const brief=rawSpeech&&e.question&&e.ask&&e.ask!==e.question?'进一步追问 · '+e.ask:story;
  const sentence=brief.match(/^.{22,68}?[。！？]/u)?.[0];
  return `<article class="digest-card" style="--tint:${colors[art]}">
   <button class="digest-main" ${act('evidence',e.id)}>${pressNumber(i)}
   <div class="digest-copy"><span>${esc(summaryKind(e))}<br>${esc(area)} · ${esc(labelRecord(e))} · ${date(e.at)}</span>
   <h2>${esc(title)}</h2><p>${esc(sentence||brief)}</p></div></button>
   <div class="digest-meta">${e.f?'研究归纳 · ':'自动整理 · '}${esc(e.f?.state||(db.reviews[e.id]?outcomes[db.reviews[e.id][0].state]:'单条材料，待核实'))}</div>
   <footer>${button('reader',e.id,'原文','book','')+ib('locate-term',e.name,'locate','在地图中查看')+ib('entry-feedback',e.id,'minus','调整这条推荐')+toggleSave(e.id)}</footer></article>`
 });
 const choices=uniq([...db.liked,...fieldNames()]).slice(0,4);
 const poll=`<article class="digest-poll"><section><div>${I('dawn',23)}</div><h2>下一期，想多读点什么？</h2><p>多选感兴趣的领域，优先读到相关发现。</p>${choices.map(d=>button('digest-like',d,d,db.liked.includes(d)?'ok':'','poll-choice'+(db.liked.includes(d)?' active':''))).join('')}${button('feed-pref','','全部阅读偏好','arrow','poll-more')}</section></article>`;
 if(!entries.length&&!evidence.length&&!runs.size&&editionMode==='daily')entries.push(`<article class="digest-card blank"><div class="digest-copy"><h2>接上显示器，电脑为什么没声音了？</h2><p>虚构示例 · 从一条评论出发，核对原话和实验结果。示例不会联网或写入资料库。</p></div><footer>${button('demo-sky','path','沿线索查看','arrow','')+button('desk-enter','cases','提出自己的问题','research','')}</footer></article>`);
 if(!entries.length)entries.push(`<article class="digest-card blank" style="--tint:#153957"><div class="digest-copy"><h2>${editionMode==='daily'?'今天暂无新发现':'暂无匹配的摘录'}</h2><p>可以换个方向，或从资料库继续阅读。</p></div><footer>${button('archive',1,'回看往期摘录','arrow','')}</footer></article>`);
 entries.push(poll);
 return mast+`<div class="digest-intro"><div><h1>${editionMode==='daily'?'今日摘录':'从资料库重读'}</h1><span>${pick.length?'从 '+list.length+' 条中选出 '+pick.length+' 条摘录与研究归纳':'等待新资料'}</span></div>${dayButtons()}</div>${dailyDirections()}${previousHost?'<div class="issue-feedback">后台仍是旧版。请从系统托盘退出一线千寻后台，再打开一线千寻以载入已恢复的研究。</div>':''}<div class="issue-feedback" role="status" aria-live="polite">${esc(issue.feedback||desk.status)}</div><section class="digest-grid">${entries.join('')}</section><div class="digest-all">${button('archive',1,'查看全部摘录','arrow','btn')}</div>`
}
ui['digest-like']=id=>{issue=newIssue();db.liked=db.liked.includes(id)?db.liked.filter(t=>t!==id):db.liked.concat(id);save();
 for(const b of document.querySelectorAll('.poll-choice')){const on=db.liked.includes(b.dataset.id);b.classList.toggle('active',on);b.setAttribute('aria-pressed',String(on));b.innerHTML=(on?I('ok',16):'')+esc(b.dataset.id)}
 toast(db.liked.includes(id)?'已优先推荐该领域':'已取消优先推荐')
};
ui.archive=id=>{archive=!!+id;issueTab=archive?'archive':'today';render()};
ui['topic-root']=()=>chooseCollection();
ui.mode=id=>+id===3?showBox('待探索',gaps().map(n=>row('new',n.id,n.ask,n.name)).join('')||'<p>没有待查问题</p>'):openSpace('area');

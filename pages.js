function noteSnippet(n,lib=false){
 return `<div class="sourcecard file-cover"><small class="case-code">${fileNumber(n.name)}</small>${lib===true?caseTrail(n):''}<div class="line">${tag(n.kind)}${tag(n.engine,'quiet')}<small>${n.online?esc(n.f.state):n.time!=null?'P1 · '+mm(n.time):'B 站'}</small>${toggleSave(n.id)}</div>
 <button class="note-main" ${act('evidence',n.id)}><h3>${lib===true?highlightTerm(n.name,query):esc(n.name)}</h3><p>${esc(n.question||n.claim)}</p>${lib===true&&query?'<small>'+highlightTerm(hitLocation(n,query),query)+'</small>':''}<small>${date(n.at,true)} 收录</small></button>
 <div class="line muted">${I('video',15)}<span>${esc(videos[n.bv].author)}</span>${goLink(n.url,n.online?'原始出处':'原片')}</div></div>`
}

function evidenceBox(id,tour=false,back=false){
 const n=byId[id];if(!n)return;if(n.online)return liveEvidence(n,back);markRead(n);headers();const v=videos[n.bv],other=details(n.name).filter(x=>x.id!==id);
 const a=n.body.indexOf(n.claim);let quote=esc(n.body.slice(0,a))+'<mark>'+esc(n.claim)+'</mark>'+esc(n.body.slice(a+n.claim.length));
 let k=cards().findIndex(n=>n.id===id);
 showBox(tour?'发现导览　'+(k+1)+' / '+cards().length:'概念档案',`${caseHead(n)}<div class="line">${tag(n.domain)}${tag(n.engine+' · '+(n.topic||'原句'),'quiet')}${toggleSave(n.id)}</div>
 ${pathLinks(n)}${entryIntro(n)}${n.question?`<h3>${esc(n.question)}</h3>`:''}
 <blockquote>${quote}<small>${esc(n.kind)}　${n.time!=null?'P1 · '+mm(n.time):''}　/　${esc(v.author)}　/　${date(v.at,true)}</small></blockquote>
 <div class="buttons">${button('reader',id,'对照视频与原文','video','btn primary')}${goLink(n.url,v.title)}</div>
 <p class="caption">${n.kind==='评论'?'这里记录的是评论者的观点，尚未独立核实。':'高亮部分逐字来自资料库。字幕和语音转写可能听错，关键内容请回听。'}</p>
 ${n.ask?`<div class="hint"><b>${I('spark',15)} AI 追问</b>${esc(n.ask)}</div>`:''}
 ${other.length?`<h3>其他记录</h3>${other.map(e=>row('evidence',e.id,e.engine+' · '+e.kind,e.claim)).join('')}`:''}
 <h3>同片提及</h3><div class="chips">${[...new Set(v.notes.map(z=>z.name))].filter(x=>x!==n.name).map(chip).join('')||'<small>未发现同片的其他术语</small>'}</div>
 ${readingExtensions(n)}${refActions(n)}${noteList(id)}<div class="buttons">${button('locate-term',n.name,'地图定位','locate')}${button('add-note',id,'记笔记','edit')}${button('new',id,'创建研究','add')}${button('attach',id,'关联已有课题','link')}</div>
 ${tour?`<div class="tourfoot">${k>0?button('tour',cards()[k-1].id,'上一条','prev'):''}${k===cards().length-1?button('finish','','结束导览','ok','btn primary'):button('tour',cards()[k+1].id,'下一条','arrow','btn primary')}</div>`:''}`,true,back&&!tour)
}
function videoBox(bv){
 const v=videos[bv];if(!v)return;
 showBox('视频资料',`<h2>${esc(v.title)}</h2><p>${esc(v.author)}　·　${date(v.at,true)} 收录　·　${esc(v.lane)}</p>
 <div class="line">${tag('P1 / '+v.parts)}${tag(mm(v.duration||0))}${button('reader',bv,'逐字稿与评论','video','btn primary')}${goLink('https://www.bilibili.com/video/'+v.bv+'/','打开 B 站')}</div>
 <div class="hint">平台字幕 ${v.sub} 条　　本机转写 ${v.asr} 条　　评论 ${v.comments} 条<br>${!v.sub&&!v.asr?'缺少视频正文，评论或简介不可视为正文。':v.asr===1?'仅识别到少量语音。':'模型读取抽样片段，未分析画面。'}</div>
 <h3>知识摘录 · ${v.notes.length}</h3>${evidence.filter(e=>e.bv===bv).map(e=>row('evidence',e.id,e.name+'　·　'+e.kind+' · '+e.engine,e.claim)).join('')||'<p>暂时没有可以回看的知识摘录。</p>'}`,true,true)
}
function libraryPage(){
 return atlasIndex()+`
 <div class="case-toolbar">${libraryTotals()}<div class="buttons">${button('review-list','','核对记录','list','text')+button('compare-model','','模型对照','layers','text')}</div></div><div class="tools library-filters">${libraryTools()}<label class="find">${I('search')}<input type="search" id="q" placeholder="搜档案号、标题、概念或引文" value="${esc(query)}"></label>
 <select id="feed" aria-label="资料来源">${[['all','所有材料'],['sub','平台字幕'],['asr','本机转写'],['com','含评论摘录'],['none','缺少正文']].map(([v,n])=>option(v,n,db.feed)).join('')}</select>
 <select id="model" aria-label="提取模型">${['全部','Flash','Qwen','研究模型','原文'].map(m=>option(m,m==='全部'?'全部模型':m,db.model)).join('')}</select>
 <select id="domain" aria-label="领域">${option('','全部领域',domain)+fieldNames().map(d=>option(d,d,domain)).join('')}</select></div>
 <div id="lib-results">${libraryRows()}</div>`
}
function option(v,t,selected){return `<option value="${esc(v)}" ${String(v)===String(selected)?'selected':''}>${esc(t)}</option>`}
// Match across the entire collection, but build DOM for a few screens at a time.
let libraryBatch,libraryObserver;
function moreLibrary(){
 const el=$('#lib-next'),list=$('#lib-cards'),batch=libraryBatch;
 if(!el||!list||!batch)return;
 const end=Math.min(batch.rows.length,batch.pos+32);
 list.insertAdjacentHTML('beforeend',batch.rows.slice(batch.pos,end).map(fn=>fn()).join(''));
 batch.pos=end;
 if(end>=batch.rows.length){libraryObserver?.disconnect();el.remove()}
 else el.textContent='继续加载 · 还有 '+(batch.rows.length-end)+' 项'
}
ui['lib-more']=moreLibrary;
function libraryRows(){
 libraryObserver?.disconnect();
 let rows=[];
 for(const n of evidence.filter(e=>e.online)){
  if(librarySource&&librarySource!==platformOf(n)||libraryType&&libraryType!==materialOf(n)||!inField(n,domain)||db.model!=='全部'&&db.model!==n.engine)continue;
  if(!({all:true,com:n.kind.includes('评论'),sub:n.kind.includes('字幕'),asr:n.kind.includes('转写')})[db.feed])continue;
  if(!query||match([fileNumber(n.name),n.name,n.claim,n.question,n.kind,videos[n.bv]?.title,videos[n.bv]?.author,n.f.state,n.domain,...displayPaths(n).flat()].join(' '),query))rows.push(()=>noteSnippet(n,true))
 }
 const researchCount=rows.length;
 for(let v of records){
  if(librarySource&&librarySource!=='bilibili')continue;
  if(!({all:true,sub:v.sub,asr:v.asr,com:v.notes.some(x=>x.kind==='评论'),none:!v.sub&&!v.asr})[db.feed])continue;
  let ns=v.notes.filter(n=>(!libraryType||materialOf(n)===libraryType)&&inField(n,domain)&&(db.model==='全部'||n.engine===db.model));
  if((domain||libraryType||db.model!=='全部')&&!ns.length)continue;
  if(query&&!match([v.bv,v.title,v.author,...ns.flatMap(n=>[fileNumber(n.name),n.name,n.claim,n.question,n.ask,...displayPaths(n).flat()])].join(' '),query))continue;
  rows.push(()=>`<article class="librow"><div class="libmeta"><span>${I('video',16)} B 站 · ${esc(v.author)}</span><span>${date(v.at)}　/　${esc(v.lane)}</span></div><button ${act('video',v.bv)}><h3>${highlightTerm(v.title,query)} ${I('next',16)}</h3>${query?'<small>'+highlightTerm(match(v.title,query)?'标题命中':match(v.author,query)?'作者命中 · '+v.author:hitLocation(ns.map(x=>byId[stable(v,x)]).find(x=>x&&match([x.name,x.claim,x.question,x.ask].join(' '),query))||{bv:v.bv,domain:''},query),query)+'</small>':''}</button>
  <div class="meta">${v.sub?'平台字幕 '+v.sub+' 条':v.asr?'本机转写 '+v.asr+' 条':'只有评论或简介可用，缺少正文'}　·　评论 ${v.comments} 条　·　${ns.length} 条摘录</div>
  <div class="chips">${ns.map(n=>button('evidence',stable(v,n),n.name+' · '+n.kind+' · '+n.engine,'folder','chip')).join('')}</div></article>`)
 }
 const filter=JSON.stringify([query,librarySource,libraryType,domain,db.model,db.feed]);
 const pos=Math.min(rows.length,libraryBatch?.filter===filter?Math.max(32,libraryBatch.pos):32);
 const batch=libraryBatch={rows,pos,filter};
 if(pos<rows.length&&window.IntersectionObserver)queueMicrotask(()=>{
  const el=$('#lib-next');
  if(!el||batch!==libraryBatch)return;
  libraryObserver=new IntersectionObserver(entries=>{
   if(batch===libraryBatch&&el.isConnected&&entries.some(e=>e.isIntersecting))moreLibrary()
  },{root:screen,rootMargin:'700px'});
  libraryObserver.observe(el)
 });
 return rows.length?`<div class="hrow"><small>研究记录 ${researchCount} 条　·　视频 ${rows.length-researchCount} 条</small>${button('clear-filter','','清空筛选','','text')}</div><div class="grid two" id="lib-cards">${rows.slice(0,pos).map(fn=>fn()).join('')}</div>${pos<rows.length?'<button class="btn" id="lib-next" data-a="lib-more">继续加载 · 还有 '+(rows.length-pos)+' 项</button>':''}`:empty(librarySource||libraryType||db.feed!=='all'||db.model!=='全部'||domain?'当前筛选范围无匹配，请清空筛选后重试':'本机资料库无匹配',button('clear-filter','','清空筛选','close'))
}
function topicsPage(){
 return head('我的主题','把不同领域的资料、课题和路线放在同一个目标下。',button('topic-root','','建立主题','add','btn primary'))+
 (db.topics.length?`<section class="panel pad">${db.topics.map(t=>row('custom',t.id,t.name,t.detail||t.domain)).join('')}</section>`:empty('从最近研究预选，需要时取消或增减，不会移动原研究。',button('topic-recent','','从最近研究建立主题','history')))
}
function studyPage(){
 if(activeTask)return taskPage();
 return studyNotes()
}
function studyNotes(){
 const list=db.tasks.filter(t=>researchTab==='全部'||opts[t.status]===researchTab).sort((a,b)=>b.at-a.at);
 return `<div class="hrow"><h2>手动研究笔记</h2><div class="buttons">${button('cost','','比较单位成本','coins')+button('new','','新建手动课题','add')}</div></div><div class="buttons filters">${['全部',...opts].map(m=>button('filter',m,m,'','btn '+(m===researchTab?'chosen':''))).join('')}
 </div>
 <div class="grid two">${list.map(t=>`<button class="task panel" ${act('task',t.id)}><div class="line"><span>${esc(byId[t.refs[0]]?.domain||'研究课题')}</span>${tag(opts[t.status],t.status===3?'':'quiet')}</div>
 <h2>${esc(t.title)}</h2><p>${esc(t.desc||'暂无补充说明')}</p><div class="hrow"><small>${t.seed?'建议课题':date(t.at,true)}　·　${t.refs.length} 条证据　·　${db.notes.filter(n=>n.parent==='task:'+t.id).length} 条记录</small>${I('arrow')}</div></button>`).join('')}</div>${list.length?'':empty('此筛选下没有手动研究笔记。自动探索的任务在后台单独管理。',button('control-open','','查看后台任务','list'))}
 <div class="hrow"><h2>证据核对</h2>${button('review-list','','查看全部核对记录','list','text')}</div><div class="panel pad">${reviewRows(true)}</div>
 <div class="hrow"><h2>从未解的问题开始</h2>${button('mode',3,'全部待探索','go','text')}</div><div class="panel pad">${gaps().sort((a,b)=>score(b)-score(a)).slice(0,4).map(n=>row('new',n.id,n.ask,n.domain+' · '+n.name,'add')).join('')||'<p>没有待处理的线索</p>'}</div>`
}
function suggestions(t){
 const refs=t.refs.map(id=>byId[id]).filter(Boolean),same=uniq(refs.flatMap(relatedRefs)).filter(n=>!t.refs.includes(n.id));
 if(same.length&&refs.length<3)return same.sort((a,b)=>Number(b.time!=null)-Number(a.time!=null)).slice(0,4);
 let keys=[t.title,...pendingCriteria(t).filter(c=>!c.covered).map(c=>c.c)].join(' ').toLowerCase().match(/[a-z0-9]+|[\u4e00-\u9fff]+/g)||[];
 keys=keys.flatMap(k=>{if(!/[\u4e00-\u9fff]/.test(k))return [k];return Array.from({length:k.length-1},(_,i)=>k.slice(i,i+2))});
 return evidence.filter(e=>!t.refs.includes(e.id)&&(refs.length<3||refs.every(x=>sourceID(x)!==sourceID(e)))).map(e=>[e,keys.filter(k=>match([e.name,e.question,e.claim,e.ask].join(' '),k)).length]).filter(p=>p[1]>=(refs.length>=3?2:1)).sort((a,b)=>b[1]-a[1]).slice(0,4).map(p=>p[0])
}
function taskPage(){
 const t=db.tasks.find(x=>x.id===activeTask);if(!t){activeTask='';return studyPage()}
 const refs=t.refs.map(id=>byId[id]).filter(Boolean),suggest=suggestions(t);
 return `<div class="hrow">${button('study-back','','所有研究','prev','text')}${button('study-talk',t.id,'带着出处对话','spark')+button('mind-task',t.id,db.minds.some(m=>m.taskId===t.id)?'返回关联导图':'在导图中拆解','branch')+button('edit-task',t.id,'编辑课题','edit')}</div>
 <section class="panel pad"><div class="line"><span>${esc(byId[t.refs[0]]?.domain||'研究课题')}</span>${tag(t.seed?'建议课题':'本地研究','quiet')}</div>
 <h1>${esc(t.title)}</h1><p>${esc(t.desc)}</p>
 <div class="buttons filters">${opts.map((s,i)=>button('status',i,s,i===t.status?'ok':'','btn '+(i===t.status?'chosen':''))).join('')}</div>
 ${taskSummary(t,refs)}
 <div class="buttons">${button('add-note','task:'+t.id,'记录实践结果','edit','btn primary')}${button('find-ref',t.id,'添加证据','link')}${button('task-export',t.id,'导出报告','download')}${button('cost','','比较单位成本','coins')}</div></section>
 <div class="hrow"><h2>已关联的依据 · ${refs.length} 个片段 · ${new Set(refs.map(sourceID)).size} 个出处</h2></div>
 ${refs.length?`<div class="grid two">${refs.map(n=>`<div>${noteSnippet(n)}${refAssignment(t,n)}${button('remove-ref',n.id,'解除关联','','text subtle')}</div>`).join('')}</div>`:'<p>尚未关联资料。可从资料库选取原句，作为支持材料或反例。</p>'}
 <section class="panel pad">${noteList('task:'+t.id,true)}</section>
 ${suggest.length&&!(refs.length>=3&&new Set(refs.map(sourceID)).size===1&&suggest.every(x=>sourceID(x)===sourceID(refs[0])))?`<h2>可能相关的资料</h2><p class="caption">优先列出同篇简报和同一来源的片段，再按题目匹配。</p><div class="panel pad">${suggest.map(n=>row('evidence',n.id,refTitle(n),recommendationReason(t,n)+' · '+n.claim)).join('')}</div>`:''}
 <div class="hrow">${button('delete-task',t.id,'移除课题','trash','text danger')}</div>`
}
function pathPage(){
 const individual=db.userTrails.map(t=>`<div class="history-item"><span>${date(t.at)}</span><div><b>${esc(t.name)}</b><p>来自 ${esc(trailLabel(t.parent)||'我的记录')}</p><small>${esc(t.detail)}</small></div>${ib('trail-new',t.id,'add','延伸此分支')}</div>`);
 return head('探索记录','从哪里出发，为什么拐弯，又在哪里和旧知识相遇。',button('example-toggle','',db.hideExample?'查看示例':'隐藏示例','list'))+
 `<section class="panel pad"><h2>我保存的探索</h2>${journeyList()||'<p>在手动研究课题里选择「保存探索路径」，把原话和转向理由留在一起。</p>'}</section><section class="panel pad" ${db.hideExample?'hidden':''}><div class="eyebrow">示例路径 · 不计入个人经历</div>${button('replay','','回放示例','play','text')}<h2>从 DSH 到 AI 编程助手</h2><p>这里记录发现顺序。产品间的具体技术关系有待独立核实。</p>
 ${trail.slice(0,6).map(([name,why,sub,i],k)=>`<div class="history-item"><span>0${k+1}</span><div><button class="item-link" ${act('trace',k)}>${name} ${I('go',14)}</button><p>${why}</p><small>${sub}</small></div>${ib('trail-new',k,'add','从这里添加线索')}</div>`).join('')}</section>
 <div class="hrow"><h2>我延伸的路径</h2>${button('trail-new',0,'加一条线索','add')}</div><section class="panel pad">${individual.join('')||'<p>点击任意路径右侧的加号，补上你自己的发现。</p>'}</section>
 <h2>最近操作</h2><section class="panel pad">${db.events.slice(0,24).map(x=>`<div class="history-item"><span>${date(x.at)}</span><div>${esc(x.label)}</div></div>`).join('')||'<p>暂时没有本地操作记录。</p>'}</section>`
}
function noteList(parent,full=false){
 let ns=db.notes.filter(n=>parent?n.parent===parent:noteApplies(n));
 return (ns.length||full?`<h3>${parent?.startsWith('task:')?'实践与反馈':'我的笔记'} · ${ns.length}</h3>`:'')+ns.map(n=>{
 let ref=byId[n.parent],t=db.tasks.find(t=>'task:'+t.id===n.parent);
 return `<div class="note-entry"><div class="line"><small>${date(n.at,true)} · ${esc(n.type||'随记')}</small>${ib('edit-note',n.id,'edit','编辑笔记')}${ib('del-note',n.id,'trash','删除笔记')}</div><p>${esc(n.text)}</p>${noteDetails(n)}${!parent&&(t||ref)?button(t?'task':'evidence',t?t.id:ref.id,t?t.title:ref.name,'link','text'):''}</div>`
 }).join('')+(!ns.length&&full?'<p>写下验证结果、反例或下次要留意的事。</p>':'')
}
function notesPage(){
 let ns=db.bookmarks.map(id=>byId[id]).filter(Boolean);
 return head('收藏与笔记','你的摘录、判断和实际试过的结果，分开保存。',button('add-note','','写一条笔记','edit','btn primary'))+
 `<div class="buttons filters">${button('bookmarks',0,'收藏 '+ns.length,'saved','btn '+(!filterNotes?'chosen':''))+button('bookmarks',1,'笔记 '+db.notes.length,'book','btn '+(filterNotes?'chosen':''))}</div>`+
 (filterNotes?`<section class="panel pad">${noteFilters()+noteList('',true)}</section>`:ns.length?`<div class="grid two">${ns.map(noteSnippet).join('')}</div>`:empty('点击概念档案上的书签，把值得回看的证据留在这里。',button('nav','library','打开资料库','book')))
}
function oldSettings(){
 return head('设置','管理地图、个人记录和资料入口。')+
 `<section class="panel pad"><h2>阅读与地图</h2>${[['theme','深色模式',db.theme==='dark'],['showTerrain','显示地图细节',db.showTerrain],['showLines','知识连线',db.showLines]].map(([a,s,t])=>`<div class="setting"><span>${s}</span><button role="switch" aria-checked="${t}" aria-label="${s}" ${act(a)}><i></i></button></div>`).join('')}</section>
 <section class="panel pad"><h2>资料与巡游</h2>${row('sources','','B 站资料快照',date(records[0].at,true)+' · 点击查看采集与分析范围')}
 ${row('compare-model','','本地 Qwen 与 Flash','浏览两组已经保存的模型输出')}
 <div class="setting"><div>原巡游后台<small>启动原软件后可在原窗口调整模型、定时和登录。这里不会触发新的采集。</small></div>${goLink('http://127.0.0.1:18739/','打开后台')}</div>
 <p class="caption">${isDesk?'到研究台查看并行探索、待探索和各来源的实际读取结果。授权群消息仅在本机匹配。':'离线版浏览已有资料。通过启动一线千寻打开跨平台研究。'}</p></section>
 <section class="panel pad"><h2>我的数据</h2><p>资料从本地巡游库读取或随快照保存，个人笔记和课题保存在当前浏览器。更换或移动文件前请导出备份。导入将替换当前个人记录。</p>
 <div class="buttons">${button('export','','导出个人数据','download')}${button('import','','导入备份','folder')}<input type="file" accept=".json" id="file" hidden></div>
 <p class="caption">快照只提取 B 站资料，未包含登录凭据或模型密钥。本页不会自动上传数据。</p></section>`
}

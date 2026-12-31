// Local reading, exact source attribution and passage navigation.
function highlightTerm(value,q){
 const raw=String(value||'');if(!q?.trim())return esc(raw);
 let flat='',positions=[];
 for(let i=0;i<raw.length;i++){const x=normalizedText(raw[i]);flat+=x;for(let j=0;j<x.length;j++)positions.push(i)}
 const selected=[];
 for(const term of q.trim().split(/\s+/).map(normalizedText).filter(Boolean)){
  let j=flat.indexOf(term);
  while(j>=0){selected.push([positions[j],positions[j+term.length-1]+1]);j=flat.indexOf(term,j+term.length)}
 }
 let at=0,result='';
 for(const [i,end] of selected.sort((x,y)=>x[0]-y[0]||y[1]-x[1])){
  if(i<at)continue;
  result+=esc(raw.slice(at,i))+'<mark>'+esc(raw.slice(i,end))+'</mark>';at=end
 }
 return result+esc(raw.slice(at))
}
function matchingPart(text,q,max=110){
 const s=String(text||'');
 const i=s.toLowerCase().indexOf(String(q).trim().split(/\s+/)[0].toLowerCase()),start=Math.max(0,i-34);
 return (start?'…':'')+short(s.slice(start),max)
}
function extractRows(body){
 const lines=String(body||'').split('\n').map(l=>l.trim()).filter(Boolean);
 const result=[];
 for(let i=0;i<lines.length;i++){
  if(!lines[i].includes('|')&&!lines[i].includes('\t'))continue;
  const split=l=>l.replace(/^\||\|$/g,'').split(/\||\t/).map(v=>v.trim());
  const heads=split(lines[i]);if(heads.length<2)continue;
  for(let j=i+1;j<lines.length;j++){
   const values=split(lines[j]);if(values.length!==heads.length)break;
   if(!values.every(v=>/^:?-+:?$/.test(v)))result.push(values.map((v,k)=>(heads[k]||'第'+(k+1)+'列')+'＝'+v).join('　'));
   i=j
  }
 }
 return result
}
function tableWarning(s){
 return /[a-z][A-Z][a-z]*\d+-hour|(?:cap|credits|额度)(?:weekly|monthly|\d{2,})|(?:\d+[$¥￥]){2,}|(?:weekly|monthly|hourly)\s+(?:cap|credits)/i.test(s)&&!extractRows(s).length?'表格列名或周期可能丢失，金额与套餐的对应关系请核对原表。':''
}
function publishedAt(v){
 if(!v)return '未知';
 if(/^\d+$/.test(String(v)))return date(v>1e12?v/1000:v,true);
 if(/^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}$/.test(v))return date(v,true);
 const d=Date.parse(v);
 return Number.isFinite(d)&&String(v).includes(':')?date(d/1000,true):'具体时间未知'
}
function quoteToken(a){
 return JSON.stringify([a.quote,a.title,a.author||(a.kind==='comment'?'评论者未署名':'作者未知'),a.second,a.url,kindName[a.kind]||a.kind,platforms[a.source]||a.source,a.at||a.published,a.acquired])
}
ui['citation']=value=>{
 const [quote,title,author,t,url,kind,platform,published,acquired]=JSON.parse(value);
 const fields=[['原话','「'+quote+'」'],['标题',title],['出处',[author,platform,kind].filter(Boolean).join(' · ')],['发布时间',published?'发布于 '+publishedAt(published):''],['取得时间',acquired?date(acquired,true):''],['时间点',t!=null?mm(t):''],['链接',url]].filter(a=>a[1]);
 showBox('复制可核对的引文','<form id="cite-form"><div class="buttons">'+fields.map(([k,v])=>'<label><input type="checkbox" name="part" value="'+esc(v)+'" checked> '+k+'</label>').join('')+'</div><textarea readonly rows="6" aria-label="引文预览"></textarea>'+button('copy-cite','','复制引文','link','btn primary')+'<small role="status"></small></form>',false,true);
 const f=$('#cite-form');f.onchange=()=>f.querySelector('textarea').value=new FormData(f).getAll('part').join('\n');f.onchange()
};
ui['copy-cite']=async()=>{
 const t=$('#cite-form textarea');if(!t.value)return;
 try{await navigator.clipboard.writeText(t.value);$('#cite-form small').textContent='已复制'}
 catch{t.select();$('#cite-form small').textContent='已选中引文，请按 Ctrl+C'}
};
function docMarkup(text,quote){
 const clean=String(text||'').replace(/\r/g,'').trim();
 function part(s){
  return s.split(/(https?:\/\/[^\s<>「」。，]+)/g).map(v=>/^https?:\/\//.test(v)?'<a class="doc-url" rel="noreferrer noopener" target="_blank" href="'+esc(v)+'">'+esc(v)+'</a>':esc(v)).join('')
 }
 const x=quote?clean.indexOf(quote):-1;
 const h=x<0?part(clean):part(clean.slice(0,x))+'<mark id="quote-target">'+esc(quote)+'</mark>'+part(clean.slice(x+quote.length));
 return '<div class="doc-body">'+h.replace(/\n[ \t]*(?:\n[ \t]*)+/g,'\n\n')+'</div>'
}
const docsLocal=new Map();
async function getLocalDoc(key){
 if(!docsLocal.has(key)){
  const doc=(await live('doc',{key}))?.doc;
  if(doc){if(docsLocal.size>=24)docsLocal.delete(docsLocal.keys().next().value);docsLocal.set(key,doc)}
 }
 return docsLocal.get(key)
}
function forumFloor(d){
 if(!d.postNumber)return '';
 const parent=d.replyTo?' · 回复第 '+esc(d.replyTo)+' 楼':'';
 return ' · 第 '+esc(d.postNumber)+' 楼'+parent
}
async function openContext(key,quote=''){
 const prior=dlg.querySelector('.inside'),d=await getLocalDoc(key);
 if(!d||prior!==dlg.querySelector('.inside'))return;
 const rows=extractRows(d.body);
 showBox(d.title||'原始材料','<section class="source-reading">'+'<small>'+esc([platforms[d.source]||d.source,kindName[d.kind]||d.kind,'发布于 '+publishedAt(d.published)].join(' · '))+forumFloor(d)+'</small><p>'+(d.replyKey?button('live-doc',d.replyKey,'查看被回复的原文','book','text'):'')+goLink(d.url,'打开原始出处')+'</p>'+(rows.length?'<details open class="paper"><summary>按表头阅读</summary>'+rows.map(r=>'<p>'+esc(r)+'</p>').join('')+'</details>':esc(tableWarning(d.body)))+docMarkup(d.body,quote)+'</section>',true,true);
 $('#quote-target')?.scrollIntoView({block:'center'})
}
ui['context-quote']=id=>openContext(...JSON.parse(id));
function relatedSentences(body,statement,quote){
 const s=String(body||'').split(/(?<=[。！？\n；])/).map(v=>v.trim()).filter(Boolean);
 const keys=t=>new Set((t.toLowerCase().match(/[a-z0-9]+(?:[.-][a-z0-9]+)*|[\u4e00-\u9fff]+/g)||[]).flatMap(v=>/^[a-z0-9]/.test(v)?[v]:Array.from({length:v.length-1},(_,i)=>v.slice(i,i+2))));
 const words=keys(statement),seen=keys(quote);
 const score=v=>[...keys(v)].filter(k=>words.has(k)&&!seen.has(k)).length;
 const initial=s.findIndex(v=>v.includes(quote)||quote.includes(v));
 if(initial>=0)for(const k of keys(s[initial]))seen.add(k);
 const extra=s.map((v,i)=>({v,i,n:score(v)})).filter(x=>x.n>=4&&x.i!==initial).sort((a,b)=>b.n-a.n)[0];
 return [initial>=0?initial:null,extra?.i].filter(i=>i!=null).map(i=>({line:s[i],before:s[i-1],after:s[i+1]}))
}
async function locateSources(n){
 const panel=$('#local-quotes');if(!panel)return;
 for(const ref of n.f.support.slice(0,6)){
  if(!panel.isConnected)return;if(!ref.key)continue;
  const doc=await getLocalDoc(ref.key);if(!doc||!panel.isConnected)continue;
  const nearby=relatedSentences(doc.body,n.f.statement,ref.quote);
  const label=[platforms[ref.source]||ref.source,kindName[ref.kind]||ref.kind,'发布 '+publishedAt(doc.published),'收录 '+date(n.at,true)].join(' · ');
  const rows=extractRows(doc.body);
  panel.insertAdjacentHTML('beforeend','<details class="paper" open><summary>'+esc(label)+'</summary>'+esc(tableWarning(doc.body))+
   (rows.length?rows.filter(x=>match(x,ref.quote.slice(0,8))).slice(0,3).map(x=>'<p>'+esc(x)+'</p>').join(''):'')+
   nearby.map((item,i)=>'<div class="context-lines"><small>'+esc(short(item.before,140))+'</small>'+item.line.split(/(?<=[，；])(?=[^，；]{8,})/).filter(Boolean).map((part,k)=>row('context-quote',JSON.stringify([ref.key,part]),(i?'同文相关句 · 待核对':'原文定位')+' '+(k+1),part,'locate')).join('')+'<small>'+esc(short(item.after,140))+'</small></div>').join('')+'</details>')
 }
}
function passageGroup(d){return ['transcript','asr'].includes(d[0])?'speech':d[0]}
function videoPassages(){
 const {docs,tab,idx,v,continuous}=readerState,q=$('#find-text').value.trim(),labels={speech:v.sub?'平台字幕':'本机转写',comment:'评论',video:'简介',all:'全部类型'};
 const matches=(d,key)=>passageGroup(d)===key&&(!q||match(d[1],q));
 const groups=['speech','comment','video'];
 const all=groups.flatMap(key=>docs.filter(d=>matches(d,key)));
 $$('[data-a="transcript"]').forEach(b=>{
  const k=b.dataset.id;
  b.textContent=labels[k]+' '+(k==='all'?all.length:docs.filter(d=>matches(d,k)).length);
  b.classList.toggle('chosen',k===tab);b.setAttribute('aria-pressed',String(tab===k))
 });
 const fragment=(d,i)=>{
  const [kind,body,t,reply]=d;
  const a={title:v.title,author:reply?'评论者':v.author,kind,source:'bilibili',quote:body,second:t,url:timecode(v,t,reply)};
  return '<section class="phrase"><button class="passage '+(idx===i?'playing':'')+'" '+act('seek',i)+'><small>'+esc(kindName[kind]||kind)+(t!=null?' '+mm(t):'')+'</small><span>'+highlightTerm(body,q)+'</span></button><div class="buttons">'+(t!=null?button('play-hit',i,'从 '+mm(t)+' 播放','play','text')+(q&&!continuous?button('read-around',i,'连续阅读','','text'):''):'')+button('citation',quoteToken(a),'复制引文','','text')+'</div></section>'
 };
 const output=[];
 for(const g of groups){
  if(continuous?g!=='speech':tab!=='all'&&tab!==g)continue;
  const records=docs.map((d,i)=>[d,i]).filter(([d])=>passageGroup(d)===g);
  const rows=records.map(([d,i],pos)=>{
   if(!continuous&&!matches(d,g))return '';
   const context=x=>records[x]?'<small class="near-line">'+esc(records[x][0][1])+'</small>':'';
   return q&&!continuous&&g==='speech'?context(pos-2)+context(pos-1)+fragment(d,i)+context(pos+1)+context(pos+2):fragment(d,i)
  }).filter(Boolean);
  if(rows.length)output.push('<h3>'+labels[g]+' · '+rows.length+'</h3>'+rows.join(''))
 }
 $('#read-mode').innerHTML=continuous?button('return-hits','','返回命中列表','prev','text'):'';
 $('#passages').innerHTML=output.join('')||'<p>'+(docs.some(d=>tab==='all'||passageGroup(d)===tab)?'当前类型无匹配，可试试全部类型。':'此类原文尚未生成或不可用。')+'</p>';
 if(!q||continuous){const el=$('#passages .playing');if(el)$('#passages').scrollTop=el.offsetTop-55}
}
ui['play-hit']=id=>setAt(+id,true);
ui['read-around']=id=>{readerState.hitY=$('#passages').scrollTop;readerState.continuous=true;setAt(+id,false);passages()};
ui['return-hits']=()=>{readerState.continuous=false;passages();$('#passages').scrollTop=readerState.hitY||0};


function provenance(n){
 const a=n.f?.support||[];
 const rows=a.map(r=>[platforms[r.source]||r.source,kindName[r.kind]||r.kind].join(' · '));
 const sources=new Set(a.map(r=>r.thread||r.url||r.key));
 return '<p class="byline">'+esc(uniq(rows).join(' / '))+'　'+sources.size+' 个出处 · '+date(n.at,true)+' 收录</p>'+
  (n.f?.raw?'<small>自动整理，尚未编审</small>':'')+(tableWarning(n.claim)?'<p class="hint">'+esc(tableWarning(n.claim))+'</p>':'')
}
function platformOf(n){return n.f?.support[0]?.source||'bilibili'}
function materialOf(n){return n.f?.support[0]?.kind||({评论:'comment',字幕:'transcript',平台字幕:'transcript',简介:'video',语音转写:'asr',本机转写:'asr'}[n.kind]||n.kind)}
function labelRecord(n){return [platforms[platformOf(n)]||(n.online?platformOf(n):'B 站'),kindName[materialOf(n)]||materialOf(n)].join(' · ')}
function sourceID(n){const r=n.f?.support?.[0];return r?[r.source,r.thread||r.url||r.key].join('/'):n.bv}
function hitLocation(n,q){
 if(!q)return '';
 if(!n?.id)return '资料字段命中';
 const v=videos[n.bv],entry=[['名称',n.name],['标题',v.title],['原话',n.claim],['作者',v.author],['路径',displayPaths(n).flat().join(' ')],['摘要',n.question]].find(([_,x])=>match(x,q));
 return !entry?'多字段匹配':entry[0]+'命中 · '+matchingPart(entry[1],q,74)
}
let hitPage=0,hitScope='';
function localResults(reset=true){
 const input=$('#search-field');if(!input)return;
 if(reset){hitPage=0;hitScope=''}
 const q=input.value.trim(),task=input.dataset.task,items=[];
 const groups=new Map(),indexRows=[];
 const semantic=!!(isDesk&&q&&decisionState&&serviceCaps?.vector);
 const modelHits=input.vectorKey===q?input.vectorHits:null;
 function add(group,a,id,title,info,fields=[],extra=0){
  const key=String(group)+'|'+String(id)+'|'+String(title).slice(0,50);
  if(semantic){
   const obj=byId[id],edges=obj?[obj.bv,obj.f?.route,...displayPaths(obj).flat().slice(-2)]:a==='route-info'?[String(id).split('|')[1]]:[];
   indexRows.push({id:key,name:String(title||'').slice(0,120),quote:fields.map(x=>x[1]).filter(Boolean).join(' ').slice(0,410),links:edges.filter(Boolean).map(String)});
  }
  const extraHit=modelHits?.get(key);
  const kind=[['标题',title],...fields].find(([,text])=>match(text,q));
  if(!extraHit&&!kind&&!match([title,...fields.map(x=>x[1])].join(' '),q))return;
  const rank=!q?0:(normalizedText(title)===normalizedText(q)?100:match(title,q)?50:kind?24:extraHit?extraHit.rank:17)+extra;
  const reason=kind?kind[0]+'命中':extraHit?.match||'多字段匹配';
  const body=kind&&kind[0]!=='标题'?matchingPart(kind[1],q):fields.find(x=>x[1])?.[1]||'';
  groups.set(group,(groups.get(group)||0)+1);
  items.push({group,rank,html:'<button type="button" class="jump" '+act(a,id)+'><div><strong>'+highlightTerm(title,q)+'</strong><small>'+esc([group,info,q&&reason].filter(Boolean).join(' · '))+'</small><small>'+highlightTerm(short(body,112),q)+'</small></div>'+I(task?'add':'next',16)+'</button>'})
 }
 if(q&&!task){
  for(const m of db.minds)add('导图','open-map',m.id,m.name,date(m.at),[['研究问题',m.nodes[0]?.title],['路线',m.solution?.groups?.map(g=>g.name).join(' ')]],4);
  for(const j of publicJobs()){
   for(const r of j.sharedWork||[])add('协作成果','explore-center',j.id,r.name,r.kind,[['工作区',r.quote]],3);
   for(const b of j.routes)if(b.status!=='ignored'&&b.ref&&b.ref.source!=='qq'&&j.cfg.sites.includes(b.ref.source)){
    add('探索线索','route-info',j.id+'|'+b.id,b.label,leadState(b),[['原话',b.ref.quote],['依据',b.director?.why],['进度',b.hint]],0)
   }
  }
  for(const t of db.tasks)add('手动课题','task',t.id,t.title,date(t.at),[['已有判断',t.desc],['条件',[t.accept,t.reject].join(' ')]],6);
  for(const t of db.notes)add('本机笔记','edit-note',t.id,t.type||'随记',date(t.at),[['正文',t.text],['引用原句',t.excerpt],['出处',t.webOrigin?.title],['检索词',t.webOrigin?.query],['关联',byId[t.parent]?.name],['复查',[t.result,t.retry,t.environment,t.conclusion].join(' ')]],7);
  for(const t of qxShelf())add('深度文章','qx-book',t.id,t.title,date(t.at,true),[['作者',t.author],['正文',t.body],['引文',(t.references||[]).map(r=>r.quote).join(' ')]],8);
  for(const issue of articleView().items)for(const story of issue.stories)for(const s of [story,...reportsFor(story)]){
   add('调查简报','brief-open',s.key,s.title,date(issue.at),[['正文',s.text],['段落',s.sections?.map(x=>[x.title,x.text].join(' ')).join(' ')],['关联标题',story.title]],8)
  }
  for(const t of db.topics)add('我的主题','custom',t.id,t.name,t.domain,[['说明',t.detail]]);
  for(const d of domains)add('知识领域','locate-term',termNames(d)[0],d,'');
  if(!db.hideExample)for(const [i,t] of trail.slice(0,6).entries())add('示例路径','trace',i,t[0],'示例');
  for(const t of db.userTrails)add('探索记录','trace',t.id,t.name,date(t.at),[['转向原因',t.detail]]);
  for(const v of records)add('视频','video',v.bv,v.title,'B 站 · '+date(v.at),[['作者',v.author],['编号',v.bv]]);
  for(const c of db.chats.filter(v=>v.user))add('以前的问题','chat-history-hit',db.chats.indexOf(c),c.text,c.roomLabel||'本机会话')
 }
 for(const n of evidence){
  const v=videos[n.bv];
  add(n.online?'研究记录':'视频摘录',task?'link-ref':'evidence',n.id,n.name,labelRecord(n)+' · '+(n.time!=null?mm(n.time)+' · ':'')+date(n.at),[['原话',n.claim],['归纳',n.question],['追问',n.ask],['作者',v.author],['原文标题',v.title],['路径',displayPaths(n).flat().join(' ')],['相关词',relatedAlias(n)]],1);
 }
 const state=$('#semantic-status');
 if(input.lastQuery!==q){input.lastQuery=q;if($('#ranked-studies'))$('#ranked-studies').innerHTML=''}
 if(state){
  const msg=!q?'':!semantic?'本机关键词匹配':modelHits?input.vectorNote:'本机语义与关系检索中…';
  state.innerHTML='<small>'+esc(msg)+'</small>'+(q&&!task&&decisionState&&db.permissions.semantic!=='no'?button('rank-studies','','AI 重排公开研究结果','spark','text'):'')
 }
 if(semantic&&!modelHits&&input.loading!==q)queueVectorSearch(input,q,indexRows);
 const rows=items.filter(i=>!hitScope||i.group===hitScope).sort((a,b)=>b.rank-a.rank);
 const pages=Math.ceil(rows.length/30);hitPage=Math.max(0,Math.min(hitPage,pages-1));
 const tabs=groups.size>1?'<div class="buttons scope-tabs">'+[['',items.length],...groups].map(([g,k])=>button('results-group',g,(g||'全部')+' '+k,'','text '+(hitScope===g?'chosen':''))).join('')+'</div>':'';
 $('#results').innerHTML=tabs+'<div id="local-hits">'+(rows.length?rows.slice(hitPage*30,(hitPage+1)*30).map(x=>x.html).join(''):'<p>'+(!liveConnected&&isDesk&&!linkFault?'正在同步研究资料，当前快照无匹配':task?'可关联的摘录无匹配':'本机无匹配')+'，试试减少一个词。</p>')+'</div>'+
 (pages>1?'<div class="hrow">'+(hitPage?button('results-next','-1','上一页','prev','text'):'')+' 第 '+(hitPage+1)+' / '+pages+' 页 '+(hitPage+1<pages?button('results-next','1','下一页','next','text'):'')+'</div>':'')+
 (q&&!task?'<div class="buttons">'+button('chat-prefill',q,'向一线千寻提问','spark')+button('ask',q,'新建课题','add')+'</div>':'');
 selectHit(0)
}
function relatedAlias(n){
 const term=db.semantic?.[n.name];
 return [n.topic,term?.group,...term?.path||[],...db.topics.filter(t=>t.ref===n.id||t.refs?.includes(n.id)).map(t=>t.name)].join(' ')
}
ui['results-next']=v=>{hitPage+=Number(v);localResults(false);$('#search-field').focus()};
ui['results-group']=id=>{hitScope=id;hitPage=0;localResults(false);$('#search-field').focus()};
ui['chat-history-hit']=id=>{const v=db.chats[id];restoreQuestion(v)};
let librarySource='',libraryType='';
function libraryTools(){
 const select=(id,title,value,items)=>'<select id="'+id+'" aria-label="'+title+'">'+option('',title,value)+items.map(([k,v])=>option(k,v,value)).join('')+'</select>';
 const sources=uniq(['bilibili',...evidence.map(platformOf)]),types=uniq([...Object.keys(kindName),...evidence.map(materialOf)]);
 return select('library-source','全部平台',librarySource,sources.map(s=>[s,platforms[s]||s]))+select('library-type','材料类型',libraryType,types.map(s=>[s,kindName[s]||s]))
}
document.addEventListener('change',e=>{
 if(!['library-source','library-type'].includes(e.target.id))return;
 if(e.target.id==='library-type')libraryType=e.target.value;else librarySource=e.target.value;
 $('#lib-results').innerHTML=libraryRows()
});
function libraryTotals(){
 const online=evidence.filter(n=>n.online),video=evidence.length-online.length;
 return '<div class="buttons">'+button('count-detail','online','研究记录 '+online.length,'','text')+button('count-detail','videos','视频 '+records.length,'','text')+button('count-detail','notes','摘录合计 '+evidence.length,'','text')+'</div>'
}
ui['count-detail']=scope=>{
 const all=scope==='videos'?records.map(v=>row('video',v.bv,v.title,v.author+' · '+date(v.at))):evidence.filter(n=>scope!=='online'||n.online).map(n=>row('evidence',n.id,refTitle(n),labelRecord(n)+' · '+date(n.at)));
 showBox('构成清单 · '+all.length,'<p>每条研究记录按判断计数。视频按 BV 号计数，摘录合计包括视频各次提取及研究记录。每日简报会从每个来源选代表摘录。</p>'+all.join(''),true,true)
};


// Tie amounts to the exact published wording, never infer validity from the capture time.
function sourceRole(a){
 if(a.kind==='comment')return '评论者个人说法';
 if(a.kind==='answer')return '答主说法';
 if(['transcript','asr','auto_caption'].includes(a.kind))return '视频中提及';
 if(a.kind==='channel')return '频道发布';
 if(a.kind==='post')return '发帖者说法';
 return '原文作者表述'
}
function amountHints(text,sources){
 const amounts=s=>uniq(Array.from(String(s||'').matchAll(/(?:[$￥¥€]\s*\d[\d,]*(?:\.\d+)?|\d[\d,]*(?:\.\d+)?\s*(?:美元|人民币|元|积分|点数|美金|欧元|USD|RMB|credits?))/gi),x=>x[0].replace(/[,\s]/g,'').toLowerCase()));
 const values=amounts(text);
 if(!values.length)return '';
 const hints=values.slice(0,8).map(x=>{
  const hits=sources.filter(a=>amounts(a.quote).includes(x));
  const tags=hits.map(a=>sourceRole(a)+' · '+(platforms[a.source]||a.source)+' · '+(kindName[a.kind]||a.kind)+' · 发布 '+publishedAt(a.at));
  return '<div><b>'+esc(x)+'</b>　'+esc(uniq(tags).join(' / ')||'引文未逐字给出此数值，需回到原文核对')+'</div>'
 });
 return '<aside class="number-refs">'+hints.join('')+'<small>发布时间与适用期分开核对。原话未说明的期限按未知处理。</small></aside>'
}
function answerTimeline(f){
 const versions=[...(f.versions||[])].sort((a,b)=>b.at-a.at),prev=versions[0];
 if(!prev||prev.statement===f.statement)return '';
 return '<details class="paper"><summary>这一说法的变化 · '+date(f.at,true)+'</summary><p>上次记录　'+date(prev.at,true)+' · '+esc(prev.state)+'</p><p>'+esc(prev.statement)+'</p><p>本次　'+esc(f.state)+' · '+esc(f.statement)+'</p><small>下方历史版本保留原有引文和回滚入口。</small></details>'
}
function restoreQuestion(v){
 if(!v)return;
 chatWindow('','',roomOf(v));
 const i=chatHistory(roomOf(v)).indexOf(v),bubble=$$('#conversation > .bubble')[i];
 if(bubble){bubble.classList.add('matched-message');bubble.tabIndex=-1;bubble.focus({preventScroll:true});bubble.scrollIntoView({block:'center'})}
}


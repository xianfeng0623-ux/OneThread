// Today's representatives are selected before older material. The sidebar
// never needs the rest of the sort. Compute each preference weight once.
function cards(todayOnly=false){
 const dismissed=new Set(db.dismissed),seen=new Set(),result=[],ranked=[];
 const today=calendarDay(now()),weights=scoreContext(),liked=new Set(db.liked);
 for(const n of evidence){
  if(dismissed.has(n.id))continue;
  const current=calendarDay(n.at)===today;
  if(todayOnly&&!current)continue;
  const relevant=liked.size>0&&(liked.has(n.domain)||displayPaths(n).some(p=>liked.has(p[0])));
  ranked.push({n,current,relevant,value:score(n,weights)})
 }
 ranked.sort((a,b)=>b.current-a.current||b.relevant-a.relevant||b.value-a.value||b.n.at-a.n.at);
 for(const {n} of ranked){
  const id=n.bv+'|'+Number(contestedEntry(n));
  if(!seen.has(id)){seen.add(id);result.push(n)}
 }
 return result
}
function timecode(v,t,reply=''){
 return 'https://www.bilibili.com/video/'+v.bv+'/'+(reply?'#'+reply:t!=null?'?t='+Math.floor(t):'')
}
let readerState;
function reader(id){
 if(byId[id]?.online)return liveEvidence(byId[id]);
 const n=byId[id],v=videos[n?.bv||id];if(!v)return;
 if(n)markRead(n);
 const docs=v.text||[],matches=docs.findIndex(d=>n&&(n.time!=null?d[2]!=null&&Math.floor(d[2])===Math.floor(n.time):n.url.endsWith(d[3])&&d[3]||d[0]==='video'&&n.kind==='简介'));
 const idx=matches<0?Math.max(0,docs.findIndex(d=>d[2]!=null)):matches;
 const tab=docs[idx]?.[0]==='comment'?'comment':docs[idx]?.[0]==='video'?'video':'speech';
 readerState={n,v,docs,idx,tab};
 showBox('视频与原文',`<div class="readgrid"><div><h2>${esc(v.title)}</h2><p>${esc(v.author)}　·　P1　·　${mm(v.duration||0)}</p><div id="player"></div>
 <div id="at"></div>${n?`<div class="line">${tag(n.name)}${tag(n.kind,'quiet')}${toggleSave(n.id)}</div><blockquote>${esc(n.claim)}</blockquote><div class="buttons">${button('add-note',n.id,'记笔记','edit')}${button('new',n.id,'继续研究','add')}</div>`:''}
 <p class="caption">点播放后才加载 B 站播放器。站点限制内嵌播放时，可用「去原片」核对。评论为用户观点，语音转写可能有误。</p></div>
 <div><div class="buttons filters">${[['all','全部类型'],['speech',v.sub?'平台字幕':'本机转写'],['comment','评论'],['video','简介']].map(([x,t])=>button('transcript',x,t)).join('')}</div>
 <input type="search" id="find-text" placeholder="搜索字幕、评论或简介"><div id="read-mode"></div><div id="passages"></div></div></div>`,true,true);
 dlg.classList.add('reading');passages();setAt(idx,false)
}
function passages(){videoPassages()}
function setAt(i,start){
 const r=readerState; r.idx=i;
 const [kind,body,t,reply]=r.docs[i]||[],sec=Math.max(0,Math.floor(t??0));
 const url=timecode(r.v,t,reply);
 $('#at').innerHTML=`<div class="hrow">${goLink(url,reply?'去原评论':'去原片'+(t!=null?' · '+mm(sec):''))}${t!=null?button('load-video','','播放选中位置 '+mm(sec),'play','text'):''}</div>`;
 const playing=!!$('#player iframe');
 if(start&&t!=null)$('#player').innerHTML=`<iframe title="哔哩哔哩视频" referrerpolicy="no-referrer" allowfullscreen allow="autoplay; fullscreen" src="https://player.bilibili.com/player.html?bvid=${r.v.bv}&amp;page=1&amp;t=${sec}&amp;autoplay=1&amp;danmaku=0"></iframe>`;
 else if(!playing||!start)$('#player').innerHTML=`<button ${act('load-video')} aria-label="播放原片">${I('play',36)}<span>点击加载 B 站视频　${mm(sec)}</span></button>`;
 $$('.passage').forEach(b=>b.classList.toggle('playing',+b.dataset.id===i))
}
function compareModels(){
 const panel=e=>`<div class="panel pad"><h2>${e}</h2><p>${new Set(evidence.filter(n=>n.engine===e).map(n=>n.bv)).size} 条有摘录的视频　·　${evidence.filter(n=>n.engine===e).length} 条摘录</p>${evidence.filter(n=>n.engine===e).map(n=>row('evidence',n.id,n.name,videos[n.bv].title)).join('')}</div>`;
 showBox('模型对照',`<p>按当前资料库统计，两组材料覆盖范围、提示和审核方式可能不同。条数不代表准确率。</p><div class="grid two">${panel('Qwen')+panel('Flash')}</div>`,true,true)
}
function searchBox(taskId=''){
 showBox(taskId?'选择证据':'搜索知识或提出问题',`<input id="search-field" type="search" data-task="${esc(taskId)}" maxlength="180" placeholder="${taskId?'搜索概念或引文':'关键词、课题、B 站链接，或一个想研究的问题'}"><div id="semantic-status"></div><div id="ranked-studies"></div><div id="results"></div>`,false,true);$('#search-field').focus();searchResults()
}
function searchResults(){localSearch()}
function costBox(){
 const fields=['每小时的时间价值（元）','方案 A 现金（元）','方案 A 用时（分钟）','方案 A 合格结果数','方案 B 现金（元）','方案 B 用时（分钟）','方案 B 合格结果数'];
 showBox('比较单位成本',`<p>用同一批任务比较。时间价值留为 0 时，只计算现金成本。下方初始值为可调整的示例。</p><form id="cost-edit"><div class="costgrid">${input("方案 A 名称","a",db.costNames?.[0]||"方案 A",false,false)+input("方案 B 名称","b",db.costNames?.[1]||"方案 B",false,false)}</div><div class="costgrid">${fields.map((x,i)=>`<label>${x}<input type="number" name="c${i}" value="${db.cost[i]}" required step="${[3,6].includes(i)?1:'any'}" min="${[3,6].includes(i)?1:0}" max="1000000000"></label>`).join('')}</div><div id="cost-result" class="hint"></div><button class="btn primary">保存比较</button></form>`,false,true);calc()
}
function calc(){
 const cells=$$('#cost-edit input[type=number]'),form=$('#cost-edit'),out=$('#cost-result');
 if(cells.some(e=>!e.validity.valid||!Number.isFinite(e.valueAsNumber))){out.textContent='每项合格结果数须为正整数。请补全非负的金额和用时。';return false}
 const [hour,ca,ma,na,cb,mb,nb]=cells.map(e=>e.valueAsNumber);
 const costs=[[form.elements.a.value||'方案 A',ca/na,ma/na],[form.elements.b.value||'方案 B',cb/nb,mb/nb]];
 const money=n=>n.toLocaleString('zh-CN',{minimumFractionDigits:3,maximumFractionDigits:5});
 const slope=ma/na-mb/nb,delta=cb/nb-ca/na,pivot=delta*60/slope;
 const threshold=!slope&&!delta?'两项单位现金、用时相同。':!slope||pivot<0?'在非负时间价值下没有交点。':'时间价值每小时 '+money(pivot)+' 元时，两者单位成本相同。';
 out.innerHTML=costs.map(([name,cash,minutes])=>'<p><b>'+esc(name)+'</b>　'+money(cash+minutes*hour/60)+' 元/条<br><small>现金 '+money(cash)+' 元 ＋ 时间 '+money(minutes*hour/60)+' 元（'+minutes.toFixed(2)+' 分钟）</small></p>').join('')+'<strong>'+threshold+'</strong>';
 return true
}
function download(name,data){
 const a=document.createElement('a'),url=URL.createObjectURL(new Blob([data],{type:'text/plain;charset=utf-8'}));
 a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}
function taskReport(t){
 const lines=['# '+t.title,'导出于 '+date(now(),true),opts[t.status],t.desc,'','## 资料与出处',...t.refs.map(k=>byId[k]).filter(Boolean).map(n=>'- '+date(n.at,true)+' 收录 · '+n.claim+' ['+n.kind+']('+n.url+')'),'','## 实践记录',...db.notes.filter(n=>n.parent==='task:'+t.id).map(n=>'- '+date(n.at,true)+' '+n.text)];
 download('一线千寻研究-'+t.id+'.md',lines.join('\n\n'))
}

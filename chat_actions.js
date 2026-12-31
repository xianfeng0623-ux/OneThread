// Read status directly. Model proposals are inert until the user chooses a specific action.
function wordsForChat(s){
 const parts=String(s||'').normalize('NFKC').toLowerCase().match(/[a-z0-9][a-z0-9-]+|[\u3400-\u9fff]+/g)||[];
 return new Set(parts.flatMap(x=>/^[a-z0-9]/.test(x)?[x]:Array.from({length:x.length-1},(_,i)=>x.slice(i,i+2))).filter(k=>!['任务','课题','进度','状态','继续','最近','探索','研究','什么','现在','后台','情况','这个','一下','怎么','帮我','之前','检索','正在','打开','暂停','还有','多少'].includes(k)))
}
function matchTasks(q,room){
 const jobs=publicJobs();
 const a=wordsForChat(q),score=s=>[...wordsForChat(s)].reduce((v,k)=>v+(a.has(k)?(k.length>3?4:1):0),0);
 const ranked=jobs.map(j=>({id:j.id,score:Math.max(2*score(mapByKey(j.id)?.name),2*score(j.topic),...((db.minds.find(m=>m.id===j.id)?.solution?.groups||[]).map(g=>score([g.name,...Object.values(g.sections||{})].join(' '))))) })).sort((a,b)=>b.score-a.score);
 if(ranked[0]?.score>0)return ranked.filter(x=>x.score===ranked[0].score).map(x=>x.id);
 if(jobs.some(j=>j.id===room))return [room];
 return []
}
function chatRuntime(q,room){
 if(!consoleState().online)return {connected:false};
 let matches=matchTasks(q,room);
 const r=controlState;
 if(!matches.length&&/这个|那个|刚才|上次|接着|继续|这项|那项|这个问题|这条|这张图/.test(q)){
  const previous=chatHistory(room).slice(0,-1).reverse().find(v=>!v.user);
  if(previous?.taskIds?.length===1)matches=previous.taskIds
 }
 const chosen=publicJobs().filter(j=>matches.includes(j.id));
 const focus=chosen.length===1?chosen[0]:null;
 return {connected:true,backend:consoleState().title,paused:r.paused,enabledJobs:r.jobs,activeThreads:r.active,waiting:r.waiting,roaming:r.roaming,preflight:r.preflight,
  researchAllowed:db.permissions.research!=='no',sites:singleSources(),usage:serviceCaps?.budget,
  totalJobs:publicJobs().length,matched:matches,available:chosen.slice(0,12).map(j=>({id:j.id,topic:short(j.topic,96),auto:j.auto,status:taskState(j),round:j.round,...counters(j)})),
  ...(focus?{focus:{id:focus.id,topic:focus.topic,summary:focus.hint,records:focus.findings.length,
   branches:focus.routes.filter(b=>publicRoute(b)&&[b.ref,b.newRef].every(r=>permittedReference(r,focus))&&(b.status==='running'||b.status==='ready')).sort((a,b)=>Number(q.includes(b.label))-Number(q.includes(a.label))||leadOrder(a,b)).slice(0,6).map(b=>({id:b.id,title:b.label,status:leadState(b),value:leadScore(b),reason:b.rating?.reason}))}}:{})}
}
function taskReply(ids=[],intro=''){
 if(!consoleState().online)return {via:'后台连接失败',text:'暂时无法核实后台状态。请检查一线千寻托盘，或点后台管理重连。',control:true};
 const jobs=publicJobs().filter(j=>!ids.length||ids.includes(j.id)).sort((a,b)=>Number(b.status==='running')-Number(a.status==='running')),r=controlState;
 const working=jobs.filter(j=>j.status==='running');
 const summary=r.paused?'后台已全局暂停。':!r.jobs&&!r.active?'后台在线，当前没有课题在探索。':'后台在线，已开启 '+r.jobs+' 个课题，当前有 '+r.active+' 个探索任务在执行。';
 const idle=!r.paused&&!r.jobs&&!r.active&&jobs.length&&jobs.every(j=>j.status==='paused')?'所选课题已暂停。':'';
 const reason=db.permissions.research==='no'?'研究权限已关闭。':r.paused?'恢复后台后，还需要单独继续已暂停的课题。':!serviceCaps?.budget?.remaining?'今日寻迹额度已用完。':!r.interestReady&&working.length?'尚未同步长期方向。':'';
 const note=(r.waiting?r.waiting+'。':'')+(r.roaming?'正在处理 '+r.roaming+' 路巡游。':'')+(r.preflight?'正在预查巡游建议。':'')+(r.fault?'调度异常 · '+r.fault+'。':'')+(r.search?.query?'正在单次检索「'+r.search.query+'」。':'')+(r.mind?'正在整理导图。':'')+(r.editor?'正在编审。':'')+(r.atlas?'正在整理知识地图。':'');
 const budget=serviceCaps?.budget;
 const usage=budget?'今日寻迹已用 '+budget.used+' / '+budget.limit+' 次，剩余 '+budget.remaining+' 次。'+(budget.roamLimit?'巡游已用 '+budget.roamUsed+' / '+budget.roamLimit+' 次。':''):'';
 const list=jobs.length>1?[]:jobs.slice(0,1).map(j=>'《'+short(mapByKey(j.id)?.displayTitle?jobDisplayName(j):questionLabel(j.topic),35)+'》'+taskState(j)+'，第 '+j.round+' 轮，'+counters(j).ready+' 条线索待探索。');
 return {via:'一线千寻 · 后台实况　'+stampTime(r.updated),text:[intro,summary+note+reason+(jobs.length>1?idle:''),usage,...list,jobs.length>8?'其余任务可在后台管理查看。':''].filter(Boolean).join('\n'),taskIds:jobs.slice(0,8).map(j=>j.id),control:true}
}
function taskDetail(intent){
 const jobs=publicJobs().filter(j=>!intent.ids.length||intent.ids.includes(j.id));
 const ids=jobs.map(j=>j.id);
 const v={via:'一线千寻 · 后台实况　'+stampTime(controlState.updated),control:true,taskIds:ids.length===1?ids:[]};
 if(intent.kind==='log'){
  const ops=recentOperations(jobs).slice(0,5);
  const lines=ops.map(o=>stampTime(o.at)+'　'+(ids.length>1?short(o.topic,15)+' · ':'')+short(o.note,94));
  v.text=lines.length?'最近的研究记录，按时间倒序排列。\n'+lines.join('\n'):'所选范围内还没有研究记录。'
 }else{
  const all=queueForJobs(jobs),queue=all.filter(({b})=>b.scope!=='world'),world=all.length-queue.length;
  v.queue=ids.length===1?ids[0]:'';
  const lines=queue.slice(0,5).map(({j,b},i)=>i+1+'. '+short(b.director?.group||b.label,52)+(b.rating&&!b.director?.order?' · '+leadScore(b)+' · '+leadState(b):'')+(b.manual?' · 手动优先':'')+(jobs.length>1?' · '+short(questionLabel(j.topic),16):''));
  v.text='课题待查 '+queue.length+' 条，全局待查 '+world+' 条。'+(lines.length?'以下是课题优先方向。\n'+lines.join('\n'):'可在线索库查看其他线索。')
 }
 return v
}
function mentionedSites(q){
 const names={web:/全网|网页|互联网/,bilibili:/b\s*站|哔哩哔哩|bilibili/i,zhihu:/知乎/,tieba:/贴吧/,forum:/中文论坛/,github:/github/i,youtube:/youtube|油管/i,reddit:/reddit/i,telegram:/telegram|小飞机|电报/i,linuxdo:/linux[.\s]*do\b/i,stack:/stack\s*overflow/i,discourse:/python\s*论坛/i,rust:/rust\s*论坛/i,arduino:/arduino\s*论坛/i,julia:/julia\s*论坛/i,v2ex:/v2ex/i,hackernews:/hacker\s*news/i};
 return Object.keys(names).filter(k=>names[k].test(q))
}
function namedSourceScope(s){
 return /^(?:(?:B\s*站|哔哩哔哩|知乎|百度贴吧|贴吧|GitHub|YouTube|油管|Reddit|Telegram|小飞机|电报|Linux[.\s]*Do(?:论坛)?|Stack\s*Overflow|Hacker\s*News|(?:Python|Rust|Arduino|Julia)\s*论坛|V2EX|中文论坛|、|和|与|及|，|,|\s)+)$/i.test(s)&&mentionedSites(s).length>0
}
// Resolve a subject within the same read scope as the chat tools. This is a read, never a queue operation.
function leadQuestion(q,room){
 const text=q.normalize('NFKC').trim().replace(/[。！？?!]+$/,'').trim();
 if(!text||/^(?:请|帮我|给我|麻烦|现在|直接|你|先|\s)*(?:优先|新建|建立|开始|持续探索|自主探索|继续|恢复|暂停|停止|取消|打开|关闭|开启|单次检索|联网|全网|搜索|搜一下|检索|在.+(?:搜索|检索))/.test(text))return null;
 const last=chatHistory(room).slice(0,-1).reverse().find(v=>!v.user);
 const follow=/^(?:那|那么)?(?:现在|目前|这条|这个|它|后来|然后|那条|现在还)(?:呢|怎么样了|什么情况|有进展吗|查了吗|查到哪了|还在查吗)$/.test(text);
 const prior=follow?last?.leadLinks:null;
 const explicit=/(?:线索|关键词|分支|词条)/.test(text);
 const subject=text.replace(/^(?:(?:麻烦|帮我|给我|请问|请|你|现在|当前|目前|查一下|查查|查看|看看|查一查|关于|那个|这个|那条|这条|线索|关键词|分支|词条|的状态|的进度)[，,：:\s]*)+/,'')
   .replace(/(?:这个|这条|那条|那个|的|这|那)?(?:线索|关键词|分支|词条)?(?:现在|目前|当前|到底|的|调查|研究|探索|查证|进展|状态|情况|进度|还在|正在|在|有|被)*(?:是啥情况|是什么情况|啥情况|什么情况|怎么样了?|咋样了?|到哪了|到哪里了|查过吗|查了吗|查到哪了|查得如何|查了没|进展如何|排第几|排在哪|在哪|如何|归档了|吗|了|呢)?$/,'');
 const norm=v=>normalizedText(v).replace(/[，。？！,?!「」《》“”"'：:]/g,'');
 const key=norm(subject);
 if(!prior?.length&&(!key||/^(后台|研究|当前|任务|全部|所有|全局|进度|状态|情况|队列|探索|待查|待定|全部任务|系统|额度|模型)$/.test(key)))return null;
 const matches=[];
 for(const j of publicJobs()){
  if(j.id!==room&&!generalRoom(room))continue;
  const permitted=ref=>!ref||(ref.source!=='qq'&&j.cfg?.sites?.includes(ref.source)&&(!liveCfg.sites||liveCfg.sites.includes(ref.source)));
  for(const b of j.routes){
   if(!b.ref||b.status==='ignored'||!permitted(b.ref)||!permitted(b.newRef))continue;
   const forms=[b.label,b.rawLabel,b.q].filter(Boolean).map(norm);
   let rank=prior?.length?(prior.some(v=>v.id===j.id&&v.route===b.id)?4:0):
    forms.includes(key)?3:key.length>=2&&forms.some(x=>x.startsWith(key))?2:key.length>=2&&forms.some(x=>x.includes(key))?1:0;
   if(!rank&&explicit&&!prior?.length&&forms.some(x=>x.length>=2&&norm(text).includes(x)))rank=1;
   if(rank)matches.push({rank,j,b})
  }
 }
 const best=Math.max(0,...matches.map(x=>x.rank));
 const rows=matches.filter(x=>x.rank===best).slice(0,6).map(({j,b})=>{
  const d=b.director,ref=b.newRef||b.ref;
  return {id:j.id,route:b.id,topic:short(j.topic,90),label:b.label,original:b.rawLabel,scope:b.scope,status:b.status,
    state:b.status==='archive'?(b.decision==='discard'?'已丢弃':'已归档'):leadState(b),
    reason:short(b.hint||d?.why||'',175),group:d?.group,preview:!!b.preview,round:b.rnd||0,
    source:ref.source,kind:ref.kind,quote:short(ref.quote||'',180)}
 });
 if(!rows.length&&!explicit&&!prior?.length)return null;
 if(!rows.length&&/哪些|所有|全部|多少|队列|待查|待探索|列表/.test(text))return null;
 return {subject:prior?.length?prior[0].label:subject||text,rows}
}
function localLeadReply(lead,notice=''){
 const lines=lead.rows.map(v=>'「'+v.label+'」'+v.state+' · '+(v.scope==='world'?'全局探索':'问题探索')+' · 来自《'+short(v.topic,44)+'》\n'+
  [v.reason,v.preview?'有预调查记录':'未见预调查记录',v.round?'关联第 '+v.round+' 轮':'未见独立调查轮次'].filter(Boolean).join('。'));
 const text=lines.length?lines.join('\n\n'):'当前会话可查的线索中没有找到「'+short(lead.subject,60)+'」，可以换用原词或更短的名称。';
 return {text:text+(notice?'\n\n'+notice:''),via:'一线千寻 · 本机线索　'+stampTime(controlState.updated),refs:[]}
}
function parseCommand(q,room,lead=leadQuestion(q,room)){
 const text=q.trim().replace(/[。！!]+$/,'').trim();
 const gh=text.match(/^(?:请|帮我|读取|看看|查看|打开|分析|阅读|一下|\s)*(https:\/\/github\.com\/[\w-]+\/[\w.-]+\/(?:issues|pull|releases)\/[\w.+/-]+)$/i);
 if(gh)return {kind:'search',query:gh[1],sites:['github']};
 if(lead)return null;
 if(/(?:为什么|为啥|怎么|解释|分析|重复|对比|比较|归类|分组|溯源|核对|评分|排名|有哪些相似|哪些线索|排第|排在|调查目的)/.test(text)&&/(?:后台|待探索|队列|线索|排名|评分|研究记录|日志|分数|课题|研究进度)/.test(text))return null;
 const ids=/全部课题|所有课题|所有任务|全部任务|整个后台/.test(text)?[]:matchTasks(q,room);
 if(/^(?:给我|请|帮我)?(?:打开|进入|显示)(?:后台|管理后台|后台管理|后台面板|任务管理)$/.test(text))return {kind:'panel'};
 if(/(?:待探索|排队的线索|待查线索|探索队列|线索队列|接下来.{0,4}(查什么|查啥|研究什么|探索什么)|下一步.{0,4}(查什么|查啥|探索什么))/.test(text))return {kind:'queue',ids};
 if(/(最近|刚才|上一轮|上次|最后一次|过去|今天).{0,10}(读了|查了|搜了|做了|做过|干了|查过|处理了|访问了|看了|探索了|研究了)|(?:后台|研究|探索|任务)(?:日志|记录|动态)|上次查到哪|最后一次.{0,3}工作/.test(text))return {kind:'log',ids};
 if(/(?:^|后台|现在|一线千寻|拾闻|你|目前|查看|看看|查一下|列出).{0,8}(?:几个任务|多少任务|任务有哪些|有哪些任务|任务列表|多少课题|哪些课题|哪些线程|几个线程|哪些线程|哪个线程|几个在跑|还有任务吗|还有在跑|在哪个平台|哪些平台在|忙什么|工作了没|有没有在干|开始了吗|还在干|还在做|还在搜|干嘛呢|现在呢|在不在工作)/.test(text))return {kind:'status',ids};
 if(/(?:巡游|旧采集).{0,10}(?:进度|状态|在跑|工作|运行|开启|在刷|在采集|还在|正常|停了|开着)|^(?:查看)?(?:B\s*站)?巡游[？?]*$/i.test(text))return {kind:'cruise'};
 const priority=text.match(/^(?:请|帮我|麻烦|给我)*(?:优先查一下|优先追查|优先探索|优先研究|优先查|优先核实)\s*[：:]?\s*(.{2,70})$/);
 if(priority)return {kind:'priority',query:priority[1]};
 if(/^(你|一线千寻|拾闻|通用对话|对话)?(能做什么|能干什么|能干啥|可以做什么|能干嘛|有什么功能|怎么操作|操作示例|指令帮助|能用什么工具)[？?]*$/.test(text))return {kind:'help'};
 if(/^(?:一线千寻|拾闻|后台|我|你|今天|现在|还有|剩余|查看|还剩|的|查一下|自动|探索|有|多少|可用|额度|次数|用量|已用|了|还|剩|共享|用了|次)+[？?]*$/.test(text)&&/额度|次数|用量|多少次/.test(text))return {kind:'status',ids};
 const last=chatHistory(room).slice(0,-1).reverse().find(v=>!v.user);
 const follow=/^(那|那么)?(现在|这会儿|现在还|接下来)(呢|怎么样了|什么情况|有进展吗)[？?]*$/.test(text);
 if(follow&&last?.control)return {kind:'status',ids:last.taskIds||[]};
 // Match the whole request. Unknown subjects must reach the Agent, even with time and status words.
 if(/^(?:请|帮我|查看|显示|查查|查一下|看看|你|一线千寻|拾闻|现在|目前|当前|整个|全部|所有|的|后台|任务|课题|研究|探索|检索|自动|进度|运行|还|在|正在|到底|有没有|有在|没在|继续|\s)*(?:后台|任务|任务列表|任务状态|状态|运行情况|情况|管理|进度|第几轮了|怎么样了|咋样了|啥情况|什么情况|进展如何|做什么|做了什么|干什么|干啥|干嘛|在忙啥|工作吗|有没有工作|有在跑|有没有跑|跑着吗|有任务吗|跑什么|查什么|在探索什么|在查什么|到哪了|什么时候开始|还在探索吗|有没有在探索|在探索|有进展吗|研究到哪了|查到哪了|暂停了吗|有动静吗|卡住了|在干什么|有新进展|干了什么)[？?]*$/.test(text))return {kind:'status',ids};
 const prefix=/^(?:(?:你|请|帮我|麻烦|把|给我|让一线千寻|现在|直接)\s*)*/;
 const command=text.replace(prefix,'').replace(/[，,\s]/g,'');
 const global=command.match(/^(暂停|停止|恢复|继续)(?:全部|所有|全局|后台)(?:的)?(?:后台)?(?:探索|研究|课题|任务|调度|探索任务|运行)?$/);
 if(global)return {kind:'global',paused:/暂停|停止/.test(global[1])};
 if(/^(停止|取消|中止|停下)(?:这次|本次|当前|单次)?(?:单次)?检索$/.test(command))return {kind:'stopSearch'};
 const explicit=!/[？?]|不要|别再|能否|能不能|可以吗|怎么|为什么|如果|假如|怎样|是否|有没有|还是|帮我解释|请问|不想|取消/.test(text);
 const simple=text.replace(prefix,'');
 const op=simple.match(/^(继续探索|继续追查|继续研究|继续检索|接着查|恢复探索|恢复研究|恢复|继续|暂停探索|暂停研究|暂停|停止探索|停止研究|打开导图|查看导图|查看进度|开启追踪|关闭追踪|停止追踪|持续追踪)\s*(.*)$/);
 const suffix=simple.match(/^(.{1,58}?)(?:的)?(?:课题|任务)?\s*(暂停探索|暂停研究|暂停|停止探索|继续探索|继续研究|恢复探索|开启追踪|关闭追踪|停止追踪)$/);
 if(explicit&&(op||suffix)){
  const verb=op?op[1]:suffix[2];
  const action=/追踪/.test(verb)?'track':/暂停|停止/.test(verb)?'pause':/导图/.test(verb)?'open':/进度/.test(verb)?'status':'resume';
  const label=(op?op[2]:suffix[1]).replace(/^(?:一下|之前的|这个|刚才的|原来的|那个|当前|关于|对|《|「|：|:)+|(?:的?(?:课题|任务|研究|导图|探索)|》|」|吧|一下)+$/g,'').trim();
  const norm=v=>v.normalize('NFKC').toLowerCase().replace(/[\s，。？?「」《》]/g,'');
  const parts=[...wordsForChat(label)],named=label?publicJobs().filter(j=>norm(j.topic).includes(norm(label))||parts.length>0&&parts.every(k=>wordsForChat(j.topic).has(k))).map(j=>j.id):[];
  const prev=last?.taskIds||[];
  const selected=label?named:publicJobs().some(j=>j.id===room)?[room]:prev.length===1?prev:publicJobs().length===1?[publicJobs()[0].id]:[];
  const certain=selected.length===1&&(!label||norm(label).length>1)&&(label||verb.length>=3||verb==='暂停');
  if(action==='status')return {kind:'status',ids:selected};
  return {kind:'task',action,ids:selected,label,direct:!!certain,value:!/(关闭|停止)/.test(verb)}
 }
 const search=text.match(/^(?:(?:请|帮我|给我|麻烦|现在|用|去|到|在|先|你|去下|上|B\s*站|哔哩哔哩|知乎|百度贴吧|贴吧|GitHub|YouTube|油管|Reddit|Telegram|小飞机|电报|Stack\s*Overflow|Hacker\s*News|Python\s*论坛|V2EX|中文论坛|、|和|与|及|，|,|全网|网页|互联网|联网|网上|公开|直接)\s*)*(搜索一下|查一下|搜一下|搜索|检索|查一查|搜一搜|查查|搜搜|查询|搜|查)\s*[：:]?\s*(.{1,90})$/i);
 if(search&&!/(?:不要|不用|别去|别搜|仅限本机|本地资料|本机资料|我的账户|我的账号|我的密码|我的聊天|我的课题|我的研究|本地记录|本机记录)/.test(text)&&!/(进度|任务状态|后台状态|第几轮|在探索吗|在工作吗)[？?]*$/.test(search[2])&&!/^(看|询|到|了|过|的|进度|状态|课题|任务|后台|记录|一下后台|一下进度)/.test(search[2])&&!/^(有没有在|是否|现在还|后台|任务|进度)/.test(search[2])){
  // Only an explicit destination routes the request. Platform names in the subject remain search terms.
  const prefix=text.slice(0,-search[2].length).trim();
  let subject=search[2].trim(),sites=mentionedSites(prefix);
  if(/^https:\/\/github\.com\//i.test(subject)&&!sites.length)sites=['github'];
  const scope=subject.match(/^在(.{1,72}?)(?:上|里|中|内)[，,\s]+(.+)$/);
  if(!sites.length&&scope&&namedSourceScope(scope[1])){sites=mentionedSites(scope[1]);subject=scope[2].trim()}
  return {kind:'search',query:subject,sites}
 }
 const start=text.match(/^(?:(?:你|请|帮我|给我|麻烦|直接)\s*)*(新建研究|研究并建图|新建课题|建立课题|开始研究|开始探索|自主探索|持续探索|画思维导图|新建思维导图)\s*[：:]?\s*(.{2,90})$/);
 if(start)return {kind:'propose',action:/自主/.test(start[1])?'explore':'launch',query:start[2],track:/持续/.test(start[1]),ids};
 if(/^(你|一线千寻|拾闻|后台)?(现在)?(还)?(在|有在|有没有在)?(探索|研究|检索|查资料|工作|运行)(吗|没|么|呢|嘛)[？?]*$/.test(text))return {kind:'status',ids};
 return null
}
function priorityOptions(query,room){
 const norm=s=>String(s||'').toLowerCase().replace(/\s/g,'');
 const key=norm(query);
 const jobs=publicJobs(),scope=jobs.some(j=>j.id===room)?jobs.filter(j=>j.id===room):jobs;
 const options=scope.flatMap(j=>j.routes.filter(b=>publicRoute(b)&&['ready','waiting'].includes(b.status)&&[b.label,b.q].some(s=>norm(s).includes(key))).map(b=>({id:j.id,route:b.id,rank:(norm(b.label)===key?100:0)+(b.priority||0)}))).sort((a,b)=>b.rank-a.rank);
 return options.slice(0,5)
}
function jobTool(raw){
 if(!raw||typeof raw!=='object')return;
 const {action,id}=raw;
 if(!['search','launch','explore','status','resume','pause','open','prioritize'].includes(action))return;
 const job=publicJobs().find(j=>j.id===id);
 if(['resume','pause','open','prioritize'].includes(action)&&!job)return;
 if(['search','launch','explore'].includes(action)){
  const query=typeof raw.query==='string'?raw.query.trim().slice(0,90):'';
  if(!query)return;
  return {action,query,track:raw.track===true,...(action==='search'&&Array.isArray(raw.sites)&&raw.sites.includes('web')?{sites:['web'],webMode:Object.hasOwn(webModes,raw.webMode)?raw.webMode:''}:{})}
 }
 if(action==='prioritize'&&!job.routes.some(b=>b.id===raw.route&&publicRoute(b)))return;
 return {action,id:job?.id,route:action==='prioritize'?raw.route:undefined}
}
function chatExtras(v,latest=true){
 if(!isDesk)return '';
 const cards=(latest&&v.taskIds||[]).map(id=>{
  const j=publicJobs().find(x=>x.id===id);
  return `<div data-live-task="${esc(id)}">${j&&consoleState().online?taskPanel(j,true):''}</div>`
 }).join('');
 const tool=jobTool(v.tool);
 const actions=[];
 for(const link of v.leadLinks||[]){
  const j=publicJobs().find(x=>x.id===link.id),b=j?.routes.find(x=>x.id===link.route);
  if(b&&b.ref?.source!=='qq'&&j.cfg?.sites?.includes(b.ref?.source))actions.push(button('route-info',j.id+'|'+b.id,'查看线索 · '+short(b.label,24),'route','text'))
 }
 if(latest&&tool?.query)actions.push(button('chat-launch',v.key,(tool.action==='explore'?'自主探索':tool.action==='search'?'单次检索':'建图研究')+' · '+short(tool.query,25),'spark','btn'));
 if(latest)for(const pick of tool?.action==='prioritize'?[tool]:v.priorities||[]){
  const job=publicJobs().find(j=>j.id===pick.id),branch=job?.routes.find(b=>b.id===pick.route&&publicRoute(b));
  if(branch)actions.push(button('chat-priority',job.id+'|'+branch.id,'优先追查「'+short(branch.label,32)+'」 · '+short(questionLabel(job.topic),20),'route','btn'))
 }
 if(latest&&v.queue==='')actions.push(button('ctl-queue','','查看待探索队列','layers','text'));
 if(v.cruise)actions.push(button('sources','','查看独立巡游','orbit','text'));
 if(latest&&v.control)actions.push(button('control-open','','后台管理','settings','text'),button('chat-status','','刷新状态','sync','text'));
 const sources=v.web?webReceipt(v):'';
 if(v.scopeReview&&v.localId)actions.unshift(button('scope-review',v.localId,'调整范围再查','search','btn primary'));
 return cards+sources+(actions.length?'<div class="ctl-buttons">'+actions.join('')+'</div>':'')
}
ui['chat-priority']=key=>{
 const [id,route]=key.split('|');
 return taskCommand('prioritize',id,runs.get(id)?.status,true,route)
};
ui['chat-status']=()=>converse('后台现在在干什么？');
ui['chat-launch']=key=>{
 const v=chatHistory(chatRoom).find(x=>x.key===key);
 const t=jobTool(v?.tool);if(t?.query)searchForm(t.query,t.action,t.track,t.sites||null,t.action==='search'?v.resumeQuestion||'':'',t.webMode)
};
function searchForm(query='',action='search',track=false,selected=null,question='',webMode=''){
 if(!consoleState().online)return toast('请先连接一线千寻后台');
 const choose=action==='search',scope=selected===null?defaultScope(chatRoom):cleanScope(selected);
 const label=choose?'单次检索':action==='explore'?'自主探索':'新建课题';
 showBox(label,`<div id="chat-launcher"><label>公开检索词<input id="query-word" maxlength="${choose?240:90}" value="${esc(query)}" placeholder="只填可以公开搜索的内容"></label>
 ${choose?'<div id="lookup-scope">'+lookupPicker(scope)+'<div id="web-strategy" hidden><label>本次网页策略<select id="web-mode">'+webOptions(webMode,true)+'</select></label></div></div>':''}
 ${choose&&document.documentElement.dataset.workspaceAgent==='1'&&db.permissions.chat!=='no'?'<label class="ctl-check"><input id="lookup-compare" type="checkbox" '+(question?'checked':'')+'>检索后对照本机课题和资料，继续分析</label><input id="lookup-question" maxlength="1000" aria-label="分析问题" placeholder="要核对的问题（仅发给对话模型）" value="'+esc(question)+'">':''}
 ${action==='launch'?'<label class="ctl-check"><input id="ctl-repeat" type="checkbox" '+(track?'checked':'')+'>本轮研究结束后定期复查</label>':''}
 <p>${choose?'只查本次勾选的来源。不会建立课题或扣除自动探索次数。':'会启动持续研究，使用已配置的探索额度，可随时在后台管理里暂停。'}</p>
 <div class="lookup-submit">${button('chat-run',action,label,'spark','btn primary')}</div></div>`,false,true);
 if(choose){updateSourceTotals();inspectAccountScope();$('#query-word').focus()}
}
function chatHelp(){
 const current=!!isDesk;
 return {via:'一线千寻 · 工具说明',control:true,text:current?'工具目录有 '+Object.keys(harnessCatalog.reads).length+' 项读取和 '+Object.keys(harnessCatalog.actions).length+' 项可提议的操作，实际可用范围取决于会话和授权。\n\n我可以连续查本机课题、完整待探索队列、存档线索、评分依据、发现路径、导图、原文和正反证据，无需逐项确认。还能检索笔记和偏好，需先允许使用个人资料。\n\n你可以直接问「这条线索为什么排在前面」「找出重复调查」「这条结论的原文在哪里」。公开检索按来源权限执行，改导图、建课题和保存笔记可先核对。点上方「全部工具」查看可用操作。':'离线版只处理本机资料和导图。启动一线千寻后台后可使用研究工具。'}

}
ui['chat-help']=()=>ui['chat-tools']();
ui['chat-search-box']=()=>searchForm();
ui['chat-new-study']=()=>searchForm('','launch');
ui['chat-run']=async action=>{
 if(talking||controlBusy)return;
 const query=$('#query-word')?.value.trim(),sites=selectedLookup();
 if(!query)return toast('请填写可公开搜索的内容');
 if(action==='search'&&!sites.length)return toast('请至少选一个平台');
 if(controlState?.paused)return toast('请先恢复后台');
 if(!['search','launch','explore'].includes(action))return;
 if(action==='search'){
  if(sites.some(k=>!singleSources().includes(k)))return toast('请先启用所选来源');
  const remember=!!$('#keep-lookup')?.checked;
  const compare=!!$('#lookup-compare')?.checked,question=$('#lookup-question')?.value.trim();
  const webMode=sites.includes('web')?$('#web-mode')?.value:'';
  backBox();converse(compare?(question||'检索「'+query+'」，与本机相关课题和原文交叉核对，说明一致与分歧。'):'检索 '+query,[],'text',{kind:'search',query,sites,remember,compare,webMode});return
 }
 const existing=publicJobs().find(j=>j.topic.trim().toLowerCase()===query.toLowerCase());
 if(existing){backBox();chatReceipt('已有同名课题，请在原课题中继续。',existing.id);return}
 if(!allowJob())return;
 const id=uid(),room=chatRoom;
 controlBusy=true;
 try{
  const r=await live('launch',{id,topic:query,track:action==='explore'||!!$('#ctl-repeat')?.checked,auto:action==='explore',fromChat:true,cfg:{...liveCfg,ai:true,limit:db.quota}});
  if(!r||!runs.has(id)){toast(linkFault||'没有收到新课题的回执，请检查后台');return}
  backBox();chatReceipt('已建立'+(action==='explore'?'自主探索任务':'研究课题')+'。'+taskState(runs.get(id))+'。',id,room)
 }finally{controlBusy=false}
};


// Keep the returned sample separate from the number of passages the reader actually processed.
function receiptRows(v){
 return Array.isArray(v?.web?.records)?v.web.records.filter(x=>x&&typeof x.quote==='string'&&typeof x.source==='string'):[]
}
function receiptSites(v){
 return Array.isArray(v?.web?.sites)?v.web.sites.filter(x=>x&&typeof x.site==='string'):[]
}
function webItemLabel(x){
 const url=webUrl(x.url,x.source);
 let marker='';
 if(url&&['bilibili','youtube'].includes(x.source)){
  const t=new URL(url).searchParams.get('t');
  if(t&&/^\d{1,8}s?$/.test(t))marker=' · '+mm(parseInt(t,10))
 }
 return (platforms[x.source]||x.source)+' · '+(kindName[x.kind]||x.kind||'公开内容')+marker
}
function webMarkdown(v){
 if(!v.web)return '';
 const lines=['',(v.web.previous?'### 引用已有摘录 · ':'### 单次检索 · ')+v.web.query,date(v.web.at||v.at,true)+' 检索'];
 for(const s of receiptSites(v))lines.push('- '+(platforms[s.site]||s.site)+' · 读取 '+s.count+' 条'+(s.error?' · '+s.error:''));
 for(const x of receiptRows(v)){
  const url=webUrl(x.url,x.source);
  lines.push('',webItemLabel(x)+(v.webRefs?.includes(x.id)?' · 已引用':'')+'　'+x.title,'> '+x.quote.replace(/\n/g,'\n> '));
  if(url)lines.push('<'+url+'>')
 }
 return '\n'+lines.join('\n')
}
function receiptCount(v){
 const sites=receiptSites(v),n=receiptRows(v).length;
 const total=sites.reduce((sum,x)=>sum+(Number.isInteger(x.count)&&x.count>0?x.count:0),0);
 return !v.web?.previous&&total>=n&&total?'读取 '+total+' 条 · 选出 '+n+' 段':n+' 段摘录'
}
function webReceipt(v){
 const rows=receiptRows(v),sites=receiptSites(v),cited=rows.filter(x=>v.webRefs?.includes(x.id)),key=v.localId||'';
 const names=[...new Set(rows.map(x=>x.source))],failed=sites.filter(s=>s.error);
 const detail=sites.map(s=>'<li><b>'+esc(platforms[s.site]||s.site)+'</b> '+esc(s.sources!=null?s.sources+' 个来源 · ':'')+esc(s.count)+' 条'+(Array.isArray(s.route)?'<small>'+s.route.map(x=>esc(x.read+' · '+(x.error||x.n+' 条'))).join(' → ')+'</small>':'')+(s.error?'<span>'+esc(s.error)+'</span>':'')+'</li>').join('');
 const filters=[['*','全部 '+rows.length],...(cited.length?[['cited','已引用 '+cited.length]]:[]),...(names.length>1?names.map(k=>[k,(platforms[k]||k)+' '+rows.filter(x=>x.source===k).length]):[])];
 const chips=filters.length>1?'<div class="lookup-tools receipt-filters" aria-label="筛选本次摘录">'+filters.map(([k,title],i)=>'<button type="button" data-web-filter="'+esc(k)+'" aria-pressed="'+(!i)+'">'+esc(title)+'</button>').join('')+'</div>':'';
 const body=rows.map((x,i)=>{
  const cited=v.webRefs?.includes(x.id),url=webUrl(x.url,x.source);
  return '<article data-web-site="'+esc(x.source)+'" data-quoted="'+!!cited+'"><small>'+esc(webItemLabel(x))+(cited?' · 已引用':'')+'</small><b>'+esc(x.title)+'</b><p>'+esc(x.quote)+'</p><div class="lookup-tools">'+(url?goLink(url,'原始出处'):'')+(key?button('web-note',key+'|'+i,'留存原话','edit','text'):'')+'</div></article>'
 }).join('');
 const again=key?'<div class="lookup-tools">'+(rows.length?button('web-pick',key,'选摘录追问','spark','text'):'')+button('web-again',key,'换来源查','search','text')+(failed.length?button('web-retry',key,'重试有报错的平台','history','text'):'')+'</div>':'';
 return '<details class="chat-sources" data-receipt="'+esc(key)+'" '+(!rows.length?'open':'')+'><summary>'+(v.web.previous?'引用已有摘录 · ':'单次检索 · ')+esc(short(v.web.query,38))+' · '+receiptCount(v)+(failed.length?' · '+failed.length+' 个平台有提示':'')+'</summary><small>'+date(v.web.at||v.at,true)+(v.web.previous?' 检索 · 追问未重新访问平台':' 检索　各平台读取量包含未选入回答的材料。')+'</small>'+(detail?'<ul class="lookup-outcomes">'+detail+'</ul>':'')+again+chips+body+'</details>'
}
function filterWeb(box,k){
 for(const btn of box.querySelectorAll('[data-web-filter]'))btn.setAttribute('aria-pressed',String(btn.dataset.webFilter===k));
 for(const row of box.querySelectorAll('[data-web-site]'))row.hidden=!(k==='*'||(k==='cited'?row.dataset.quoted==='true':row.dataset.webSite===k))
}
document.addEventListener('click',e=>{
 const btn=e.target.closest('[data-web-filter]');if(btn)filterWeb(btn.closest('.chat-sources'),btn.dataset.webFilter)
});
function captureReceiptView(){
 const box=$('#conversation');if(!box)return;
 return {top:box.scrollTop,open:Array.from(box.querySelectorAll('.chat-sources[open]'),s=>[s.dataset.receipt,s.querySelector('[data-web-filter][aria-pressed=true]')?.dataset.webFilter||'*'])}
}
function restoreReceiptView(state){
 const box=$('#conversation');if(!state||!box)return;
 for(const d of box.querySelectorAll('.chat-sources')){
  const view=state.open.find(([id])=>id===d.dataset.receipt);
  d.open=!!view;if(view)filterWeb(d,view[1])
 }
 box.scrollTop=state.top
}
function webMessage(id){return chatHistory(chatRoom).find(m=>!m.user&&m.localId===id)}
ui['scope-review']=id=>{
 const pending=webMessage(id)?.scopeReview;
 if(pending)searchForm(pending.query,'search',false,pending.sites)
};
for(const action of ['web-again','web-retry'])ui[action]=id=>{
 const msg=webMessage(id);if(!msg?.web)return toast('请重新打开检索记录');
 const sites=receiptSites(msg).filter(s=>action==='web-again'||s.error).map(s=>s.site);
 searchForm(msg.web.query,'search',false,sites.length?sites:[...new Set(receiptRows(msg).map(x=>x.source))])
};
function originLabel(ref){
 const url=webUrl(ref.url,ref.source);
 return '<div class="note-anchor"><small>'+esc(webItemLabel(ref))+' · '+date(ref.at,true)+' 检索</small><p>'+esc(ref.title)+'</p>'+(url?goLink(url,'回到原始出处'):'')+'</div>'
}
ui['web-note']=token=>{
 const [id,i]=token.split('|'),msg=webMessage(id),x=receiptRows(msg)[Number(i)];
 if(!x)return toast('检索结果已更新，请重试');
 const parent='search:'+id+':'+i;
 const existing=db.notes.find(n=>n.parent===parent&&n.webOrigin);
 if(existing)return noteForm(parent,existing.id);
 const origin={source:x.source,kind:x.kind,title:x.title,url:webUrl(x.url,x.source),query:msg.web.query,at:msg.web.at||msg.at};
 noteForm(parent,'','个人判断',x.quote,origin)
};

function refreshEvidencePick(){
 const box=$('#web-ask');if(!box)return;
 const all=[...box.querySelectorAll('input[name=piece]')],count=all.filter(x=>x.checked).length;
 box.querySelector('[role=status]').textContent='已选 '+count+' / 6';
 for(const x of all)x.disabled=!x.checked&&count>=6;
 box.querySelector('[data-a=ask-excerpts]').disabled=!count
}
ui['web-pick']=id=>{
 const message=webMessage(id),rows=receiptRows(message);if(!rows.length)return;
 const prior=$$('.chat-sources').find(x=>x.dataset.receipt===id);
 const filter=prior?.querySelector('[data-web-filter][aria-pressed=true]')?.dataset.webFilter;
 const visited=new Set(),preferred=rows.some(x=>message.webRefs?.includes(x.id));
 const list=rows.map((x,i)=>{
  const cited=message.webRefs?.includes(x.id),checked=visited.size<6&&
   (filter&&filter!=='*'?(filter==='cited'?cited:x.source===filter):preferred?cited:!visited.has(x.source));
  if(checked)visited.add((filter&&filter!=='*')||preferred?i:x.source);
  return '<label class="quote-choice"><input name="piece" type="checkbox" value="'+i+'" '+(checked?'checked':'')+'><span><small>'+esc(webItemLabel(x))+(cited?' · 上次已引用':'')+'</small><b>'+esc(x.title)+'</b>'+esc(x.quote)+'</span></label>'
 }).join('');
 showBox('选摘录追问','<div id="web-ask" data-key="'+esc(id)+'"><p>这次只对照已有摘录。发送给对话模型的材料以此处勾选为准，不附带聊天历史、私人笔记或图片，不会发起新检索。</p>'+
 '<label for="ask-web-text">想弄清什么？</label><textarea id="ask-web-text" rows="2" maxlength="1000" placeholder="这些来源的说法有哪些分歧？"></textarea>'+
 '<div class="lookup-tools"><span role="status"></span>'+button('ask-clear','','清空选择','','text')+button('ask-compare','','比较说法','','text')+button('ask-check','','核对条件','','text')+'</div>'+
 '<div class="pick-quotes">'+list+'</div><div class="lookup-submit">'+button('ask-excerpts','','用所选摘录回答','spark','btn primary')+'</div></div>',true,true);
 refreshEvidencePick();$('#ask-web-text').focus()
};
ui['ask-clear']=()=>{for(const el of $$('#web-ask input'))el.checked=false;refreshEvidencePick()};
ui['ask-compare']=()=>{$('#ask-web-text').value='这些摘录有哪些共识和分歧？哪些说法来自不同的独立出处，哪些可能只是重复？';$('#ask-web-text').focus()};
ui['ask-check']=()=>{$('#ask-web-text').value='这些说法成立需要什么条件？逐条列出原文依据、适用范围和仍需核实的地方。';$('#ask-web-text').focus()};
document.addEventListener('change',e=>{if(e.target.matches('#web-ask input'))refreshEvidencePick()});
ui['ask-excerpts']=()=>{
 if(talking)return toast('请等待本会话的回复');
 if(db.permissions.chat==='no')return toast('对话模型权限已关闭，未发送摘录。');
 const f=$('#web-ask'),msg=webMessage(f.dataset.key),query=$('#ask-web-text').value.trim();
 if(!query){$('#ask-web-text').focus();return toast('请填写问题或选一个提问方式')}
 const rows=receiptRows(msg),items=$$('#web-ask input:checked').map(x=>rows[Number(x.value)]);
 if(!items.length||items.length>6||items.some(x=>!x))return toast('请选择 1 至 6 段现有摘录');
 const sample={query:msg.web.query,at:msg.web.at||msg.at,sites:[],records:items,previous:true};
 backBox();converse(query,[],'text',{kind:'ask-web',sample})
};

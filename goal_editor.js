// The checked option sends an explicit versioned command. Ordinary edits stay local.
const goalUpdates=new Set();
function syncGoalView(m,j){
 const id=j.goalId||'';
 if(!id||m.goalId===id)return;
 const history=j.goalHistory||[],keep=new Set(history.map(t=>t.goalId));
 const cache=m.goalEdits||{};
 const localFields=['mapChanges','routeLabels','buckets','routeOffsets','removed','ignored'];
 if(keep.has(m.goalId||''))cache[m.goalId||'']=Object.fromEntries(localFields.map(k=>[k,m[k]]));
 const restored=cache[j.restoredFrom]||{};
 m.goalEdits=Object.fromEntries(Object.entries(cache).filter(([k])=>keep.has(k)));
 const manual=(m.mapChanges||[]).filter(x=>x.custom).map(x=>({...x,parent:x.parent?.startsWith('own_')?x.parent:'root'}));
 const root=m.nodes[0];root.title=j.topic;root.manual=true;
 const local=m.nodes.filter(n=>!n.remote&&n.origin==='我');
 const ids=new Set(local.map(n=>n.id));ids.add('root');
 for(const n of local)if(n!==root&&!ids.has(n.parent))n.parent='root';
 m.nodes=[root,...local.filter(n=>n!==root)];
 for(const k of localFields)delete m[k];
 Object.assign(m,{mapChanges:manual,ignored:[]},restored);
 delete m.solution;delete m.solutionVersions;delete m.overview;delete m.serverVersion;delete m.proposal;delete m.requestedRestore;
 Object.assign(m,{goalId:id,name:j.topic,displayTitle:true,edit:(m.edit||0)+1,at:now(),savedPositions:{}});
 m.journal.unshift({at:now(),note:'研究目标 · '+j.topic});
 undoMaps.delete(m.id);views.delete(m.id);editStates.delete(m.id)
}
function goalControls(m,chat=false){
 const j=runs.get(m.id);if(!isDesk||!m.live||!j)return m.live?'<small>后台尚未连接，此处只改导图标题。</small>':'';
 const paused=j.status==='paused'||background?.paused;
 return `<section class="goal-choice">
 <label><input type="checkbox" name="syncGoal"> 同步修改研究目标</label>
 <small>当前目标　${esc(j.topic)}</small>
 <small class="goal-local">不勾选时只改标题，研究方向保持不变。</small>
 <small class="goal-sync">新标题会作为公开研究问题。重新规划路线，旧资料和线索按新问题复核，保留最近两个研究版本。首轮免费，后续复核与探索按设置计数。${paused?'当前暂停，恢复后再开始。':'保存后按新问题研究。'}追踪开关不变。</small>
 ${!chat&&j.goalHistory?.length?'<details><summary>恢复以前的研究目标</summary>'+j.goalHistory.map(h=>row('goal-restore',h.version,h.topic,'恢复此版本 · '+date(h.at,true),'history')).join('')+'</details>':''}
 <small class="goal-error" role="alert"></small></section>`
}
async function changeGoal(op,version=''){
 const m=mapByKey(op.map),j=runs.get(op.map);
 if(!j||!m||op.node!=='root'||changeStamp(m)!==op.stamp||j.topic!==op.topic||(j.goalId||'')!==op.goalId)
  throw Error('课题已经变化，请重新选择。');
 if(goalUpdates.has(m.id))throw Error('正在保存，请稍候。');
 const topic=version?j.goalHistory.find(v=>v.version===version)?.topic:op.title?.trim().replace(/\s+/g,' ');
 if(!topic||!version&&topic.length>160)throw Error('同步研究目标时，标题请填写 1 至 160 字。');
 if(!version&&topic===j.topic)return commitBranch({...op,title:topic});
 if(!version&&(db.permissions.research==='ask'||j.status!=='paused'&&db.permissions.research==='no')&&
    !confirm('将「'+topic+'」作为新的公开研究问题？会保留原材料，按研究权限和额度设置运行。'))return '';
 if(version&&!confirm('恢复到「'+topic+'」的研究计划和材料归类？当前版本将保留，暂停与追踪开关保持不变。'))return '';
 goalUpdates.add(m.id);
 try{
  const data=await live(version?'goal-restore':'goal-change',{id:m.id,topic,version,expectedTopic:j.topic,expectedGoal:op.goalId,expectedStatus:j.status});
  const fresh=runs.get(m.id);
  if(!data||fresh?.topic!==topic||!fresh.goalId||fresh.goalId===op.goalId)throw Error(linkFault||'没有收到后台保存回执，请刷新后核对。');
  if(page==='mind')mindPage();
  return (version?'已恢复研究目标':'标题和研究目标已同步')+' · '+topic+(fresh.status==='paused'?'（仍然暂停）':'')+(memory?' · 本机编辑缓存未写入，请先备份':'')
 }finally{goalUpdates.delete(m.id)}
}
ui['goal-restore']=version=>submitBranch(false,version);

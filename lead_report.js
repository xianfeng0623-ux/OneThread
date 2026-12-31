function evidenceState(r){
 const f=r.features||{};
 if(f.evidence==='question'){
  if(f.question)return '仅有提问，尚待核实';
  if(f.listed)return '仅在名单中提及';
  return '仅有线索，尚待核实'
 }
 return ({none:'尚无支持材料',claim:'只有转述或摘要',single:'一份直接记录',conflict:'材料有分歧'}[f.evidence]||r.evidence||'待核实')
}
function leadReportV3(b){
 const r=b.rating,f=r.features,adj=Math.min(100,r.priority+5*Number(!!b.recommended));
 const prior=r.evaluatedAt?b.previousAssessment:([3,4].includes(b.initialRating?.version)?b.initialRating:b.previousAssessment);
 const tier=r.tier?'<h3>'+esc(r.tier+' · '+r.tierLabel+(f.secondRead?' · '+(f.firstTier?'初评 '+f.firstTier+'，复核 '+f.suggested:'已独立复核'):''))+'</h3><p>'+esc((f.suggested&&f.suggested!==r.tier?'模型建议 '+f.suggested+'，按规则归入 '+r.tier+'。':'')+r.tierReason)+'</p>'+(r.investigation&&['S','A','B'].includes(r.tier)?'<p><b>再查一次能弄清什么</b>　'+esc(r.investigation)+'</p>':''):'';
 const metric=(title,num,old)=>'<div><small>'+title+'</small><strong>'+Number(num)+'</strong>'+(old!=null?'<small>复评前 '+Number(old)+'</small>':'')+'</div>';
 const axes=[['fit','长期相关',20],['answer','问题贡献',15],['gain','知识增量',30],['branch','发散潜力',20],['use','决策作用',15]];
 const actions={preview:'先补查已有资料，必要时看公开摘要',deepen:'深入调查',watch:'暂存，等新材料再评',archive:'仅保留出处',manual:'已手动优先'};
 const action=b.status==='pending'?'待定 · 等待研究决策官':b.status==='complete'?'已完成，本次评分不会重启调查':b.status==='ignored'?'已忽略，未重新入队':b.status==='archive'?'已移出队列 · '+(actions[b.decision]||'仅保留出处'):actions[b.decision]||leadState(b);
 const rows=axes.map(([key,title,w])=>'<div class="lead-axis"><span>'+title+'</span><i><b style="width:'+20*r.scores[key]+'%"></b></i><span>'+r.scores[key]+'/5</span></div>').join('');
 const proof=(b.preview?.refs||[]).map(x=>x.local?refCard(x):'<blockquote>'+esc(x.quote)+' '+goLink(x.url,'公开摘要')+'</blockquote>').join('');
 return '<section class="lead-report"><small>'+esc((r.world?'全局探索':'问题研究')+' · '+(r.evaluatedAt?'Agent 复评 '+date(r.evaluatedAt,true):b.preview?'预探索复评':'初评'))+'</small>'+
 tier+'<div class="tri-score discovery-scores">'+metric('研究价值',r.points,prior?.points)+metric('辅助参考',adj,prior?.priority)+'</div>'+
 '<b>'+esc(action)+'</b><p>'+esc([r.novelty,r.methodName?'对照「'+r.methodName+'」':'',r.role].filter(Boolean).join(' · '))+'</p>'+
 '<p>'+esc(['instance','repeat'].includes(f.novelty)?'与已知办法相比，暂未发现新的关键条件。':r.reason+'。')+esc(r.notes.join('。'))+'</p>'+
 '<p><b>证据状态</b>　'+esc(evidenceState(r))+'。'+(r.tier==='A'||r.tier==='S'?'这里说明相关说法有多少材料支持，新概念可以先调查。':'')+'</p>'+(r.delta?'<blockquote>'+esc(r.delta)+'</blockquote>':'')+
 '<details><summary>如何使用评分</summary><p>这些分数只解释初筛时看到的信息。主管按目标、已有结论与调查缺口横向比较，不按分数派工。</p>'+rows+'</details></section>'+
 (proof?'<details><summary>查看预探索依据</summary>'+proof+'</details>':'')
}

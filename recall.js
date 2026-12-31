function thoughtCard(s){
 if(!s)return '';
 return `<details class="recall-block"><summary>语境解释与其他可能性</summary>
 <p>${esc(s.meaning)}</p>${s.alternative?`<small>另一种解释</small><p>${esc(s.alternative)}</p>`:''}
 ${s.mechanism?`<small>可能的原理</small><p>${esc(s.mechanism)}</p>`:''}
 ${(s.uses||[]).map(t=>`<p>· ${esc(t)}</p>`).join('')}
 <small>${esc(s.uncertain)}　以上为模型推测。</small></details>`
}
function returnList(j,compact=false){
 const all=j.routes.filter(b=>b.bridge&&publicRoute(b)).sort((a,b)=>(b.bridge.checked||b.bridge.at)-(a.bridge.checked||a.bridge.at));
 if(!all.length)return '';
 const items=all.slice(0,compact?2:all.length).map(b=>row('route-info',j.id+'|'+b.id,b.bridge.label,
  (b.status==='complete'?b.bridge.state:routeState(b))+' · '+short(b.bridge.hypothesis,compact?60:150),'route')).join('');
 return `<section class="recall-block"><div class="hrow"><h3>回溯研究　${all.length}</h3>${compact?button('recalls',j.id,'查看全部','next','text'):''}</div>${items}</section>`
}
function returnDetails(j,b){
 const h=b.bridge;
 if(!h)return '';
 const source=runs.get(h.job),origin=source?.routes.find(r=>r.id===h.origin);
 const anchor=byId['online'+h.knowledge];
 const k=j.id+'|'+b.id;
 const found=j.findings.filter(f=>f.route===b.id);
 const ready=!!h.checked;
 return `<section class="recall-block">
 <div class="hrow"><h3>待检验的假设</h3>${tag(h.state)}</div>
 <p>${esc(h.hypothesis)}</p><small>为什么回到这个问题</small><p>${esc(h.reason)}</p>
 <small>什么情况下不成立</small><p>${esc(h.counter)}</p>
 ${h.variant?`<small>备选解释 · 仍需核对</small><p>${esc(h.variant.alternative)}</p><small>如何区分</small><p>${esc(h.variant.contrast)}</p>`:''}
 ${anchor?row('evidence',anchor.id,'关联旧知识 · '+anchor.name,anchor.question):''}
 ${thoughtCard(h.meaning)}</section>
 <div class="buttons">${origin?button('route-info',h.job+'|'+origin.id,'发现它的原分支','route'):''}${button('job-sky',k,'在星图定位','orbit')}${!j.auto&&b.rnd?button('focus-return',k,'回到原图','branch'):''}${button('job',j.id,'探索进度','research')}</div>
 <h3>补充检索</h3><div class="chips">${h.queries.map((q,i)=>tag((i+1)+'　'+q,'quiet')).join('')}</div>
 <p>${esc(b.hint)}</p>
 ${h.lastReview?`<p>第 ${h.lastReview.rounds.join('、')} 次复查 · ${h.lastReview.rows} 条新材料　${esc(h.lastReview.gap)}</p>`:''}
 ${ready?`<small>第 ${(h.evidenceRounds||h.rounds).join('、')} 次检索　·　${esc(h.sites.map(s=>platforms[s]||s).join('、')||'暂无可用来源')}　·　新材料 ${h.checkedRows} 条　·　送审 ${h.readSamples} 段</small>
 <div class="recall-block"><h3>核查结果　${esc(h.state)}</h3><p>${esc(h.gap)}</p>
 ${h.audit?`<details><summary>判断依据</summary><p>${esc(h.audit)}</p></details>`:''}</div>`:''}
 ${found.length?`<h3>补入原问题的判断</h3>${found.map(f=>row('evidence','online'+f.id,f.name,f.state+' · '+f.statement)).join('')}`:''}
 ${h.support.length?`<details><summary>支持假设的摘录 · ${h.support.length}</summary>${h.support.map(refCard).join('')}</details>`:''}
 ${h.against.length?`<details><summary>相反的摘录 · ${h.against.length}</summary>${h.against.map(refCard).join('')}</details>`:''}
 <details><summary>最早的线索 · 仅作来路记录</summary>${refCard(b.ref)}</details>
 <div class="buttons">${button('recalls',j.id,'全部回溯','history')}${b.status==='running'?'':button('priority',k,'优先补查','spark')}</div>`
}
function sourceConnections(x){
 if(!x)return '';
 return thoughtCard(x.sense)+(x.returns||[]).map(t=>{
  const j=runs.get(t.job),b=j?.routes.find(b=>b.id===t.route);
  return b&&publicRoute(b)?row('route-info',t.job+'|'+t.route,'回到旧问题 · '+short(j.topic,36),b.bridge?.hypothesis||b.hint,'route'):''
 }).join('')
}
ui.recalls=id=>{
 const j=runs.get(id);if(!j)return;
 showBox('新线索带回的研究',`<h3>${esc(j.topic)}</h3><p>原话用于解释发现路径。假设和补查得到的证据分开保存。</p>${returnList(j)}`,true,true)
};
ui['focus-return']=k=>{
 const [id,route]=k.split('|');ui['open-map'](id);
 const m=activeMind(),target=nodeBy(m,route);
 if(!target)return toast('此卡片已被移除或尚未同步');
 if(m.live||m.solution)return explainPlanCard('card_'+route);
 selected=route;delete m.overview;
 let p=target;
 while(p){p.fold=false;p=nodeBy(m,p.parent)}
 const el=$('#board'),group=treeCoordinates(m).filter(v=>[route,target.parent].includes(v.n.id)||v.n.parent===route);
 const xs=group.map(v=>v.x),ys=group.map(v=>v.y);
 const l=Math.min(...xs),r=Math.max(...xs)+212,t=Math.min(...ys),b=Math.max(...ys)+98;
 const z=clamp(Math.min((el.clientWidth-92)/(r-l),(el.clientHeight-88)/(b-t)),.23,1);
 m.camera={x:el.clientWidth/2-(l+r)*z/2,y:el.clientHeight/2-(t+b)*z/2,z};
 drawBoard();save()
};

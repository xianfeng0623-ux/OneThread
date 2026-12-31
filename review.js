const outcomes=['待核对','仅见单一来源','有独立印证','存在分歧','已过时或待复查'];
function reviewRows(open=false){
 const rows=Object.entries(db.reviews).filter(([id,arr])=>byId[id]&&arr.length&&(!open||[0,3,4].includes(arr[0].state))).sort((a,b)=>b[1][0].at-a[1][0].at);
 return rows.slice(0,open?5:rows.length).map(([id,arr])=>row('evidence',id,byId[id].name+' · '+outcomes[arr[0].state],arr[0].note)).join('')||'<p>暂无'+(open?'待处理的':'')+'核对记录。从知识档案的「核对」进入。</p>'
}
function reviewBlock(e){
 const arr=db.reviews[e.id]||[],r=arr[0],compare=byId[r?.other];
 return `<section class="review-line"><div class="hrow"><h3>${esc(outcomes[r?.state||0])} ${r?tag('个人核对','quiet'):''}</h3><div class="buttons">${arr.length>1?button('review-old',e.id,'前两版','history','text'):''}${button('review',e.id,'核对','edit','text')}</div></div>
 ${r?`<p>${esc(r.note)}</p>${r.scope?'<p>适用环境　'+esc(r.scope)+'</p>':''}${r.needed?'<p>尚缺　'+esc(r.needed)+'</p>':''}<small>${date(r.at,true)}　${compare?(sourceID(e)===sourceID(compare)?'同一出处，不能独立印证':'不同出处，仍需辨别是否转载'):'暂未关联另一份摘录'}</small>${compare?row('evidence',compare.id,compare.name+' · '+compare.kind,compare.claim):''}`:'<p>原话能定位，内容仍需结合其他来源核实。</p>'}</section>`
}
function saveReview(id,item){
 let versions=db.reviews[id]||[];
 db.reviews[id]=[{...item,at:now()},...versions].slice(0,3);
 cue(['mark','mark','stamp','doubt','doubt'][item.state]);
 log('核对 · '+byId[id].name+' · '+outcomes[item.state]);
 closeDialog();if(page==='study'||page==='day')refresh();evidenceBox(id)
}
ui['review-list']=()=>showBox('核对记录',reviewRows(),false,true);
ui.review=id=>{
 const r=db.reviews[id]?.[0],n=byId[id];
 const refs=prioritizedRefs(n);
 manageForm('check-evidence','核对「'+n.name+'」',`<blockquote>${esc(n.claim)}</blockquote><label>核对状态<select name="state">${outcomes.map((s,i)=>option(i,s,r?.state??0)).join('')}</select></label>
 <label>筛选对照材料<input type="search" id="peer-search" placeholder="输入关键词缩小范围"></label><label>另一份依据或反例<select name="other">${option('','暂不关联',r?.other)+refs.map(e=>option(e.id,e.name+' · '+videos[e.bv].author+' · '+short(e.claim,29),r?.other)).join('')}</select></label>
 <div id="peer"></div>${input('我的理解','note',r?.note||'',true)+input('适用环境','scope',r?.scope,false,false)+input('还缺什么证据','needed',r?.needed,false,false)}<p>你的核对记录独立于原始摘录。不同作者也可能引用同一来源。</p>`,id,'确认并保存');
 const el=$('#check-evidence [name="other"]');$('#peer-search').oninput=e=>{for(const o of el.options)o.hidden=!!o.value&&!match(o.text,e.target.value)};(el.onchange=()=>{const v=byId[el.value];$('#peer').innerHTML=v?`<blockquote>${esc(v.claim)}<small>${esc(videos[v.bv].title)}</small></blockquote>${goLink(v.url,'查看对照原文')}`:''})()
};
document.addEventListener('submit',e=>{
 if(e.target.id!=='check-evidence')return;
 const id=e.target.dataset.key,values=Object.fromEntries(new FormData(e.target)),state=+values.state;
 if(!values.note.trim())return;
 if(state===2&&(!byId[values.other]||sourceID(byId[values.other])===sourceID(byId[id]))){alert('请关联来自不同出处且能独立追溯的依据。');return}
 if(state===2&&!confirm('确认两份材料来源独立，时间与适用条件可以比较？'))return;
 if(state===3&&!confirm('保留原文并将这条分歧加入研究台的待核对记录？'))return;
 saveReview(id,{...values,state})
});
ui['review-old']=id=>showBox('核对历史',db.reviews[id].map((r,i)=>`<section class="panel pad"><small>${i?'前 '+i+' 版':'当前版'}　·　${date(r.at,true)}</small><h3>${esc(outcomes[r.state])}</h3><p>${esc(r.note)}</p>${i?button('review-restore',id+'|'+i,'恢复此版','history','text'):''}</section>`).join(''),false,true);
ui['review-restore']=value=>{const [id,k]=value.split('|');if(confirm('确认恢复所选版本？将保留当前记录作为上一版。'))saveReview(id,db.reviews[id][k])};

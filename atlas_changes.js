// Corrections change the atlas only. No evidence, research status or goals are edited.
function atlasPendingButton(){
 return atlasView.proposal?button('atlas-preview',atlasView.proposal,'待确认 · '+atlasView.countChanges+' 项','history'):''
}
function atlasActions(entry){
 if(!isDesk||!background?.resident)return '';
 const pinned=atlasView.pins?.includes(entry.name);
 return '<div class="buttons">'+(pinned?'<small>手工固定</small>':'')+
  (atlasPendingButton()||button('atlas-correct',entry.id,'纠正分类','edit','text'))+
  button('atlas-dialog','','分类版本','history','text')+'</div>'
}
function atlasNames(paths){
 return paths?.length?paths.map(path=>path.join(' › ')).join('　·　'):'无地图归属'
}
ui['atlas-preview']=async proposal=>{
 const knownAtlas=atlasView.id;
 const data=await live('atlas-preview',{proposal,knownAtlas});
 if(!data?.changes)return;
 const decision=JSON.stringify([proposal,knownAtlas]);
 showBox('核对地图变化',`<small>${esc(date(data.at,true))}　·　${data.changes.length} 项</small>
 <p>${esc(data.summary)}</p><p>确认后才改变位置。原文、个人笔记和课题进度保持原样。</p>
 <div class="atlas-diff">${data.changes.map(x=>`<section><b>${esc(x.name)}</b>
 <small>原位置　${esc(atlasNames(x.old))}</small><p>新位置　${esc(atlasNames(x.new))}</p></section>`).join('')}</div>
 <div class="buttons">${button('atlas-apply',decision,'应用这批变化','ok','btn primary')}
 ${button('atlas-discard',decision,'放弃这批变化')}${button('back','','稍后决定')}</div>`,true,true)
};
for(const [act,accept] of [['atlas-apply',true],['atlas-discard',false]])ui[act]=async raw=>{
 const [proposal,knownAtlas]=JSON.parse(raw);
 const d=await live('atlas-resolve',{proposal,knownAtlas,accept});
 if(d?.atlas){closeDialog();toast(accept?'已确认地图变更，可从分类版本恢复':'已保留原分类')}
};
ui['atlas-correct']=async id=>{
 const entry=byId[id];if(!entry)return toast('资料已有变化，请刷新');
 const name=entry.name,knownAtlas=atlasView.id;
 const info=await live('atlas-suggest',{name,knownAtlas});
 if(!info?.paths)return;
 const existing=displayPaths(entry),key=JSON.stringify([name,knownAtlas,info.stamp]);
 const same=evidence.filter(v=>v.name===name).length;
 showBox('纠正分类',`<h3>${esc(name)}</h3><small>当前　${esc(atlasNames(existing))}</small>
 <p>这会调整本空间同名概念的主位置（${same} 条摘录），保留其他领域的入口。仅用于分类，原判断和证据保持原样。</p>
 <label>新位置，用 › 分隔层级<input id="atlas-path" value="${esc(existing[0].join(' › '))}" maxlength="4096"></label>
 <p>保存后固定位置，自动整理将跳过它。${info.pinned?'解除固定后，下次整理可重新分类。':''}</p>
 ${info.group.length?`<details><summary>原来在同一分支的 ${info.group.length} 个概念 · 可选</summary>
 <p>这些概念也可能需要复查。只移动你勾选的项目。</p><div class="atlas-diff">${info.group.map(x=>`<label class="setting"><input type="checkbox" name="atlas-also" value="${esc(x.name)}">${esc(x.name)}</label>`).join('')}</div></details>`:''}
 <div class="buttons">${button('atlas-check',key,'预览变化','edit','btn primary')}${info.pinned?button('atlas-release',key,'解除固定'):''}</div><section id="atlas-checklist"></section>`,true,true)
};
function atlasSelection(key,release=false){
 const [name,knownAtlas,stamp]=JSON.parse(key);
 const path=$('#atlas-path').value.split('›').map(s=>s.trim());
 const also=release?[]:$$('#dialog [name="atlas-also"]:checked').map(x=>x.value);
 return {name,knownAtlas,stamp,path,also,release}
}
ui['atlas-check']=key=>{
 const data=atlasSelection(key);
 if(data.path.some(p=>!p))return toast('每级都要有领域名');
 const list=[data.name,...data.also];
 $('#atlas-checklist').innerHTML=`<h3>将固定 ${list.length} 个概念</h3><p>${esc(list.join('、'))}</p>
 <p>新位置　${esc(data.path.join(' › '))}</p>${button('atlas-confirm',JSON.stringify(data),'确认并固定','ok','btn primary')}`
};
async function atlasSave(data){
 const result=await live('atlas-correct',data);
 if(result?.atlas){closeDialog();toast(data.release?'已解除固定':'已保存分类，原文和判断未改动')}
}
ui['atlas-confirm']=raw=>{
 const data=JSON.parse(raw),key=JSON.stringify([data.name,data.knownAtlas,data.stamp]);
 if(JSON.stringify(atlasSelection(key))!==raw)return toast('选项已变化，请重新预览');
 return atlasSave(data)
};
ui['atlas-release']=key=>atlasSave(atlasSelection(key,true));

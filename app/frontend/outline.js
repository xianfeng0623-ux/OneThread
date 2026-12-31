// Local outline navigation uses the same edited node tree as the card canvas.
function mapOutline(m){
 const live=m.live||m.solution,tree=live?planIndex(m):null,rows=[];
 function visit(n,level,route){
  const children=live?primaryItems(n):m.nodes.filter(c=>c.parent===n.id);
  if(n.id!=='root')rows.push({n,level,route,has:!!children.length});
  for(const k of children)visit(k,level+1,n.id==='root'?k.id:route)
 }
 visit(tree?.root||m.nodes[0],0,'');return rows
}
function outlineDialog(){
 const m=activeMind(),rows=mapOutline(m),live=m.live||m.solution;
 showBox('导图大纲','<div class="hrow"><b>'+esc(m.name)+'</b>'+button('outline-md','','导出 Markmap','download','text')+'</div><input type="search" id="outline-query" placeholder="搜索路线或节点，回车定位"><div class="outline-rows"></div>',true);
 const field=$('#outline-query');
 function fill(){
  const q=field.value.trim();
  $('.outline-rows').innerHTML=rows.filter(r=>!q||match(r.n.title+' '+r.n.desc,q)).map(({n,level,has})=>
    '<div style="--depth:'+Math.min(6,level-1)+'">'+button('outline-jump',n.id,n.title,'','text')+(live&&level===1&&has?button('outline-focus',n.id,'只看这支','locate','text'):'')+'</div>').join('')||'<p>没有匹配的节点。</p>'
 }
 fill();field.focus();field.oninput=fill;
 field.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();$('.outline-rows button')?.click()}}
}
ui['outline']=outlineDialog;
ui['outline-md']=()=>{
 const m=activeMind(),plain=s=>String(s).replace(/[\r\n]+/g,' ').replace(/[\\*_\[\]<>\x60]/g,'\\$&');
 const lines=['---','markmap:','  initialExpandLevel: 1','---','# '+plain(m.name),''];
 for(const {n,level} of mapOutline(m))lines.push('  '.repeat(level-1)+'- '+plain(n.title));
 download('一线千寻大纲-'+m.id+'.md',lines.join('\n'))
};
ui['outline-jump']=id=>{
 const m=activeMind();closeDialog();
 if(!m.live&&!m.solution){selected=id;mindPage();return}
 const {v,index}=currentView();let n=index.get(id);if(!n)return;
 v.expanded.clear();v.spot=id;
 if(n.parent==='root')v.expanded.add(id);
 while(n.parent&&n.parent!=='root'){v.expanded.add(n.parent);n=index.get(n.parent)}
 v.only=n.id;v.locating=id;mindPage()
};
ui['outline-focus']=id=>ui['outline-jump'](id);
ui['outline-all']=()=>{
 const {v}=currentView();delete v.only;delete v.spot;v.expanded.clear();mindPage()
};
function outlineSelect(v,camera,board,coords){
 const selected=v.locating;
 if(!selected)return;
 delete v.locating;
 const point=coords.find(p=>p.n.id===selected);if(!point)return;
 const card=$$('#sheet .plan-card').find(c=>c.dataset.card===selected);
 const z=Math.max(.85,camera.z);
 camera.x=board.clientWidth/2-(point.x+(card?.offsetWidth||220)/2)*z;
 camera.y=board.clientHeight/2-(point.y+(card?.offsetHeight||100)/2)*z;
 camera.z=z
}
document.addEventListener('keydown',e=>{
 if(page!=='mind'||dlg.open||!activeMind()||e.isComposing)return;
 if(e.key==='Escape'&&viewFor(activeMind()).only){e.stopImmediatePropagation();e.preventDefault();ui['outline-all']()}
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='f'){e.preventDefault();outlineDialog()}
},true);

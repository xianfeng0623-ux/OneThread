function effectiveLayout(m){
 if(['right','radial'].includes(m.orientation))return m.orientation;
 const el=$('#board'),w=el?.clientWidth||1100,h=el?.clientHeight||680;
 const levels=[],lookup=new Map(m.nodes.map(n=>[n.id,n])),depths=new Map([['root',0]]);
 function depth(n){
  if(depths.has(n.id))return depths.get(n.id);
  const p=lookup.get(n.parent),v=p?depth(p)+1:0;
  depths.set(n.id,v);return v
 }
 for(const n of m.nodes){const d=depth(n);levels[d]=(levels[d]||0)+1}
 const breadth=Math.max(...levels),pressure=Math.max((levels.length*268-56)/Math.max(w-60,300),(breadth*124-26)/Math.max(h-65,275));
 return m.nodes.length>=15||m.nodes.length>=7&&(breadth>=6||pressure>1.42)?'radial':'right'
}
function offsetKeys(m){return m.shown==='radial'?['rx','ry']:['dx','dy']}
function treeCoordinates(m){
 const chosen=effectiveLayout(m),radial=chosen==='radial';
 if(m.shown!==chosen){m.camera=null;m.shown=chosen}
 const [dx,dy]=offsetKeys(m),coords=[],pool=new Map();
 for(const n of m.nodes){if(!pool.has(n.parent))pool.set(n.parent,[]);pool.get(n.parent).push(n)}
 let leaf=0;
 const walk=(n,depth=0,branch=0)=>{
  const kids=n.fold?[]:pool.get(n.id)||[],begin=leaf;
  const children=kids.map((kid,j)=>walk(kid,depth+1,depth?branch:j));
  if(!children.length)leaf++;
  const v={n,x:depth*268,y:kids.length?(children[0].y+children.at(-1).y)/2:124*begin,depth,branch,kids:pool.get(n.id)?.length||0,sector:(begin+leaf)/2};
  coords.push(v);return v
 };
 walk(m.nodes[0]);
 if(radial){
  const levels=[];
  for(const v of coords){
   const angle=2*Math.PI*(v.sector-.5)/leaf-Math.PI*.5;
   v.u=Math.cos(angle);v.v=Math.sin(angle);(levels[v.depth]??=[]).push(v)
  }
  let ring=0;
  const aspect=($('#board')?.clientWidth||1100)/($('#board')?.clientHeight||680);
  const sx=258*clamp(aspect/2,1,1.3),sy=134*clamp(1.4/aspect,1,1.45);
  for(const [depth,points] of levels.entries()){
   if(depth){
    ring+=1.44;
    for(const [i,p] of points.entries())if(points.length>1){
     const q=points[(i+1)%points.length];
     ring=Math.max(ring,1/Math.max(Math.abs(p.u-q.u),Math.abs(p.v-q.v)))
    }
   }
   for(const p of points){p.x=p.u*sx*ring;p.y=p.v*sy*ring}
  }
 }
 return coords.map(v=>({...v,x:v.x+(v.n[dx]||0),y:v.y+(v.n[dy]||0)}))
}
// The card geometry matches treeCoordinates. The plate is anchored to the question, not the viewport.
const clueInks=[
 ['#f3c16c','#815017'],['#71cfbe','#1c655e'],['#ff9478','#a13f2c'],
 ['#86bdec','#265786'],['#c9a6e4','#714984'],['#bbce86','#596629'],['#ea9ab1','#8b3b5b']
];
function cluePalette(i,root=false){
 if(root)return '--wire:#ffc875;--branch:#ffe2a9';
 const [wire,ink]=clueInks[i%clueInks.length];
 return `--wire:${wire};--branch:${ink}`
}
function caseBoardTitle(m){
 return `<div class="case-title"><small>调查档案　/　${fileNumber(m.id)}</small>${mapHeading(m)}</div>`
}
function casePin(point,number){
 return `<i class="case-pin" aria-hidden="true"></i>${point.depth===1?`<i class="case-tab" aria-hidden="true">${String(number+1).padStart(2,'0')}</i>`:''}`
}
function caseFace(board,z){
 if(board.classList.contains('answer-board')&&matchMedia('(max-width:670px)').matches)z=1;
 board.classList.toggle('distant',z<.8);
 board.classList.toggle('miniature',z<.69)
}
function wireGeometry(a,b,radial){
 const x=a.x+106,y=a.y+49,u=b.x+106,v=b.y+49;
 const wide=Math.abs(u-x),tall=Math.abs(v-y);
 // Leave the short edge for neighbours in a column. Vertical ports are reserved for stacked cards.
 const vertical=radial&&wide<240&&tall>=110;
 const from=vertical?y:x,to=vertical?v:u,cross=vertical?x:y,end=vertical?u:v;
 const d=to>=from?1:-1,r=end>=cross?1:-1,h=vertical?49:106;
 const l=from+d*h,t=to-d*h,mid=(t+l)/2;
 const f=(ax,bx)=>vertical?bx+' '+ax:ax+' '+bx;
 const port=Math.min(9,Math.max(0,(Math.abs(to-from)-2*h)/5));
 const k=Math.max(0,Math.min(16,(Math.abs(to-from)-2*h)/2-port,Math.abs(end-cross)/2));
 const bend=`L${f(mid-k*d,cross)} L${f(mid,cross+k*r)} L${f(mid,end-k*r)} L${f(mid+k*d,end)}`;
 const path=`M${f(l,cross)} ${k>1?bend:''} L${f(t,end)}`;
 const node=(ax,bx)=>vertical?[bx,ax]:[ax,bx];
 return {path,ports:[node(l+port*d,cross),node(t-port*d,end)]}
}
function moveWire(el,a,b,radial){
 if(!el)return;
 const {path,ports}=wireGeometry(a,b,radial);
 el.querySelectorAll('path').forEach(p=>p.setAttribute('d',path));
 el.querySelectorAll('g').forEach((socket,i)=>socket.setAttribute('transform','translate('+ports[i].join(' ')+')'))
}
function cluePath(a,b,radial){
 const {path,ports}=wireGeometry(a,b,radial);
 const socket=([x,y])=>`<g transform="translate(${x} ${y})"><circle r="4.6" fill="#0c2334" stroke="currentColor" stroke-width="1.2"/><circle r="2" fill="#ffe2a5"/></g>`;
 return `<g class="case-wire" data-to="${esc(b.n.id)}" style="color:var(--wire);${cluePalette(b.branch)}">
 <path stroke="#04101e" stroke-opacity=".8" stroke-width="4" d="${path}"/>
 <path stroke="currentColor" stroke-linejoin="round" stroke-width="1.9" d="${path}"/>
 ${ports.map(socket).join('')}</g>`
}
// First use spare space on the left, then allow a taller bottom margin if necessary.
function clearZoomControl(board,coords,camera){
 const tool=board.querySelector('.boardScale');
 if(!tool?.offsetHeight)return;
 const right=board.clientWidth-Math.max(150,tool.offsetWidth)-33;
 const bottom=board.clientHeight-tool.offsetHeight-33;
 const {x,y,z}=camera;
 const low=coords.filter(p=>y+(p.y+98)*z>bottom);
 if(!low.length)return;
 const dx=x+(Math.max(...low.map(p=>p.x))+212)*z-right;
 if(dx<=0)return;
 if(x+Math.min(...coords.map(p=>p.x))*z-dx>=24){camera.x-=dx;return}
 const top=Math.min(...coords.map(p=>p.y)),h=Math.max(...coords.map(p=>p.y))+98-top;
 const scale=Math.min(z,Math.max(1,bottom-26)/h);
 camera.z=scale;
 camera.x=board.clientWidth/2+(x-board.clientWidth/2)*scale/z;
 camera.y=bottom-(top+h)*scale
}
const casePlate=(()=>{
 const ring=(r,attr='')=>`<circle r="${r}" ${attr}/>`;
 let ticks='';
 for(let i=0;i<120;i++){
  const major=i%10===0;
  ticks+=`<g transform="rotate(${i*3})"><path d="M0 -151V-${major?139:i%5===0?143:147}" stroke-width="${major?1.5:.85}"/>${major?'<path d="M-3 -156L0 -160L3 -156L0 -152Z" fill="#d9b574"/><path d="M0 -134V-89" opacity=".34"/>':''}</g>`
 }
 return `<g class="case-dial" stroke="#d1aa6f">${ring(166,'stroke-dasharray="2 8" opacity=".55"')}${ring(155)}${ring(152)}${ticks}${ring(137)}${ring(133,'opacity=".55"')}${ring(121,'stroke-dasharray="6 4" opacity=".45"')}${ring(96)}${ring(90,'stroke-width="4" stroke="#60889b"')}${ring(84)}${ring(76,'stroke-dasharray="1 3" stroke-width="7"')}
 <path d="M0 -183V183M-182 0H182" opacity=".48"/>
 <path d="M-8 -111L0 -141L8 -111L0 -93Z M-8 111L0 141L8 111L0 93Z" fill="#0c2232"/><path d="M0 -139V-94L-7 -111ZM0 139V94L7 111Z" fill="#cfb67d"/>
 <circle cy="-111" r="4" fill="#ffe3a0"/><circle cy="111" r="4" fill="#ffe3a0"/></g>`
})();
function caseLines(root,lines){
 return `<svg aria-hidden="true" class="case-lines" width="1" height="1" fill="none">
 <g transform="translate(${root.x+106} ${root.y+49})">${casePlate}</g>${lines}</svg>`
}
// Highlight only the current family. In dense views, the line to the question remains easy to follow.
function caseTrace(board,coords){
 const links=new Map(coords.map(p=>[p.n.id,p.n.parent]));
 const cards=new Map([...board.querySelectorAll('[data-card]')].map(el=>[el.dataset.card,el]));
 const wires=new Map([...board.querySelectorAll('[data-to]')].map(el=>[el.dataset.to,el]));
 const status=board.nextElementSibling?.querySelector('#mindStatus+small');
 const hint=status&&(status.dataset.hint??=status.textContent);
 if(status)status.textContent=hint;
 let last,marked=[];
 function trace(el){
  const id=el?.closest?.('[data-card]')?.dataset.card;
  if(last===id)return;
  last=id;
  marked.forEach(el=>el.classList.remove('on-trace'));marked=[];
  board.classList.toggle('tracing',!!id&&id!=='root');
  if(status&&board.clientWidth>670){
   const title=k=>cards.get(k)?.querySelector('b')?.textContent;
   const parent=links.get(id);
   status.textContent=!id?hint:(parent&&parent!=='root'?title(parent)+'  ›  ':'')+title(id)
  }
  if(!id||id==='root')return;
  for(let k=id;k&&cards.has(k);k=links.get(k)){
   marked.push(cards.get(k));
   if(wires.has(k))marked.push(wires.get(k))
  }
  for(const [child,parent] of links)if(parent===id&&wires.has(child))marked.push(wires.get(child));
  marked.forEach(el=>el.classList.add('on-trace'))
 }
 board.classList.remove('tracing');
 board.onpointerover=e=>trace(e.target);
 board.onpointerleave=()=>trace(null);
 board.onfocusin=e=>trace(e.target);
 board.onfocusout=e=>trace(e.relatedTarget)
}

function layoutLabel(m){return (m.orientation&&m.orientation!=='auto'?'':'自动 · ')+(m.shown==='radial'?'中心发散':'向右展开')}
ui['choose-layout']=()=>{
 const m=activeMind();
 showBox('导图布局',`<p>仅调整这张图。两种布局分别保留手动拖动的位置。</p>${[['auto','自动判断','结合内容量、同层分支数和画布大小'],['right','向右展开','把问题放在左边，向右阅读'],['radial','中心发散','问题居中，向四周展开分支']].map(([v,title,sub])=>row('set-layout',v,title,sub,(m.orientation||'auto')===v?'ok':'next')).join('')}`)
};
ui['set-layout']=key=>{
 const m=activeMind();if(!m||!['right','radial','auto'].includes(key))return;
 m.orientation=key;m.camera=null;closeDialog();if(m.live||m.solution)mindPage();else drawBoard();save()
};


// Static printed ephemera on the map shelf. Inline so the offline edition needs no downloads.
function detectiveSketch(){
 const type=(x,y,w,n)=>Array.from({length:n},(_,i)=>`<path d="M${x} ${y+i*5}h${w-i*17%18}" stroke="#453728" stroke-width="2.4" stroke-dasharray="9 1 6 1 12 1 5 1" opacity=".53"/>`).join('');
 const skyline=Array.from({length:17},(_,i)=>{
  const x=i*11,h=20+i*47%55;
  return `<path d="M${x} 121v-${h}h13v${h}" fill="#192c2e"/><path d="M${x+4} 116v-${h-8}" stroke="#899488" stroke-width="3" stroke-dasharray="${i%3+2} 6"/>`
 }).join('');
 const ridges=Array.from({length:14},(_,i)=>{
  const u=3+3.4*i,t=10+3.5*i;
  return `<path d="M${-u-7} ${31+i} C${-u+10} 5 ${-u-14} ${-t} 0 ${-t} C${u+17} ${-t+1} ${u-6} 19 ${u+5} 34" stroke-dasharray="${33+i*13} ${i%2+2} 34 2"/>`
 }).join('');
 return `<svg aria-hidden="true" class="detective-sketch" viewBox="0 0 430 330" fill="none">
 <defs>
  <linearGradient id="brass-edge" x1="0" y1="0" x2=".84" y2="1"><stop stop-color="#87542a"/><stop offset=".25" stop-color="#fae0a5"/><stop offset=".49" stop-color="#936035"/><stop offset=".65" stop-color="#412514"/><stop offset=".9" stop-color="#efbc6d"/><stop offset="1" stop-color="#aa7336"/></linearGradient>
  <linearGradient id="print-fog" x2=".3" y2="1"><stop stop-color="#6b928c"/><stop offset=".55" stop-color="#ebdbb5"/><stop offset="1" stop-color="#14353c"/></linearGradient>
  <radialGradient id="clue-lens" cx=".65" cy=".32" r=".68"><stop stop-color="#e2f8dd" stop-opacity=".09"/><stop offset=".84" stop-color="#356b70" stop-opacity=".19"/><stop offset=".99" stop-color="#123040" stop-opacity=".55"/></radialGradient>
  <radialGradient id="case-red" cx=".25" cy=".23" r=".8"><stop stop-color="#fff7bd"/><stop offset=".29" stop-color="#d95235"/><stop offset=".86" stop-color="#7f160e"/><stop offset="1" stop-color="#490f10"/></radialGradient>
  <clipPath id="whorl"><ellipse rx="51" ry="55"/></clipPath>
 </defs>
 <g transform="translate(135 57) rotate(-10)">
  <rect x="-2" y="-3" width="233" height="231" fill="#422f1f" opacity=".65"/>
  <path d="M0 0H226V225H220L216 229L189 225H0Z" fill="#c9ae81"/>
  <path d="M10 12H214M10 36H214" stroke="#534831" stroke-width="2"/>
  <text x="16" y="31" fill="#332b20" font-size="19" font-family="Georgia,serif" font-weight="bold" letter-spacing="2">The Daily Record</text>
  ${type(12,43,97,33)}${type(117,43,94,33)}
 </g>
 <g transform="translate(41 104) rotate(-13)">
  <rect x="1" y="4" width="191" height="153" fill="#050911" opacity=".5"/>
  <rect width="191" height="153" fill="#e4d8be"/>
  <g transform="translate(6 6)">
  <rect width="179" height="121" fill="url(#print-fog)"/>
  <circle cx="107" cy="43" r="21" fill="#fff7d5" opacity=".68"/>
  ${skyline}
  <path d="M0 23Q105 78 179 22 M0 29Q100 90 179 25 M0 16L179 77" stroke="#23383c"/>
  <path d="M26 121L30 9L34 121 M18 17H42M16 23H44" stroke="#172b2b" stroke-width="4"/>
  </g>
  <path d="M15 141H73M90 141H118" stroke="#867558" stroke-dasharray="3 2"/>
 </g>
 <g transform="translate(210 98) rotate(9)">
  <rect x="2" y="6" width="174" height="176" fill="#0006"/>
  <rect width="174" height="176" fill="#e8d9b5"/>
  <rect x="6" y="6" width="162" height="164" stroke="#897653"/>
  ${type(16,18,141,4)}
  <g transform="translate(87 99) rotate(12)" clip-path="url(#whorl)" stroke="#1d363a" stroke-width="2.1" stroke-linecap="round">${ridges}<path d="M0 -4 Q6 28 -13 47M-28 34Q-14 46 4 54 M18 28L43 57"/></g>
 </g>
 <path d="M5 194L100 111L294 48L340 123L423 91" stroke="#250f09" stroke-width="4" opacity=".38"/>
 <path d="M5 192L100 109L294 46L340 121L423 89" stroke="#b53527" stroke-width="2"/>
 ${[[100,109],[294,46],[340,121]].map(([x,y])=>`<circle cx="${x+2}" cy="${y+3}" r="8" fill="#08070766"/><circle cx="${x}" cy="${y}" r="7" fill="url(#case-red)"/>`).join('')}
 <g transform="translate(280 209) rotate(59)">
  <path d="M0 71V174" stroke="#0006" stroke-width="23" transform="translate(6 3)"/>
  <rect x="-8" y="61" width="16" height="29" rx="3" fill="url(#brass-edge)"/>
  <rect x="-11" y="85" width="22" height="92" rx="10" fill="#291816" stroke="#9c6a37" stroke-width="2"/>
  <path d="M-6 95V167" stroke="#976949" stroke-width="4" stroke-linecap="round"/>
  <path d="M-11 90H11M-11 98H11M-11 168H11" stroke="url(#brass-edge)" stroke-width="5"/>
  <circle cx="5" cy="4" r="66" stroke="#0005" stroke-width="11"/>
  <circle r="65" stroke="#2b2116" stroke-width="13" fill="url(#clue-lens)"/>
  <circle r="66" stroke="url(#brass-edge)" stroke-width="8"/>
  <circle r="60" stroke="#fcebaf" stroke-width="1.5"/>
  <path d="M-46 24A51 51 0 0 1 -38 -35" stroke="#fff" stroke-linecap="round" stroke-width="6" opacity=".53"/>
 </g></svg>`
}

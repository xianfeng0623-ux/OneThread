function cover(domain,compactCard=false,variant=0){
 const k={'人工智能':0,'声音技术':1,'生命科学':2,'工程制造':3,'天文探索':4}[domain]??4;
 const [paper,light,mid,ink]=[
  ['#dbf4ec','#96dfc5','#36ab8d','#076259'],
  ['#dfedff','#98cef7','#438fdd','#2448a0'],
  ['#f0e7ff','#d4b5f9','#a171db','#6741a2'],
  ['#ffefd9','#ffd08b','#e1904a','#a05427'],
  ['#e2e5ff','#b1bfee','#6275d4','#363983']
 ][k];
 let art='';
 const path=(d,stroke,width=1,fill='none',op=1)=>`<path d="${d}" stroke="${stroke}" stroke-width="${width}" fill="${fill}" opacity="${op}" stroke-linejoin="round" stroke-linecap="round"/>`;
 const dot=(x,y,r,c)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`;
 if(k===0){
  for(const dir of [-1,1]){
   for(let i=0;i<6;i++){
    const y=18+i*14,dy=(i-2.5)*8,x=160+dir*(89+i%3*15);
    art+=path(`M160 60 L${160+dir*68} ${60+dy} L${x} ${y} H${160+dir*146}`,mid,1.6,'none',.56)+dot(x,y,2.7,mid);
   }
  }
  for(let j=2;j>=0;j--){
   const y=7+j*18;
   art+=path(`M100 ${y+28} l60 -28 60 28 v8 l-60 28 -60 -28z`,paper,1.6,ink);
   art+=path(`M100 ${y+28} l60 -28 60 28 -60 28z`,paper,1.5,[mid,light,mid][j]);
   art+=path(`M160 ${y+56} v8l60 -28 v-8z`,paper,1.1,mid)
  }
  art+=path('M130 35l30 -14 30 14 -30 14z','#fff',1.6,ink);
  for(let j=-1;j<=1;j++)art+=dot(160+j*11,35,3,'#eafff9')
 }else if(k===1){
  for(let j=0;j<43;j++){
   const x=j*7.7,r=(3+Math.pow(Math.sin(j*.174),4)*41+Math.sin(j*.87)*5);
   art+=path(`M${x} ${60-r}v${2*r}`,light,3.2,'none',.68)
  }
  for(let j=0;j<19;j++){
   let d='';for(let i=-5;i<=325;i+=3){let y=60+Math.sin(.042*i+j*.095)*Math.sin(i*.012)*42+(j-9)*1.35;d+=(i===-5?'M':'L')+i+' '+y.toFixed(2)}
   art+=path(d,j%4===1?ink:mid,j%4===1?2:1.4,'none',.72)
  }
 }else if(k===2){
  let a='',b='';
  for(let i=-10;i<=330;i+=2){
   const t=Math.sin(i*.043+.6),u=103-i*.27,y=u+t*36,z=u-t*36;
   a+=(i===-10?'M':'L')+i+' '+y;b+=(i===-10?'M':'L')+i+' '+z;
   if((i+10)%12===0){art+=path(`M${i} ${y} V${z}`,mid,2.7,'none',.55)+dot(i,y,4,mid)+dot(i,z,4,light)}
  }
  art+=path(a,ink,6)+path(b,paper,10)+path(b,mid,6)
 }else if(k===3){
  for(let i=-6;i<16;i++)art+=path(`M${i*31} 0l215 120 M${i*31} 0l-215 120`,light,1.1,'none',.75);
  for(const [x,y,w] of [[127,54,28],[181,31,39],[238,62,35],[80,86,35],[137,82,41],[191,99,31]]){
   art+=path(`M${x-w} ${y}l${w} -${w/2} ${w} ${w/2} -${w} ${w/2}z`,'#fff9ee',1.6,'#ffe0a8');
   art+=path(`M${x-w} ${y}l${w} ${w/2} v120 l-${w} -${w/2}z`,'#fff5df',1.6,mid);
   art+=path(`M${x+w} ${y}l-${w} ${w/2} v120 l${w} -${w/2}z`,'#fff5df',1.6,ink);
   for(let j=1;j<5;j++)art+=path(`M${x-w+j*w/5} ${y+j*w/10} v105`,light,2)
  }
 }else{
  art+=dot(160,60,45,mid)+dot(143,50,30,light)+path('M118 43C52 87 70 122 176 80S277 16 205 29',ink,6)
 }
 const stars=[[37,23],[272,85],[68,94],[238,19],[292,44],[21,73],[209,95]];
 for(const [i,[x,y]] of stars.entries())art+=i%3?dot(x,y,2.4,i%2?mid:'#fff'):path(`M${x} ${y-7}q0 7 7 7q-7 0 -7 7q0 -7 -7 -7q7 0 7 -7z`,'none',0,ink);
 return `<svg class="cover" viewBox="0 0 320 120" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><rect width="320" height="120" fill="${paper}"/><g transform="${compactCard?'':`translate(${variant?85:75} 7) scale(.86)`}">${art}</g></svg>`
}
function topicCard(n){
 if(!n.depth)return `<span class="planet"><svg width="82" height="54" viewBox="0 0 82 54"><g fill="none" stroke="#b5fad3" transform="translate(41 27) rotate(-24)"><circle r="19" opacity=".45"/><circle r="13.5" fill="#defde3" stroke="#fff"/><ellipse rx="33" ry="8" stroke-width="1.8"/><circle cx="28" cy="-4" r="3" fill="#fff"/></g><path d="M14 11h8m-4-4v8m45 24h6m-3-3v6" stroke="white" stroke-width="1.5"/></svg></span><strong>${esc(n.name)}</strong><small>${mode===1?domains.length+' 个领域 · '+terms.length+' 个概念':mode===2?'探索起点':'待验证的线索'}</small>`;
 if(n.kind==='domain')return `${cover(n.name,true)}<span class="card-title">${esc(n.name)}</span><small>${termNames(n.name).length} 个概念　·　${evidence.filter(e=>e.domain===n.name).length} 条摘录</small>`;
 const e=n.kind==='term'?atTerm(n.name):n.kind==='gap'?byId[n.ref]:null;
 const sub=e?e.kind+(e.time!=null?' · '+mm(e.time):' · B 站'):n.kind==='trail'?trail[n.ref][2]:n.kind==='user'?'我的线索':'自建主题';
 const wide=[...n.name].reduce((a,x)=>a+(x.charCodeAt(0)>127?1:.56),0)>7.35;
 return `<span class="card-title ${wide?'long':''}">${esc(n.name)}</span><small>${I(e?'video':n.kind==='custom'?'folder':'route',14)}${esc(sub)}</small>`
}
// 一线千寻 · frontispiece and the instruments of the celestial atlas.
const threadStars='角亢氐房心尾箕斗牛女虚危室壁奎娄胃昴毕觜参井鬼柳星张翼轸';
function threadTheme(){try{return localStorage.getItem('oneThread.appearance')||'dark'}catch{return 'dark'}}
function threadOpening(){
 const el=$('#thread-intro');
 if(motionOff()||location.hash||location.search||page!=='home'){el.remove();return}
 el.innerHTML=`<div>${logo}<b>一线千寻</b><svg class="intro-line" viewBox="0 0 200 24"><path fill="none" d="M5 19L51 6L92 15L140 4L195 12"/>${[[5,19],[51,6],[92,15],[140,4],[195,12]].map(([x,y],i)=>'<circle cx="'+x+'" cy="'+y+'" r="2.4" style="animation-delay:'+i*.19+'s"/>').join('')}</svg><small>循一线，寻万象</small></div>`;
 const skip=e=>{if(e?.type==='keydown'&&!['Escape','Enter',' '].includes(e.key))return;el.remove();document.removeEventListener('keydown',skip,true)};
 el.onclick=skip;document.addEventListener('keydown',skip,true);
 cue('start');
 requestAnimationFrame(()=>el.classList.add('out'));
 setTimeout(skip,1620)
}
function threadRand(seed){return ()=>((seed=seed*16807%2147483647)/2147483647)}
let firstWelcome;
function threadHome(){
 if(firstWelcome===undefined){firstWelcome=!qxRead('welcomeSeen',false)&&!qxRead('guided',false);qxWrite('welcomeSeen',true)}
 const when=new Date(),day='日一二三四五六'[when.getDay()];
 screen.className='frontispiece';
 screen.innerHTML=`<canvas id="thread-chart" aria-hidden="true"></canvas>
 <div class="thread-leaf">
 <div class="folio-date"><i></i>${calendarDay(now()).replaceAll('/',' · ')}　星期${day}　${date(now()).slice(-5)}</div>
 <div class="thread-copy"><div class="home-kicker"><b>寻</b> 一线千寻 <span>／</span> ONE THREAD</div>
 <h1>循一线<span>，</span><br>寻万象<span>。</span></h1>
 <div class="front-tools">${button('thread-sky','path','探索路径','route','open-atlas')}${button('thread-sky','area','知识地图','compass','open-route')}</div></div>
 <div id="thread-recent"></div>
 <div class="home-imprint">一线千寻 <span></span> 知识档案　／　<strong></strong></div>
 ${firstWelcome?`<div class="start-corner"><div class="buttons">${button(qxRead('walkPosition',0)?'walk-start':'choose-mode','resume',qxRead('walkPosition',0)?'继续导引':'新手导引','book','text')+button('desk-enter','today','进入今日','next','btn')}</div>${skipHomeChoice()}</div>`:''}</div>`;
 threadRecent();
 ticker=setInterval(()=>{
  const el=$('.folio-date');if(!el)return;
  el.innerHTML='<i></i>'+calendarDay(now()).replaceAll('/',' · ')+'　星期'+'日一二三四五六'[new Date().getDay()]+'　'+date(now()).slice(-5)
 },15000);
 const canvas=$('#thread-chart'),positionGate=attachGate(canvas);
 let old='';
 watch=new ResizeObserver(()=>{
  const w=canvas.clientWidth,h=canvas.clientHeight;
  if(!w||!h||old===w+'x'+h||!canvas.isConnected)return;
  old=w+'x'+h;
  const d=Math.min(devicePixelRatio,2);canvas.width=w*d;canvas.height=h*d;
  const ctx=canvas.getContext('2d');ctx.scale(d,d);
  threadBackground(ctx,w,h,true);positionGate(w,h)
 });watch.observe(canvas)
}
ui['thread-sky']=k=>{if(k==='area'&&page==='home')return openSpace(k,'',false,true,true);space.who='both';space.requested='';openSpace(k)};
function threadRecent(){
 const el=$('#thread-recent');if(!el)return;
 const stat=$('.dock small');if(stat)stat.textContent=records.length+' 条视频 · '+evidence.length+' 条摘录';
 const m=db.minds.find(t=>t.id===db.lastStudy)||db.minds[0];
 const n=!m&&sortedNotes().find(e=>!db.dismissed.includes(e.id));
 const lead=m?['open-map',m.id,m.name,'继续研究']:n?['evidence',n.id,n.name,'最新收录']:['mind','','从一个问题开始','新建研究'];
 const html=`<button ${act(lead[0],lead[1])}><small>${I('folder',16)} ${lead[3]}</small><b>${esc(lead[2])}</b>${I('arrow',20)}</button>`;
 if(el.latest!==html){el.innerHTML=html;el.latest=html}
 $('.home-imprint strong').textContent=terms.length+' 个概念　'+evidence.length+' 份摘录'
}
function threadWheel(c,x,y,r,full=false){
 const tau=Math.PI*2;
 c.save();c.translate(x,y);
 const line=(a,b,d,e)=>{c.beginPath();c.moveTo(a,b);c.lineTo(d,e);c.stroke()};
 const ring=(t,width=1)=>{c.beginPath();c.arc(0,0,r*t,0,tau);c.lineWidth=width;c.stroke()};
 const spin=(n,fn)=>{c.save();for(let i=0;i<n;i++){fn(i);c.rotate(tau/n)}c.restore()};
 c.strokeStyle='#d1975e';c.fillStyle='#f5d29e';
 if(full){
  c.strokeStyle='#be88548c';[.27,.49,.52,.69,.73,.78,.96,1,1.018,1.082,1.37].forEach(t=>ring(t,.8));
  c.lineWidth=.7;
  spin(360,i=>line(0,-r,0,-r*(i%10===0?1.075:i%5===0?1.047:1.023)));
  c.strokeStyle='#f5b874ad';c.fillStyle='#f2c48f';
  c.font='500 '+Math.max(11,r*.068)+'px SimSun,serif';c.textAlign='center';c.textBaseline='middle';
  spin(28,i=>{line(0,-r*.78,0,-r*.96);c.save();c.rotate(tau/56);c.fillText(threadStars[i],0,-r*.87);c.restore()});
  c.strokeStyle='#c78d538c';c.lineWidth=.7;
  spin(56,i=>{line(0,-r*.72,0,-r*(i%7?.75:1.15));if(i%7===0){line(0,0,0,-r*1.57);c.strokeRect(-2,-r*1.15-2,4,4)}});
  spin(16,i=>{line(0,-r*.69,r*.486,-r*.486);line(0,-r*.5,r*.264,-r*.636)});
  spin(8,()=>{c.beginPath();c.ellipse(0,-r*.33,r*.12,r*.36,0,0,tau);c.stroke()});
  c.fillStyle='#ebbd83';c.font=r*.051+'px Georgia,serif';
  spin(12,i=>c.fillText('子丑寅卯辰巳午未申酉戌亥'[i],0,-r*.61));
  c.strokeStyle='#facb8b';ring(.5,1);ring(.992,1);ring(.7,.85)
 }else{
  c.strokeStyle='#eeb776aa';ring(.98,.8);ring(.78,1);
  spin(12,()=>line(0,-r*.83,0,-r*1.09))
 }
 c.strokeStyle='#ffcc8a';c.lineWidth=full?1.2:.85;
 spin(8,i=>{
  const v=r*(i%2?.49:.94),b=r*.105;
  c.beginPath();c.moveTo(-b,-b);c.lineTo(0,-v);c.lineTo(b,-b);c.lineTo(0,-b*1.7);c.closePath();c.fillStyle='#0b1620';c.fill();c.stroke();
  c.beginPath();c.moveTo(0,-v);c.lineTo(0,-b*1.7);c.lineTo(b,-b);c.fillStyle='#ebb16aa8';c.fill()
 });
 ring(.18,1);ring(.22,.7);
 c.fillStyle='#fcd595';c.shadowColor='#ff7e22';c.shadowBlur=11;c.beginPath();c.arc(0,0,Math.max(r*.046,2.3),0,tau);c.fill();c.restore()
}
function threadLight(c,x,y,r,color='#ff882a'){
 const g=c.createRadialGradient(x,y,0,x,y,r);
 g.addColorStop(0,'#fff6cf');g.addColorStop(.09,color+'dd');g.addColorStop(.32,color+'46');g.addColorStop(1,color+'00');
 c.fillStyle=g;c.fillRect(x-r,y-r,r*2,r*2)
}
function threadBackground(c,w,h,cover=false){
 const random=threadRand(8459),compact=w<690;
 const {x,y,r}=gateMetrics(w,h);
 c.save();c.fillStyle='#050910';c.fillRect(0,0,w,h);
 // Dust and engraved arcs sit on a separate, cached layer behind the data.
 c.globalCompositeOperation='lighter';
 for(let j=0;j<Math.round(108*Math.min(1,w/h));j++){
  const xx=w*random(),yy=y+Math.sin(xx/w*5.3)*h*.23+(random()-.5)*h*.64;
  const a=Math.max(18,(.04+random()*.34)*Math.min(w,h)),g=c.createRadialGradient(xx,yy,0,xx,yy,a);
  g.addColorStop(0,j%4?'#0a345818':'#60411d16');g.addColorStop(1,'#102f4800');c.fillStyle=g;c.fillRect(xx-a,yy-a,a*2,a*2)
 }
 for(let i=0;i<Math.min(60000,w*h/44);i++){
  const u=w*random(),v=h*random(),sz=Math.pow(random(),11);
  c.globalAlpha=.07+random()*.68;c.fillStyle=i%3?'#eac895':'#a6c8d8';c.fillRect(u,v,.45+sz,.45+sz);
  if(sz>.98&&random()<.14){threadLight(c,u,v,random()*12+3);c.fillRect(u-4,v,9,.55);c.fillRect(u,v-5,.55,10)}
 }
 c.globalAlpha=1;c.globalCompositeOperation='source-over';
 if(!cover){
  c.strokeStyle='#d9a85f35';c.lineWidth=.65;
  for(let i=0;i<4;i++){
   c.beginPath();c.ellipse(.52*w,.52*h,w*(.42+.012*i),h*(.48+.011*i),-.17,.1,6.18);c.stroke()
  }
  for(let i=0;i<110;i++){
   const u=w*(i+.5)/110,step=i%5?4:10;
   c.beginPath();c.moveTo(u,0);c.lineTo(u,step);c.moveTo(u,h);c.lineTo(u,h-step);c.stroke()
  }
 }
 if(cover){
  for(let i=0;i<23;i++){
   let angle=(i+.36)*Math.PI*2/23;
   const pt=(a,d)=>[x+Math.cos(a)*r*d,y+Math.sin(a)*r*d];
   let prev=pt(angle,1.08);
   for(let j=0;j<9;j++){
    angle+=(random()-.5)*.33;
    const [u,v]=pt(angle,1.26+j*.27+random()*.21);
    c.strokeStyle=i%3?'#dca16099':'#ffb266c7';c.lineWidth=random()+.47;
    c.beginPath();c.moveTo(...prev);c.lineTo(u,v);c.stroke();prev=[u,v];
    const major=random()>.76;
    c.fillStyle='#081320';c.beginPath();c.arc(u,v,major?5:2.2,0,2*Math.PI);c.fill();c.stroke();
    if(major)threadLight(c,u,v,random()*26+9);
    c.fillStyle='#ffcf85';c.fillRect(u-1,v-1,2,2)
   }
  }
 }
 c.globalAlpha=cover?1:.24;threadWheel(c,cover?x:w*.52,cover?y:h*.52,cover?r:Math.min(w,h)*.245,true);
 c.globalAlpha=1;
 if(cover){
  const fade=c.createLinearGradient(0,0,w,0);fade.addColorStop(0,'#060911f5');fade.addColorStop(.32,'#070b13d5');fade.addColorStop(.66,compact?'#06091288':'#06091200');
  c.fillStyle=fade;c.fillRect(0,0,w,h)
 }
 c.restore()
}

const skyGrounds=new Map();
function atlasGround(c,w,h,d,path){
 const key=[w,h,d,path,db.showTerrain].join('/');
 let threadFieldCache=skyGrounds.get(path);
 if(threadFieldCache?.key!==key){
  const el=document.createElement('canvas');el.width=w*d;el.height=h*d;
  const pen=el.getContext('2d');pen.scale(d,d);
  if(path){
   pen.fillStyle='#060918';pen.fillRect(0,0,w,h);
   if(db.showTerrain){
    const dust=threadRand(17);
    for(let i=0;i<w*h/430;i++){
     const k=dust()>.95?1.25:.74;
     pen.fillStyle=dust()>.56?'#c39157':'#9093b8';pen.globalAlpha=.12+dust()*.38;
     pen.fillRect(dust()*w,dust()*h,k,k)
    }
    pen.globalAlpha=1;
    const rand=threadRand(38);
    for(let i=0;i<64;i++){
     const x=rand()*w,y=rand()*h,k=(i<6?45:3)*(.45+rand());
     pen.save();pen.translate(x,y);pen.rotate(i*.79);pen.fillStyle=i%2?'#bf212d':'#f98e1c';
     pen.globalAlpha=i<6?.11:rand()*.49;
     if(i%3){pen.fillRect(-k,-k,k*2,k*2)}else{pen.beginPath();pen.arc(0,0,k,0,7);pen.fill()}pen.restore()
    }
   }
  }else if(db.showTerrain)illuminatedSky(pen,w,h);
  else{pen.fillStyle='#070e19';pen.fillRect(0,0,w,h)}
  threadFieldCache={key,el};skyGrounds.set(path,threadFieldCache)
 }
 c.drawImage(threadFieldCache.el,0,0,w,h)
}
function beginWire(node,delay=0){
 if(!motionOff()){node.wireStart=performance.now()+delay;node.growth=0}
}
function pathWire(ctx,a,b,hot){
 const dx=b.X-a.X,dy=b.Y-a.Y,sign=Math.sign(dx),rise=Math.sign(dy);
 const bend=Math.min(Math.abs(dx)*.32,Math.abs(dy)*.5);
 const x=sign*bend,y=rise*bend;
 const length=2*Math.SQRT2*bend+Math.hypot(dx-2*x,dy-2*y);
 let f=1;
 if(b.wireStart&&!motionOff()){
  const stamp=performance.now(),elapsed=Math.max(0,stamp-b.wireStart);
  b.wireStart=Math.max(stamp,b.wireStart);
  f=b.growth=clamp((b.growth||0)+elapsed*(chronicle?.speed||1)/(chronicle?340:soundPrefs.motion==='rich'?590:360),0,1);
  if(f<1){
   requestSky();
   ctx.save();ctx.setLineDash([Math.max(.01,length*f),length+1]);ctx.shadowColor=b.c;ctx.shadowBlur=9;
  }else delete b.wireStart
 }
 ctx.beginPath();ctx.moveTo(a.X,a.Y);ctx.lineTo(a.X+x,a.Y+y);
 ctx.lineTo(b.X-x,b.Y-y);ctx.lineTo(b.X,b.Y);ctx.stroke();
 if(f<1){ctx.restore();return}
 if(Math.hypot(dx,dy)<58)return;
 ctx.save();ctx.translate((a.X+b.X)/2,(a.Y+b.Y)/2);
 ctx.rotate(Math.atan2(dy-2*rise*bend,dx-2*sign*bend));
 ctx.fillStyle=hot?'#fffbd1':b.c;ctx.beginPath();ctx.moveTo(-4,-3);ctx.lineTo(4,0);ctx.lineTo(-4,3);ctx.fill();ctx.restore()
}
function fileNumber(name){
 let h=2166136261;
 for(const ch of String(name).normalize('NFKC').toLowerCase().trim())h=Math.imul(h^ch.codePointAt(0),16777619);
 return 'QX-'+(h>>>0).toString(16).toUpperCase().padStart(8,'0')
}
function caseHead(n){
 const state=n.f?.against?.length?'有分歧':n.f?.state||(!n.online&&db.reviews[n.id]?.length?outcomes[db.reviews[n.id][0].state]:'待核实');
 const link=db.semantic[n.name]?.links||[];
 const related=uniq(link.map(x=>x.to).filter(x=>x&&x!==n.name&&atTerm(x))).slice(0,6);
 const same=details(n.name).filter(e=>e.id!==n.id);
 const count=n.f?.support?.length||1;
 const others=(!n.online||!same.length)?'':'<details class="same-term"><summary>同名档案记录　'+same.length+' 份</summary>'+same.map(e=>row('evidence',e.id,e.kind+'　'+date(e.at,true),short(e.f?.statement||e.claim,82),'book')).join('')+'</details>';
 return `<header class="casehead"><div><small>概念档案　／　${fileNumber(n.name)}</small><h1>${esc(n.name)}</h1>
 <div class="casefacts">${esc(displayPaths(n)[0]?.join(' › ')||n.domain)}　·　${count} 条材料　·　${date(n.at,true)}</div></div>
 <span>${esc(state)}</span></header><div class="buttons">${button('qx-collect',n.id,'收录文章','book','text')+button('qx-location',n.id,'星盘位置','locate','text')+(mapByKey(n.online)?button('qx-case',n.online,'关联研究','branch','text'):'')}</div>${others}${related.length?'<div class="case-links">关联线索　'+related.map(chip).join('')+'</div>':''}`
}


function pressMast(){
 let d,week;
 const current=!archive&&issueTab==='report'&&articleView().current;
 const dateValue=current?.at||now();
 d=new Date(dateValue*1000);week='日一二三四五六'[d.getDay()];
 const nowText=(current?'出刊　':'')+date(dateValue,true);
 return `<header class="press-mast"><div class="press-mark" aria-hidden="true"><b>QX</b><i>ONE THREAD　/　DAILY BRIEF</i></div><div class="press-title"><small>一线千寻　/　DAILY BRIEF</small><h1>每日简报</h1><time>${nowText}　星期${week}</time></div><aside><strong>${twoDigits(d.getMonth()+1)}<em>/</em>${twoDigits(d.getDate())}</strong><small>DAILY　／　简报</small></aside></header>`
}
function pressNumber(i){return `<div class="press-no" aria-hidden="true"><b>${twoDigits(i+1)}</b><span>PAGE ${twoDigits(i+1)}</span></div>`}
function archivePlate(i=0){
 const lines=Array.from({length:72},(_,j)=>`<path d="M0 -79V-${j%6?87:96}" transform="rotate(${j*5})"/>`).join('');
 const ornament=Array.from({length:12},(_,j)=>`<ellipse rx="${18+i%4*6}" ry="64" cy="-19" transform="rotate(${j*30})"/>`).join('');
 return `<svg viewBox="-105 -105 210 210" class="old-plate" aria-hidden="true" fill="none" stroke="currentColor" stroke-width=".7"><circle r="101"/><circle r="96"/><circle r="89"/><circle r="78"/><circle r="66"/><circle r="32"/>${lines}${ornament}<path d="M-104 0H104M0-104V104M-70-70 70 70M70-70-70 70"/><circle r="10" fill="currentColor"/></svg>`
}

function essayPage(){
 return `<section class="long-shelf essay-index">
 <header><span>一线千寻　／　独立文库</span><small>LONGFORM　 ·　 ${qxNum(qxShelf().length)}</small></header>
 <div class="essay-cloth">${archivePlate(2)}${logo}<h1>深度文章</h1><small>THE ARCHIVE</small>${archivePlate(1)}</div>
 <div class="archive-strips" aria-hidden="true">${Array.from({length:15},(_,i)=>'<i>'+archivePlate(i)+'</i>').join('')}</div>
 <div class="essay-zero">${button('qx-collect','','收录文章','add')+originalsButton()+longStart()}${qxShelf().length?'':'　还没有收录文章'}</div></section><div class="qx-panel">${[...longDrafts].map(([id,d])=>row('article-start',id,d.title,'草稿待审 · 仅本窗口','book')).join('')+qxShelf().map(qxBook).join('')}</div>`
}
function issueHeadline(story,issue,i,supplement){
 return `<header class="bulletin-lead">${pressNumber(i)}<div><small>一线千寻　/　${supplement?'简报补充':'每日简报'}　　 ${date(issue.at,true)}</small><h1>${esc(storyScope(story))}</h1></div></header>`
}


// Ink wash, fine stars and engraved scales are cached separately from the live graph.
function illuminatedSky(c,w,h){
 const rand=threadRand(90771),tau=2*Math.PI;
 const m=document.createElement('canvas'),u=m.width=clamp(Math.round(w*.51),170,850),v=m.height=clamp(Math.round(h*.51),100,570);
 const pen=m.getContext('2d'),ink=pen.createImageData(u,v),field=new Float32Array(u*v);
 for(let pitch=124;pitch>1;pitch*=.49){
  const stride=Math.ceil(u/pitch)+2,lattice=Float32Array.from({length:stride*(Math.ceil(v/pitch)+2)},()=>rand()-.5);
  for(let y=0;y<v;y++){
   const dy=y/pitch,j=Math.floor(dy),ty=dy-j,fy=ty*ty*(3-2*ty);
   for(let x=0;x<u;x++){
    const dx=x/pitch,i=Math.floor(dx),tx=dx-i,fx=tx*tx*(3-2*tx),off=j*stride+i;
    const a=lattice[off]*(1-fx)+lattice[off+1]*fx,b=lattice[off+stride]*(1-fx)+lattice[off+stride+1]*fx;
    field[y*u+x]+=((1-fy)*a+fy*b)*Math.pow(pitch/124,.43)
   }
  }
 }
 for(let y=0;y<v;y++)for(let x=0;x<u;x++){
  const f=field[y*u+x],xx=x/u,yy=y/v;
  const d=Math.abs(yy-.61+.29*Math.sin(xx*5.4-1.1)+f*.37);
  const cloud=Math.pow(Math.max(.05,.57+f*.94),1.86)*(.43+.5*Math.exp(-5*d));
  const shade=1.04-.95*((xx-.5)**2+(yy-.5)**2),noise=rand()*6-3;
  const i=(y*u+x)*4;
  ink.data[i]=(4+18*cloud+noise)*shade;ink.data[i+1]=(13+58*cloud+noise)*shade;ink.data[i+2]=(28+73*cloud+noise)*shade;ink.data[i+3]=255
 }
 pen.putImageData(ink,0,0);c.drawImage(m,0,0,w,h);
 c.save();c.globalCompositeOperation='lighter';
 for(let i=0;i<Math.min(49000,w*h/58);i++){
  const x=rand()*w,y=rand()*h,p=rand()**12,r=.23+p*.93;
  c.globalAlpha=(.09+rand()*.44)*(.67+p*.58);c.fillStyle=i%3?'#c6cbd2':'#edac61';
  if(p>.83){
   c.beginPath();c.arc(x,y,r,0,tau);c.fill();
   if(p>.978){
    const a=rand()*14+4;
    threadLight(c,x,y,a,i%4?'#94cdff':'#fa9127');c.fillRect(x-a*.54,y,.97*a,.56);c.fillRect(x,y-a*.58,.5,1.11*a)
   }
  }else c.fillRect(x,y,r+.26,r+.26)
 }
 c.restore()
}
function atlasRim(c,w,h){
 c.save();
 for(const [offset,color] of [[2,'#98613a'],[5,'#e1ad64'],[9,'#8a5e3c']]){
  c.strokeStyle=color;c.lineWidth=.8;c.strokeRect(offset,offset,w-2*offset,h-2*offset)
 }
 for(let k=0;k<2;k++){
  c.save();if(k){c.translate(w,h);c.rotate(Math.PI)}
  c.fillStyle='#dba75c';for(let j=0;j<w-30;j+=7)c.fillRect(16+j,9,.75,j%70?2:6);
  c.restore()
 }
 for(const x of [0,w])for(const y of [0,h]){
  c.save();c.translate(x,y);c.scale(x?-1:1,y?-1:1);c.strokeStyle='#e0a75c';c.lineWidth=1;
  c.strokeRect(5,5,21,21);c.strokeRect(9,9,12,12);c.strokeRect(14,14,19,19);c.restore()
 }
 c.restore()
}


function atlasIndex(){
 const groups=fieldTree(),inks=catalogInks(groups.map(g=>g.label));
 return `<header class="case-catalog"><canvas id="catalog-sky" aria-hidden="true"></canvas>
 <div><small>一线千寻　／　THE KNOWLEDGE ATLAS</small><h1><i>卷</i>知识档案</h1>
 <p>${groups.length} 个领域　·　${terms.length} 个概念　·　${evidence.length} 份摘录</p>
 <div class="buttons">${button('thread-sky','path','探索路径','route','btn primary')+button('thread-sky','area','知识地图','compass','btn')}</div></div>
 <button class="catalog-direct" ${act('catalog-map')} aria-label="展开知识地图" title="展开知识地图"></button>
 </header>
 <nav class="case-subjects" aria-label="按档案领域筛选">${[['','全部'],...groups.map(d=>[d.label,d.label,d.notes.size])].map(([id,name,n])=>'<button '+act('catalog-domain',id)+' style="--catalog-ink:'+(inks.get(id)||'#eacda6')+'" aria-pressed="'+(id===domain)+'">'+esc(name)+(n?'<small>'+n+'</small>':'')+'</button>').join('')}</nav>`
}
function caseTrail(n){
 const path=displayPaths(n)[0]||[n.domain];
 return '<button class="case-trail" title="在星图中定位" '+act('field-jump',JSON.stringify([n.id,0]))+'>'+I('compass',17)+'<span>'+path.map(esc).join('　›　')+'</span>'+I('go',12)+'</button>'
}
ui['catalog-map']=()=>{
 const requested=domain;
 ui['thread-sky']('area');
 const p=space.atlas?.roots.find(p=>p.label===requested);
 if(p)ui['sector-aim'](p.i)
};
ui['catalog-domain']=id=>{
 const select=$('#domain');if(!select)return;
 select.value=id;select.dispatchEvent(new Event('change',{bubbles:true}))
};
document.addEventListener('change',e=>{
 if(e.target.id==='domain'){
  for(const el of $$('.case-subjects button'))el.setAttribute('aria-pressed',String(el.dataset.id===e.target.value));
  $('#catalog-sky')?.paintField?.(e.target.value)
 }
});
function bindAtlasIndex(){
 const el=$('#catalog-sky');if(!el)return;
 let previous='';
 watch?.disconnect();
 watch=new ResizeObserver(()=>{
  const w=el.clientWidth,h=el.clientHeight,d=Math.min(2,devicePixelRatio);
  if(!el.isConnected||!w||!h||previous===w+'x'+h)return;
  previous=w+'x'+h;el.width=w*d;el.height=h*d;
  const c=el.getContext('2d');c.scale(d,d);
  const paper=document.createElement('canvas');
  paper.width=el.width;paper.height=el.height;
  const ctx=paper.getContext('2d');ctx.scale(d,d);illuminatedSky(ctx,w,h);
  const plate={all:[],links:[],x:0,y:0,w:800,h:800};
  plotFields(plate,chartPoint(plate));
  el.paintField=label=>{
   const focus=plate.atlas.roots.find(p=>p.label===label);
   c.drawImage(paper,0,0,w,h);c.save();
   const scale=Math.min(h*.001165,w*.00064);
   c.translate(w*(w<610?.88:.716),h*.505);c.scale(scale,scale);c.translate(-400,-400);
   plate.pinnedBranch=focus?.key||'';
   paintFields(plate,c,true);
   c.textAlign='center';c.textBaseline='middle';c.fillStyle=focus?.c||'#ffdd98';c.font='600 39px Georgia';
   c.fillText(String(focus?.amount||plate.atlas.concepts.size),400,400);
   c.restore();
   const fade=c.createLinearGradient(0,0,w,0);
   fade.addColorStop(0,'#040c19fa');fade.addColorStop(.32,'#050c19ee');fade.addColorStop(.61,w<610?'#050c19cb':'#050c1900');
   c.fillStyle=fade;c.fillRect(0,0,w,h);atlasRim(c,w,h)
  };
  el.paintField(domain)
 });watch.observe(el)
}

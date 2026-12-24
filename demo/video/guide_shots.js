/* ---------- 연출 모음. build_guide.py가 guide.html 안에 넣는다. ----------
 * video-shotcraft(https://github.com/Vincentwei1021/video-shotcraft, Apache-2.0)의 레시피 문서를 참고해
 * 이 필름의 캔버스와 실제 엔진 데이터에 맞게 새로 구현했다. 구역 제목의 괄호가 참고한 레시피 이름이다.
 * 레시피의 시간 단위는 30fps 프레임이므로 F를 곱해 초로 바꾼다. */
const F=1/30;
const fall=p=>p*p*(1.9-.9*p),snappy=p=>1-Math.pow(1-p,5);
const pulse=(t,a,b,c)=>t<b?seg(t,a,b):1-seg(t,b,c);

/* ---------- 카메라. view 안에서는 box, line, text가 원근 투영을 거친다. ---------- */
let CAM=null,LIFT=0;
/** px,py: 바라보는 평면 위의 점, sx,sy: 그 점이 놓일 화면 위치, rx,ry,rz: 기울기(도), d: 거리, s: 배율 */
function view(o,fn){const k=Math.PI/180,c={d:1800,s:1,rx:0,ry:0,rz:0,...o},before=CAM;
 CAM={...c,cx:Math.cos(c.rx*k),nx:Math.sin(c.rx*k),cy:Math.cos(c.ry*k),ny:Math.sin(c.ry*k),cz:Math.cos(c.rz*k),nz:Math.sin(c.rz*k)};
 try{fn()}finally{CAM=before}}
/** 평면에서 z만큼 띄워서 그린다 */
function raise(z,fn){const before=LIFT;LIFT=before+z;try{fn()}finally{LIFT=before}}
function proj(x,y){const c=CAM,a=(x-c.px)*c.s,b=(y-c.py)*c.s,z=LIFT*c.s,X=a*c.cz-b*c.nz,Y=a*c.nz+b*c.cz;
 const X2=X*c.cy+z*c.ny,Z=z*c.cy-X*c.ny,f=c.d/Math.max(c.d*.15,c.d-(Y*c.nx+Z*c.cx));
 return[c.sx+X2*f,c.sy+(Y*c.cx-Z*c.nx)*f,f*c.s]}
/** 둥근 사각형의 테두리를 투영한 점들 */
function outline(x,y,w,h,r){const pts=[];[[x+w-r,y+r,-90],[x+w-r,y+h-r,0],[x+r,y+h-r,90],[x+r,y+r,180]].forEach(([cx,cy,a])=>{for(let i=0;i<=5;i++){const q=(a+i*18)*Math.PI/180;pts.push(proj(cx+Math.cos(q)*r,cy+Math.sin(q)*r))}});return pts}
function trace(pts){pts.forEach((p,i)=>i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]))}
/** 글자마다 그 자리의 기울기를 적용해 그린다. 벡터로 그리므로 확대해도 선명하다. */
function textOnPlane(s,x,y,a){const w=ctx.measureText(s).width,x0=x-(a==='center'?w/2:a==='right'?w:0);ctx.textAlign='left';
 [...s].reduce((head,ch)=>{const gx=x0+ctx.measureText(head).width,p=proj(gx,y);
  if(p[0]>-200&&p[0]<W+200&&p[1]>-200&&p[1]<H+200){const u=proj(gx+1,y),v=proj(gx,y+1);ctx.save();ctx.transform(u[0]-p[0],u[1]-p[1],v[0]-p[0],v[1]-p[1],p[0],p[1]);ctx.fillText(ch,0,0);ctx.restore()}
  return head+ch},'')}
/** 흐린 그림자. 도형은 화면 밖에 그리고 그림자만 안으로 옮겨 온다. */
function shadow(pts,blur,alpha){const m=ctx.getTransform().a||1,far=8000;ctx.save();ctx.shadowColor='rgba(13,27,96,'+alpha+')';ctx.shadowBlur=blur*2*m;ctx.shadowOffsetX=far;ctx.translate(-far/m,0);ctx.beginPath();trace(pts);ctx.closePath();ctx.fillStyle='#000';ctx.fill();ctx.restore()}
/** 바닥에 남는 그림자 두 겹. 높이 뜰수록 크고 흐리고 옅어지며 빛의 반대쪽으로 밀린다. */
function ground(x,y,w,h,r,z,H){const k=clamp(z/H),g=k*w*.05;
 shadow(outline(x-g+k*10,y-g+k*22,w+g*2,h+g*2,r+g),lerp(3,18,k),lerp(.32,.16,k));
 shadow(outline(x-g*2+k*26,y-g*2+k*50,w+g*4,h+g*4,r+g*2),lerp(10,40,k),lerp(.09,.2,k))}
/** 화면 위쪽(먼 곳)을 흐리게 해 얕은 초점을 만든다. filter가 없는 브라우저에서는 넘어간다. */
const HAZE=document.createElement('canvas');HAZE.width=W;HAZE.height=H;
function farBlur(depth,px){const g=HAZE.getContext('2d');if(!('filter'in g)||px<.3)return;
 g.globalCompositeOperation='source-over';g.clearRect(0,0,W,H);g.filter='blur('+px+'px)';g.drawImage(cv,0,0,W,depth,0,0,W,depth);g.filter='none';
 g.globalCompositeOperation='destination-in';const m=g.createLinearGradient(0,0,0,depth);m.addColorStop(0,'#000');m.addColorStop(.45,'#000');m.addColorStop(1,'transparent');g.fillStyle=m;g.fillRect(0,0,W,H);ctx.drawImage(HAZE,0,0)}
/** 곡선을 점으로 나눠 길이 비율 p까지만 그릴 수 있게 한다 */
function curve(a,b,c,d,n=36){return Array.from({length:n+1},(_,i)=>{const t=i/n,u=1-t;return[0,1].map(k=>u*u*u*a[k]+3*u*u*t*b[k]+3*u*t*t*c[k]+t*t*t*d[k])})}
function strokePath(pts,p,color,lw,dash,offset=0){if(p<=0)return;const n=(pts.length-1)*p,i=Math.floor(n),part=pts.slice(0,i+1);if(i<pts.length-1)part.push([0,1].map(k=>lerp(pts[i][k],pts[i+1][k],n-i)));
 ctx.beginPath();trace(part);ctx.strokeStyle=color;ctx.lineWidth=lw;ctx.lineCap='round';ctx.lineJoin='round';ctx.setLineDash(dash||[]);ctx.lineDashOffset=offset;ctx.stroke();ctx.setLineDash([]);ctx.lineDashOffset=0;ctx.lineCap='butt'}

/* ---------- 소개: 썼다 지우고 고쳐 쓰는 제목 (typewriter-moves) ---------- */
const CHO='ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ';
/** 한글을 자판으로 치는 순서(초성, 중성, 종성)대로 만든 중간 모습들 */
function keystrokes(s){return[...s].reduce(({head,all},ch)=>{const c=ch.charCodeAt(0)-0xac00,jong=c%28,forms=c<0||c>11171?[ch]:[CHO[Math.floor(c/588)],String.fromCharCode(0xac00+c-jong),...(jong?[ch]:[])];return{head:head+ch,all:[...all,...forms.map(f=>head+f)]}},{head:'',all:['']}).all}
const PLAIN='설치합니다',PITCH='아래부터 쌓습니다';
const DRAFT=keystrokes(PLAIN),FINAL=keystrokes(PITCH);
// 망설임 없이 치고, 멈춰서 깜박이고, 지운 뒤 더 빠르게 고쳐 쓴다
const TYPE=(()=>{const a=5.5,b=a+DRAFT.length*2*F,c=b+18*F,d=c+PLAIN.length*2.4*F,e=d+FINAL.length*1.5*F;return{a,b,c,d,e}})();
function headline(t){if(t<TYPE.b)return DRAFT[Math.floor(clamp((t-TYPE.a)/(TYPE.b-TYPE.a))*(DRAFT.length-1))];if(t<TYPE.c)return PLAIN;
 if(t<TYPE.d)return PLAIN.slice(0,PLAIN.length-Math.floor((t-TYPE.c)/(TYPE.d-TYPE.c)*PLAIN.length));return FINAL[Math.floor(clamp((t-TYPE.d)/(TYPE.e-TYPE.d))*(FINAL.length-1))]}
function drawHeadline(t){const p=seg(t,4.9,5.4,out);fade(p,()=>text('작은 Redis를',100,430+(1-p)*40,120,C.white,{w:700}));if(t<5.2)return;
 const s=headline(t),blink=x=>Math.floor((t-x)/(4*F))%2===0,busy=t<TYPE.b||(t>=TYPE.c&&t<TYPE.e);text(s,100,580,120,C.white,{w:700});
 const on=busy||(t<TYPE.c?blink(TYPE.b):t<TYPE.e+16*F&&blink(TYPE.e));if(on)box(110+width(s,120,{w:700}),522,12,112,3,C.white)}

/* ---------- Step 1: 책상 위의 노드가 떠올랐다 내려앉는다 (element-body-moves) ---------- */
const LIST=DATA.list.map((f,i)=>({...f,t:[0,1.6,3,4.4,6.4,9][i]}));
const DESK=110;
function listLayout(keys){const all=['head',...keys,'tail'],gap=262,x0=810-(all.length-1)*gap/2;return all.map((id,i)=>({id,x:x0+i*gap,y:540}))}
/** 옮기는 동안 각 노드의 자리와 높이. 한 번에 한 노드만 책상에서 뜬다. */
function listBodies(f,a,b){const p=f.p,moved=f.cur.call.startsWith('move')?'user:1':'';
 const stay=b.map(n=>{const from=a.find(m=>m.id===n.id);if(!from)return{...n,alpha:seg(p,0,.3),z:(1-fall(clamp(p*1.1)))*DESK*1.3};
  const up=n.id===moved?Math.min(seg(p,0,.3,out),1-fall(clamp((p-.72)/.28))):0,q=n.id===moved?seg(p,.2,.8):p;return{...n,x:lerp(from.x,n.x,q),alpha:1,z:up*DESK,hot:up>.02}});
 const gone=p<1?a.filter(n=>!b.some(m=>m.id===n.id)).map(n=>({...n,y:n.y+seg(p,.35,1)*70,z:seg(p,0,.35,out)*DESK*.7,alpha:1-seg(p,.45,.95),gone:1})):[];
 return[...stay,...gone].sort((m,n)=>m.z-n.z)}
function drawList(t){const f=at(LIST,t,.95),a=listLayout(f.prev.keys),b=listLayout(f.cur.keys),p=f.p;
 view({px:810,py:540,sx:810,sy:570,rx:lerp(30,22,seg(t,0,12.6,x=>x)),d:1900},()=>{
  fade(seg(t,.1,.6),()=>{shadow(outline(110,400,1400,290,34),30,.12);box(110,400,1400,290,34,'#dfe6ff',C.line)});
  const links=(ls,al)=>fade(al*seg(t,.5,1),()=>{for(let i=0;i+1<ls.length;i++){const l=ls[i].x+104,r=ls[i+1].x-104;arrow(l,528,r,528,C.blue,4);arrow(r,554,l,554,C.blue,4)}});
  if(f.i)links(a,1-seg(p,0,.2));links(b,f.i?seg(p,.85,1):1);
  const bodies=listBodies(f,a,b);bodies.forEach(n=>fade(n.alpha*seg(t,.3,.8),()=>{if(n.id!=='head'&&n.id!=='tail')ground(n.x-96,n.y-50,192,100,14,n.z,DESK)}));
  bodies.forEach(n=>raise(n.z,()=>{const dummy=n.id==='head'||n.id==='tail',k=1+.08*n.z/DESK,w=192*k,h=100*k;
   fade(n.alpha*seg(t,.3,.8),()=>{box(n.x-w/2,n.y-h/2,w,h,14,n.gone?C.redT:dummy?C.bg:n.hot?C.blue:C.white,n.gone?C.red:dummy?C.mute:C.blue,3,dummy?[8,7]:null);
    text(n.id,n.x,n.y,(dummy?28:32)*k,n.gone?C.red:dummy?C.mute:n.hot?C.white:C.ink,{mono:1,a:'center',w:600})})}));
  fade(seg(t,3,3.6),()=>{text('앞 = 최근에 쓴 키',b[1].x-96,640,28,C.mute);if(b.length>3)text('뒤 = 오래 안 쓴 키',b[b.length-2].x+96,640,28,C.mute,{a:'right'})})});
 const cp=seg(t,f.cur.t,f.cur.t+.4,out);
 fade(cp,()=>{const w=width(f.cur.call,36,{mono:1,w:600})+64;box(810-w/2,282,w,76,38,C.tint);text(f.cur.call,810,320,36,C.deep,{mono:1,a:'center',w:600})})}

/* ---------- 둘러보기: 저장소 표면을 낮게 날며 훑는다 (graze-face-tour) ---------- */
const TOUR=DATA.tour,TOUR_H=62;
// 카메라가 지나가는 길: 해시맵, LRU, 힙을 차례로 지난 뒤 물러나 전체를 본다
const PATH=[[0,{px:760,py:480,rx:58,rz:-24,s:2.5}],[3.2,{px:1130,py:510,rx:55,rz:-15,s:2.4}],[6,{px:960,py:690,rx:54,rz:11,s:2.3}],[8.6,{px:1080,py:830,rx:50,rz:17,s:2.2}],[11,{px:1080,py:630,rx:13,rz:0,s:1.12}],[13.4,{px:1080,py:630,rx:9,rz:0,s:1.14}]];
/** 지점마다 멈추지 않도록 이웃한 지점의 기울기를 이어서 지난다 */
function flight(t){const i=Math.max(0,PATH.findIndex((k,j)=>j+1===PATH.length-1||t<PATH[j+1][0])),n=PATH.length-1,k=j=>PATH[Math.max(0,Math.min(n,j))];
 const h=k(i+1)[0]-k(i)[0],u=clamp((t-k(i)[0])/h),u2=u*u,u3=u2*u,slope=(j,f)=>j===0||j===n?0:(k(j+1)[1][f]-k(j-1)[1][f])/(k(j+1)[0]-k(j-1)[0]);
 return Object.fromEntries(Object.keys(PATH[0][1]).map(f=>[f,(2*u3-3*u2+1)*k(i)[1][f]+(u3-2*u2+u)*h*slope(i,f)+(3*u2-2*u3)*k(i+1)[1][f]+(u3-u2)*h*slope(i+1,f)]))}
const FLYERS=[...TOUR.b.flatMap((b,i)=>b.map((e,j)=>({kind:'entry',id:e[0],v:e[1],ex:e[2],x:hashAt(i).x+5,y:hashAt(i).y+9+j*56,w:88,h:104,r:8,land:1.3+i*.32}))),
 ...TOUR.lru.map((id,i)=>({kind:'node',id,...lruAt(i),w:134,h:72,r:10,land:5+i*.3})),
 ...TOUR.heap.map((h,i)=>({kind:'record',key:h[1],ex:h[0],live:h[2],tot:h[3],...heapAt(i),w:232,h:82,r:10,land:7.7+i*.32}))];
const PAINT={entry:entryCard,node:nodeCard,record:h=>recordCard(h,TOUR.t)};
function drawTour(t){ctx.fillStyle=C.deep;ctx.fillRect(0,0,W,H);
 view({...flight(t),sx:960,sy:lerp(560,480,seg(t,8.6,11)),d:1500},()=>{
  shadow(outline(PX-40,300,PW+80,640,30),40,.5);box(PX-40,300,PW+80,640,30,C.bg);
  for(const n of['hash','lru','heap']){const p=PANEL[n];box(p.x,p.y,p.w,p.h,16,C.white,C.line);panelTitle(n,1)}
  for(let i=0;i<8;i++){const h=hashAt(i);box(h.x,h.y,98,122,10,C.bg,C.line);text(String(i),h.x+49,h.y-13,20,C.mute,{mono:1,a:'center'})}
  // 엔트리와 노드가 모두 내려앉은 뒤에 둘을 잇는 점선이 자란다
  FLYERS.filter(n=>n.kind==='node').forEach(n=>{const e=FLYERS.find(m=>m.kind==='entry'&&m.id===n.id),x1=e.x+44,y1=e.y+104,x2=n.x+67,y2=n.y;
   strokePath(curve([x1,y1],[x1,y1+50],[x2,y2-50],[x2,y2]).map(q=>proj(...q)),seg(t,n.land+.1,n.land+.6),C.blue,3*proj(x2,y2)[2],[14,11])});
  fade(seg(t,6.1,6.5),()=>{for(let i=0;i+1<TOUR.lru.length;i++){const x=lruAt(i).x,y=PANEL.lru.y;arrow(x+136,y+44,x+174,y+44,C.blue,3,9);arrow(x+174,y+62,x+136,y+62,C.blue,3,9)}});
  text('최근',PX+122,PANEL.lru.y+116,22,C.mute);text('오래됨',lruAt(TOUR.lru.length-1).x+134,PANEL.lru.y+116,22,C.mute,{a:'right'});
  const air=FLYERS.map(n=>({...n,z:(1-fall(clamp((t-n.land+1.15)/1.15)))*TOUR_H}));
  air.forEach(n=>{if(n.z>.5)ground(n.x,n.y-(n.kind==='record'?8:0),n.w,n.h,n.r,n.z,TOUR_H)});air.forEach(n=>raise(n.z,()=>PAINT[n.kind](n)))});
 farBlur(520,9*(1-seg(t,9,10.6)));
 const g=ctx.createLinearGradient(0,850,0,965);g.addColorStop(0,'rgba(13,39,150,0)');g.addColorStop(1,'rgba(13,39,150,.94)');ctx.fillStyle=g;ctx.fillRect(0,850,W,230)}

/* ---------- Step 7: 유리 입력창에 명령을 친다 (glass-pill-dictation-typing) ---------- */
const PILL_TIME=2.6,PILL_POP=.6;
/** 쓰기 시작하면 입력창의 빛이 글자에 자리를 내주며 꺼진다 */
function drawPill(t,cx,cy,typed){const p=seg(t,PILL_POP,PILL_POP+20*F,snappy),glow=1-seg(t,PILL_POP+10*F,PILL_TIME-.1),w=1240,h=132,k=lerp(1.25,1,p);
 fade(seg(t,PILL_POP,PILL_POP+2*F,x=>x),()=>{ctx.save();ctx.translate(cx,cy);ctx.scale(k,k);
  const sun=ctx.createRadialGradient(330,0,0,330,0,440);sun.addColorStop(0,'rgba(90,125,255,'+.6*glow+')');sun.addColorStop(1,'rgba(90,125,255,0)');ctx.save();ctx.scale(1,.42);ctx.fillStyle=sun;ctx.fillRect(-140,-450,940,900);ctx.restore();
  ctx.save();ctx.shadowColor='rgba(13,39,150,.2)';ctx.shadowBlur=50;ctx.shadowOffsetY=20;box(-w/2,-h/2,w,h,66,'#f8faff');ctx.restore();
  const g=ctx.createLinearGradient(-w/2,0,w/2,0);[[0,0],[.38,.12],[.78,.5],[1,.92]].forEach(([x,a])=>g.addColorStop(x,'rgba(62,102,246,'+a*glow+')'));
  box(-w/2,-h/2,w,h,66,g);box(-w/2,-h/2,w,h,66,null,mix('#c3cdf2','#ffffff',glow),2.5);
  const bx=w/2-66,tone=mix('#525c7a','#ffffff',glow);ctx.beginPath();ctx.arc(bx,0,46,0,7);ctx.fillStyle='rgba(18,64,224,'+glow+')';ctx.fill();ctx.strokeStyle=mix('#c3cdf2','#1240e0',glow);ctx.lineWidth=2.5;ctx.stroke();
  line(bx+16,-17,bx+16,8,tone,5);arrow(bx+18,8,bx-20,8,tone,5,13);ctx.restore()});
 return Math.floor(typed.length*clamp((t-PILL_POP-.3)/(PILL_TIME-PILL_POP-.4))+1e-6)}

/* ---------- 연결: 부품 목록이 뒤집혀 하나의 Mini Redis가 된다 (integration-hub-map) ---------- */
const FLIP=1.7,FLIP_LEN=35*F,JOIN=FLIP+FLIP_LEN+.12,PIPE=JOIN+12*F;
const HUB={x:960,y:500,w:560,h:360};
const FILES=['linked_list.py','hash_map.py','min_heap.py','store.py','commands.py'];
const ROLES=['쓴 순서를 기억','키로 값을 찾기','먼저 만료될 키 찾기','한도와 만료 관리','입력을 명령으로'];
const SPOTS=[[290,320],[290,690],[960,860],[1630,690],[1630,320]];
const GLYPH=[(x,y,c)=>{box(x-26,y-10,20,20,5,null,c,4);box(x+6,y-10,20,20,5,null,c,4);line(x-6,y,x+6,y,c,4)},
 (x,y,c)=>{for(let i=0;i<4;i++)box(x-22+(i%2)*24,y-22+(i>>1)*24,20,20,5,i===1?c:null,c,4)},
 (x,y,c)=>{line(x,y-14,x-18,y+14,c,4);line(x,y-14,x+18,y+14,c,4);[[0,-15],[-18,14],[18,14]].forEach(([a,b])=>box(x+a-8,y+b-8,16,16,8,c))},
 (x,y,c)=>{for(let i=0;i<3;i++)box(x-24,y-23+i*17,48,12,5,i===1?c:null,c,4)},
 (x,y,c)=>{line(x-20,y-14,x-6,y,c,5);line(x-6,y,x-20,y+14,c,5);line(x+2,y+16,x+22,y+16,c,5)}];
/** 부품 카드 가장자리에서 가운데 카드 가장자리로 가는 관 */
const PIPES=SPOTS.map(([x,y])=>{if(x===HUB.x)return curve([x,y-60],[x,y-90],[x,HUB.y+HUB.h/2+40],[x,HUB.y+HUB.h/2]);
 const d=x<HUB.x?1:-1,a=[x+d*190,y],b=[HUB.x-d*HUB.w/2,HUB.y+(y<HUB.y?-70:70)];return curve(a,[a[0]+d*110,a[1]],[b[0]-d*110,b[1]],b)});
function hubFront(){box(HUB.x-280,HUB.y-180,560,360,26,C.white,C.line,3);text('만든 부품',HUB.x-236,HUB.y-126,34,C.ink,{w:700});text('5개',HUB.x+236,HUB.y-126,34,C.blue,{w:700,a:'right'});
 FILES.forEach((f,i)=>{const y=HUB.y-66+i*50;box(HUB.x-236,y-13,26,26,13,C.tint);box(HUB.x-229,y-6,12,12,6,C.blue);text(f,HUB.x-190,y+1,28,C.ink,{mono:1})})}
function hubBack(t){box(HUB.x-280,HUB.y-180,560,360,26,C.blue);text('Mini Redis',HUB.x,HUB.y-40,78,C.white,{w:700,a:'center'});text('python3 main.py',HUB.x,HUB.y+44,32,C.pale,{mono:1,a:'center'});
 fade(seg(t,PIPE+.4,PIPE+.8),()=>{box(HUB.x-130,HUB.y+88,260,54,27,C.white);text('부품 5개 연결됨',HUB.x,HUB.y+116,26,C.blue,{w:600,a:'center'})})}
function drawHub(t){const turn=seg(t,FLIP,FLIP+FLIP_LEN,p=>1-Math.pow(1-p,3))*180,windup=-7*pulse(t,FLIP-.45,FLIP-.12,FLIP+.05),ry=turn+windup;
 PIPES.forEach(p=>{const grow=seg(t,PIPE,PIPE+10*F,out);strokePath(p,grow,C.tint,20);strokePath(p,grow,C.blue,8);});
 fade(seg(t,PIPE+.35,PIPE+.6),()=>PIPES.forEach((p,i)=>strokePath(p,1,C.white,5,[16,74],-(t*140+i*31))));
 const breath=1+.012*Math.sin((t-PIPE)*2.4)*seg(t,PIPE+.5,PIPE+1.2);
 view({px:HUB.x,py:HUB.y,sx:HUB.x,sy:HUB.y,ry:ry>90?ry-180:ry,d:1700,s:lerp(.94,1,seg(t,.2,.7,out))*breath},()=>fade(seg(t,.2,.6),()=>{shadow(outline(HUB.x-270,HUB.y-150,540,350,26),34,.24);if(ry>90)hubBack(t);else hubFront()}));
 // 카드가 옆면을 보이는 순간에만 짧게 빛난다
 const edge=FLIP+FLIP_LEN*(1-Math.cbrt(.5)),flash=pulse(t,edge-F,edge+F,edge+4*F);fade(flash,()=>{const g=ctx.createRadialGradient(HUB.x,HUB.y,0,HUB.x,HUB.y,300);g.addColorStop(0,'rgba(120,150,255,.95)');g.addColorStop(1,'rgba(120,150,255,0)');ctx.save();ctx.translate(HUB.x,0);ctx.scale(.22,1);ctx.translate(-HUB.x,0);ctx.fillStyle=g;ctx.fillRect(HUB.x-320,HUB.y-320,640,640);ctx.restore()});
 const pop=clamp((t-JOIN)/(10*F)),k=pop<=0?0:1+2.2*Math.pow(pop-1,3)+1.2*Math.pow(pop-1,2);
 if(k>0)SPOTS.forEach(([x,y],i)=>fade(seg(t,JOIN,JOIN+.1),()=>{ctx.save();ctx.translate(x,y);ctx.scale(k,k);ctx.save();ctx.shadowColor='rgba(13,39,150,.16)';ctx.shadowBlur=26;ctx.shadowOffsetY=10;box(-190,-60,380,120,22,C.white);ctx.restore();box(-190,-60,380,120,22,null,C.line);
  box(-170,-38,76,76,18,C.tint);GLYPH[i](-132,0,C.blue);text(PARTS[i],-74,-17,29,C.ink,{w:700});text(ROLES[i],-74,22,24,C.mute);ctx.restore()}))}

/* ---------- Step 8: 테스트 묶음이 한 장씩 쌓이며 더미를 누른다 (list-stack-press) ---------- */
const TOTAL=TESTS.reduce((a,b)=>a+b[1],0);
const GROUPS=(()=>{const known=[['이중 연결 리스트',['linked_list']],['해시맵',['hash_map']],['최소 힙',['min_heap']],['저장소 엔진',['store']],['명령 처리',['parser','commands','repl']]],used=known.flatMap(g=>g[1]);
 const all=TESTS.map(([n,c])=>[n.replace('test_',''),c]),pick=(name,has)=>{const own=all.filter(([n])=>has(n));return{name,files:own.length,count:own.reduce((a,b)=>a+b[1],0)}};
 return[...known.map(([n,f])=>pick(n,x=>f.includes(x))),pick('보너스와 시연',x=>!used.includes(x))].reduce((r,g)=>[...r,{...g,before:r.reduce((a,b)=>a+b.count,0)}],[])})();
const CUE=i=>1.5+i*.58,FLY=22*F,LAST_CUE=CUE(GROUPS.length-1);
/** 자리마다 숫자 띠를 굴려 from에서 to로 넘긴다 */
function digitRoll(from,to,p,x,y,size,color){const wd=width('0',size,{mono:1,w:600}),lh=size*1.1,n=String(TOTAL).length;ctx.save();ctx.beginPath();ctx.rect(x-4,y-lh/2,wd*n+8,lh);ctx.clip();
 for(let d=0;d<n;d++){const u=10**(n-1-d),a=Math.floor(from/u)%10,step=(Math.floor(to/u)%10-a+10)%10,pos=a+step*p,i=Math.floor(pos);
  for(const j of[i,i+1])fade(to<u&&u>1?.18:1,()=>text(String(j%10),x+d*wd,y+(j-pos)*lh,size,color,{mono:1,w:600}))}ctx.restore()}
function drawTests(t){const press=GROUPS.reduce((s,g,i)=>s+(i&&t>CUE(i)?10*pulse(t,CUE(i),CUE(i)+4*F,CUE(i)+10*F):0),0),landed=GROUPS.filter((g,i)=>t>=CUE(i)).length;
 GROUPS.forEach((g,i)=>{const c=CUE(i),q=clamp((t-c+FLY)/FLY);if(q<=0)return;const p=out(q),z=1-p,y=236+i*108+z*620+(i<landed-1||t>=c+.01?press:0),tilt=(i%2?1:-1)*2.4*z*Math.PI/180,k=1+.06*z;
  ctx.save();ctx.translate(620,y+48);ctx.rotate(tilt);ctx.scale(k,k);ctx.save();ctx.shadowColor='rgba(13,39,150,'+lerp(.12,.26,z)+')';ctx.shadowBlur=lerp(8,60,z);ctx.shadowOffsetY=lerp(3,42,z);box(-520,-48,1040,96,16,C.white);ctx.restore();box(-520,-48,1040,96,16,null,C.line);
  text(g.name,-490,-13,29,C.ink,{w:700});text('파일 '+g.files+'개',-490,23,23,C.mute);text(String(g.count),490,1,38,C.blue,{mono:1,w:600,a:'right'});
  // 카드가 멈춘 뒤에 통과 표시가 따라온다
  const per=Math.max(24,Math.ceil(g.count/3)),rows=Math.ceil(g.count/per);for(let j=0;j<g.count;j++){const on=seg(t,c+.1+j/g.count*.32,c+.2+j/g.count*.32,out),dx=-220+(j%per)*Math.min(24,590/per),dy=(Math.floor(j/per)-(rows-1)/2)*25;ctx.beginPath();ctx.arc(dx,dy,7+on*(1-on)*8,0,7);ctx.fillStyle=mix(C.line,C.blue,on);ctx.fill()}
  const sweep=seg(t,LAST_CUE+.75,LAST_CUE+1.35,x=>x);if(sweep>0&&sweep<1){ctx.beginPath();ctx.roundRect(-520,-48,1040,96,16);ctx.clip();const x=lerp(-900,900,sweep)-i*28,s=ctx.createLinearGradient(x-150,0,x+150,40);s.addColorStop(0,'rgba(120,150,255,0)');s.addColorStop(.5,'rgba(120,150,255,.32)');s.addColorStop(1,'rgba(120,150,255,0)');ctx.fillStyle=s;ctx.fillRect(-520,-48,1040,96)}
  ctx.restore()});
 // 첫 카드보다 숫자판이 먼저 나와 시선을 모은다
 const a=seg(t,.45,.85,out),g=GROUPS[Math.max(0,landed-1)],roll=landed?seg(t,CUE(landed-1),CUE(landed-1)+9*F,out):0,done=landed===GROUPS.length&&roll===1;
 fade(a,()=>{ctx.save();ctx.translate(1355,330);ctx.scale(lerp(.9,1,a),lerp(.9,1,a));text('통과한 테스트',0,-104,30,C.mute,{a:'center'});const w=width('0',120,{mono:1,w:600})*String(TOTAL).length;digitRoll(landed?g.before:0,landed?g.before+g.count:0,roll,-w/2,6,120,done?C.blue:C.ink);text(done?TOTAL+'개 모두 통과':'전체 '+TOTAL+'개',0,102,30,done?C.blue:C.mute,{a:'center',w:600});ctx.restore()})}

/* ---------- 요약: 증거 화면이 한 칸씩 넘어가고 동사가 바뀐다 (word-relay-filmstrip) ---------- */
const VERBS=['찾습니다','비웁니다','만료시킵니다'],NOTES=['해시맵이 버킷을 바로 찾습니다.','LRU 리스트의 맨 뒤부터 지웁니다.','힙의 맨 위가 먼저 만료됩니다.'];
const CUT=[0,2.9,5.7],REEL={x:100,w:820,h:460,gap:90,cy:540};
const outputOf=(cmds,line)=>cmds.find(c=>c.line===line).out;
const LRU_STEPS=DATA.lru[DATA.lru.length-1].steps,LRU_PEAK=LRU_STEPS.reduce((a,b)=>b.s.used>a.s.used?b:a).s,LRU_END=LRU_STEPS[LRU_STEPS.length-1].s;
function shell(rows){rows.forEach(([kind,s],i)=>{const y=104+i*84;if(kind==='in'){text('>',44,y,36,'#7d8ab5',{mono:1});text(s,84,y,36,C.white,{mono:1})}else text(s,84,y,36,kind==='wait'?'#f5b95e':'#8ea6ff',{mono:kind==='out',w:600})})}
const FRAMES=[{dark:1,draw(){shell([['in',DATA.engine[0].line],['out',DATA.engine[0].out],['in','GET user:1'],['out',outputOf(DATA.engine,'GET user:1')]])}},
 {draw(){text('used_memory',44,72,30,C.mute,{mono:1});text(LRU_PEAK.used+' → '+LRU_END.used,776,72,44,C.ink,{mono:1,w:600,a:'right'});const s=732/40;box(44,112,732,56,12,C.bg,C.line);let c=0;
  LRU_PEAK.mem.forEach(([id,n])=>{const gone=!LRU_END.lru.includes(id);box(44+c*s+4,116,n*s-8,48,9,gone?C.redT:C.blue,gone?C.red:null,3);text(id,44+(c+n/2)*s,141,24,gone?C.red:C.white,{mono:1,w:600,a:'center'});c+=n});
  line(44+LRU_PEAK.max*s,98,44+LRU_PEAK.max*s,186,C.ink,4);text('한도 '+LRU_PEAK.max,44+LRU_PEAK.max*s,214,26,C.ink,{a:'center',w:600});
  LRU_PEAK.lru.forEach((id,i)=>{const gone=!LRU_END.lru.includes(id),x=44+i*250;box(x,286,212,92,14,gone?C.redT:C.tint,gone?C.red:C.blue,3,gone?[9,7]:null);text(id,x+106,333,32,gone?C.red:C.ink,{mono:1,w:600,a:'center'});if(i)arrow(x-34,332,x-4,332,C.blue,4,10)});text('최근',44,414,26,C.mute);text('제거',756,414,26,C.red,{a:'right'})}},
 {dark:1,draw(){const i=DATA.result.findIndex(c=>c.line.startsWith('EXPIRE')),e=DATA.result[i],w=DATA.result.slice(i).find(c=>c.line.startsWith('@sleep')),j=DATA.result.indexOf(w),ttl=DATA.result.slice(j).find(c=>c.line.startsWith('TTL'));shell([['in',e.line],['wait',w.line.split(' ')[1]+'초 기다립니다'],['in',ttl.line],['out',ttl.out]])}}];
/** 글자가 가려진 칸 아래에서 하나씩 올라오고, 다음 말이 오기 전에 먼저 위로 빠진다 */
function relay(word,x,y,size,color,start,end,t){const h=size*1.3,leave=seg(t,end-8*F,end,p=>p*p);ctx.save();ctx.beginPath();ctx.rect(x-10,y-h/2,900,h);ctx.clip();
 [...word].forEach((ch,i)=>{const p=seg(t,start+i*1.6*F,start+(i*1.6+16)*F,out);if(p>0&&leave<1)text(ch,x+width(word.slice(0,i),size,{w:700}),y+(1-p)*h-leave*h,size,mix(color,C.mute,seg(t,end-14*F,end-6*F)),{w:700})});ctx.restore()}
function drawRelay(t){ctx.fillStyle=C.bg;ctx.fillRect(0,0,W,H);const n=CUT.filter(c=>t>=c).length-1,pos=CUT.reduce((s,c,i)=>s+(i?seg(t,c-8*F,c+10*F):0),0);
 fade(seg(t,.05,.5),()=>FRAMES.forEach((f,i)=>{const d=Math.min(1,Math.abs(i-pos)),y=REEL.cy+(i-pos)*(REEL.h+REEL.gap),k=1-.06*d;if(Math.abs(i-pos)>1.6)return;ctx.save();ctx.translate(REEL.x+REEL.w/2,y);ctx.scale(k,k);ctx.translate(-REEL.w/2,-REEL.h/2);
  ctx.save();ctx.shadowColor='rgba(13,39,150,'+.22*(1-d)+')';ctx.shadowBlur=50;ctx.shadowOffsetY=18;box(0,0,REEL.w,REEL.h,26,f.dark?C.ink:C.white);ctx.restore();if(!f.dark)box(0,0,REEL.w,REEL.h,26,null,C.line);f.draw();fade(.68*d,()=>box(-3,-3,REEL.w+6,REEL.h+6,28,C.bg));ctx.restore()}));
 const start=n?CUT[n]+7*F:.7,end=CUT[n+1]??1e3,near=CUT.slice(1).reduce((m,c)=>t>=c-8*F&&t<c+26*F?(t<c?1-seg(t,c-8*F,c-2*F):seg(t,c+10*F,c+26*F)):m,seg(t,.6,1.1));
 line(REEL.x+REEL.w+10,REEL.cy,lerp(REEL.x+REEL.w+10,990,near),REEL.cy,C.blue,4);
 fade(seg(t,.3,.8),()=>text('작은 Redis는',1030,REEL.cy-78,84,C.mute,{w:500}));
 relay(VERBS[n],1030,REEL.cy+62,126,C.blue,start,end,t);
 fade(seg(t,start,start+.3)*(1-seg(t,end-10*F,end-2*F)),()=>{text((n+1)+' / '+VERBS.length,1034,REEL.cy-190,30,C.blue,{mono:1,w:600});text(NOTES[n],1034,REEL.cy+196,34,C.ink)})}

/* ---------- 완성: 끝말이 세로로 굴러 답에 멈춘다 (vertical-word-roll-blur-cycle) ---------- */
const REELWORDS=['연결 리스트','해시맵','최소 힙','작은 Redis'],ROLL_AT=[1.5,2.55,3.6],ROLL_LEN=.62;
const settle=u=>{const b=u-1;return .7*(1-Math.pow(1-u,5))+.3*(1+2.7*b*b*b+1.7*b*b)};
/** 세로 방향으로만 흐린 글자. 여러 번 겹쳐 그리므로 모든 브라우저에서 같다. */
function blurY(s,x,y,size,color,alpha,b){if(b<.4)return fade(alpha,()=>text(s,x,y,size,color,{w:700}));for(let i=-9;i<=9;i++)fade(alpha*.115*Math.exp(-i*i/40),()=>text(s,x,y+i*b*.24,size,color,{w:700}))}
function wordRoll(t,x,y,size){const row=size*1.32,at=q=>ROLL_AT.reduce((s,a)=>s+settle(clamp((q-a)/ROLL_LEN)),0),pos=at(t),speed=Math.abs(at(t+F)-at(t))*14;ctx.save();ctx.beginPath();ctx.rect(x-10,y-row*1.5,900,row*3);ctx.clip();
 REELWORDS.forEach((w,i)=>{const d=Math.abs(i-pos);if(d>2)return;const last=i===REELWORDS.length-1,rest=last?1:1-seg(t,ROLL_AT[2]+1.1,ROLL_AT[2]+1.7),a=(d<1?1-.65*d:Math.max(.08,.35-.27*(d-1)))*rest;blurY(w,x,y+(i-pos)*row,size,mix(C.pale,C.white,clamp(1-2.4*d)),a,(d<1?9*d:9+5*(d-1))+speed)});ctx.restore()}

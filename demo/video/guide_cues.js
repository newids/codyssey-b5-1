/* ---------- 효과음 목록. 화면과 같은 상수에서 시각을 얻으므로 연출을 고쳐도 소리가 따라온다. ----------
 * 재생기는 소리를 내지 않는다. record_guide.py가 film.cues를 읽어 sound.py로 소리를 만든다.
 * t: 영상 전체 기준 시각(초), kind: sound.py의 효과음 이름, n: 음 높이 순서, g: 크기 배율 */
const CUES=(()=>{const list=[];
 const on=(name,fn)=>{const s=SCENES.find(x=>x.name===name);fn((t,kind,n=0,g=1)=>list.push({t:s.at+t,kind,n,g}),s)};
 const typing=(add,a,dur,chars)=>{const n=Math.max(1,Math.min(chars,Math.round(dur/.075)));for(let i=0;i<n;i++)add(a+dur*i/n,'key',i)};
 const OPS={find:['blip',0,.6],link:['pop',1,.6],put:['pop',3,1],lru:['move',0,1],ttl:['blip',4,.8],over:['warn',0,1]};
 /** 터미널 입력, 결과, 저장소 상태가 바뀌는 순간 */
 const store=(add,run,g=1)=>{run.term.forEach(c=>{if(c.wait){const secs=parseInt(c.line,10);for(let i=0;i<secs*2;i++)add(c.a+i*.375,'clock',i%2);return}
   typing(add,c.a,c.type,c.line.length);if(c.out)add(c.done,c.out.startsWith('(error)')?'error':'ok',0,g)});
  run.frames.forEach((f,i)=>{const o=OPS[f.op],again=run.frames[i-1]?.op===f.op;if(f.op==='remove'&&!again)add(f.t,'drop',0,g);else if(o)add(f.t,o[0],o[1],o[2]*g)})};

 SCENES.forEach(s=>{if(s.wipe)list.push({t:s.at,kind:'whoosh',n:0,g:1})});
 // 완성한 부품이 탑에 들어갈 때마다 한 음씩 올라간다
 [['Step 1',0],['Step 2',1],['Step 3',2],['Step 6',3],['Step 7',4]].forEach(([name,i])=>on(name,(add,s)=>{if(i!==3)add(s.dur-1,'move',0,.8);add(s.dur-.25,'dock',i)}));
 on('소개',add=>{[[.7,17],[2.4,10]].forEach(([s,n])=>{typing(add,s,.9,n);add(s+1.1,'ok')});
  typing(add,TYPE.a,TYPE.b-TYPE.a,DRAFT.length);typing(add,TYPE.c,TYPE.d-TYPE.c,PLAIN.length);typing(add,TYPE.d,TYPE.e-TYPE.d,FINAL.length);add(TYPE.e+.1,'chime',2)});
 on('Step 1',add=>LIST.forEach((f,i)=>{if(!i)return;if(f.call.startsWith('remove'))return add(f.t,'drop');add(f.t,f.call.startsWith('move')?'move':'pop',i);add(f.t+.85,'thud',i)}));
 on('Step 2',add=>{HB.forEach((b,i)=>add(1.3+i*.45,'blip',i));add(4.45,'chime',1,.7);HK.forEach((k,i)=>{add(HDROP(i)+.2,'pop',i);if(k.from!==k.to)add(HGROW+1.2+i*.12,'pop',i,.8)});add(HDROP(HK.length-1)+.5,'warn');add(HGROW,'riser')});
 on('Step 3',add=>{HEAP.forEach((f,i)=>{const s={push:'pop',swap:'move',pop:'drop'}[f.op];if(s)add(f.t,s,i)});add(9.4,'chime',3,.7)});
 on('Step 4',add=>{for(let i=0;i<3;i++){add(.7+i*.35,'move',i,.7);add(1.6+i*.35,'thud',i)}store(add,ENGINE)});
 on('Step 5',add=>store(add,LRU));
 on('Step 6',add=>store(add,TTL));
 on('둘러보기',add=>FLYERS.forEach((f,i)=>add(f.land,'thud',i,.9)));
 on('Step 7',add=>{const at=x=>x+PILL_TIME-.7;add(PILL_POP,'pop',0);typing(add,PILL_POP+.3,PILL_TIME-PILL_POP-.4,DATA.parse.line.length);
  [3,8,DATA.parse.line.length].forEach((e,i)=>add(at(1+2.6*e/DATA.parse.line.length),'pop',2+i));for(let i=0;i<3;i++)add(at(5.4+i*.4),'blip',i);add(at(6.6),'chime',2,.7);add(at(8.4),'ok')});
 on('연결',add=>{add(FLIP-.1,'whoosh',0,.8);for(let i=0;i<5;i++)add(JOIN+i*.03,'pop',i,.6);add(PIPE+.35,'shimmer')});
 on('Step 8',add=>{GROUPS.forEach((g,i)=>{add(CUE(i),'thud',i,1.2);add(CUE(i)+.15,'blip',i)});add(LAST_CUE+.75,'shimmer')});
 on('결과',add=>{store(add,RESULT,.8);add(REAL[REAL.length-1].done+.3,'chime',4)});
 on('요약',add=>CUT.forEach((c,i)=>{if(i)add(c-.25,'whoosh',0,.6);add(c+.75,'pop',i*2)}));
 on('완성',add=>{for(let i=0;i<5;i++)add(.3+i*.12,'pop',i,.7);ROLL_AT.forEach((a,i)=>add(a,'move',i,.8));add(ROLL_AT[2]+ROLL_LEN*.8,'shimmer')});
 return list.sort((a,b)=>a.t-b.t)})();

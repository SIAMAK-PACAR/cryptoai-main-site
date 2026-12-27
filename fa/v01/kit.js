const W=1920,H=1080,cv=document.getElementById('c'),g=cv.getContext('2d');const L=TIMING.L,SC0={};L.forEach((l,i)=>{(SC0[l.s]=SC0[l.s]||[]).push(i)});const ORDER=Object.keys(SC0);
const C={bg:'#0a0d15',pn:'#121826',ln:'#232c3f',tx:'#eef2f8',mu:'#8d99b0',up:'#26b59a',dn:'#f0554f',ac:'#f5bd1f',bl:'#59a9ff'};
const cl=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)),ez=x=>{x=cl(x);return x*x*(3-2*x)},lerp=(a,b,x)=>a+(b-a)*x,pr=(t,a,d=.5)=>ez((t-a)/d);
const fa=s=>String(s).replace(/\d/g,d=>'۰۱۲۳۴۵۶۷۸۹'[d]),money=n=>fa(Math.round(n).toString().replace(/\B(?=(\d{3})+$)/g,'٬'))+' دلار';
function A(a,f){if(a<=.004)return;g.save();g.globalAlpha*=cl(a);f();g.restore()}
function tx(s,x,y,sz=40,c=C.tx,o={}){g.font=`${o.w||700} ${sz}px Vz`;g.textAlign=o.a||'center';g.direction=o.d||'rtl';g.textBaseline='middle';if(o.max){const w=g.measureText(s).width;if(w>o.max){g.font=`${o.w||700} ${sz*o.max/w}px Vz`}}g.fillStyle=c;g.fillText(s,x,y);return g.measureText(s).width}
function rr(x,y,w,h,r,f,st,lw=2){g.beginPath();g.roundRect(x,y,w,h,r);if(f){g.fillStyle=f;g.fill()}if(st){g.strokeStyle=st;g.lineWidth=lw;g.stroke()}}
function ln(x1,y1,x2,y2,c,w=3,ds){g.save();g.beginPath();if(ds)g.setLineDash(ds);g.moveTo(x1,y1);g.lineTo(x2,y2);g.strokeStyle=c;g.lineWidth=w;g.lineCap='round';g.stroke();g.restore()}
function arr(x1,y1,x2,y2,c,w=5){const a=Math.atan2(y2-y1,x2-x1),k=w*3.4;ln(x1,y1,x2-Math.cos(a)*k*.8,y2-Math.sin(a)*k*.8,c,w);g.beginPath();g.moveTo(x2,y2);g.lineTo(x2-k*Math.cos(a-.5),y2-k*Math.sin(a-.5));g.lineTo(x2-k*Math.cos(a+.5),y2-k*Math.sin(a+.5));g.fillStyle=c;g.fill()}
function tag(s,x,y,c,o={}){const z=o.z||30;g.font=`700 ${z}px Vz`;g.direction='rtl';const w=g.measureText(s).width+z*1.1,h=z*1.75,X=o.a=='r'?x-w:o.a=='l'?x:x-w/2;rr(X,y-h/2,w,h,h/2,o.o?C.bg:c,c,2.5);tx(s,X+w/2,y+z*.04,z,o.o?c:(o.fc||'#0a0d15'));return w}
function ring(x,y,r,c,a=1,w=5){A(a,()=>{g.beginPath();g.arc(x,y,r,0,7);g.strokeStyle=c;g.lineWidth=w;g.shadowColor=c;g.shadowBlur=22;g.stroke()})}
function X(x,y,r,c,w=9){ln(x-r,y-r,x+r,y+r,c,w);ln(x+r,y-r,x-r,y+r,c,w)}
function ck(x,y,r,c,w=9){g.beginPath();g.moveTo(x-r,y);g.lineTo(x-r*.25,y+r*.7);g.lineTo(x+r,y-r*.75);g.strokeStyle=c;g.lineWidth=w;g.lineCap=g.lineJoin='round';g.stroke()}
function rnd(s){return()=>{s=(s*1664525+1013904223)>>>0;return s/4294967296}}
/* candles from way-points [index, close]; fx = {index:{o,h,l,c}} exact overrides */
function gen(wp,n,nz,seed,fx={}){const r=rnd(seed),o=[];let p=wp[0][1];for(let i=0;i<n;i++){let k=0;while(k<wp.length-2&&i>wp[k+1][0])k++;const[a,b]=[wp[k],wp[k+1]],m=lerp(a[1],b[1],cl((i-a[0])/(b[0]-a[0])));const hit=wp.some(q=>q[0]==i);let c=m+(hit?0:(r()-.5)*2*nz),q={o:p,c};q.h=Math.max(p,c)+r()*nz*.9;q.l=Math.min(p,c)-r()*nz*.9;Object.assign(q,fx[i]||{});q.h=Math.max(q.h,q.o,q.c);q.l=Math.min(q.l,q.o,q.c);o.push(q);p=q.c}return o}
/* chart in box; n = how many candles are visible (fraction = forming) */
function chart(cs,n,b){const N=b.N||cs.length,dx=b.w/N,Y=v=>b.y+b.h-(v-b.lo)/(b.hi-b.lo)*b.h,Xx=i=>b.x+(i+.5)*dx;
 if(!b.nogrid){for(let k=0;k<=4;k++)ln(b.x,b.y+b.h*k/4,b.x+b.w,b.y+b.h*k/4,'#192033',2)}
 for(let i=0;i<Math.min(cs.length,Math.ceil(n));i++){const q=cs[i],f=cl(n-i);let c=q.c,h=q.h,l=q.l;if(f<1){const path=q.c>=q.o?[q.o,q.l,q.h,q.c]:[q.o,q.h,q.l,q.c],u=f*3,k=Math.min(2,Math.floor(u));c=lerp(path[k],path[k+1],u-k);h=Math.max(q.o,c,...path.slice(0,k+1));l=Math.min(q.o,c,...path.slice(0,k+1))}
  const cc=c>=q.o?C.up:C.dn,x=Xx(i),w=Math.max(4,dx*.6);ln(x,Y(h),x,Y(l),cc,Math.max(2.5,dx*.09));const y1=Y(Math.max(q.o,c)),y2=Y(Math.min(q.o,c));g.fillStyle=cc;g.beginPath();g.roundRect(x-w/2,y1,w,Math.max(4,y2-y1),3);g.fill()}
 return{X:Xx,Y,dx}}
function lvl(b,y,c,s,a,o={}){A(a,()=>{const x2=lerp(b.x+b.w,b.x,ez(a));ln(b.x+b.w,y,x2,y,c,o.w||4,o.ds);if(s)tag(s,o.r?b.x+b.w-8:b.x+8,y+(o.dy||0),c,{a:o.r?'r':'l',z:o.z||28,o:o.o})})}
const BX={x:110,y:210,w:1700,h:640};
function head(n,s,t,c=C.ac){A(pr(t,0),()=>{g.font='800 54px Vz';if(n){rr(1738,60,82,82,24,c);tx(fa(n),1779,104,52,'#0a0d15');tx(s,1710,103,54,C.tx,{a:'right'})}else tx(s,1820,103,54,C.tx,{a:'right'})})}
/* big number card at the start of each mistake */
function intro(n,s,t){const a=(1-pr(t,2.0,.45));A(a,()=>{g.fillStyle=C.bg;g.fillRect(0,0,W,900);const k=.8+.2*pr(t,0,.5);g.save();g.translate(960,430);g.scale(k,k);A(pr(t,0,.35),()=>{rr(-120,-250,240,240,64,C.ac);tx(fa(n),0,-122,160,'#0a0d15');tx('اشتباه '+['','اول','دوم','سوم','چهارم','پنجم'][n],0,62,44,C.mu);tx(s,0,150,82,C.tx,{max:1600})});g.restore()})}
/* captions: one sentence at a time, current word lit */
const CAP=L.map(l=>{const tk=l.t.split(/\s+/),n=l.w.length,out=[];let cur=[];const len=l.w.map(w=>w[1].replace(/[\s‌]/g,'').length),cw=[];let s=0;for(const x of len){cw.push(s);s+=x}const cl2=tk.map(x=>x.replace(/[\s‌،.:؟!]/g,'').length),S=cl2.reduce((a,b)=>a+b,0);let q=0;tk.forEach((w,j)=>{const p=q/S*s;let k=0;while(k<n-1&&cw[k+1]<=p+.01)k++;q+=cl2[j];cur.push([w,l.a+l.w[k][0]]);if(/[.؟!]$/.test(w)&&cur.length>1||j==tk.length-1){out.push(cur);cur=[]}});if(cur.length)out.push(cur);return out});
function caption(t){let i=-1;for(let k=0;k<L.length;k++)if(t>=L[k].a-.05)i=k;if(i<0)return;let c=CAP[i][0];for(const x of CAP[i])if(t>=x[0][1]-.08)c=x;const z=44;g.font=`700 ${z}px Vz`;const sp=14,ws=c.map(x=>g.measureText(x[0]).width);let tot=ws.reduce((a,b)=>a+b+sp,0),rows=[[]];if(tot>1640){let acc=0;c.forEach((x,j)=>{if(acc>tot/2&&rows.length<2){rows.push([])}rows[rows.length-1].push(j);acc+=ws[j]+sp})}else rows=[c.map((_,j)=>j)];
 const y0=rows.length>1?938:966;rows.forEach((r,ri)=>{const w=r.reduce((a,j)=>a+ws[j]+sp,-sp);let x=960+w/2;r.forEach(j=>{const on=t>=c[j][1]-.05,now=on&&(j==c.length-1||t<c[j+1][1]-.05);tx(c[j][0],x,y0+ri*64,z,now?C.ac:on?C.tx:'#717d95',{a:'right'});x-=ws[j]+sp})})}
function frame(t){g.setTransform(1,0,0,1,0,0);g.globalAlpha=1;g.shadowBlur=0;g.fillStyle=C.bg;g.fillRect(0,0,W,H);let s=ORDER[0];for(const k of ORDER)if(t>=L[SC0[k][0]].a-.4)s=k;const ids=SC0[s],t0=L[ids[0]].a-.4,at=i=>L[ids[i]].a-t0,lt=t-t0;
 A(pr(lt,0,.35),()=>SCN[s](lt,at,i=>L[ids[i]].b-t0));g.globalAlpha=1;ln(120,892,1800,892,'#1a2133',2);caption(t);tx('CryptoAI',100,60,26,C.mu,{a:'left',d:'ltr'});g.fillStyle='#1a2133';g.fillRect(0,1070,W,10);g.fillStyle=C.ac;g.fillRect(0,1070,W*t/TIMING.total,10)}
window.shot=(t,q)=>{frame(t);return cv.toDataURL('image/jpeg',q||.92)};

(()=>{
let seed=7;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
const W=1080,H=document.body.offsetHeight,NS='http://www.w3.org/2000/svg';
const lay=document.createElement('div');lay.className='decor';document.body.prepend(lay);
// snowflakes
for(let i=0;i<(H>1500?70:50);i++){const s=document.createElement('span');const big=rnd()<.25;
 s.textContent=big?'❄':'•';const x=big?(rnd()<.5?rnd()*110:W-130+rnd()*110):rnd()*W;s.style.cssText=`left:${x}px;top:${rnd()*H}px;font-size:${big?18+rnd()*26:8+rnd()*14}px;opacity:${big?.35+rnd()*.4:.15+rnd()*.35};${rnd()<.3?'filter:blur(1.5px)':''}`;lay.appendChild(s)}
// garland
let svg=`<svg class="garland" width="${W}" height="110" viewBox="0 0 ${W} 110">`;
const N=4,seg=W/N;let path='M-10 8';for(let i=0;i<N;i++){path+=` Q${seg*i+seg/2} 70 ${seg*(i+1)} 8`}
svg+=`<path d="${path}" stroke="#1d3a22" stroke-width="4" fill="none"/>`;
const cols=['#ff3b4f','#ffd36b','#3ee07a','#4fc3ff','#ff8a3d'];let k=0;
for(let i=0;i<N;i++)for(let j=1;j<=5;j++){const t=j/6;const x0=seg*i,x1=seg*(i+1),cx=seg*i+seg/2;
 const x=(1-t)**2*x0+2*(1-t)*t*cx+t*t*x1,y=(1-t)**2*8+2*(1-t)*t*70+t*t*8;const c=cols[k++%5];
 svg+=`<g transform="translate(${x} ${y}) rotate(${(t-.5)*-50})"><rect x="-6" y="0" width="12" height="9" rx="2" fill="#2a2a2a"/><ellipse cx="0" cy="22" rx="10" ry="15" fill="${c}" filter="url(#gl)"/><ellipse cx="-3" cy="17" rx="3" ry="5" fill="#fff" opacity=".6"/></g>`}
svg+=`<defs><filter id="gl" x="-150%" y="-150%" width="400%" height="400%"><feGaussianBlur stdDeviation="5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs></svg>`;
lay.insertAdjacentHTML('beforeend',svg);
// baubles
const ball=(x,len,r,c1,c2)=>`<div class="ball" style="left:${x-r}px;width:${2*r}px"><div class="str" style="height:${len}px"></div><div class="cap"></div>
<div class="orb" style="width:${2*r}px;height:${2*r}px;background:radial-gradient(circle at 35% 30%,#fff 0 6%,${c1} 18%,${c2} 80%)"></div></div>`;
lay.insertAdjacentHTML('beforeend',ball(48,H>1500?150:110,30,'#ff4d5e','#8a0015')+ball(100,H>1500?70:50,22,'#ffe08a','#b37800')+ball(W-48,H>1500?140:105,30,'#5fd0ff','#0a4e9a')+ball(W-100,H>1500?65:48,22,'#ff4d5e','#8a0015'));
// snowdrift
lay.insertAdjacentHTML('beforeend',`<svg class="drift" width="${W}" height="90" viewBox="0 0 ${W} 90" preserveAspectRatio="none"><path d="M0 50 C120 10 220 60 340 35 S560 5 700 40 S930 15 1080 45 L1080 90 L0 90Z" fill="#dfe9ff"/><path d="M0 68 C160 40 300 75 460 55 S760 40 900 62 S1040 55 1080 60 L1080 90 L0 90Z" fill="#fff"/></svg>`);
})();

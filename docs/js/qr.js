// QR code en octets, correction L, versions 1 à 5 (106 octets au plus) : un seul bloc suffit.
export function qr(texte){
  const o=[...new TextEncoder().encode(texte)],v=[17,32,53,78,106].findIndex(c=>o.length<=c);
  if(v<0)throw Error('texte trop long');
  const nd=[19,34,55,80,108][v],ne=[7,10,15,20,26][v],T=21+4*v,bits=[];
  const met=(x,n)=>{while(n--)bits.push(x>>n&1)};
  met(4,4);met(o.length,8);o.forEach(x=>met(x,8));met(0,Math.min(4,nd*8-bits.length));while(bits.length%8)bits.push(0);
  for(let k=0;bits.length<nd*8;k++)met(k%2?17:236,8);
  const D=[];for(let i=0;i<nd;i++)D.push(parseInt(bits.slice(i*8,i*8+8).join(''),2));
  // Reed-Solomon sur GF(256)
  const E=[],G=[];for(let i=0,x=1;i<255;i++){E[i]=x;G[x]=i;x<<=1;if(x>255)x^=285}
  const mul=(a,b)=>a&&b?E[(G[a]+G[b])%255]:0;
  let g=[1];for(let i=0;i<ne;i++){const h=[...g,0];g.forEach((c,k)=>{h[k+1]^=mul(c,E[i])});g=h}
  const r=[...D,...Array(ne).fill(0)];for(let i=0;i<nd;i++){const c=r[i];if(c)g.forEach((q,k)=>{r[i+k]^=mul(q,c)})}
  r.slice(nd).forEach(x=>met(x,8));
  // motifs fixes
  const m=Array.from({length:T},()=>Array(T).fill(0)),fixe=m.map(l=>l.map(()=>false));
  const pose=(x,y,c)=>{if(x>=0&&y>=0&&x<T&&y<T){m[y][x]=+!!c;fixe[y][x]=true}};
  for(let i=0;i<T;i++){pose(6,i,i%2===0);pose(i,6,i%2===0)}
  for(const[a,b]of[[3,3],[T-4,3],[3,T-4]])for(let y=-4;y<5;y++)for(let x=-4;x<5;x++){const d=Math.max(Math.abs(x),Math.abs(y));pose(a+x,b+y,d!==2&&d!==4)}
  if(v)for(let y=-2;y<3;y++)for(let x=-2;x<3;x++)pose(T-7+x,T-7+y,Math.max(Math.abs(x),Math.abs(y))!==1);
  const format=k=>{
    const d=8|k;let q=d;for(let i=0;i<10;i++)q=q<<1^(q>>9)*1335;
    const f=(d<<10|q)^21522,b=i=>f>>i&1;
    for(let i=0;i<6;i++)pose(8,i,b(i));pose(8,7,b(6));pose(8,8,b(7));pose(7,8,b(8));for(let i=9;i<15;i++)pose(14-i,8,b(i));
    for(let i=0;i<8;i++)pose(T-1-i,8,b(i));for(let i=8;i<15;i++)pose(8,T-15+i,b(i));pose(8,T-8,1);
  };
  format(0);
  let i=0;for(let d=T-1;d>0;d-=2){if(d===6)d=5;for(let k=0;k<T;k++)for(let j=0;j<2;j++){const x=d-j,y=(d+1&2)===0?T-1-k:k;if(!fixe[y][x])m[y][x]=bits[i++]??0}}
  const MASQUES=[(x,y)=>(x+y)%2,(x,y)=>y%2,x=>x%3,(x,y)=>(x+y)%3,(x,y)=>((x/3|0)+(y/2|0))%2,(x,y)=>x*y%2+x*y%3,(x,y)=>(x*y%2+x*y%3)%2,(x,y)=>((x+y)%2+x*y%3)%2];
  const masque=k=>{for(let y=0;y<T;y++)for(let x=0;x<T;x++)if(!fixe[y][x]&&!MASQUES[k](x,y))m[y][x]^=1};
  const note=()=>{
    let n=0;const cols=m[0].map((_,x)=>m.map(l=>l[x]));
    for(const l of[...m,...cols]){const t=l.join('');for(const s of t.match(/0{5,}|1{5,}/g)??[])n+=s.length-2;for(const s of['10111010000','00001011101'])for(let p=t.indexOf(s);p>=0;p=t.indexOf(s,p+1))n+=40}
    for(let y=1;y<T;y++)for(let x=1;x<T;x++)if(m[y][x]===m[y-1][x]&&m[y][x]===m[y][x-1]&&m[y][x]===m[y-1][x-1])n+=3;
    return n+Math.floor(Math.abs(m.flat().reduce((a,b)=>a+b,0)/T/T*100-50)/5)*10;
  };
  let mieux=0,min=Infinity;for(let k=0;k<8;k++){masque(k);format(k);const n=note();if(n<min){min=n;mieux=k}masque(k)}
  masque(mieux);format(mieux);return m;
}

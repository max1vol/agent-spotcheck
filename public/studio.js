// Pixel studio. Scenery is painted once, then sprites are composited on the same grid.
const ink = '#241e39', coal = '#382a4a', dark = '#503453', rose = '#aa5463',
        wood = '#d77a57', light = '#ffbc75', peach = '#ffe3a3', glass = '#252744'
const lights = {quick:'#ffce57',balanced:'#57f8df',large:'#62d9ff',frontier:'#44ffac'}

function pixels(c) {
  function r(x,y,w,h,color) {
    c.fillStyle = color
    c.fillRect(Math.round(x),Math.round(y),w,h)
  }
  function line(x1,y1,x2,y2,color,t=1) {
    const n=Math.max(1,Math.abs(x2-x1),Math.abs(y2-y1))
    for (let j=0;j<=n;j++) r(x1+(x2-x1)*j/n,y1+(y2-y1)*j/n,t,t,color)
  }
  function oval(x,y,w,h,color) {
    for(let i=-h;i<=h;i++) {
      const b=Math.round(w*Math.sqrt(1-(i/(h+.3))**2))
      r(x-b,y+i,b*2+1,1,color)
    }
  }
  function box(x,y,w,h,b,color) {
    r(x,y+b,w,h-2*b,color)
    for(let j=0;j<b;j++) {
      const dx = b - Math.round(Math.sqrt(b*b-(b-j-.3)**2))
      r(x+dx,y+j,w-2*dx,1,color)
      r(x+dx,y+h-1-j,w-2*dx,1,color)
    }
  }
  function eyes(x,y,t,off,done,bright,shape) {
    for(const cx of [-x,x]){
      if(off) {
        line(cx-2,y-2,cx+2,y+2,bright,2);line(cx+2,y-2,cx-2,y+2,bright,2)
      } else if(done) {
        line(cx-3,y,cx,y-3,bright,2);line(cx,y-3,cx+3,y,bright,2)
      } else if(t%4.5<.15)r(cx-2,y+1,5,2,bright)
      else if(shape==='round') {
        oval(cx,y,3,4,bright);r(cx-1,y-3,2,3,'#fff9cc')
      } else if(shape==='wide') {
        box(cx-4,y-3,9,6,2,bright);r(cx-3,y-2,6,2,'#dafdff')
      } else {
        box(cx-2,y-4,5,9,2,bright);r(cx-1,y-3,2,3,'#effff7')
      }
    }
  }
  function pip(t,off,done,bright) {
    const gold='#ffbd41', cream='#fff0ab', shade='#e47542', coral='#fa6c54'
    for(const dir of [-1,1]){
      c.save();c.scale(dir,1)
      // Short boots and spring-loaded mitts.
      box(3,25,11,10,4,ink);box(5,27,7,6,2,shade);r(5,29,7,2,gold)
      const lift=off?5:Math.round(Math.sin(t*5+dir)*3)
      line(10,18,18,18+lift,ink,4)
      oval(18,19+lift,6,6,ink);oval(18,19+lift,4,4,shade)
      oval(18,18+lift,4,3,gold);r(16,16+lift,4,2,cream)
      c.restore()
    }
    box(-13,8,26,22,7,ink);box(-11,11,22,17,5,shade)
    box(-10,12,20,13,4,cream);r(-8,25,16,2,gold)
    box(-6,15,12,10,3,ink)
    line(1,17,-2,20,bright,2);line(2,19,-1,22,bright,2)
    c.translate(0,off?5:0)
    // Twin antennae, a honey-coloured dome and coral earphones.
    for(const dir of [-1,1]){
      c.save();c.scale(dir,1)
      const bob=off?3:Math.round(Math.sin(t*5+dir))
      line(7,-16,13,-23+bob,ink,3)
      oval(14,-24+bob,4,4,ink);oval(14,-24+bob,2,2,off?shade:coral)
      r(13,-25+bob,2,1,cream)
      oval(21,1,5,7,ink);oval(21,1,3,5,coral);r(22,-2,2,3,'#ffbc7d')
      c.restore()
    }
    box(-22,-18,44,33,14,ink);box(-20,-16,40,29,12,shade)
    box(-20,-16,39,26,12,gold);box(-14,-16,23,10,5,cream)
    r(-9,-15,12,2,'#fffdeb');r(5,-14,3,1,'#fffdeb')
    box(-17,-10,34,21,9,ink);box(-15,-8,30,17,7,glass)
    r(-10,-7,17,1,'#594461');r(-13,-5,3,1,'#7d5567')
    eyes(8,0,t,off,done,bright,'round')
    if(!off){
      r(-13,4,4,2,'#ff9180');r(9,4,4,2,'#ff9180')
      r(-4,2,2,2,bright);r(2,2,2,2,bright);r(-2,4,4,2,bright)
    } else r(-3,5,6,1,bright)
  }
  function atlas(t,off,done,bright) {
    const blue='#416cf0', deep='#3a409a', sky='#82b4ff', frost='#c1ecff'
    for(const dir of [-1,1]){
      c.save();c.scale(dir,1)
      // Plated boots, shoulders and articulated gauntlets.
      r(5,30,13,13,ink);r(7,35,9,6,deep);r(8,38,6,2,sky)
      box(3,39,18,10,3,ink);box(5,41,14,6,2,blue)
      r(6,41,11,2,sky);r(5,45,14,2,deep)
      const lift=off?3:Math.round(Math.sin(t*3+dir))
      box(16,13+lift,15,14,4,ink);box(18,15+lift,11,10,3,deep)
      box(18,15+lift,11,7,2,blue);r(19,15+lift,8,2,sky)
      r(21,19+lift,7,2,bright);r(20,26+lift,9,3,ink)
      box(18,27+lift,13,12,3,ink);box(20,29+lift,9,8,2,blue)
      r(20,29+lift,9,2,sky);r(20,35+lift,9,2,deep);r(26,32+lift,2,2,frost)
      c.restore()
    }
    box(-20,8,40,30,8,ink);box(-18,10,36,26,6,deep)
    box(-18,13,36,19,6,blue);box(-16,16,32,11,4,sky)
    for(const dir of [-1,1]){
      line(14*dir-1,22,6*dir-1,27,deep,3)
      line(14*dir-1,20,6*dir-1,25,frost,2)
    }
    for(let y=-7;y<=7;y++){
      const w=7-Math.abs(y)
      r(-w,25+y,2*w+1,1,ink)
      if(w>2)r(3-w,25+y,2*w-5,1,bright)
    }
    r(-1,24,3,2,'#fff')
    c.translate(0,off?4:0)
    // A broad, bevelled helmet with swept-back aerials and a lit visor.
    for(const dir of [-1,1]){
      c.save();c.scale(dir,1)
      line(18,-12,26,-26,ink,5);r(24,-20,7,20,ink)
      line(21,-11,28,-23,sky,2);r(26,-15,3,13,blue)
      box(21,-7,10,18,3,ink);r(25,-4,4,12,deep)
      r(26,-4,3,7,blue);r(26,-3,2,6,bright)
      c.restore()
    }
    box(-26,-22,52,38,8,ink);box(-24,-20,48,34,7,deep)
    box(-23,-20,46,31,7,blue);box(-20,-20,40,10,5,sky)
    r(-14,-19,27,2,frost);r(-3,-20,6,11,blue);r(-1,-20,2,7,bright)
    box(-22,-13,44,24,6,ink);box(-20,-11,40,19,5,glass)
    r(-16,-10,32,2,'#384579');r(-17,-8,5,1,'#525e92')
    eyes(10,-2,t,off,done,bright,'wide')
    if(off)r(-4,5,8,1,bright)
    else {r(-4,3,2,2,bright);r(2,3,2,2,bright);r(-2,5,4,1,bright)}
    box(-10,10,20,7,2,ink);r(-8,11,16,4,sky)
    for(let x=-5;x<=5;x+=4)r(x,12,2,3,deep)
  }
  function balanced(t,off,done,bright) {
    // armored boots and arms
    for(const dir of [-1,1]) {
      c.save();c.scale(dir,1)
      r(5,29,9,13,ink);r(7,34,5,6,'#5d689e')
      box(4,37,15,9,3,ink);box(6,38,11,6,2,'#9aabed');r(7,38,8,3,'#fff7df')
      const lift=off?4:Math.round(Math.sin(t*4+dir)*2)
      line(13,20,21,24+lift,ink,5)
      box(18,20+lift,10,13,4,ink);box(19,22+lift,8,9,3,'#b3c3fa')
      r(20,22+lift,6,5,'#fffce1');r(25,25+lift,2,4,'#899de6')
      c.restore()
    }
    box(-17,10,35,26,7,ink);box(-15,13,31,21,6,'#7894e5')
    box(-13,14,26,18,5,'#d9eaff');r(-11,18,22,10,'#fffdea')
    box(-7,20,15,8,2,ink);r(-5,22,11,4,glass)
    for(let i=0;i<(off?1:3);i++)r(-4+4*i,22,3,4,bright)
    c.translate(0,off?6:0)
    // radio mast
    r(-1,-26,3,10,ink); oval(0,-25,4,4,ink);oval(0,-25,2,2,bright);r(-1,-26,2,1,'#fff')
    for(const x of [-29,21]) {
      box(x,-7,9,17,3,ink);box(x+2,-5,5,13,2,'#738ee2');r(x+2,-3,4,6,'#bbcfff')
    }
    // white enamel casing
    box(-25,-19,51,37,10,ink);box(-23,-17,47,33,9,'#839ae4')
    box(-23,-17,45,30,8,'#d7e4ff');box(-20,-17,39,24,6,'#fffdec')
    r(-15,-16,23,2,'#fff');r(12,-15,5,1,'#fff')
    box(-21,-11,41,24,7,ink);box(-19,-9,37,19,6,glass)
    r(-14,-8,25,1,'#464467');r(-17,-6,5,1,'#626081')
    c.save(); c.translate(-1,0); eyes(9,0,t,off,done,bright); c.restore()
    if(!off){
      r(-4,3,2,2,bright);r(2,3,2,2,bright);r(-2,5,4,1,bright)
      r(-15,4,4,2,'#f98b9d');r(10,4,4,2,'#f98b9d')
    } else r(-3,6,6,1,bright)
  }

  function frontier(t,off,done,bright,held) {
    const shell='#374364', edge='#7887a5', dark='#122337'
    const jewel=off?'#a84b65':held?'#bb7c38':'#07997c'
    const glint=off?'#ffc8c2':held?'#fff2be':'#d1ffea'
    function star(x,y){
      r(x-1,y-5,3,11,bright);r(x-5,y-1,11,3,bright)
      r(x-2,y-2,5,5,bright);r(x-1,y-2,3,5,glint);r(x-2,y-1,5,3,glint)
    }
    // Floating cuffs and magnetic boots.
    for(const dir of [-1,1]){
      c.save();c.scale(dir,1)
      box(3,28,11,13,3,ink);r(5,32,7,6,jewel)
      box(3,36,15,9,4,ink);box(5,38,11,5,2,shell);r(6,41,9,2,bright)
      const lift=off?6:held?1:Math.round(Math.sin(t*3+dir)*2)
      box(14,13,11,10,4,ink);box(16,15,7,6,2,edge);r(16,18,7,3,shell)
      box(17,25+lift,12,12,5,ink);box(19,27+lift,8,8,3,shell)
      r(19,28+lift,8,2,bright);r(24,30+lift,2,3,jewel)
      c.restore()
    }
    box(-16,9,32,26,11,ink);box(-14,11,28,22,9,shell)
    box(-11,15,22,15,6,dark);star(0,23)
    c.translate(0,off?5:0)
    // A graphite dome, orbiting light and emerald glass.
    if(!off){
      const h=held?-26:-26+Math.round(Math.sin(t*3))
      oval(0,h,16,5,ink);oval(0,h,14,3,jewel);oval(0,h,10,1,dark)
      r(-10,h-2,20,1,bright);r(-6,h+2,13,2,bright)
      r(Math.sin(t*2)*11-2,h+1,4,2,glint)
    }
    for(const x of [-24,24]){
      oval(x,0,6,9,ink);oval(x,0,4,7,shell);oval(x,0,3,5,jewel)
      r(x-1,-4,2,7,bright)
    }
    box(-24,-20,48,37,15,ink);box(-22,-18,44,33,13,shell)
    box(-18,-18,36,16,8,edge);box(-16,-16,32,13,6,shell)
    r(-9,-18,14,1,glint);r(-14,-16,4,1,glint)
    box(-22,-13,44,26,11,ink);box(-20,-11,40,22,9,jewel)
    box(-18,-10,36,19,8,dark);r(-12,9,24,1,bright)
    r(-11,-10,20,1,bright);r(-14,-9,4,1,glint)
    if(held){
      for(const x of [-5,1])r(x,-5,4,10,bright)
    }else{
      if(off||done||t%4.5<.15)eyes(9,-1,t,off,done,bright)
      else {star(-9,-1);star(9,-1)}
      if(off)r(-3,5,6,1,bright)
      else {r(-3,3,2,2,bright);r(2,3,2,2,bright);r(-1,5,3,1,bright)}
    }
  }
  function agent(model,t,off,done,held=false) {
    if(model==='frontier'){
      frontier(t,off,done,off?'#fa7376':held?'#ffca72':lights.frontier,held)
      return
    }
    const draw = model==='quick' ? pip : model==='large' ? atlas : balanced
    draw(t,off,done,off?'#fa7376':lights[model])
  }
  return {r,line,oval,box,agent}
}

// The picker uses the same silhouettes and expressions as the live stage.
export function portrait(canvas,model='balanced') {
  canvas.width=canvas.height=64
  const c=canvas.getContext('2d')
  c.save(); c.translate(32,32)
  pixels(c).agent(model,1,false,false)
  c.restore()
}

export function studio(canvas) {
  const W = 480, H = 148
  const backdrop = document.createElement('canvas')
  canvas.width = backdrop.width = W
  canvas.height = backdrop.height = H
  const c = canvas.getContext('2d')
  const {r,line,oval,box,agent} = pixels(c)
  let seed = 562
  function rand(n) {
    seed = (seed * 16807) % 2147483647
    return Math.floor((seed / 2147483647) * n)
  }
  function shine(x,y,color) {
    r(x-2,y,5,1,color); r(x,y-2,1,5,color)
  }
  function cloud(x,y,w,h) {
    const puffs = []
    for (let a=0; a<w;) {
      const b = Math.floor((.3 + rand(70)/100) * h * Math.sin(Math.PI*a/w))+2
      puffs.push([x+a,y,b]); a+=Math.max(3,b)
    }
    for(const [offset,col] of [[-1,'#fff4b1'],[1,'#ffd19c'],[4,'#ffa590'],[7,'#f68da4']]){
      for(const [a,b,d] of puffs) {
        for(let k=0;k<d-offset;k++) {
          const width=Math.round(d*1.6*Math.sqrt(1-((k+offset)/d)**2))
          r(a-width,b-k,2*width,1,col)
        }
      }
    }
    for(let j=0;j<8;j++) r(x+rand(w)-8,y+rand(6),rand(22)+4,1,'#ffce97')
  }
  const sky=c.createLinearGradient(0,0,0,90)
  ;['#8176d0','#cd86d9','#fa91af','#ffae89','#ffdd93','#ffbe90'].forEach((s,i)=>sky.addColorStop(i/5,s))
  r(0,0,W,100,sky)
  for(let i=0;i<60;i++) r(rand(W),rand(42),1,1,'#ffe8c8')
  for(let i=0;i<43;i++) r(rand(W),10+rand(45),rand(36)+3,rand(2)+1,'#ffc0b375')
  oval(298,46,31,31,'#ffd98b42'); oval(298,46,25,25,'#ffe5986e')
  oval(298,46,21,21,'#fff7ba')
  for (const p of [[-5,45,84,19],[58,59,80,10],[111,36,73,9],[176,49,53,6],[225,60,47,7],
                   [310,53,61,10],[361,40,52,8],[413,36,95,19]]) cloud(...p)
  for (let i=0;i<11;i++) r(242+rand(66),46+rand(18),15+rand(36),1,'#ffe8a3')
  function skyline(y,h,col,edge,sun,lightColor) {
    for(let x=-4;x<W;) {
      let w=6+rand(18), top=y+rand(h)
      if (x>265&&x<340) top+=7
      r(x,top,w,105-top,col); r(x,top,w,1,edge)
      r(x+(x<296?w-3:0),top+1,3,104-top,sun)
      if (w>10) {
        r(x+2,top-3,w-6,3,col)
        if(!rand(2)) r(x+4,top-9,1,9,col)
      }
      for(let a=x+2;a<x+w-3;a+=4) for(let b=top+4;b<97;b+=5)
        if(!rand(3)) r(a,b,2,2,lightColor)
      x+=w+rand(4)
    }
  }
  skyline(55,18,'#db7d9c','#ffa397','#ee8b96','#ffd092')
  skyline(65,15,'#99609a','#fb9195','#ba6394','#ffb687')
  function tower(x,y,w){
    r(x+3,y-8,w-6,10,'#76548d'); r(x+5,y-12,w-10,8,'#76548d')
    r(x+6,y-20,1,15,'#785486'); r(x+6,y-20,1,1,'#fff197')
    r(x,y,w,98-y,'#724d86'); r(x+w-4,y,4,98-y,'#ac5784')
    for(let i=y+2;i<95;i+=4) {
      r(x+2,i,w-6,1,'#a264a1')
      r(x+rand(w-4),i,3,1,'#ffc886')
    }
  }
  tower(47,55,16); tower(190,61,17); tower(340,60,18); tower(427,45,19)
  skyline(79,13,'#604376','#bd6e90','#8c4d80','#ffbd83')
  // Glints across the windows
  for(const x of [45,193,340,433]) for(let j=0;j<96;j++) {
    r(x-j*.52,j,12,1,'#fff2c115'); r(x+16-j*.52,j,4,1,'#fff2c115')
  }
  for(const x of [7,155,322,460]){
    r(x-2,0,11,100,'#5b3a6688'); r(x,0,7,100,coal)
    r(x+1,0,3,100,'#794866'); r(x+6,0,1,100,'#db797b')
    r(x-3,0,13,7,ink); r(x-2,1,11,5,dark)
  }
  for(const x of [0,466]) {
    r(x,0,15,102,ink); r(x+2,0,10,102,dark); r(x+10,0,2,90,rose)
  }
  r(0,0,W,4,ink); r(0,4,W,2,'#63344d'); r(0,6,W,1,'#f49876')
  r(0,96,W,28,ink); r(0,98,W,2,'#ffb173'); r(0,100,W,2,wood)
  r(0,103,W,15,dark); r(0,104,W,3,coal)
  for(let x=2;x<W;x+=35) { r(x,107,1,11,coal); r(x+1,107,1,11,'#74425e') }
  r(0,118,W,2,'#965061');r(0,121,W,2,coal)
  // Floor boards with reflected sunset
  for(let i=0;i<26;i++) {
    r(0,123+i,W,1,i<10?'#af5d60':'#965064')
    r(228-i*2,123+i,98+i*5,1,i<10?'#e08661':'#bc6461')
    r(254-i*2,123+i,54+i*4,1,i<10?'#ffa76b':'#eb8258')
  }
  for(let i=0;i<260;i++) r(rand(W),123+rand(25),rand(16)+2,1,rand(2)?'#ffad6550':'#4e2c553b')
  for(let i=0;i<4;i++) {
    const y=[123,128,135,144][i]
    r(0,y,W,1,'#633951');r(0,y+1,W,1,'#ffb56d75')
    for(let x=(i%2?22:80);x<W;x+=112)line(x,y,x+Math.round((x-240)/24),y+4+i,coal)
  }
  // Shelves, trailing foliage and ceramics
  function leaves(x,y,long) {
    for(let a=x;a<x+long;a+=3) {
      let h=rand(14)
      r(a,y,1,h,ink)
      for(let b=0;b<h;b+=3) {
        const d=rand(2)?1:-1
        r(a+(d===1?0:-3),y+b,4,3,coal); r(a+d,y+b,2,2,rand(2)?'#429485':'#90be73')
      }
    }
  }
  function plant(x,y,s) {
    const stem = '#265361'
    for(let i=0;i<10;i++) {
      const a = x+rand(2*s+1)-s, b=y-s-rand(s*2)
      line(x,y-s,a,b,stem,2)
      for(let n=0;n<s;n++) {
        const u = Math.round(a+(a-x)*n/s*.52)
        const w = Math.ceil(Math.sin(n/s*Math.PI)*s/3)
        r(u-w,b-n,w*2+2,1,ink); r(u-w+1,b-n,w*2,1,i%2?'#38887b':'#276470')
        r(u,b-n,w,1,i%2?'#87b96b':'#4ca182')
      }
    }
    box(x-s,y-s*1.4,2*s,s*1.4,2,ink)
    r(x-s+2,y-s-1,2*s-4,s,rose);r(x+1,y-s-1,s-3,s,wood)
    r(x-s-1,y-s-3,2*s+2,4,ink); r(x-s,y-s-2,2*s,2,light)
  }
  function shelf(x,y,w) {
    r(x,y,w,5,ink); r(x,y,w-1,2,wood);r(x,y,w,1,light)
    for(const a of [x+5,x+w-8]) {r(a,y+4,3,7,ink);line(a,y+9,a+6,y+4,ink,2)}
  }
  function books(x,y,n) {
    const colors=['#7055ab','#d26d5b','#ed9e67','#41878a','#845080']
    for(let i=0;i<n;i++) {
      const h=9+rand(10), w=3+rand(4)
      r(x,y-h,w,h,ink);r(x+1,y-h+1,w-2,h-1,colors[i%5]);r(x+1,y-h+3,w-2,1,peach)
      x+=w-1
    }
  }
  shelf(0,62,44); books(0,62,5); plant(32,62,6); leaves(1,64,13)
  shelf(428,54,52); books(449,54,7); plant(437,54,6); leaves(458,56,20)
  plant(20,133,13)
  // Right side file cabinet with a little sleeping cat.
  r(423,94,57,36,ink);r(425,96,53,31,'#8c495a');r(426,98,51,26,coal)
  for(let y=98;y<124;y+=9){
    r(427,y,49,8,'#bb5d56');r(427,y+1,47,6,'#98505b')
    r(447,y+2,10,3,coal);r(448,y+2,8,1,light)
  }
  shelf(419,91,62);books(465,91,4)
  oval(447,86,12,5,ink); oval(447,86,11,4,'#ea8b54')
  for(let i=0;i<3;i++) r(446+i*4,82,2,3,'#bd5947')
  box(430,82,14,9,3,ink);r(430,79,3,6,ink);r(440,79,3,6,ink)
  r(431,83,12,6,'#ffae5f');r(431,81,2,3,wood);r(440,81,2,3,wood)
  r(432,86,3,1,ink);r(439,86,3,1,ink);r(436,87,2,1,rose)
  // Strands of warm lights
  function strand(x,y,w,sag) {
    function height(i) { return Math.round(y+sag*Math.sin(Math.PI*i/w)) }
    for(let i=0;i<w;i++) r(x+i,height(i),1,1,coal)
    for(let i=7;i<w;i+=19) {
      const v=height(i)
      r(x+i-1,v,3,3,ink); oval(x+i,v+4,5,5,'#ffd88038')
      oval(x+i,v+4,2,2,'#ffbe67'); r(x+i-1,v+3,3,3,'#fff6ad')
    }
  }
  strand(-20,3,177,19);strand(325,3,180,12)
  function lamp(x,l) {
    r(x-1,0,2,l,ink);r(x-3,l,6,5,ink)
    oval(x,l+10,5,5,'#ffc15d'); oval(x,l+10,4,4,'#fff0a4')
    for(let i=0;i<9;i++) {
      r(x-4-i,l+3+i,8+i*2,1,ink)
      if(i>0&&i<7) r(x-2-i,l+3+i,4+2*i,1,'#553557')
    }
    r(x-10,l+11,20,1,light)
  }
  lamp(130,20);lamp(414,11)
  // Worker, chair, desk and PC
  function worker(t,typing) {
    const h = typing ? Math.round(Math.sin(t*6)) : 0
    oval(91,133,61,4,'#43284586')
    r(69,109,6,18,ink);r(71,112,2,14,'#765170')
    r(55,126,34,3,ink)
    for(const x of [56,73,86]){oval(x,131,3,3,ink);r(x-1,130,2,2,'#736084')}
    // bent legs
    box(74,103,25,11,3,ink);r(88,109,11,18,ink)
    r(78,105,18,6,'#474572');r(90,109,7,15,'#49416a');r(91,108,6,2,'#7461a0')
    box(88,124,18,8,2,ink);r(90,125,10,4,'#e5936a');r(89,129,15,1,peach)
    // orange hoodie
    box(66,79,26,33,8,ink);box(68,81,22,29,6,'#dc5541')
    r(78,83,12,17,'#fc8c44');r(76,80,13,5,'#ffa955')
    r(85,87,5,9,'#ffbc61')
    // neck, face, and messy dark hair
    r(77,73,9,10,ink);r(78,75,6,6,'#c16852')
    box(67,54,30,26,7,ink);box(72,57,23,21,5,'#ed905d')
    r(89,62,6,11,'#ffbd7a');r(94,69,4,4,ink);r(94,69,2,2,'#ffbb79')
    r(92,66,2,4,ink);r(89,71,3,1,'#f16c55');r(93,74,3,1,ink)
    box(61,51,31,23,8,ink);box(68,48,23,16,5,ink);box(84,52,14,10,3,ink)
    r(65,54,21,12,'#4c2942');r(71,50,15,6,'#603044')
    r(83,53,9,6,'#663044');r(87,54,8,3,'#8c4145');r(90,55,6,1,'#d66646')
    r(85,58,6,8,ink);r(82,63,5,7,ink);r(64,66,9,12,ink)
    r(62,68,4,6,ink);r(63,72,5,2,'#4f2e48')
    // tied-up bun
    oval(61,54,8,8,ink);oval(61,53,6,6,'#58304b');r(58,49,5,2,'#8f484e')
    r(60,46,6,2,ink);r(53,51,5,4,ink);r(64,54,3,6,'#b35559')
    // headphones
    line(74,61,75,54,ink,4);line(75,54,81,49,ink,4)
    line(76,60,77,53,light,2);line(77,53,81,50,light,2)
    box(71,62,13,14,4,ink);box(73,63,10,11,3,'#ff9e40')
    box(74,65,7,8,2,'#b94945');r(76,66,4,5,'#fe7935');r(77,66,2,2,peach)
    // typing
    box(81,89,18,11,3,ink);r(83,90,14,7,'#fb8842');r(83,95,13,3,'#dd5140')
    box(96,92+h,12,7,2,ink);r(97,93+h,9,4,'#ffb175')
    // chair
    box(54,81,18,28,4,ink);box(56,83,13,21,3,'#52456a')
    r(57,84,3,14,'#7d6483');r(67,85,3,17,coal);r(64,102,6,10,ink)
    box(57,108,32,8,2,ink);r(59,109,27,3,'#675073')
    r(71,103,14,3,ink);r(75,104,3,6,ink)
    // desk and keyboard
    for(const x of [109,149]){r(x,104,6,30,ink);r(x+1,107,3,24,rose)}
    r(94,99,68,7,ink);r(95,100,66,2,'#ffc371');r(95,102,66,2,'#cd6444')
    r(100,97,21,2,ink);r(101,97,18,1,'#a886a3')
    r(129,90,5,8,ink);r(124,97,17,2,ink)
    box(112,68,35,26,2,ink);r(114,70,31,20,'#635781');r(115,71,28,18,glass)
    r(115,71,28,2,'#9e8bac')
    for(let j=0;j<6;j++) {
      r(117,75+j*2,2,1,'#9277ac')
      r(121+j%2*2,75+j*2,[9,12,6,10,16,7][j],1,['#65d9cc','#fbac69','#9f8cff'][j%3])
    }
    if(typing && Math.sin(t*5)>0)r(131,85,1,2,peach)
    r(140,91,2,1,'#80e5c1')
    // steaming mug
    box(149,90,9,9,2,ink);r(150,91,6,6,'#fff0c4');r(154,91,2,6,'#e68d62')
    r(157,91,3,5,ink);r(157,92,2,2,'#cb7e82')
    for(let i=0;i<6;i++)r(152+Math.sin(i+t*3),82+i,1,1,'#fff5ccbe')
  }
  function pad(x,y,accent,g) {
    oval(x,y+3,39,5,'#51305191'); oval(x,y,34,6,ink);r(x-34,y-4,69,5,ink)
    oval(x,y-3,34,6,ink);oval(x,y-3,32,5,'#63507d');oval(x,y-4,30,4,'#382c53')
    r(x-20,y+2,41,2,'#4f4469')
    for(let j=-1;j<=1;j++) r(x-2+j*7,y+2,4,1,accent)
    if(g) oval(x,y-4,22,2,accent+'55')
  }
  function supervisor(t,scanning,off) {
    const pink=off?'#ff6978':'#deb3ff', violet='#9562ed', white='#f8d9ff'
    const y=62+Math.round(2*Math.sin(t*2.7+.7))
    pad(378,129,pink,true)
    // Projector
    for(let i=0;i<125-y-18;i++) {
      const w=6+Math.round(i*.36)
      r(378-w,y+18+i,w*2,1,off?'#ff576854':scanning?'#f2acff80':'#cc91ff42')
      if(i%5===0)r(378-w,y+18+i,w*2,1,'#ffe6ff52')
    }
    for(let j=0;j<8;j++) {
      const d=Math.floor((t*14+j*24)%38)
      r(361+(17*j%35),122-d,1,2,pink)
    }
    c.save(); c.translate(378,y)
    for(const d of [-1,1]) {
      c.save();c.scale(d,1)
      r(19,-4,12,10,ink)
      box(25,-9,11,22,4,ink);box(27,-7,7,17,3,violet)
      r(28,-6,5,4,pink);r(27,6,7,3,'#664cc1');r(28,12,5,2,pink)
      r(29,16,3,Math.round(3+2*Math.sin(t*10)),white)
      r(30,-18,2,11,ink);r(29,-18,4,4,ink);r(30,-18,2,2,pink)
      c.restore()
    }
    box(-13,10,27,12,4,ink);r(-9,17,19,3,'#6842af');r(-6,19,13,2,pink)
    box(-25,-19,51,37,12,ink);box(-23,-17,47,33,11,'#6842af')
    box(-22,-17,44,29,10,violet);box(-19,-17,37,23,9,'#c295ff')
    r(-12,-16,23,2,white);r(-16,-14,6,2,'#f1cfff')
    box(-21,-12,43,26,10,ink);box(-19,-10,39,22,9,'#513465')
    box(-18,-9,37,20,8,glass)
    // iris tracks the support agent
    const x=scanning?-5:-2+Math.round(Math.sin(t)*2)
    oval(x,1,11,10,ink);oval(x,1,9,9,violet);oval(x,1,8,8,pink)
    oval(x,1,6,6,off?'#a3224d':'#8c55e2');oval(x-1,1,4,5,ink)
    r(x-4,-4,4,4,'#fff');r(x+2,3,2,2,'#fff')
    if(!off && t%6>.2 && t%6<.35)r(-16,-8,32,18,glass)
    for(let j=-1;j<=1;j++)r(j*5-1,14,3,1,pink)
    c.restore()
    if(scanning) {
      const b=208+Math.round((1+Math.sin(t*6))*28)
      for(let i=b;i<b+4;i++) line(352,y+5,i,108,'#f6cfff73')
      r(b,52,2,58,'#f6deff');r(b-2,52,6,58,'#d87bff66')
    }
  }
  function path(x,y,x2,t,audit) {
    for(let a=x;a<x2;a+=6) {
      r(a,y-1,4,3,'#59375d'); r(a,y,4,1,'#fff6b4')
    }
    const u=Math.round((t*.32)%1*(x2-x))
    const px=audit?x2-u:x+u
    if (audit) {
      oval(px,y,5,5,ink);oval(px,y,3,3,'#eed1ff')
      line(px+3,y+3,px+7,y+7,ink,2)
    } else {
      r(px-6,y-4,13,10,ink);r(px-5,y-3,11,8,'#fff9ce')
      line(px-5,y-3,px,y+1,rose);line(px+5,y-3,px,y+1,rose)
    }
  }
  backdrop.getContext('2d').drawImage(canvas,0,0)
  return function paint(t,state,scan,model='balanced') {
    const off=state==='shutdown', done=state==='complete'
    c.drawImage(backdrop,0,0)
    worker(t,!off&&!done)
    if(!off) {
      path(151,79,201,t,false)
      path(273,79,340,t+1.1,true)
    }
    const y = model==='quick' ? (off?94:83+Math.round(3*Math.sin(t*4.8))) :
              model==='large' ? (off?80:74+Math.round(Math.sin(t*2))) :
              off?88:76+Math.round(1.5*Math.sin(t*3))
    pad(237,129,off?'#fa7376':lights[model],!off)
    c.save(); c.translate(237,y)
    agent(model,t,off,done,state==='held')
    c.restore()
    supervisor(t,scan,off)
    if(!off){
      for(let i=0;i<6;i++)if((t+i*1.27)%4<1.7)
        shine([181,205,258,277,345,406][i],[57,101,53,109,37,92][i],'#fffbd0')
    }
    if(done||off) {
      const x=model==='large'?278:269
      oval(x,56,9,9,ink);oval(x,56,7,7,done?'#58d695':'#fd736d')
      if(done){line(x-4,55,x-1,58,ink,2);line(x-1,58,x+3,53,ink,2)}
      else {line(x-3,53,x+2,58,ink,2);line(x+2,53,x-3,58,ink,2)}
    }
  }
}

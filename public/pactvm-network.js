// Two projections keep the 3D hardware to scale in a hero or a compact run panel.
const day = {
  partners:['#ac317e','#235ccd','#087988'], core:'#5444c5', standby:'#476582',
  outcomes:{funded:'#08764d', unauthorized:'#ac5800', rejected:'#be2843'},
  grid:'#4453a522', left:'#f6f9ff', right:'#d8e3fe', lid:'#fff',
  door:'#e4eeff', dial:'#ffffff', orbit:'#5444c5',
  badge:'#ffffff', halo:'36', vertex:'#433d8c'
}
const night = {
  partners:['#f5a1df','#83acff','#59dcdb'], core:'#ad90ff', standby:'#8fb3c4',
  outcomes:{funded:'#60ebaf', unauthorized:'#ffbd5f', rejected:'#ff6f81'},
  grid:'#848aff19', left:'#141b33', right:'#10152d', lid:'#141b38',
  door:'#162736', dial:'#152639', orbit:'#e2d8ff',
  badge:'#171a34', halo:'63', vertex:'#efeaff'
}
const hub = [287,182]
const regular = {width:540, height:320, centerY:160, terminals:[[121,99],[60,182],[121,265]], vault:[453,99]}
const compact = {width:686, height:252, centerY:153, terminals:[[51,118],[-20,182],[51,246]], vault:[536,163]}

function line(ctx, points, stroke, width=1, fill) {
  ctx.beginPath()
  points.forEach(([x,y], i) => i ? ctx.lineTo(x,y) : ctx.moveTo(x,y))
  if (fill) {
    ctx.closePath()
    ctx.fillStyle = fill
    ctx.fill()
  }
  ctx.strokeStyle = stroke
  ctx.lineWidth = width
  ctx.stroke()
}

function dot(ctx, x, y, radius, colour) {
  ctx.fillStyle = colour
  ctx.beginPath()
  ctx.arc(x,y,radius,0,2*Math.PI)
  ctx.fill()
}

function glow(ctx, x, y, radius, colour) {
  const gradient = ctx.createRadialGradient(x,y,0,x,y,radius)
  gradient.addColorStop(0, colour)
  gradient.addColorStop(1, colour.slice(0,7)+'00')
  ctx.fillStyle = gradient
  ctx.fillRect(x-radius,y-radius,radius*2,radius*2)
}

function ground(ctx,palette) {
  for (let n=-544;n<=544;n+=16) {
    for (const sign of [-1,1]) {
      line(ctx,[[-420,182+n-sign*350],[980,182+n+sign*350]],palette.grid,.7)
    }
  }
  for (let u=-8;u<=8;u++) {
    for (let v=-8;v<=8;v++) {
      const x = hub[0]+48*(u-v), y = hub[1]+24*(u+v)
      dot(ctx,x,y,1,'#777dca52')
    }
  }
  // Registration marks around the processor.
  for (const dx of [-1,1]) {
    for (const dy of [-1,1]) {
      const x = hub[0]+dx*85, y = hub[1]+dy*70
      line(ctx,[[x-9*dx,y],[x,y],[x,y-9*dy]],'#9e8fe073')
    }
  }
}

// A glass prism with two shaded front faces and a translucent enamel lid.
function prism(ctx, palette, x, y, size, height, colour, opacity='2d') {
  const top = y-height
  const left = [x-size,top], front = [x,top+size/2], right = [x+size,top]
  line(ctx,[left,front,[x,y+size/2],[x-size,y]],colour+'bd',.8,palette.left)
  line(ctx,[left,front,[x,y+size/2],[x-size,y]],colour+'95',.7,colour+'23')
  line(ctx,[right,front,[x,y+size/2],[x+size,y]],colour+'ab',.8,palette.right)
  line(ctx,[left,[x,top-size/2],right,front],colour+'d8',.85,palette.lid)
  line(ctx,[left,[x,top-size/2],right,front],colour+'b7',.75,colour+opacity)
}

function platform(ctx,palette,x,y,size,colour) {
  glow(ctx,x,y,size*1.5,colour+'31')
  prism(ctx,palette,x,y,size,5,colour)
  prism(ctx,palette,x,y-5,size*.95,3,colour,'8a')
  prism(ctx,palette,x,y-9,size,6,colour,'20')
  for (let i=-3;i<=3;i++) {
    const dx = i*size*.09
    for (const d of [-1,1]) {
      const u = x+d*(size*.5+dx), v = y+size*.25-dx*.5
      line(ctx,[[u,v-1],[u,v-3.5]],colour+'9e',1)
    }
  }
}

function terminal(ctx,palette,[x,y],colour,t) {
  platform(ctx,palette,x,y,43,colour)
  for (let layer=0;layer<3;layer++) {
    const base = y-15-layer*12
    prism(ctx,palette,x,base,30,10,colour)
    const pulse = .5+.5*Math.sin(t*3+layer)
    line(ctx,[[x-26,base-4],[x-5,base+6.5]],colour+'85',1.7)
    line(ctx,[[x-26,base-4],[x-20+pulse*11,base-1+pulse*5.5]],colour,1.8)
    for (let j=0;j<3;j++) {
      dot(ctx,x+9+j*6,base+5-j*3,1.3,j===layer?'#fbf8ff':colour)
    }
  }
  const lid = y-49
  line(ctx,[[x-21,lid],[x,lid-10.5],[x+21,lid],[x,lid+10.5]],colour,1,colour+'36')
  glow(ctx,x,lid,18,colour+'78')
  line(ctx,[[x-9,lid],[x,lid-4.5],[x+9,lid],[x,lid+4.5]],colour,1,colour)
  dot(ctx,x,lid,2,'#ffffff')
}

function strongbox(ctx,palette,[x,y],funded,t) {
  const mint = palette.outcomes.funded
  const colour = funded ? mint : palette.standby
  if (funded) glow(ctx,x,y-26,88,mint+'50')
  platform(ctx,palette,x,y,62,colour)
  prism(ctx,palette,x,y-16,45,49,colour,'32')
  // Door, hinges and three-spoke combination wheel on the near face.
  ctx.save()
  ctx.transform(1,.5,0,1,x-45,y-65)
  ctx.fillStyle = palette.door
  ctx.fillRect(4,4,37,41)
  ctx.strokeStyle = colour
  ctx.strokeRect(4,4,37,41)
  ctx.fillStyle = colour
  ctx.fillRect(2,10,4,8)
  ctx.fillRect(2,31,4,8)
  ctx.translate(23,24)
  dot(ctx,0,0,13,colour)
  dot(ctx,0,0,11.8,palette.dial)
  if (funded) {
    glow(ctx,0,0,22,mint+'87')
    line(ctx,[[-7,0],[-2,5],[7,-5]],mint,2.7)
  } else {
    for (let n=0;n<3;n++) {
      ctx.rotate(Math.PI*2/3)
      line(ctx,[[0,0],[0,9]],colour,1.9)
    }
    dot(ctx,0,0,4,colour)
  }
  ctx.restore()
  for (let j=0;j<4;j++) {
    const top = y-31-j*4
    line(ctx,[[x+9,top+14],[x+37,top]],colour+'98',1.2)
  }
  line(ctx,[[x+8,y-52+18],[x+37,y-52+3.5]],colour,2)
  if (funded) glow(ctx,x+23,y-41,18+4*Math.sin(t*3),colour+'aa')
}

// Rotate the core about the vertical axis, then project its 3D vertices.
// Rendering far faces first keeps the internals visible through the shell.
function cube(ctx,palette,x,y,r,angle,colour,inner) {
  const vertices = []
  for (const z of [-1,1]) {
    for (let j=0;j<4;j++) {
      const a = angle + Math.PI*j/2
      vertices.push([x+r*Math.cos(a), y+r*(Math.sin(a)*.5+z*.61), Math.sin(a)-z*.7])
    }
  }
  const faces = [[0,1,2,3],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]]
  const depth = face => face.reduce((sum, i) => sum+vertices[i][2], 0)
  faces.sort((a,b) => depth(a)-depth(b))
  for (const face of faces) {
    const near = depth(face)>0
    const points = face.map(i => vertices[i])
    const tint = inner ? (near ? 'ae' : '55') : (near ? '3a' : '15')
    line(ctx,points,near ? colour : colour+'70',near ? 1.2 : .7,colour+tint)
  }
  for (const [u,v] of vertices) dot(ctx,u,v,inner ? 1 : 1.6,palette.vertex)
}

function verdict(ctx,palette,x,y,activity,colour) {
  dot(ctx,x,y,21,colour)
  dot(ctx,x,y,19,palette.badge)
  if (activity==='funded') {
    line(ctx,[[x-10,y-1],[x-3,y+6],[x+10,y-7]],colour,4)
  } else if (activity==='unauthorized') {
    ctx.strokeStyle = colour
    ctx.lineWidth = 3
    ctx.beginPath()
    ctx.arc(x,y-3,6,Math.PI,2*Math.PI)
    ctx.stroke()
    ctx.fillStyle = colour
    ctx.fillRect(x-9,y-3,18,13)
    dot(ctx,x,y+3,2.2,palette.badge)
  } else {
    line(ctx,[[x-7,y-7],[x+7,y+7]],colour,3.6)
    line(ctx,[[x-7,y+7],[x+7,y-7]],colour,3.6)
  }
}

function processor(ctx,palette,t,activity) {
  const [x,y] = hub
  const active = activity==='validating'
  const colour = palette.outcomes[activity] ?? palette.core
  const h = y-86+Math.sin(t*1.7)*3
  platform(ctx,palette,x,y,78,colour)
  prism(ctx,palette,x,y-16,59,5,colour,'12')
  glow(ctx,x,y-24,55,colour+'6a')
  for (let i=0;i<3;i++) {
    const r = 33+10*i+Math.sin(t*2+i)*2
    ctx.strokeStyle = colour+['aa','70','4d'][i]
    ctx.beginPath()
    ctx.ellipse(x,y-25,r,r*.5,0,0,2*Math.PI)
    ctx.stroke()
  }
  for (let i=0;i<14;i++) {
    const f = (i*.618+t*(active ? .7 : .25))%1
    const dx = Math.sin(i*14)*40
    line(ctx,[[x+dx,y-22],[x+dx,h]],colour+'22',.8)
    dot(ctx,x+dx,y-22+(h-y+22)*f,.9,colour+'b5')
  }
  const angle = .32+t*(active ? .88 : .22)
  glow(ctx,x,h,98,colour+palette.halo)
  glow(ctx,x,h,42,colour+'99')
  if (active) {
    ctx.save()
    ctx.setLineDash([7,5])
    ctx.lineDashOffset = -t*25
    ctx.strokeStyle = palette.orbit
    ctx.beginPath()
    ctx.ellipse(x,h,75,32,-.18,0,2*Math.PI)
    ctx.stroke()
    ctx.restore()
  }
  cube(ctx,palette,x,h,20,-angle,colour,true)
  cube(ctx,palette,x,h,47,angle,colour,false)
  glow(ctx,x,h,17,'#ebe2ffb0')
  if (palette.outcomes[activity]) verdict(ctx,palette,x,h,activity,colour)
}

function circuit(ctx,[x,y],[endX,endY],colour,time,enabled,transfer=false) {
  if (transfer) line(ctx,[[x,y],[endX,endY]],colour+'22',19)
  for (let i=-1;i<=1;i++) {
    const offset = 6*i
    const start = y+offset, end = endY+offset
    const tint = enabled ? '96' : '45'
    line(ctx,[[x,start],[endX,end]],transfer ? colour : colour+tint,transfer ? 1.6 : 1)
    if (!enabled) continue
    const f = (time+.48+i*.33)%1
    const u = x+(endX-x)*f, v = start+(end-start)*f
    line(ctx,[[u,v],[u-11,v-11*(end-start)/(endX-x)]],transfer ? '#e0fff6' : colour,2)
    glow(ctx,u,v,10,colour+'ab')
    dot(ctx,u,v,1.8,'#edf4ff')
  }
}

export function mountPactNetwork(canvas) {
  const ctx = canvas.getContext('2d')
  const reduced = matchMedia('(prefers-reduced-motion: reduce)')
  let palette = document.documentElement.dataset.theme === 'dark' ? night : day
  let activity = 'idle'
  let view = regular
  let frame, previous = 0, start = performance.now()

  function paint(now) {
    const t = reduced.matches ? 0 : (now-start)/1000
    ctx.resetTransform()
    ctx.clearRect(0,0,canvas.width,canvas.height)
    const scale = Math.min(canvas.width/view.width,canvas.height/view.height)
    ctx.setTransform(scale,0,0,scale,canvas.width/2-270*scale,canvas.height/2-view.centerY*scale)
    ctx.lineCap = 'round'
    ctx.lineJoin = 'round'
    ground(ctx,palette)
    const speed = activity==='validating' ? .86 : .28
    const funded = activity==='funded'
    const passing = activity==='validating' || funded || activity==='idle'
    view.terminals.forEach((point,i) => {
      circuit(ctx,point,hub,palette.partners[i],t*speed+i*.19,passing)
    })
    circuit(ctx,hub,view.vault,palette.outcomes.funded,t*.52,funded,funded)
    strongbox(ctx,palette,view.vault,funded,t)
    view.terminals.forEach((point,i) => terminal(ctx,palette,point,palette.partners[i],t+point[1]))
    processor(ctx,palette,t,activity)
  }

  function animate(now) {
    if (!canvas.isConnected) return
    if (now-previous>=32) {
      paint(now)
      previous = now
    }
    frame = requestAnimationFrame(animate)
  }

  function refresh() {
    cancelAnimationFrame(frame)
    const {width,height} = canvas.getBoundingClientRect()
    if (!width || !height) return
    view = width > 2.1*height && height < 300 ? compact : regular
    const ratio = Math.min(devicePixelRatio,3)
    canvas.width = Math.round(width*ratio)
    canvas.height = Math.round(height*ratio)
    paint(performance.now())
    if (!reduced.matches) frame = requestAnimationFrame(animate)
  }
  new ResizeObserver(refresh).observe(canvas)
  reduced.addEventListener('change',refresh)
  window.addEventListener('pactvm-theme', event => {
    palette = event.detail === 'dark' ? night : day
    refresh()
  })
  refresh()
  return function setActivity(next) {
    if (!['idle','validating','rejected','unauthorized','funded'].includes(next) || activity===next) return
    activity = next
    start = performance.now()
    paint(start)
  }
}

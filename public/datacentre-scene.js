// Axonometric drawing in a 640 × 300 view. Hardware is cached, and only the
// indicator lights and packets travelling along the traces are animated.
const tilt = .40
const project = (u, v, z = 0) => [324 + 1.07*(u-v), 185 + tilt*(u+v) - z]
const day = {
  accent: {ready:'#4b4fd7', running:'#026ca4', blocked:'#bd3748', funded:'#087651'},
  halo:'#7991f029', grid:'#586bc32e', cross:'#546bc586', pin:'#ffffff',
  trace:'#5368bf', packet:'#453da7', edge:'#455694', rail:'#4852cc',
  footing:'#8a9cdc', layer:'#cbd5fc', groove:'#a2b3ed', rim:'#f4f8ff',
  deck:'#d8e0ff', seam:'#98a9e1', inset:'#667bc8',
  front:['#e0e7ff','#a2b6ec'], side:['#e2ecff','#a4b8f7'], lid:['#ffffff','#d6deff'],
  panel:'#f6f9ff', vent:'#5a71b3', track:'#788ec3', slot:'#354580',
  divider:'#a8b9ee', grill:'#95abf0', led:'#d1d9ff', live:'#73f9c8', diode:'#ffffff'
}
const night = {
  accent: {ready:'#aa98ff', running:'#60caef', blocked:'#ff847d', funded:'#58ecc2'},
  halo:'#5446cf50', grid:'#747fee28', cross:'#909bea62', pin:'#24274d',
  trace:'#8076e9', packet:'#c9cbff', edge:'#8d94ee', rail:'#a396ff',
  footing:'#0a1027', layer:'#141739', groove:'#221e52', rim:'#393a7c',
  deck:'#232553', seam:'#54589a', inset:'#121632',
  front:['#262658','#17193e'], side:['#343477','#181b44'], lid:['#46488c','#262960'],
  panel:'#272a60', vent:'#121631', track:'#6266bc', slot:'#0a102b',
  divider:'#6065ab', grill:'#646ab3', led:'#a396ff', live:'#57eac6', diode:'#bbbffc'
}

function path(ctx, points, stroke, width = 1, fill = null) {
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

function glow(ctx, x, y, radius, colour) {
  const gradient = ctx.createRadialGradient(x, y, 0, x, y, radius)
  gradient.addColorStop(0, colour)
  gradient.addColorStop(1, colour.slice(0,7) + '00')
  ctx.fillStyle = gradient
  ctx.fillRect(x-radius,y-radius,2*radius,2*radius)
}

function disk(ctx, x, y, radius, colour) {
  ctx.fillStyle = colour
  ctx.beginPath()
  ctx.arc(x, y, radius, 0, 2*Math.PI)
  ctx.fill()
}

function gradient(ctx, start, end, first, last) {
  const gradient = ctx.createLinearGradient(...start, ...end)
  gradient.addColorStop(0, first)
  gradient.addColorStop(1, last)
  return gradient
}

function drawCampus(ctx, phase, palette) {
  const accent = palette.accent[phase]
  const lights = []
  const traces = []
  ctx.lineJoin = 'round'
  ctx.lineCap = 'round'
  glow(ctx, 330, 155, 246, palette.halo)
  for (let i=-528; i<=528; i+=24) {
    path(ctx, [project(i,-552), project(i,552)], palette.grid, .6)
    path(ctx, [project(-552,i), project(552,i)], palette.grid, .6)
  }
  for (let i=-288; i<=288; i+=96) {
    for (let j=-288; j<=288; j+=96) {
      const [x, y] = project(i, j)
      path(ctx, [[x-2,y],[x+2,y]], palette.cross, .8)
      path(ctx, [[x,y-2],[x,y+2]], palette.cross, .8)
    }
  }

  function trace(coords, colour=palette.trace) {
    const points = coords.map(([u,v]) => project(u,v, -13))
    path(ctx, points, colour+'22', 4)
    path(ctx, points, colour+'9c', 1)
    const [x,y] = points.at(-1)
    disk(ctx, x,y,3.2, colour)
    disk(ctx, x,y,1.9, palette.pin)
    traces.push({points, colour})
  }
  trace([[-89,86], [-124,86], [-124,143], [-180,143]])
  trace([[-64,128], [-85,128], [-85,158], [-131,158]], accent)
  trace([[-182,-78], [-230,-78], [-230,-36], [-245,-36]])
  trace([[64,-116], [98,-116], [98,-182], [174,-182]], accent)
  trace([[64,-99], [115,-99], [115,-166], [153,-166]])
  trace([[64,-10], [130,-10], [130,-65], [210,-65]])
  trace([[64,70], [108,70], [108,30], [160,30]], accent)
  trace([[8,151], [8,179], [-40,179], [-40,263]])

  // Laminated base with a recessed strip of light and cut corners.
  function plate(u, v, z, colour, stroke) {
    const corners = [[-u,8-v],[8-u,-v],[u-8,-v],[u,8-v],
      [u,v-8],[u-8,v],[8-u,v],[-u,v-8]]
    path(ctx, corners.map(([x,y]) => project(x,y,z)), stroke, .9, colour)
  }
  plate(64, 151, -16, palette.footing, palette.edge)
  plate(64, 151, -12, palette.layer, palette.track)
  plate(63, 150, -8, palette.groove, accent)
  plate(64, 151, -5, palette.layer, palette.track)
  plate(64, 151, 0, gradient(ctx,[145,130],[460,262],palette.rim,palette.layer),palette.edge)
  plate(59, 146, 0, palette.deck, palette.track)
  for (let v=-136; v<=136; v+=17) {
    path(ctx, [project(-58,v),project(58,v)], palette.seam, .55)
  }
  for (let u=-51; u<=51; u+=17) {
    path(ctx, [project(u,-143),project(u,143)], palette.seam, .55)
  }
  for (const v of [-108, 0, 108]) {
    path(ctx, [project(53,v-9),project(53,v+9)], accent, 1.7)
    path(ctx, [project(56,v-9),project(56,v+9)], palette.inset, 1.5)
  }

  // Each row has a side access panel, a perforated lid and hot-swap blades.
  for (let i=0; i<5; i++) {
    const v = (i-2)*54
    const z = 100
    const left = project(-41,v+25,z)
    const corner = project(41,v+25,z)
    const far = project(41,v-25,z)
    const edge = i === 2 ? accent : palette.edge
    const rail = i === 2 ? accent : palette.rail
    const front = gradient(ctx,corner,far,...palette.front)
    const side = gradient(ctx,left,project(25,v+25),...palette.side)

    path(ctx,[left, corner, project(41,v+25),project(-41,v+25)], palette.edge, .9, side)
    path(ctx,[corner, far, project(41,v-25),project(41,v+25)], edge, .9, front)
    path(ctx,[left,project(-41,v-25,z),far,corner], palette.edge, 1,
      gradient(ctx,left,far,...palette.lid))
    ctx.save()
    ctx.transform(1.07,tilt,-1.07,tilt,...project(-41,v-25,z))
    ctx.fillStyle = palette.panel
    ctx.strokeStyle = palette.track
    ctx.fillRect(5,5,72,40)
    ctx.strokeRect(5,5,72,40)
    for (let slot=10; slot<=70; slot+=4) {
      path(ctx,[[slot,10],[slot,40]], palette.vent, 2.3)
      path(ctx,[[slot+1.5,10],[slot+1.5,40]], palette.seam, .8)
    }
    ctx.restore()

    ctx.save()
    ctx.transform(1.07,tilt,0,1,...left)
    ctx.strokeStyle = palette.track
    ctx.strokeRect(4,5,74,90)
    ctx.strokeStyle = palette.inset
    ctx.strokeRect(5,6,72,88)
    for (let s=0;s<8;s++) {
      path(ctx, [[11,14+3*s],[69,14+3*s]], palette.vent, 1.8)
      path(ctx, [[11,15+3*s],[69,15+3*s]], palette.seam, .8)
    }
    path(ctx, [[11,48],[11,67],[35,67],[35,88]], palette.track, 1)
    path(ctx, [[68,48],[51,48],[51,76],[69,76]], palette.track, 1)
    path(ctx, [[17,52],[17,61],[42,61],[42,85]], rail, 1)
    for (const [x,y] of [[17,52],[42,85],[51,48],[69,76],[11,48]]) disk(ctx,x,y,1.6,rail)
    ctx.restore()

    ctx.save()
    ctx.transform(1.07,-tilt,0,1,...corner)
    path(ctx,[[2,2],[2,98]], palette.inset, 1)
    path(ctx,[[48,2],[48,98]], palette.inset, 1)
    path(ctx,[[5,5],[45,5]], rail, 1.7)
    glow(ctx,25,5,22,rail+'45')
    for (let row=0; row<9; row++) {
      const y = 10+row*9
      ctx.fillStyle = palette.slot
      ctx.fillRect(5,y,40,7.5)
      path(ctx,[[5,y+7.5],[45,y+7.5]],palette.divider,.8)
      for (let j=0;j<6;j++) {
        path(ctx, [[9+j*2.5,y+2],[9+j*2.5,y+5]], palette.grill, 1.2)
      }
      const led = (i+row)%4 === 0 ? palette.live : palette.led
      path(ctx, [[29,y+4],[36,y+4]], led, 1.7)
      disk(ctx,40,y+4,1.05,palette.diode)
      if ((i+row)%3 === 0) {
        const [x,cy] = project(41,v-8,z-y-4)
        lights.push({x,y:cy,colour:led})
      }
    }
    path(ctx, [[5,94],[45,94]], palette.slot, 3)
    path(ctx, [[7,94],[43,94]], rail, 1)
    ctx.restore()
  }
  return {lights, traces}
}

export function mountDataCentre(canvas) {
  const ctx = canvas.getContext('2d')
  const layer = document.createElement('canvas')
  const reduced = matchMedia('(prefers-reduced-motion: reduce)')
  let phase = 'ready'
  let palette = document.documentElement.dataset.theme === 'dark' ? night : day
  let lights, traces, frame, lastFrame = 0

  function render(now) {
    ctx.resetTransform()
    ctx.clearRect(0,0,canvas.width,canvas.height)
    ctx.drawImage(layer,0,0)
    ctx.setTransform(layer.getContext('2d').getTransform())
    const t = now / 1000
    lights.forEach(({x, y, colour}, i) => {
      const brightness = .5 + .5*Math.sin(3*t + i*2.1)
      glow(ctx,x,y,6+brightness*3,colour+'65')
      disk(ctx,x,y,.7+brightness*.65,'#d9faff')
    })
    traces.forEach(({points, colour}, i) => {
      const distance = (t*(phase==='running' ? 1.6 : .65) + .93*i)%3
      const segment = Math.floor(distance)
      const from = points[segment], to = points[segment+1]
      const f = distance - segment
      const x = from[0] + (to[0]-from[0])*f
      const y = from[1] + (to[1]-from[1])*f
      glow(ctx,x,y,7,colour+'be')
      disk(ctx,x,y,1.25,palette.packet)
    })
    // Let the underlying hero gradient show through the faded edge.
    ctx.save()
    ctx.globalCompositeOperation = 'destination-out'
    ctx.fillStyle = gradient(ctx,[0,0],[100,0],'#000','#0000')
    ctx.fillRect(-500,-100,600,500)
    ctx.restore()
  }

  function animate(now) {
    if (!canvas.isConnected) return
    if (now-lastFrame>65) {
      render(now)
      lastFrame = now
    }
    frame = requestAnimationFrame(animate)
  }

  function redraw() {
    cancelAnimationFrame(frame)
    const {width, height} = canvas.getBoundingClientRect()
    if (!width || !height) return
    const ratio = Math.min(window.devicePixelRatio, 3)
    canvas.width = layer.width = Math.round(width*ratio)
    canvas.height = layer.height = Math.round(height*ratio)
    const scale = Math.min(canvas.width/510, canvas.height/300)
    const background = layer.getContext('2d')
    background.setTransform(scale,0,0,scale,canvas.width/2-320*scale,canvas.height/2-150*scale)
    const campus = drawCampus(background,phase,palette)
    lights = campus.lights
    traces = campus.traces
    render(0)
    if (!reduced.matches) frame = requestAnimationFrame(animate)
  }

  new ResizeObserver(redraw).observe(canvas)
  reduced.addEventListener('change', redraw)
  window.addEventListener('pactvm-theme', event => {
    palette = event.detail === 'dark' ? night : day
    redraw()
  })
  redraw()
  return function setPhase(next) {
    if (next === phase || !Object.hasOwn(palette.accent,next)) return
    phase = next
    redraw()
  }
}

// 「环穹擂台 / Halo Arena」环境层：环形悬浮看台、分段黄铜转播环、中央投影光柱、
// 思考光束与交锋波纹。擂台外壳只建一次，棋盘与各赛制桌台仍由 arena3d.js / models 负责。
import * as THREE from 'three'
import { applyArenaMaps, pickArenaTexture } from './arena3d-textures.js'

const HALO_RADIUS = 7.9
const HALO_Y = 7.15
const ARENA_RADIUS = 12.4
const SEGMENTS = 16
const HALF_PI = Math.PI / 2

function alphaColor(color, alpha) {
  const raw = String(color || '').trim().replace('#', '')
  if (!/^[0-9a-fA-F]{3,8}$/.test(raw)) return color
  const hex = raw.length <= 4 ? raw.split('').map((ch) => ch + ch).join('') : raw
  const n = parseInt(hex.slice(0, 6), 16)
  const r = (n >> 16) & 255
  const g = (n >> 8) & 255
  const b = n & 255
  return ['rgb', 'a(', r, ', ', g, ', ', b, ', ', alpha, ')'].join('')
}

function radialTexture(white, soft) {
  const canvas = document.createElement('canvas')
  canvas.width = 256
  canvas.height = 256
  const ctx = canvas.getContext('2d')
  const grad = ctx.createRadialGradient(128, 128, 4, 128, 128, 126)
  grad.addColorStop(0, white)
  grad.addColorStop(0.34, alphaColor(white, 0.72))
  grad.addColorStop(0.7, alphaColor(white, 0.16))
  grad.addColorStop(1, alphaColor(white, 0))
  ctx.fillStyle = grad
  ctx.fillRect(0, 0, 256, 256)
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.minFilter = THREE.LinearFilter
  texture.userData = { shared: true }
  return texture
}

function ringTexture(white) {
  const canvas = document.createElement('canvas')
  canvas.width = 256
  canvas.height = 256
  const ctx = canvas.getContext('2d')
  const grad = ctx.createRadialGradient(128, 128, 34, 128, 128, 124)
  grad.addColorStop(0, alphaColor(white, 0))
  grad.addColorStop(0.56, alphaColor(white, 0.04))
  grad.addColorStop(0.72, alphaColor(white, 0.95))
  grad.addColorStop(0.8, alphaColor(white, 0.28))
  grad.addColorStop(1, alphaColor(white, 0))
  ctx.fillStyle = grad
  ctx.fillRect(0, 0, 256, 256)
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.minFilter = THREE.LinearFilter
  texture.userData = { shared: true }
  return texture
}

export function createHaloArena({ css, quality = 'high', textures = undefined }) {
  const texOpts = textures === undefined ? { level: quality } : { pack: textures, level: quality }
  const gold = css('--a3-gold')
  const brassColor = css('--a3-brass') || gold
  const cyan = css('--a3-cyan')
  const cream = css('--a3-white')
  const space = css('--a3-space')
  const stageColor = css('--a3-stage')
  const podColor = css('--a3-pod')
  const white = css('--a3-white')
  const glowTex = radialTexture(white)
  const ringTex = ringTexture(white)
  const group = new THREE.Group()
  group.name = 'halo-arena'

  // ---- 深空星尘 ----
  const dustCount = quality === 'low' ? 150 : quality === 'medium' ? 300 : 460
  const dustPositions = new Float32Array(dustCount * 3)
  for (let i = 0; i < dustCount; i += 1) {
    const angle = Math.random() * Math.PI * 2
    const radius = 11 + Math.random() * 27
    dustPositions[i * 3] = Math.cos(angle) * radius
    dustPositions[i * 3 + 1] = 0.4 + Math.random() * 12
    dustPositions[i * 3 + 2] = Math.sin(angle) * radius
  }
  const dustGeo = new THREE.BufferGeometry()
  dustGeo.setAttribute('position', new THREE.Float32BufferAttribute(dustPositions, 3))
  const dustMat = new THREE.PointsMaterial({ color: css('--a3-star'), size: 0.075, transparent: true, opacity: 0.7, depthWrite: false, sizeAttenuation: true })
  const dust = new THREE.Points(dustGeo, dustMat)
  group.add(dust)

  // 近景漂浮金尘：少量暖色颗粒绕着擂台缓慢上升。
  const moteCount = quality === 'low' ? 36 : 90
  const motePositions = new Float32Array(moteCount * 3)
  for (let i = 0; i < moteCount; i += 1) {
    const angle = Math.random() * Math.PI * 2
    const radius = 4.5 + Math.random() * 7
    motePositions[i * 3] = Math.cos(angle) * radius
    motePositions[i * 3 + 1] = 0.6 + Math.random() * 5.4
    motePositions[i * 3 + 2] = Math.sin(angle) * radius
  }
  const moteGeo = new THREE.BufferGeometry()
  moteGeo.setAttribute('position', new THREE.Float32BufferAttribute(motePositions, 3))
  const moteMat = new THREE.PointsMaterial({ color: gold, size: 0.055, transparent: true, opacity: 0.45, depthWrite: false, blending: THREE.AdditiveBlending })
  const motes = new THREE.Points(moteGeo, moteMat)
  group.add(motes)

  // ---- 悬浮环形擂台底座 ----
  const baseGroup = new THREE.Group()
  group.add(baseGroup)

  const darkMetal = new THREE.MeshStandardMaterial({ color: css('--a3-pod'), metalness: 0.72, roughness: 0.36 })
  const brassColorHi = css('--a3-brass-hi') || gold
  const brass = new THREE.MeshStandardMaterial({ color: brassColorHi, metalness: 0.58, roughness: 0.34, emissive: new THREE.Color(gold), emissiveIntensity: 0.06 })
  applyArenaMaps(brass, {
    color: 'brassColor', normal: 'brassNormal', roughness: 'brassRough',
    normalScale: 0.5, white,
  }, texOpts)
  const glass = new THREE.MeshPhysicalMaterial({
    color: cyan,
    metalness: 0.08,
    roughness: 0.12,
    transparent: true,
    opacity: 0.12,
    side: THREE.DoubleSide,
    depthWrite: false,
  })
  applyArenaMaps(glass, { normal: 'glassNormal', roughness: 'glassRough', normalScale: 0.14 }, texOpts)
  const cyanLine = new THREE.MeshBasicMaterial({ color: cyan, transparent: true, opacity: 0.42 })
  const goldLine = new THREE.MeshBasicMaterial({ color: gold, transparent: true, opacity: 0.55 })

  // 悬浮岛底：下方收窄的暗色基座，暗示整座擂台悬在深空。
  const island = new THREE.Mesh(new THREE.CylinderGeometry(ARENA_RADIUS - 0.9, 4.8, 2.8, 96), darkMetal)
  island.position.y = -2.35
  island.receiveShadow = true
  baseGroup.add(island)
  const islandCore = new THREE.Mesh(
    new THREE.TorusGeometry(5.0, 0.11, 8, 96),
    new THREE.MeshBasicMaterial({ color: cyan, transparent: true, opacity: 0.32 }),
  )
  islandCore.rotation.x = HALF_PI
  islandCore.position.y = -3.55
  baseGroup.add(islandCore)

  // 三级环形台阶：最外最宽，向内收，形成体育场看台层次。
  const steps = [
    { top: ARENA_RADIUS + 0.85, bottom: ARENA_RADIUS + 1.15, h: 0.26, y: -0.92, color: stageColor },
    { top: ARENA_RADIUS + 0.38, bottom: ARENA_RADIUS + 0.62, h: 0.24, y: -0.66, color: podColor },
    { top: ARENA_RADIUS, bottom: ARENA_RADIUS + 0.22, h: 0.22, y: -0.42, color: stageColor },
  ]
  for (const step of steps) {
    const mesh = new THREE.Mesh(
      new THREE.CylinderGeometry(step.top, step.bottom, step.h, 96),
      new THREE.MeshStandardMaterial({ color: step.color, metalness: 0.58, roughness: 0.42 }),
    )
    mesh.position.y = step.y
    mesh.receiveShadow = true
    baseGroup.add(mesh)
  }
  const floorMat = new THREE.MeshStandardMaterial({ color: css('--a3-stage'), metalness: 0.16, roughness: 0.42 })
  applyArenaMaps(floorMat, {
    color: 'floorColor', normal: 'floorNormal', roughness: 'floorRough', ao: 'floorAo',
    normalScale: 0.22, aoIntensity: 0.92, white,
  }, texOpts)
  const floor = new THREE.Mesh(
    new THREE.CylinderGeometry(ARENA_RADIUS - 0.15, ARENA_RADIUS - 0.05, 0.12, 96),
    floorMat,
  )
  floor.position.y = -0.27
  floor.receiveShadow = true
  baseGroup.add(floor)
  // 内圈深色玻璃平台：反射转播环的冷暖光，让看台不是一块纯黑地面。
  const terraceMat = new THREE.MeshStandardMaterial({
    color: css('--a3-core'), metalness: 0.18, roughness: 0.38,
    emissive: new THREE.Color(cyan), emissiveIntensity: 0.025, side: THREE.DoubleSide,
  })
  applyArenaMaps(terraceMat, {
    color: 'floorColor', normal: 'floorNormal', roughness: 'floorRough', ao: 'floorAo',
    normalScale: 0.22, aoIntensity: 0.92, white,
  }, texOpts)
  const terrace = new THREE.Mesh(
    new THREE.RingGeometry(6.45, 11.95, 96),
    terraceMat,
  )
  terrace.rotation.x = -Math.PI / 2
  terrace.position.y = -0.195
  baseGroup.add(terrace)

  // 黄铜包边与同心圆嵌线。
  for (const [radius, tube, y, material] of [
    [ARENA_RADIUS + 0.2, 0.085, -0.22, brass],
    [ARENA_RADIUS - 0.78, 0.035, -0.19, goldLine],
    [9.95, 0.028, -0.19, cyanLine],
    [7.15, 0.04, -0.18, goldLine],
    [5.86, 0.045, -0.19, brass],
  ]) {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(radius, tube, 8, 96), material)
    ring.rotation.x = HALF_PI
    ring.position.y = y
    baseGroup.add(ring)
  }

  const midRing = new THREE.Mesh(
    new THREE.TorusGeometry(8.55, 0.022, 6, 96),
    new THREE.MeshBasicMaterial({ color: cyan, transparent: true, opacity: 0.18 }),
  )
  midRing.rotation.x = HALF_PI
  midRing.position.y = -0.18
  baseGroup.add(midRing)

  // 外圈玻璃看台围栏 + 等距立柱（实例化，1 次 draw call）。
  glass.opacity = 0.2
  const rail = new THREE.Mesh(new THREE.CylinderGeometry(ARENA_RADIUS - 0.15, ARENA_RADIUS - 0.15, 0.68, 72, 1, true), glass)
  rail.position.y = 0.15
  baseGroup.add(rail)
  const railTop = new THREE.Mesh(new THREE.TorusGeometry(ARENA_RADIUS - 0.15, 0.025, 6, 96), new THREE.MeshBasicMaterial({ color: cyan, transparent: true, opacity: 0.36 }))
  railTop.rotation.x = HALF_PI
  railTop.position.y = 0.5
  baseGroup.add(railTop)
  // 玻璃围栏外层再叠一圈极淡的蚀刻刻线，让透明材质在暗场里有可读的玻璃质感。
  const glassEtchMap = pickArenaTexture(textures === undefined ? undefined : textures, quality, 'glassEtch')
  if (glassEtchMap) {
    const railEtch = new THREE.Mesh(
      new THREE.CylinderGeometry(ARENA_RADIUS - 0.145, ARENA_RADIUS - 0.145, 0.68, 72, 1, true),
      new THREE.MeshBasicMaterial({
        map: glassEtchMap, color: cyan, transparent: true, opacity: 0.17,
        blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
      }),
    )
    railEtch.position.y = 0.15
    railEtch.renderOrder = 1
    baseGroup.add(railEtch)
  }
  const postGeo = new THREE.BoxGeometry(0.07, 0.82, 0.07)
  const postMat = new THREE.MeshStandardMaterial({ color: gold, metalness: 0.86, roughness: 0.3 })
  applyArenaMaps(postMat, { normal: 'brassNormal', normalScale: 0.4 }, texOpts)
  const posts = new THREE.InstancedMesh(postGeo, postMat, 24)
  const dummy = new THREE.Object3D()
  for (let i = 0; i < 24; i += 1) {
    const angle = (i / 24) * Math.PI * 2
    dummy.position.set(Math.cos(angle) * (ARENA_RADIUS - 0.15), 0.28, Math.sin(angle) * (ARENA_RADIUS - 0.15))
    dummy.rotation.set(0, -angle, 0)
    dummy.scale.set(1, 1, 1)
    dummy.updateMatrix()
    posts.setMatrixAt(i, dummy.matrix)
  }
  posts.instanceMatrix.needsUpdate = true
  baseGroup.add(posts)

  // 遥测灯带：96 段青色短灯，沿看台内缘一圈（实例化）。
  const tickCount = 96
  const tickGeo = new THREE.BoxGeometry(0.26, 0.032, 0.055)
  const tickMat = new THREE.MeshBasicMaterial({ color: cyan, transparent: true, opacity: 0.68 })
  const ticks = new THREE.InstancedMesh(tickGeo, tickMat, tickCount)
  for (let i = 0; i < tickCount; i += 1) {
    const angle = (i / tickCount) * Math.PI * 2
    dummy.position.set(Math.cos(angle) * 10.55, -0.17, Math.sin(angle) * 10.55)
    dummy.rotation.set(0, -angle, 0)
    dummy.updateMatrix()
    ticks.setMatrixAt(i, dummy.matrix)
  }
  ticks.instanceMatrix.needsUpdate = true
  baseGroup.add(ticks)

  // 地面放射接缝：一圈若隐若现的黄铜线。
  const seamPositions = []
  for (let i = 0; i < 12; i += 1) {
    const angle = (i / 12) * Math.PI * 2 + Math.PI / 12
    seamPositions.push(Math.cos(angle) * 6.1, -0.18, Math.sin(angle) * 6.1)
    seamPositions.push(Math.cos(angle) * 10.3, -0.18, Math.sin(angle) * 10.3)
  }
  const seamGeo = new THREE.BufferGeometry()
  seamGeo.setAttribute('position', new THREE.Float32BufferAttribute(seamPositions, 3))
  const seams = new THREE.LineSegments(seamGeo, new THREE.LineBasicMaterial({ color: gold, transparent: true, opacity: 0.18 }))
  baseGroup.add(seams)

  // ---- 头顶分段黄铜转播环 ----
  const halo = new THREE.Group()
  halo.position.y = HALO_Y
  group.add(halo)
  const step = (Math.PI * 2) / SEGMENTS
  const arc = step * 0.8
  const segGeo = new THREE.TorusGeometry(HALO_RADIUS, 0.16, 7, 8, arc)
  segGeo.rotateZ(-arc / 2)
  segGeo.rotateX(HALF_PI)
  const stripGeo = new THREE.TorusGeometry(HALO_RADIUS - 0.02, 0.028, 4, 8, arc * 0.74)
  stripGeo.rotateZ(-(arc * 0.74) / 2)
  stripGeo.rotateX(HALF_PI)
  const haloBrass = new THREE.InstancedMesh(segGeo, brass, SEGMENTS)
  haloBrass.castShadow = Boolean(quality !== 'low')
  const haloStripMat = new THREE.MeshBasicMaterial({ color: brassColorHi, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending })
  const haloStrips = new THREE.InstancedMesh(stripGeo, haloStripMat, SEGMENTS)
  for (let i = 0; i < SEGMENTS; i += 1) {
    const angle = i * step
    dummy.position.set(0, 0, 0)
    dummy.rotation.set(0, -angle, 0)
    dummy.scale.set(1, 1, 1)
    dummy.updateMatrix()
    haloBrass.setMatrixAt(i, dummy.matrix)
    dummy.position.y = -0.175
    dummy.updateMatrix()
    haloStrips.setMatrixAt(i, dummy.matrix)
  }
  haloBrass.instanceMatrix.needsUpdate = true
  haloStrips.instanceMatrix.needsUpdate = true
  halo.add(haloBrass, haloStrips)

  // 悬吊索：四根极细黄铜线一直连到画外，让光环像被吊起的转播灯架。
  const cablePositions = []
  for (let i = 0; i < 4; i += 1) {
    const angle = Math.PI / 4 + (i * Math.PI) / 2
    cablePositions.push(Math.cos(angle) * HALO_RADIUS, 0.1, Math.sin(angle) * HALO_RADIUS)
    cablePositions.push(Math.cos(angle) * (HALO_RADIUS - 0.5), 7.2, Math.sin(angle) * (HALO_RADIUS - 0.5))
  }
  const cableGeo = new THREE.BufferGeometry()
  cableGeo.setAttribute('position', new THREE.Float32BufferAttribute(cablePositions, 3))
  halo.add(new THREE.LineSegments(cableGeo, new THREE.LineBasicMaterial({ color: gold, transparent: true, opacity: 0.22 })))

  // 环形内圈细光轨：反向缓慢旋转。
  const innerTrack = new THREE.Mesh(
    new THREE.TorusGeometry(HALO_RADIUS - 1.1, 0.03, 6, 96),
    new THREE.MeshBasicMaterial({ color: cyan, transparent: true, opacity: 0.42 }),
  )
  innerTrack.rotation.x = HALF_PI
  innerTrack.position.y = -0.02
  halo.add(innerTrack)

  // 活跃座位高亮弧段：跟随当前行动者。
  const activeArcMat = new THREE.MeshBasicMaterial({ color: gold, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false })
  const activeArcLen = step * 2.1
  const activeArcGeo = new THREE.TorusGeometry(HALO_RADIUS, 0.19, 8, 24, activeArcLen)
  activeArcGeo.rotateZ(-activeArcLen / 2)
  activeArcGeo.rotateX(HALF_PI)
  const activeArc = new THREE.Mesh(activeArcGeo, activeArcMat)
  activeArc.visible = false
  halo.add(activeArc)

  // 胜利/结束时的整圈金环。
  const winRingMat = new THREE.MeshBasicMaterial({ color: gold, transparent: true, opacity: 0.0, blending: THREE.AdditiveBlending, depthWrite: false })
  const winRing = new THREE.Mesh(new THREE.TorusGeometry(HALO_RADIUS, 0.1, 8, 100), winRingMat)
  winRing.rotation.x = HALF_PI
  winRing.position.y = -0.03
  halo.add(winRing)

  // ---- 中央投影光柱 ----
  const coneMat = new THREE.MeshBasicMaterial({ color: cyan, transparent: true, opacity: 0.048, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending })
  const cone = new THREE.Mesh(new THREE.ConeGeometry(5.6, 6.85, 40, 1, true), coneMat)
  cone.position.y = 3.48
  group.add(cone)
  const coneInnerMat = new THREE.MeshBasicMaterial({ color: gold, transparent: true, opacity: 0.026, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending })
  const coneInner = new THREE.Mesh(new THREE.ConeGeometry(2.8, 6.85, 32, 1, true), coneInnerMat)
  coneInner.position.y = 3.48
  group.add(coneInner)
  // 大尺度柔光：在擂台下方垫一层冷青雾气，在转播环后方垫一层暖光。
  const underGlow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: cyan, transparent: true, opacity: 0.08, blending: THREE.AdditiveBlending, depthWrite: false }))
  underGlow.position.set(0, -2.4, -4)
  underGlow.scale.set(30, 13, 1)
  group.add(underGlow)
  const haloGlow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: gold, transparent: true, opacity: 0.065, blending: THREE.AdditiveBlending, depthWrite: false }))
  haloGlow.position.set(0, HALO_Y + 0.1, -1.5)
  haloGlow.scale.set(24, 7, 1)
  group.add(haloGlow)

  // 当前座位的追光柱。
  const seatBeamMat = new THREE.MeshBasicMaterial({ color: gold, transparent: true, opacity: 0.06, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending })
  const seatBeam = new THREE.Mesh(new THREE.CylinderGeometry(0.62, 1.45, 6.7, 20, 1, true), seatBeamMat)
  seatBeam.visible = false
  group.add(seatBeam)

  // ---- 中央思考核心与思考光束 ----
  const core = new THREE.Group()
  core.position.set(0, 3.35, 0)
  const coreOrb = new THREE.Mesh(new THREE.OctahedronGeometry(0.22, 1), new THREE.MeshBasicMaterial({ color: cyan }))
  core.add(coreOrb)
  const coreGlow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: cyan, transparent: true, opacity: 0.8, blending: THREE.AdditiveBlending, depthWrite: false }))
  coreGlow.scale.set(1.2, 1.2, 1)
  core.add(coreGlow)
  const coreRing = new THREE.Mesh(new THREE.TorusGeometry(0.44, 0.022, 6, 36), new THREE.MeshBasicMaterial({ color: gold, transparent: true, opacity: 0.8 }))
  coreRing.rotation.x = HALF_PI
  core.add(coreRing)
  group.add(core)

  const thoughtMat = new THREE.MeshBasicMaterial({ color: cyan, transparent: true, opacity: 0.64, blending: THREE.AdditiveBlending, depthWrite: false })
  let thoughtMesh = null
  let thoughtCurve = null
  let thoughtParticle = null
  let thoughtKey = ''
  const duelMid = new THREE.Vector3()
  const thoughtParticleMat = new THREE.MeshBasicMaterial({ color: cyan, blending: THREE.AdditiveBlending })
  thoughtParticle = new THREE.Mesh(new THREE.SphereGeometry(0.075, 12, 8), thoughtParticleMat)
  thoughtParticle.visible = false
  group.add(thoughtParticle)

  // ---- 交锋波纹：质疑/阻挡时在两人之间展开一面全息盾与涟漪 ----
  const duel = new THREE.Group()
  duel.visible = false
  const duelDiscMat = new THREE.SpriteMaterial({ map: ringTex, color: cyan, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false })
  const duelDisc = new THREE.Sprite(duelDiscMat)
  duelDisc.scale.set(2.8, 2.8, 1)
  duel.add(duelDisc)
  const duelRingMat = new THREE.MeshBasicMaterial({ color: cyan, transparent: true, opacity: 0.8, blending: THREE.AdditiveBlending, depthWrite: false })
  const duelRing = new THREE.Mesh(new THREE.TorusGeometry(0.8, 0.04, 8, 64), duelRingMat)
  duel.add(duelRing)
  const duelCore = new THREE.Mesh(new THREE.SphereGeometry(0.13, 12, 8), new THREE.MeshBasicMaterial({ color: cyan, blending: THREE.AdditiveBlending }))
  duel.add(duelCore)
  const duelLineGeo = new THREE.BufferGeometry()
  duelLineGeo.setAttribute('position', new THREE.Float32BufferAttribute([0, 0, 0, 0, 0, 0], 3))
  const duelLineMat = new THREE.LineBasicMaterial({ color: cyan, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending })
  const duelLine = new THREE.Line(duelLineGeo, duelLineMat)
  group.add(duelLine)
  duelLine.visible = false
  duelRing.rotation.x = HALF_PI
  group.add(duel)

  // ---- 状态 ----
  const state = {
    anchors: new Map(),
    colors: [],
    activeIndex: -1,
    winnerIndex: -1,
    status: 'waiting',
    duel: null,
  }

  function resetThought() {
    if (thoughtMesh) {
      group.remove(thoughtMesh)
      thoughtMesh.geometry?.dispose?.()
      thoughtMesh = null
    }
    thoughtCurve = null
    thoughtParticle.visible = false
    thoughtKey = ''
  }

  function rebuildThought() {
    resetThought()
    const anchor = state.anchors.get(state.activeIndex)
    if (!anchor || state.status !== 'live') return
    const from = anchor.clone()
    const mid = from.clone().multiplyScalar(0.5)
    mid.y += 1.45
    const to = new THREE.Vector3(0, 3.3, 0)
    thoughtCurve = new THREE.QuadraticBezierCurve3(from, mid, to)
    const geo = new THREE.TubeGeometry(thoughtCurve, 22, 0.022, 5, false)
    thoughtMesh = new THREE.Mesh(geo, thoughtMat)
    group.add(thoughtMesh)
    thoughtParticle.visible = true
  }

  function setScene({ anchors, colors, activeIndex, winnerIndex, status, duel: duelInfo }) {
    state.anchors = anchors || new Map()
    state.colors = colors || []
    state.activeIndex = Number.isFinite(activeIndex) ? activeIndex : -1
    state.winnerIndex = Number.isFinite(winnerIndex) ? winnerIndex : -1
    state.status = status || 'waiting'
    state.duel = duelInfo || null
    const team = state.colors[state.activeIndex % (state.colors.length || 1)] || cyan
    const activeAnchor = state.anchors.get(state.activeIndex)

    if (activeAnchor && state.status === 'live') {
      const angle = Math.atan2(activeAnchor.z, activeAnchor.x)
      activeArc.visible = true
      activeArc.position.y = 0
      activeArc.rotation.y = -angle
      activeArcMat.color.set(team)
      activeArcMat.opacity = 0.85
      seatBeam.visible = true
      seatBeam.position.set(activeAnchor.x * 0.88, 3.35, activeAnchor.z * 0.88)
      seatBeamMat.color.set(team)
      seatBeamMat.opacity = 0.065
      coreOrb.material.color.set(team)
      coreGlow.material.color.set(team)
      thoughtMat.color.set(team)
      thoughtParticleMat.color.set(team)
      coneMat.color.set(cyan)
      coneInnerMat.color.set(gold)
    } else {
      activeArc.visible = false
      seatBeam.visible = false
      coreOrb.material.color.set(cyan)
      coreGlow.material.color.set(cyan)
      if (state.status === 'ended') {
        coneMat.color.set(gold)
        coneInnerMat.color.set(gold)
      } else {
        coneMat.color.set(cyan)
        coneInnerMat.color.set(gold)
      }
    }

    const winner = state.anchors.get(state.winnerIndex)
    if (state.status === 'ended' && winner) {
      const angle = Math.atan2(winner.z, winner.x)
      activeArc.visible = true
      activeArc.rotation.y = -angle
      activeArcMat.color.set(gold)
      activeArcMat.opacity = 0.95
      winRingMat.opacity = 0.62
    } else {
      winRingMat.opacity = 0
    }

    const anchorSnapshot = activeAnchor ? activeAnchor.toArray().map((v) => v.toFixed(2)).join(',') : ''
    const nextThoughtKey = `${state.activeIndex}|${state.status}|${anchorSnapshot}`
    if (nextThoughtKey !== thoughtKey) {
      thoughtKey = nextThoughtKey
      rebuildThought()
    } else if (thoughtMesh) {
      thoughtMat.color.set(team)
      thoughtParticleMat.color.set(team)
    }

    // 交锋：在两名选手之间拉起一条能量线，并在中点展开全息盾。
    const fromAnchor = state.duel && state.anchors.get(state.duel.from)
    const toAnchor = state.duel && state.anchors.get(state.duel.to)
    if (fromAnchor && toAnchor) {
      const mid = fromAnchor.clone().add(toAnchor).multiplyScalar(0.5)
      duel.position.copy(mid)
      duelDiscMat.color.set(state.colors[state.duel.to % (state.colors.length || 1)] || gold)
      duelRingMat.color.set(cyan)
      duelRing.visible = true
      duelLine.visible = true
      const posAttr = duelLine.geometry.getAttribute('position')
      const a = fromAnchor
      const b = toAnchor
      posAttr.setXYZ(0, a.x, a.y, a.z)
      posAttr.setXYZ(1, b.x, b.y, b.z)
      posAttr.needsUpdate = true
      duelLine.geometry.computeBoundingSphere()
    } else {
      duel.visible = false
      duelLine.visible = false
    }
  }

  function update(now) {
    const seconds = now * 0.001
    // 光环缓慢浮动；内圈光轨和尘埃缓慢旋转。
    halo.position.y = HALO_Y + Math.sin(seconds * 0.45) * 0.08
    innerTrack.rotation.z = seconds * 0.05
    dust.rotation.y = seconds * 0.006
    motes.rotation.y = -seconds * 0.018
    core.rotation.y = seconds * 0.36
    coreRing.rotation.z = seconds * 0.3
    coreGlow.material.opacity = 0.62 + Math.sin(seconds * 2.2) * 0.14
    coreOrb.scale.setScalar(1 + Math.sin(seconds * 2.6) * 0.08)

    if (activeArc.visible) activeArcMat.opacity = 0.72 + Math.sin(seconds * 4) * 0.16
    if (seatBeam.visible) seatBeamMat.opacity = 0.05 + Math.sin(seconds * 1.9) * 0.016
    if (winRingMat.opacity > 0) winRingMat.opacity = 0.42 + Math.sin(seconds * 2.4) * 0.12

    if (thoughtCurve && thoughtParticle.visible) {
      const u = (seconds * 0.42) % 1
      thoughtCurve.getPoint(u, thoughtParticle.position)
      thoughtParticle.scale.setScalar(0.8 + Math.sin(seconds * 8) * 0.2)
      thoughtMesh.material.opacity = 0.5 + Math.sin(seconds * 2.2) * 0.12
    }

    if (state.duel && duelLine.visible) {
      const from = state.anchors.get(state.duel.from)
      const to = state.anchors.get(state.duel.to)
      if (from && to) {
        duelMid.copy(from).add(to).multiplyScalar(0.5)
        duel.position.copy(duelMid)
        duel.position.y += Math.sin(seconds * 2.6) * 0.07
        const pulse = 0.85 + Math.sin(seconds * 5.6) * 0.12
        duelDisc.scale.setScalar(2.5 + pulse * 0.5)
        duelDiscMat.opacity = 0.7 + Math.sin(seconds * 5.6) * 0.18
        duelRing.rotation.z = seconds * 1.5
        duelRing.scale.setScalar(pulse)
        duelCore.scale.setScalar(0.9 + Math.sin(seconds * 7) * 0.25)
        duelLineMat.opacity = 0.42 + Math.sin(seconds * 4.4) * 0.16
      }
      duel.visible = true
    }
  }

  return {
    group,
    setScene,
    update,
    dispose() {
      group.traverse((child) => {
        child.geometry?.dispose?.()
        const materials = Array.isArray(child.material) ? child.material : [child.material]
        for (const material of materials) material?.dispose?.()
      })
      glowTex.dispose?.()
      ringTex.dispose?.()
    },
  }
}

export const ARENA_METRICS = Object.freeze({ HALO_RADIUS, HALO_Y, ARENA_RADIUS, SEGMENTS })

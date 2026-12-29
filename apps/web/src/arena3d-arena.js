// 「Melee Studio」3D 舞台外壳：低矮黑曜石圆台、后景黄铜拱门、地面光轨与交锋/思考特效。
// 舞台只负责环境与氛围，棋盘、专属桌台和选手舱由 arena3d.js / arena3d-models.js 提供。
import * as THREE from 'three'
import { applyArenaMaps, pickArenaTexture } from './arena3d-textures.js'
import { createStudioSkyline } from './arena3d-skyline.js'
import { createStudioVfx } from './arena3d-vfx.js'

const ARENA_RADIUS = 9.0
const HALO_RADIUS = 4.65
const HALO_Y = 0.05
const SEGMENTS = 24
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
  const grad = ctx.createRadialGradient(128, 128, 2, 128, 128, 126)
  grad.addColorStop(0, white)
  grad.addColorStop(0.32, alphaColor(white, 0.62))
  grad.addColorStop(0.66, alphaColor(white, 0.16))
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
  const grad = ctx.createRadialGradient(128, 128, 36, 128, 128, 124)
  grad.addColorStop(0, alphaColor(white, 0))
  grad.addColorStop(0.58, alphaColor(white, 0.03))
  grad.addColorStop(0.73, alphaColor(white, 0.9))
  grad.addColorStop(0.82, alphaColor(white, 0.22))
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
  const brassHi = css('--a3-brass-hi') || gold
  const cyan = css('--a3-cyan')
  const cyanSoft = css('--a3-cyan-soft') || cyan
  const white = css('--a3-white')
  const stageColor = css('--a3-stage')
  const podColor = css('--a3-pod')
  const glowTex = radialTexture(white)
  const ringTex = ringTexture(white)
  const group = new THREE.Group()
  group.name = 'halo-arena'

  // ---- 深空微尘：只保留稀疏远景，避免抢主体 ----
  const dustCount = quality === 'low' ? 80 : quality === 'medium' ? 170 : quality === 'ultra' ? 420 : 260
  const dustPositions = new Float32Array(dustCount * 3)
  for (let i = 0; i < dustCount; i += 1) {
    const angle = Math.random() * Math.PI * 2
    const radius = 15 + Math.random() * 24
    dustPositions[i * 3] = Math.cos(angle) * radius
    dustPositions[i * 3 + 1] = 2.5 + Math.random() * 14
    dustPositions[i * 3 + 2] = Math.sin(angle) * radius
  }
  const dustGeo = new THREE.BufferGeometry()
  dustGeo.setAttribute('position', new THREE.Float32BufferAttribute(dustPositions, 3))
  const dustMat = new THREE.PointsMaterial({ color: css('--a3-star'), size: 0.055, transparent: true, opacity: 0.5, depthWrite: false, sizeAttenuation: true })
  const dust = new THREE.Points(dustGeo, dustMat)
  group.add(dust)

  // ---- 圆台主体：只建一圈低矮台阶，不再用巨大的围栏和看台抢镜 ----
  const baseGroup = new THREE.Group()
  group.add(baseGroup)

  const darkMetal = new THREE.MeshStandardMaterial({ color: podColor, metalness: 0.72, roughness: 0.38 })
  const brass = new THREE.MeshStandardMaterial({ color: brassHi, metalness: 0.72, roughness: 0.28, emissive: new THREE.Color(gold), emissiveIntensity: 0.05 })
  applyArenaMaps(brass, {
    color: 'brassColor', normal: 'brassNormal', roughness: 'brassRough',
    normalScale: 0.46, white,
  }, texOpts)
  const glass = new THREE.MeshPhysicalMaterial({
    color: cyan,
    metalness: 0.05,
    roughness: 0.12,
    transparent: true,
    opacity: 0.08,
    side: THREE.DoubleSide,
    depthWrite: false,
  })
  applyArenaMaps(glass, { normal: 'glassNormal', roughness: 'glassRough', normalScale: 0.14 }, texOpts)
  const goldLine = new THREE.MeshBasicMaterial({ color: gold, transparent: true, opacity: 0.42 })
  const cyanLine = new THREE.MeshBasicMaterial({ color: cyan, transparent: true, opacity: 0.24 })

  // 悬浮岛底：下方内收，让圆台看起来悬浮在深空里。
  const island = new THREE.Mesh(new THREE.CylinderGeometry(ARENA_RADIUS - 0.12, ARENA_RADIUS - 1.5, 0.5, 96), darkMetal)
  island.position.y = -0.52
  island.receiveShadow = true
  baseGroup.add(island)

  const floorMat = new THREE.MeshStandardMaterial({ color: stageColor, metalness: 0.42, roughness: 0.34 })
  applyArenaMaps(floorMat, {
    color: 'floorColor', normal: 'floorNormal', roughness: 'floorRough', ao: 'floorAo',
    normalScale: 0.2, aoIntensity: 0.85, white,
  }, texOpts)
  const floor = new THREE.Mesh(new THREE.CylinderGeometry(ARENA_RADIUS, ARENA_RADIUS - 0.3, 0.16, 96), floorMat)
  floor.position.y = -0.22
  floor.receiveShadow = true
  baseGroup.add(floor)

  // 内圈深色镜面平台：承接桌台与选手舱的冷暖反光。
  const terraceMat = new THREE.MeshStandardMaterial({
    color: css('--a3-core'), metalness: 0.28, roughness: 0.3,
    emissive: new THREE.Color(cyan), emissiveIntensity: 0.02, side: THREE.DoubleSide,
  })
  applyArenaMaps(terraceMat, {
    color: 'floorColor', normal: 'floorNormal', roughness: 'floorRough', ao: 'floorAo',
    normalScale: 0.2, aoIntensity: 0.84, white,
  }, texOpts)
  const terrace = new THREE.Mesh(new THREE.RingGeometry(4.55, ARENA_RADIUS - 0.22, 96), terraceMat)
  terrace.rotation.x = -HALF_PI
  terrace.position.y = -0.135
  terrace.receiveShadow = true
  baseGroup.add(terrace)

  // 黄铜包边 + 同心嵌线：比旧版少一半线，只留三条清晰的层次。
  for (const [radius, tube, y, material] of [
    [ARENA_RADIUS - 0.14, 0.062, -0.15, brass],
    [7.55, 0.022, -0.125, cyanLine],
    [5.25, 0.034, -0.12, goldLine],
  ]) {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(radius, tube, 8, 96), material)
    ring.rotation.x = HALF_PI
    ring.position.y = y
    baseGroup.add(ring)
  }

  // 玻璃压圈 + 蚀刻贴图：保留高清贴图链路，但只在台沿做一圈很低的玻璃质感。
  const railEtch = pickArenaTexture(textures === undefined ? undefined : textures, quality, 'glassEtch')
  const rimGlass = new THREE.Mesh(
    new THREE.TorusGeometry(ARENA_RADIUS - 0.34, 0.16, 8, 96),
    glass,
  )
  rimGlass.rotation.x = HALF_PI
  rimGlass.position.y = -0.08
  baseGroup.add(rimGlass)
  if (railEtch) {
    const etchRing = new THREE.Mesh(
      new THREE.RingGeometry(ARENA_RADIUS - 1.25, ARENA_RADIUS - 0.42, 96),
      new THREE.MeshBasicMaterial({
        map: railEtch, color: cyan, transparent: true, opacity: 0.12,
        blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
      }),
    )
    etchRing.rotation.x = -HALF_PI
    etchRing.position.y = -0.124
    etchRing.renderOrder = 1
    baseGroup.add(etchRing)
  }

  // 低对比度遥测刻度：72 个短灯沿台沿排开，当作舞台刻度而非霓虹灯。
  const tickCount = 72
  const tickGeo = new THREE.BoxGeometry(0.16, 0.012, 0.032)
  const tickMat = new THREE.MeshBasicMaterial({ color: cyanSoft, transparent: true, opacity: 0.32 })
  const ticks = new THREE.InstancedMesh(tickGeo, tickMat, tickCount)
  const dummy = new THREE.Object3D()
  for (let i = 0; i < tickCount; i += 1) {
    const angle = (i / tickCount) * Math.PI * 2
    dummy.position.set(Math.cos(angle) * (ARENA_RADIUS - 0.72), -0.122, Math.sin(angle) * (ARENA_RADIUS - 0.72))
    dummy.rotation.set(0, -angle, 0)
    dummy.scale.set(1, 1, 1)
    dummy.updateMatrix()
    ticks.setMatrixAt(i, dummy.matrix)
  }
  ticks.instanceMatrix.needsUpdate = true
  baseGroup.add(ticks)

  // 放射接缝：12 条极淡的黄铜嵌线，把圆台分成表盘般的扇区。
  const seamPositions = []
  for (let i = 0; i < 12; i += 1) {
    const angle = (i / 12) * Math.PI * 2 + Math.PI / 12
    seamPositions.push(Math.cos(angle) * 5.1, -0.12, Math.sin(angle) * 5.1)
    seamPositions.push(Math.cos(angle) * (ARENA_RADIUS - 0.55), -0.12, Math.sin(angle) * (ARENA_RADIUS - 0.55))
  }
  const seamGeo = new THREE.BufferGeometry()
  seamGeo.setAttribute('position', new THREE.Float32BufferAttribute(seamPositions, 3))
  baseGroup.add(new THREE.LineSegments(seamGeo, new THREE.LineBasicMaterial({ color: gold, transparent: true, opacity: 0.13 })))

  // 桌台下方柔光：让对局桌像被聚光灯托起。
  const poolGlow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: cyanSoft, transparent: true, opacity: 0.075, blending: THREE.AdditiveBlending, depthWrite: false }))
  poolGlow.position.set(0, -0.06, 0)
  poolGlow.scale.set(15, 15, 1)
  group.add(poolGlow)

  // ---- 后景黄铜拱门：竖在舞台后方的半圆拱，作为构图背景，不切镜头 ----
  const halo = new THREE.Group()
  halo.position.set(0, HALO_Y, -6.2)
  group.add(halo)
  const archGeo = new THREE.TorusGeometry(HALO_RADIUS, 0.075, 12, 96, Math.PI)
  const haloBrass = new THREE.Mesh(archGeo, brass)
  halo.add(haloBrass)
  const haloStrips = new THREE.Mesh(
    new THREE.TorusGeometry(HALO_RADIUS - 0.16, 0.022, 6, 96, Math.PI),
    new THREE.MeshBasicMaterial({ color: cyanSoft, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false }),
  )
  halo.add(haloStrips)
  // 拱门内侧的玻璃弧面：增加层次，也让贴图法线在侧光下有细节。
  const glassArc = new THREE.Mesh(new THREE.TorusGeometry(HALO_RADIUS - 0.32, 0.06, 8, 96, Math.PI), glass)
  glassArc.material = new THREE.MeshBasicMaterial({ color: cyanSoft, transparent: true, opacity: 0.34, blending: THREE.AdditiveBlending, depthWrite: false })
  halo.add(glassArc)
  const archGlow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: gold, transparent: true, opacity: 0.055, blending: THREE.AdditiveBlending, depthWrite: false }))
  archGlow.position.set(0, 2.2, -0.8)
  archGlow.scale.set(16, 9, 1)
  halo.add(archGlow)

  // 远景微缩城市：复用自有开源项目《现代富翁 · 环游四十格》的 Kenney CC0 GLB 模型。
  const skyline = createStudioSkyline({ css, quality })
  group.add(skyline.group)

  // 氛围视觉层：体积光束 + 漂浮余烬 + 拱门轨道火花（按档位增减）。
  const vfx = createStudioVfx({ css, quality })
  group.add(vfx.group)

  // 地面内圈光轨（缓慢反向旋转）。
  const innerTrack = new THREE.Mesh(
    new THREE.TorusGeometry(6.65, 0.018, 6, 96),
    new THREE.MeshBasicMaterial({ color: cyan, transparent: true, opacity: 0.32 }),
  )
  innerTrack.rotation.x = HALF_PI
  innerTrack.position.y = -0.115
  baseGroup.add(innerTrack)

  // 活跃座位高亮弧段：贴地显示在行动者所在一侧。
  const activeArcMat = new THREE.MeshBasicMaterial({ color: gold, transparent: true, opacity: 0.78, blending: THREE.AdditiveBlending, depthWrite: false })
  const activeArcLen = (Math.PI * 2 / SEGMENTS) * 3.2
  const activeArcGeo = new THREE.TorusGeometry(7.05, 0.045, 6, 24, activeArcLen)
  activeArcGeo.rotateZ(-activeArcLen / 2)
  const activeArc = new THREE.Mesh(activeArcGeo, activeArcMat)
  activeArc.rotation.x = HALF_PI
  activeArc.position.y = -0.108
  activeArc.visible = false
  baseGroup.add(activeArc)

  // 胜利/结束时的整圈金环。
  const winRingMat = new THREE.MeshBasicMaterial({ color: gold, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false })
  const winRing = new THREE.Mesh(new THREE.TorusGeometry(8.05, 0.05, 8, 96), winRingMat)
  winRing.rotation.x = HALF_PI
  winRing.position.y = -0.11
  baseGroup.add(winRing)

  // 当前座位的追光柱（仅 live 时可见，低透明度）。
  const seatBeamMat = new THREE.MeshBasicMaterial({ color: gold, transparent: true, opacity: 0.04, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending })
  const seatBeam = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 1.1, 4.2, 20, 1, true), seatBeamMat)
  seatBeam.visible = false
  group.add(seatBeam)

  // ---- 中央思考核心与思考光束（仅直播时出现） ----
  const core = new THREE.Group()
  core.position.set(0, 3.55, 0)
  core.visible = false
  const coreOrb = new THREE.Mesh(new THREE.IcosahedronGeometry(0.16, 1), new THREE.MeshBasicMaterial({ color: cyan }))
  core.add(coreOrb)
  const coreGlow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: cyan, transparent: true, opacity: 0.7, blending: THREE.AdditiveBlending, depthWrite: false }))
  coreGlow.scale.set(1.05, 1.05, 1)
  core.add(coreGlow)
  const coreRing = new THREE.Mesh(new THREE.TorusGeometry(0.38, 0.018, 6, 36), new THREE.MeshBasicMaterial({ color: gold, transparent: true, opacity: 0.58 }))
  coreRing.rotation.x = HALF_PI
  core.add(coreRing)
  group.add(core)

  const thoughtMat = new THREE.MeshBasicMaterial({ color: cyan, transparent: true, opacity: 0.56, blending: THREE.AdditiveBlending, depthWrite: false })
  let thoughtMesh = null
  let thoughtCurve = null
  let thoughtParticle = null
  let thoughtKey = ''
  const thoughtParticleMat = new THREE.MeshBasicMaterial({ color: cyan, blending: THREE.AdditiveBlending })
  thoughtParticle = new THREE.Mesh(new THREE.SphereGeometry(0.06, 12, 8), thoughtParticleMat)
  thoughtParticle.visible = false
  group.add(thoughtParticle)

  // ---- 交锋波纹：质疑/阻挡时在两人之间展开一面全息盾与涟漪 ----
  const duel = new THREE.Group()
  duel.visible = false
  const duelDiscMat = new THREE.SpriteMaterial({ map: ringTex, color: cyan, transparent: true, opacity: 0.82, blending: THREE.AdditiveBlending, depthWrite: false })
  const duelDisc = new THREE.Sprite(duelDiscMat)
  duelDisc.scale.set(2.2, 2.2, 1)
  duel.add(duelDisc)
  const duelRingMat = new THREE.MeshBasicMaterial({ color: cyan, transparent: true, opacity: 0.72, blending: THREE.AdditiveBlending, depthWrite: false })
  const duelRing = new THREE.Mesh(new THREE.TorusGeometry(0.7, 0.032, 8, 64), duelRingMat)
  duelRing.rotation.x = HALF_PI
  duel.add(duelRing)
  const duelCore = new THREE.Mesh(new THREE.SphereGeometry(0.1, 12, 8), new THREE.MeshBasicMaterial({ color: cyan, blending: THREE.AdditiveBlending }))
  duel.add(duelCore)
  const duelLineGeo = new THREE.BufferGeometry()
  duelLineGeo.setAttribute('position', new THREE.Float32BufferAttribute([0, 0, 0, 0, 0, 0], 3))
  const duelLineMat = new THREE.LineBasicMaterial({ color: cyan, transparent: true, opacity: 0.45, blending: THREE.AdditiveBlending })
  const duelLine = new THREE.Line(duelLineGeo, duelLineMat)
  duelLine.visible = false
  group.add(duelLine)
  group.add(duel)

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
    const mid = from.clone().multiplyScalar(0.55)
    mid.y = Math.max(from.y, 2.2) + 1.05
    const to = core.position.clone()
    thoughtCurve = new THREE.QuadraticBezierCurve3(from, mid, to)
    const geo = new THREE.TubeGeometry(thoughtCurve, 22, 0.016, 5, false)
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
    const live = Boolean(activeAnchor && state.status === 'live')

    core.visible = live
    if (live) {
      const angle = Math.atan2(activeAnchor.z, activeAnchor.x)
      activeArc.visible = true
      activeArc.rotation.y = -angle
      activeArcMat.color.set(team)
      activeArcMat.opacity = 0.78
      seatBeam.visible = true
      seatBeam.position.set(activeAnchor.x * 0.94, Math.max(1.9, activeAnchor.y * 0.45), activeAnchor.z * 0.94)
      seatBeamMat.color.set(team)
      seatBeamMat.opacity = 0.04
      coreOrb.material.color.set(team)
      coreGlow.material.color.set(team)
      thoughtMat.color.set(team)
      thoughtParticleMat.color.set(team)
    } else {
      activeArc.visible = false
      seatBeam.visible = false
      coreOrb.material.color.set(cyan)
      coreGlow.material.color.set(cyan)
    }

    const winner = state.anchors.get(state.winnerIndex)
    if (state.status === 'ended' && winner) {
      const angle = Math.atan2(winner.z, winner.x)
      activeArc.visible = true
      activeArc.rotation.y = -angle
      activeArcMat.color.set(gold)
      activeArcMat.opacity = 0.85
      winRingMat.opacity = 0.38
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
      posAttr.setXYZ(0, fromAnchor.x, fromAnchor.y, fromAnchor.z)
      posAttr.setXYZ(1, toAnchor.x, toAnchor.y, toAnchor.z)
      posAttr.needsUpdate = true
      duelLine.geometry.computeBoundingSphere()
    } else {
      duel.visible = false
      duelLine.visible = false
    }
  }

  function update(now) {
    const seconds = now * 0.001
    vfx.update(now)
    dust.rotation.y = seconds * 0.004
    innerTrack.rotation.z = seconds * 0.03
    core.rotation.y = seconds * 0.42
    coreRing.rotation.z = seconds * 0.28
    coreGlow.material.opacity = 0.58 + Math.sin(seconds * 2.2) * 0.12
    coreOrb.scale.setScalar(1 + Math.sin(seconds * 2.6) * 0.06)
    archGlow.material.opacity = 0.05 + Math.sin(seconds * 0.8) * 0.012
    if (activeArc.visible) activeArcMat.opacity = 0.64 + Math.sin(seconds * 3.2) * 0.14
    if (seatBeam.visible) seatBeamMat.opacity = 0.032 + Math.sin(seconds * 1.9) * 0.012
    if (winRingMat.opacity > 0) winRingMat.opacity = 0.3 + Math.sin(seconds * 2.4) * 0.09
    if (thoughtCurve && thoughtParticle.visible) {
      const u = (seconds * 0.42) % 1
      thoughtCurve.getPoint(u, thoughtParticle.position)
      thoughtParticle.scale.setScalar(0.8 + Math.sin(seconds * 8) * 0.2)
      thoughtMesh.material.opacity = 0.42 + Math.sin(seconds * 2.2) * 0.1
    }
    if (state.duel && duelLine.visible) {
      const from = state.anchors.get(state.duel.from)
      const to = state.anchors.get(state.duel.to)
      if (from && to) {
        const mid = from.clone().add(to).multiplyScalar(0.5)
        duel.position.copy(mid)
        duel.position.y += Math.sin(seconds * 2.6) * 0.06
        const pulse = 0.86 + Math.sin(seconds * 5.6) * 0.1
        duelDisc.scale.setScalar(2.0 + pulse * 0.4)
        duelDiscMat.opacity = 0.62 + Math.sin(seconds * 5.6) * 0.14
        duelRing.rotation.z = seconds * 1.3
        duelRing.scale.setScalar(pulse)
        duelCore.scale.setScalar(0.86 + Math.sin(seconds * 7) * 0.2)
        duelLineMat.opacity = 0.34 + Math.sin(seconds * 4.4) * 0.12
      }
      duel.visible = true
    }
  }

  return {
    group,
    setScene,
    update,
    setVfxIntensity(value) {
      vfx.setIntensity?.(value)
    },
    dispose() {
      skyline.dispose()
      vfx.dispose()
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

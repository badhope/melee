// 迷你 3D 舞台：首页主视觉与观战页 3D 视窗共用。
// 只依赖 three core，不加载 OrbitControls；自己处理指针 / 键盘 / 缩放 / 离屏暂停。
// 颜色全部来自 theme.css 的 --s3-* 令牌（JS 里不写死颜色字面量）。
import * as THREE from '../vendor/three/three.module.js'
import { createStudioSkyline } from './arena3d-skyline.js'

const RO = typeof ResizeObserver === 'function' ? ResizeObserver : null
const IO = typeof IntersectionObserver === 'function' ? IntersectionObserver : null
const REDUCED = typeof matchMedia === 'function' ? matchMedia('(prefers-reduced-motion: reduce)') : null

function cssVar(name, fallback = '') {
  if (typeof document === 'undefined') return fallback
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return value || fallback
}

function seatSlots(count) {
  if (count <= 1) return [{ x: 0, z: 2.15, a: 0 }]
  if (count === 2) return [{ x: -3.35, z: 0.8, a: 0.4 }, { x: 3.35, z: 0.8, a: -0.4 }]
  if (count === 3) return [{ x: -3.45, z: 0.9, a: 0.6 }, { x: 3.45, z: 0.9, a: -0.6 }, { x: 0, z: -3.05, a: 0 }]
  if (count === 4) return [{ x: -3.5, z: 1.05, a: 0.6 }, { x: 3.5, z: 1.05, a: -0.6 }, { x: -3.35, z: -2.5, a: 0.35 }, { x: 3.35, z: -2.5, a: -0.35 }]
  const offset = count % 2 === 0 ? Math.PI / count : 0
  const rx = 3.7
  const rz = 2.65
  return Array.from({ length: count }, (_, i) => {
    const angle = Math.PI / 2 + offset + (i / count) * Math.PI * 2
    const x = Math.cos(angle) * rx
    const z = Math.sin(angle) * rz
    return { x, z, a: Math.atan2(-x, -z) }
  })
}

function makeNameSprite(THREE_, text) {
  const canvas = document.createElement('canvas')
  canvas.width = 384
  canvas.height = 96
  const ctx = canvas.getContext('2d')
  const serif = cssVar('--serif', 'Georgia,serif')
  ctx.clearRect(0, 0, canvas.width, canvas.height)
  ctx.font = `800 42px ${serif}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.lineWidth = 8
  ctx.strokeStyle = cssVar('--s3-space', 'black')
  ctx.strokeText(String(text || ''), canvas.width / 2, canvas.height / 2 + 2)
  ctx.fillStyle = cssVar('--s3-cream', 'white')
  ctx.fillText(String(text || ''), canvas.width / 2, canvas.height / 2 + 2)
  const texture = new THREE_.CanvasTexture(canvas)
  texture.colorSpace = THREE_.SRGBColorSpace
  texture.minFilter = THREE_.LinearFilter
  texture.generateMipmaps = false
  const material = new THREE_.SpriteMaterial({ map: texture, transparent: true, depthWrite: false })
  const sprite = new THREE_.Sprite(material)
  sprite.scale.set(1.75, 0.44, 1)
  return sprite
}

function disposeObject(root) {
  root.traverse((obj) => {
    if (obj.geometry) obj.geometry.dispose()
    const mats = Array.isArray(obj.material) ? obj.material : obj.material ? [obj.material] : []
    for (const mat of mats) {
      if (mat.map) mat.map.dispose()
      mat.dispose()
    }
  })
}

/**
 * 把一块 3D 观战桌挂进容器。
 * @param {HTMLElement} container
 * @param {{maxDpr?: number, autoRotate?: boolean, onSeat?: (index:number)=>void}} options
 */
export function mountMiniStage(container, options = {}) {
  if (!container) return null
  let renderer
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' })
  } catch {
    container.classList.add('mini-stage-fallback')
    return { fallback: true, setState() {}, dispose() {} }
  }
  renderer.setClearColor(0x000000, 0)
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 1.08
  renderer.domElement.className = 'mini-stage-canvas'
  renderer.domElement.setAttribute('tabindex', '0')
  renderer.domElement.setAttribute('role', 'img')
  renderer.domElement.setAttribute('aria-label', options.ariaLabel || 'Interactive 3D arena')
  container.appendChild(renderer.domElement)

  const scene = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 60)
  const sharedTextures = []
  let envTexture = null
  const arenaBase = new URL('../assets/arena/', import.meta.url).href
  const loadArenaTex = (file, { srgb = false, tile = true } = {}) => {
    const texture = new THREE.TextureLoader().load(new URL(file, arenaBase).href, () => renderOnce())
    texture.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace
    if (tile) {
      texture.wrapS = THREE.RepeatWrapping
      texture.wrapT = THREE.RepeatWrapping
      texture.repeat.set(2, 2)
    }
    texture.anisotropy = 4
    sharedTextures.push(texture)
    return texture
  }
  const target = new THREE.Vector3(0, 0.25, 0)

  // ---------- lights ----------
  const hemi = new THREE.HemisphereLight(0xffffff, 0x0a1118, 1.45)
  hemi.color.set(cssVar('--s3-cream', 'white'))
  hemi.groundColor.set(cssVar('--s3-space', 'black'))
  scene.add(hemi)
  const key = new THREE.DirectionalLight(0xffffff, 2.1)
  key.color.set(cssVar('--s3-cream', 'white'))
  key.position.set(4.5, 8, 5.5)
  scene.add(key)
  const rim = new THREE.PointLight(0xffffff, 12, 22, 2)
  rim.color.set(cssVar('--s3-cyan', 'white'))
  rim.position.set(-4, 3.6, -3.6)
  scene.add(rim)
  const warm = new THREE.PointLight(0xffffff, 9, 20, 2)
  warm.color.set(cssVar('--s3-gold', 'white'))
  warm.position.set(3.8, 2.8, 3.2)
  scene.add(warm)

  // ---------- static stage: low obsidian dais + compact table + rear arch ----------
  const root = new THREE.Group()
  scene.add(root)
  const stageMat = new THREE.MeshStandardMaterial({ color: cssVar('--s3-stage', 'black'), metalness: 0.46, roughness: 0.34 })
  const disc = new THREE.Mesh(new THREE.CylinderGeometry(4.72, 4.86, 0.3, 72), stageMat)
  disc.position.y = -0.54
  root.add(disc)
  const stageInlayMat = new THREE.MeshBasicMaterial({ color: cssVar('--s3-cyan', 'white'), transparent: true, opacity: 0.2 })
  for (const [radius, tube, opacity] of [[4.42, 0.022, 0.26], [4.02, 0.016, 0.16], [3.35, 0.02, 0.18]]) {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(radius, tube, 6, 96), stageInlayMat.clone())
    ring.material.opacity = opacity
    ring.rotation.x = Math.PI / 2
    ring.position.y = -0.38
    root.add(ring)
  }
  const stageRimMat = new THREE.MeshStandardMaterial({ color: cssVar('--s3-gold', 'gold'), metalness: 0.85, roughness: 0.26, emissive: new THREE.Color(cssVar('--s3-gold', 'gold')), emissiveIntensity: 0.1 })
  const stageRim = new THREE.Mesh(new THREE.TorusGeometry(4.66, 0.045, 8, 96), stageRimMat)
  stageRim.rotation.x = Math.PI / 2
  stageRim.position.y = -0.39
  root.add(stageRim)

  // Compact table: wood rail + felt top sits on the dais instead of filling the whole stage.
  const tableBase = new THREE.Mesh(
    new THREE.CylinderGeometry(3.0, 3.24, 0.34, 72),
    new THREE.MeshStandardMaterial({ color: cssVar('--s3-pod', 'navy'), metalness: 0.55, roughness: 0.32 }),
  )
  tableBase.position.y = -0.3
  root.add(tableBase)
  const railMat = new THREE.MeshStandardMaterial({ color: cssVar('--s3-rail', 'brown'), metalness: 0.32, roughness: 0.4 })
  const rail = new THREE.Mesh(new THREE.CylinderGeometry(2.92, 3.08, 0.28, 72), railMat)
  rail.position.y = -0.16
  root.add(rail)
  const feltMat = new THREE.MeshStandardMaterial({ color: cssVar('--s3-felt', 'green'), roughness: 0.9, metalness: 0.02 })
  const felt = new THREE.Mesh(new THREE.CylinderGeometry(2.7, 2.7, 0.08, 72), feltMat)
  felt.position.y = 0.015
  root.add(felt)
  const goldRim = new THREE.Mesh(
    new THREE.TorusGeometry(2.8, 0.035, 8, 96),
    new THREE.MeshBasicMaterial({ color: cssVar('--s3-gold', 'gold'), transparent: true, opacity: 0.62 }),
  )
  goldRim.rotation.x = Math.PI / 2
  goldRim.position.y = 0.06
  root.add(goldRim)
  const feltRing = new THREE.Mesh(
    new THREE.TorusGeometry(1.65, 0.018, 6, 84),
    new THREE.MeshBasicMaterial({ color: cssVar('--s3-cyan', 'white'), transparent: true, opacity: 0.3 }),
  )
  feltRing.rotation.x = Math.PI / 2
  feltRing.position.y = 0.062
  root.add(feltRing)

  // Center brass deck + floating marker.
  const deckMat = new THREE.MeshStandardMaterial({ color: cssVar('--s3-pod', 'navy'), metalness: 0.72, roughness: 0.24, emissive: new THREE.Color(cssVar('--s3-gold', 'gold')), emissiveIntensity: 0.12 })
  const deck = new THREE.Mesh(new THREE.CylinderGeometry(0.62, 0.78, 0.16, 40), deckMat)
  deck.position.y = 0.11
  root.add(deck)
  const deckRing = new THREE.Mesh(
    new THREE.TorusGeometry(0.64, 0.026, 8, 48),
    new THREE.MeshBasicMaterial({ color: cssVar('--s3-gold', 'gold'), transparent: true, opacity: 0.8 }),
  )
  deckRing.rotation.x = Math.PI / 2
  deckRing.position.y = 0.2
  root.add(deckRing)

  // Rear portal arch: the only oversized geometry, used as a clean frame behind the table.
  const archMat = new THREE.MeshStandardMaterial({ color: cssVar('--s3-gold', 'gold'), metalness: 0.82, roughness: 0.26, emissive: new THREE.Color(cssVar('--s3-gold', 'gold')), emissiveIntensity: 0.12 })
  const arch = new THREE.Mesh(new THREE.TorusGeometry(3.1, 0.052, 10, 80, Math.PI), archMat)
  arch.position.set(0, -0.2, -3.65)
  root.add(arch)
  const archInner = new THREE.Mesh(
    new THREE.TorusGeometry(2.9, 0.016, 6, 80, Math.PI),
    new THREE.MeshBasicMaterial({ color: cssVar('--s3-cyan', 'white'), transparent: true, opacity: 0.5 }),
  )
  archInner.position.set(0, -0.2, -3.66)
  root.add(archInner)

  // 远景微缩城市：复用《现代富翁 · 环游四十格》中的 Kenney CC0 模型（GLTFLoader 加载）。
  const skyline = createStudioSkyline({ css: (name) => cssVar(name, ''), quality: 'medium', compact: true })
  root.add(skyline.group)
  container.dataset.skyline = 'loading'
  skyline.ready.then((ok) => { container.dataset.skyline = ok ? 'ready' : 'fallback'; renderOnce() })

  const markers = new THREE.Group()
  markers.position.set(0, 1.28, 0)
  root.add(markers)
  const markerMat = new THREE.MeshStandardMaterial({
    color: cssVar('--s3-gold', 'gold'), metalness: 0.75, roughness: 0.22,
    emissive: new THREE.Color(cssVar('--s3-gold', 'gold')), emissiveIntensity: 0.34,
  })
  const core = new THREE.Mesh(new THREE.OctahedronGeometry(0.26, 0), markerMat)
  core.scale.set(1, 1.35, 1)
  markers.add(core)
  const orbit = new THREE.Mesh(
    new THREE.TorusGeometry(0.5, 0.015, 8, 56),
    new THREE.MeshBasicMaterial({ color: cssVar('--s3-cyan', 'white'), transparent: true, opacity: 0.6 }),
  )
  orbit.rotation.x = 1.12
  markers.add(orbit)

  // ---------- pooled seats (up to 6): compact plinth + team orb + nameplate ----------
  const teamTokens = ['--team-1', '--team-2', '--team-3', '--team-4', '--team-5', '--team-6']
  const seats = []
  const cushionGeo = new THREE.CylinderGeometry(0.5, 0.58, 0.14, 32)
  const rimGeo = new THREE.TorusGeometry(0.52, 0.024, 8, 40)
  const haloGeo = new THREE.TorusGeometry(0.7, 0.028, 8, 48)
  const orbGeo = new THREE.IcosahedronGeometry(0.17, 1)
  for (let i = 0; i < 6; i += 1) {
    const group = new THREE.Group()
    group.visible = false
    const teamColor = cssVar(teamTokens[i % teamTokens.length], cssVar('--s3-cyan', 'white'))
    const cushionMat = new THREE.MeshStandardMaterial({ color: cssVar('--s3-pod', 'navy'), metalness: 0.5, roughness: 0.32, emissive: new THREE.Color(teamColor), emissiveIntensity: 0.08 })
    const cushion = new THREE.Mesh(cushionGeo, cushionMat)
    cushion.position.y = 0.02
    group.add(cushion)
    const teamRing = new THREE.Mesh(rimGeo, new THREE.MeshBasicMaterial({ color: teamColor, transparent: true, opacity: 0.85 }))
    teamRing.rotation.x = Math.PI / 2
    teamRing.position.y = 0.09
    group.add(teamRing)
    const orb = new THREE.Mesh(orbGeo, new THREE.MeshStandardMaterial({
      color: cssVar('--s3-pod', 'navy'), metalness: 0.45, roughness: 0.16,
      emissive: new THREE.Color(teamColor), emissiveIntensity: 0.95,
    }))
    orb.scale.set(1, 1.3, 1)
    orb.position.y = 0.78
    group.add(orb)
    const halo = new THREE.Mesh(haloGeo, new THREE.MeshBasicMaterial({ color: cssVar('--s3-gold', 'gold'), transparent: true, opacity: 0.0 }))
    halo.rotation.x = Math.PI / 2
    halo.position.y = 0.06
    group.add(halo)
    const name = makeNameSprite(THREE, '')
    name.position.set(0, 1.58, 0.08)
    name.scale.set(1.5, 0.38, 1)
    name.visible = false
    group.add(name)
    const cards = new THREE.Group()
    const chips = new THREE.Group()
    root.add(group)
    seats.push({ group, halo, name, cards, chips, cushionMat, teamColor, relY: 1.1, orb })
  }

  let seatCount = 4
  let activeIndex = 0
  let labels = []
  let interactions = 0
  container.dataset.stage3d = 'ready'

  function layoutSeats(count) {
    const n = Math.max(1, Math.min(6, Number(count) || 4))
    seatCount = n
    const placed = seatSlots(n)
    seats.forEach((seat, i) => {
      const visible = i < n
      seat.group.visible = visible
      if (!visible) return
      const p = placed[i]
      seat.group.position.set(p.x, -0.38, p.z)
      seat.group.rotation.y = p.a
      seat.relY = 1.58
    })
  }

  // ---------- interaction state ----------
  const state = {
    yaw: -0.4,
    pitch: 0.52,
    dist: 12.2,
    targetYaw: -0.4,
    targetPitch: 0.52,
    targetDist: 12.2,
    dragging: false,
    lastX: 0,
    lastY: 0,
    pointerId: null,
    hoverX: 0,
    hoverY: 0,
    lastInput: 0,
    visible: true,
    running: false,
  }
  const autoRotate = options.autoRotate !== false && !(REDUCED && REDUCED.matches)
  const reducedMotion = Boolean(REDUCED && REDUCED.matches)

  function resize() {
    const w = Math.max(1, container.clientWidth)
    const h = Math.max(1, container.clientHeight)
    const coarse = typeof matchMedia === 'function' && matchMedia('(pointer: coarse)').matches
    const dpr = Math.min(window.devicePixelRatio || 1, options.maxDpr || (coarse ? 1.25 : 1.5))
    renderer.setPixelRatio(dpr)
    renderer.setSize(w, h, false)
    camera.aspect = w / h
    camera.updateProjectionMatrix()
    if (w < 460) state.targetDist = Math.max(state.targetDist, 14.2)
  }

  function applyCamera() {
    const dist = state.dist
    const cp = Math.cos(state.pitch)
    camera.position.set(Math.sin(state.yaw) * cp * dist, Math.sin(state.pitch) * dist, Math.cos(state.yaw) * cp * dist)
    camera.lookAt(target)
  }

  function resetView() {
    state.targetYaw = -0.4
    state.targetPitch = 0.52
    state.targetDist = container.clientWidth < 460 ? 14.4 : 12.2
  }

  const canvas = renderer.domElement
  const onPointerDown = (event) => {
    if (event.button !== undefined && event.button !== 0) return
    interactions += 1
    container.dataset.stage3dInteractions = String(interactions)
    state.dragging = true
    state.pointerId = event.pointerId
    state.lastX = event.clientX
    state.lastY = event.clientY
    state.lastInput = performance.now()
    try { canvas.setPointerCapture(event.pointerId) } catch { /* noop */ }
    container.classList.add('dragging')
  }
  const onPointerMove = (event) => {
    const rect = canvas.getBoundingClientRect()
    const nx = rect.width ? (event.clientX - rect.left) / rect.width - 0.5 : 0
    const ny = rect.height ? (event.clientY - rect.top) / rect.height - 0.5 : 0
    state.hoverX = nx
    state.hoverY = ny
    if (!state.dragging) return
    const dx = event.clientX - state.lastX
    const dy = event.clientY - state.lastY
    state.lastX = event.clientX
    state.lastY = event.clientY
    state.targetYaw -= dx * 0.008
    state.targetPitch = Math.max(0.26, Math.min(0.92, state.targetPitch + dy * 0.006))
    state.lastInput = performance.now()
  }
  const onPointerUp = (event) => {
    if (!state.dragging) return
    state.dragging = false
    container.classList.remove('dragging')
    try { canvas.releasePointerCapture(state.pointerId) } catch { /* noop */ }
    state.pointerId = null
    state.lastInput = performance.now()
  }
  const onPointerLeave = () => {
    state.hoverX = 0
    state.hoverY = 0
    if (!state.dragging) state.lastInput = performance.now()
  }
  const onWheel = (event) => {
    if (!options.zoom) return
    event.preventDefault()
    interactions += 1
    container.dataset.stage3dInteractions = String(interactions)
    state.targetDist = Math.max(9.5, Math.min(18, state.targetDist + Math.sign(event.deltaY) * 0.65))
    state.lastInput = performance.now()
  }
  const onDblClick = () => { interactions += 1; container.dataset.stage3dInteractions = String(interactions); resetView() }
  const onKeyDown = (event) => {
    const key = event.key
    interactions += 1
    container.dataset.stage3dInteractions = String(interactions)
    if (key === 'ArrowLeft') state.targetYaw += 0.16
    else if (key === 'ArrowRight') state.targetYaw -= 0.16
    else if (key === 'ArrowUp') state.targetPitch = Math.min(0.92, state.targetPitch + 0.06)
    else if (key === 'ArrowDown') state.targetPitch = Math.max(0.26, state.targetPitch - 0.06)
    else if (key === '+' || key === '=') state.targetDist = Math.max(9.5, state.targetDist - 0.6)
    else if (key === '-' || key === '_') state.targetDist = Math.min(18, state.targetDist + 0.6)
    else if (key === '0' || key === 'Home') resetView()
    else return
    event.preventDefault()
    state.lastInput = performance.now()
    renderOnce()
  }
  canvas.addEventListener('pointerdown', onPointerDown)
  canvas.addEventListener('pointermove', onPointerMove)
  canvas.addEventListener('pointerup', onPointerUp)
  canvas.addEventListener('pointercancel', onPointerUp)
  canvas.addEventListener('pointerleave', onPointerLeave)
  canvas.addEventListener('wheel', onWheel, { passive: false })
  canvas.addEventListener('dblclick', onDblClick)
  canvas.addEventListener('keydown', onKeyDown)

  // ---------- run loop (paused offscreen / hidden tab / reduced motion) ----------
  let raf = 0
  let last = 0
  let phase = 0
  function renderOnce() {
    applyCamera()
    renderer.render(scene, camera)
  }
  function tick(now) {
    raf = 0
    if (!state.running) return
    const dt = Math.min(0.05, last ? (now - last) / 1000 : 0.016)
    last = now
    phase += dt
    const idle = now - state.lastInput > 1600 && !state.dragging
    if (autoRotate && idle) state.targetYaw += dt * 0.12
    // damped easing toward targets; skip work when already close
    state.yaw += (state.targetYaw - state.yaw) * Math.min(1, dt * 7.5)
    state.pitch += (state.targetPitch - state.pitch) * Math.min(1, dt * 7.5)
    state.dist += (state.targetDist - state.dist) * Math.min(1, dt * 7.5)
    if (!reducedMotion) {
      core.rotation.y = phase * 0.45
      seats.forEach((seat, i) => { if (seat.orb && seat.group.visible) seat.orb.rotation.y = phase * 0.5 + i * 0.7 })
      markers.position.y = 1.28 + Math.sin(phase * 1.5) * 0.08
      core.rotation.x = phase * 0.22
      orbit.rotation.z = phase * 0.35
      seats.forEach((seat, i) => {
        if (!seat.group.visible) return
        const isActive = i === activeIndex
        seat.halo.material.opacity = isActive ? 0.55 + Math.sin(phase * 2.4 + i) * 0.22 : 0
        seat.halo.scale.setScalar(isActive ? 1 + Math.sin(phase * 2.4) * 0.03 : 1)
      })
    }
    // subtle pointer parallax
    if (!state.dragging && !reducedMotion) {
      state.targetYaw += (state.hoverX * -0.12 - 0) * dt * 0.4
    }
    renderOnce()
    if (state.running) raf = requestAnimationFrame(tick)
  }
  function start() {
    if (state.running || !state.visible) return
    state.running = true
    container.dataset.stage3dState = 'running'
    last = 0
    if (reducedMotion) {
      renderOnce()
      state.running = false
      return
    }
    raf = requestAnimationFrame(tick)
  }
  function stop() {
    state.running = false
    container.dataset.stage3dState = 'paused'
    if (raf) cancelAnimationFrame(raf)
    raf = 0
  }

  let resizeObserver = null
  if (RO) {
    resizeObserver = new RO(() => { resize(); renderOnce() })
    resizeObserver.observe(container)
  } else {
    window.addEventListener('resize', resize)
  }
  let intersectionObserver = null
  if (IO) {
    intersectionObserver = new IO((entries) => {
      for (const entry of entries) {
        state.visible = entry.isIntersecting
        if (state.visible) start()
        else stop()
      }
    }, { threshold: 0.02 })
    intersectionObserver.observe(container)
  }
  const onVisibility = () => {
    if (document.hidden) stop()
    else if (state.visible) start()
  }
  document.addEventListener('visibilitychange', onVisibility)
  const onReducedChange = () => {
    if (REDUCED && REDUCED.matches) { stop(); renderOnce() }
    else start()
  }
  if (REDUCED && REDUCED.addEventListener) REDUCED.addEventListener('change', onReducedChange)

  function applyMiniArenaTextures() {
    try {
      const floorColor = loadArenaTex('floor-color.jpg', { srgb: true })
      const floorNormal = loadArenaTex('floor-normal.jpg')
      const floorRough = loadArenaTex('floor-roughness.jpg')
      stageMat.map = floorColor
      stageMat.normalMap = floorNormal
      stageMat.normalScale.set(0.22, 0.22)
      stageMat.roughnessMap = floorRough
      stageMat.roughness = 1
      stageMat.color.set(cssVar('--s3-cream', 'white'))

      const feltColor = loadArenaTex('felt-color.jpg', { srgb: true })
      const feltNormal = loadArenaTex('felt-normal.jpg')
      const feltRough = loadArenaTex('felt-roughness.jpg')
      feltMat.map = feltColor
      feltMat.normalMap = feltNormal
      feltMat.normalScale.set(0.4, 0.4)
      feltMat.roughnessMap = feltRough
      feltMat.roughness = 1
      feltMat.color.set(cssVar('--s3-cream', 'white'))

      const woodColor = loadArenaTex('wood-color.jpg', { srgb: true })
      const woodNormal = loadArenaTex('wood-normal.jpg')
      const woodRough = loadArenaTex('wood-roughness.jpg')
      railMat.map = woodColor
      railMat.normalMap = woodNormal
      railMat.normalScale.set(0.36, 0.36)
      railMat.roughnessMap = woodRough
      railMat.roughness = 1
      railMat.metalness = 0.16
      railMat.color.set(cssVar('--s3-cream', 'white'))

      const brassColor = loadArenaTex('brass-color.jpg', { srgb: true })
      const brassNormal = loadArenaTex('brass-normal.jpg')
      const brassRough = loadArenaTex('brass-roughness.jpg')
      for (const mat of [deckMat, archMat, stageRimMat]) {
        mat.map = brassColor
        mat.normalMap = brassNormal
        mat.normalScale.set(0.3, 0.3)
        mat.roughnessMap = brassRough
        mat.roughness = 0.85
        mat.metalness = 0.82
        mat.color.set(cssVar('--s3-cream', 'white'))
      }
      seats.forEach((seat) => {
        seat.cushionMat.normalMap = floorNormal
        seat.cushionMat.roughnessMap = floorRough
        seat.cushionMat.normalScale.set(0.18, 0.18)
      })

      const sky = loadArenaTex('sky-panorama.jpg', { srgb: true, tile: false })
      sky.mapping = THREE.EquirectangularReflectionMapping
      sky.wrapS = THREE.RepeatWrapping
      sky.wrapT = THREE.ClampToEdgeWrapping
      sky.minFilter = THREE.LinearFilter
      sky.magFilter = THREE.LinearFilter
      sky.generateMipmaps = false
      if (THREE.PMREMGenerator) {
        try {
          const pmrem = new THREE.PMREMGenerator(renderer)
          envTexture = pmrem.fromEquirectangular(sky).texture
          scene.environment = envTexture
          if ('environmentIntensity' in scene) scene.environmentIntensity = 0.38
          pmrem.dispose()
        } catch { /* environment map is optional; texture maps still apply */ }
      }
      for (const material of [stageMat, feltMat, railMat, deckMat, archMat, stageRimMat, ...seats.map((seat) => seat.cushionMat)]) material.needsUpdate = true
      renderOnce()
    } catch { /* assets missing: fall back to procedural materials */ }
  }

  resize()
  resetView()
  applyCamera()
  layoutSeats(4)
  renderOnce()
  applyMiniArenaTextures()
  start()

  return {
    fallback: false,
    setState(next = {}) {
      const n = Array.isArray(next.players) && next.players.length ? next.players.length : seatCount
      const changedLayout = n !== seatCount || JSON.stringify(labels) !== JSON.stringify(next.players || [])
      activeIndex = Math.max(0, Math.min(5, Number(next.activeIndex) || 0))
      if (Array.isArray(next.players)) {
        layoutSeats(next.players.length || seatCount)
        const names = next.players.map((p) => String(p ?? ''))
        seats.forEach((seat, i) => {
          const name = names[i]
          if (!name) { seat.name.visible = false; return }
          if (seat.name.__label !== name) {
            const fresh = makeNameSprite(THREE, name)
            seat.name.material.map?.dispose()
            seat.name.material.dispose()
            fresh.position.copy(seat.name.position)
            seats[i].group.remove(seat.name)
            seats[i].group.add(fresh)
            fresh.__label = name
            seats[i].name = fresh
          }
          seat.name.visible = true
        })
        labels = names
      }
      seats.forEach((seat, i) => {
        seat.cushionMat.emissiveIntensity = i === activeIndex ? 0.38 : 0.14
        seat.cushionMat.emissive.copy(new THREE.Color(i === activeIndex ? cssVar('--s3-cyan', 'white') : seat.teamColor))
        seat.halo.material.color.set(cssVar(i === activeIndex ? '--s3-cyan' : '--s3-gold', 'white'))
      })
      if (changedLayout) renderOnce()
    },
    resetView,
    stats() {
      return {
        calls: renderer.info.render.calls,
        triangles: renderer.info.render.triangles,
        textures: renderer.info.memory.textures,
        dpr: renderer.getPixelRatio(),
        running: state.running,
        visible: state.visible,
        interactions,
      }
    },
    dispose() {
      stop()
      skyline.dispose()
      if (resizeObserver) resizeObserver.disconnect()
      else window.removeEventListener('resize', resize)
      if (intersectionObserver) intersectionObserver.disconnect()
      document.removeEventListener('visibilitychange', onVisibility)
      if (REDUCED && REDUCED.removeEventListener) REDUCED.removeEventListener('change', onReducedChange)
      canvas.removeEventListener('pointerdown', onPointerDown)
      canvas.removeEventListener('pointermove', onPointerMove)
      canvas.removeEventListener('pointerup', onPointerUp)
      canvas.removeEventListener('pointercancel', onPointerUp)
      canvas.removeEventListener('pointerleave', onPointerLeave)
      canvas.removeEventListener('wheel', onWheel)
      canvas.removeEventListener('dblclick', onDblClick)
      canvas.removeEventListener('keydown', onKeyDown)
      disposeObject(scene)
      for (const texture of sharedTextures) texture.dispose?.()
      envTexture?.dispose?.()
      renderer.dispose()
      canvas.remove()
    },
  }
}

// 迷你 3D 舞台：首页主视觉与观战页 3D 视窗共用。
// 只依赖 three core，不加载 OrbitControls；自己处理指针 / 键盘 / 缩放 / 离屏暂停。
// 颜色全部来自 theme.css 的 --s3-* 令牌（JS 里不写死颜色字面量）。
import * as THREE from '../vendor/three/three.module.js'

const RO = typeof ResizeObserver === 'function' ? ResizeObserver : null
const IO = typeof IntersectionObserver === 'function' ? IntersectionObserver : null
const REDUCED = typeof matchMedia === 'function' ? matchMedia('(prefers-reduced-motion: reduce)') : null

function cssVar(name, fallback = '') {
  if (typeof document === 'undefined') return fallback
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return value || fallback
}

function seatSlots(count) {
  if (count <= 1) return [{ x: 0, z: 2.1, a: 0 }]
  if (count === 2) return [{ x: -3.2, z: 1.1, a: 0.4 }, { x: 3.2, z: 1.1, a: -0.4 }]
  if (count === 3) return [{ x: -3.5, z: 1.2, a: 0.6 }, { x: 3.5, z: 1.2, a: -0.6 }, { x: 0, z: -2.6, a: 0 }]
  if (count === 4) return [{ x: -3.55, z: 1.25, a: 0.6 }, { x: 3.55, z: 1.25, a: -0.6 }, { x: -3.55, z: -2.35, a: 0.35 }, { x: 3.55, z: -2.35, a: -0.35 }]
  const offset = count % 2 === 0 ? Math.PI / count : 0
  const rx = 3.7
  const rz = 2.55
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

  // ---------- static stage ----------
  const root = new THREE.Group()
  scene.add(root)
  const stageMat = new THREE.MeshStandardMaterial({ color: cssVar('--s3-stage', 'black'), metalness: 0.5, roughness: 0.5 })
  const disc = new THREE.Mesh(new THREE.CylinderGeometry(5.05, 5.25, 0.32, 64), stageMat)
  disc.position.y = -0.56
  root.add(disc)
  const rimRing = new THREE.Mesh(
    new THREE.TorusGeometry(4.9, 0.035, 8, 96),
    new THREE.MeshBasicMaterial({ color: cssVar('--s3-cyan', 'white'), transparent: true, opacity: 0.3 }),
  )
  rimRing.rotation.x = Math.PI / 2
  rimRing.position.y = -0.34
  root.add(rimRing)

  const railMat = new THREE.MeshStandardMaterial({ color: cssVar('--s3-rail', 'brown'), metalness: 0.5, roughness: 0.42 })
  const rail = new THREE.Mesh(new THREE.CylinderGeometry(4.35, 4.62, 0.3, 64), railMat)
  rail.position.y = -0.28
  root.add(rail)
  const feltMat = new THREE.MeshStandardMaterial({ color: cssVar('--s3-felt', 'green'), roughness: 0.92, metalness: 0.02 })
  const felt = new THREE.Mesh(new THREE.CylinderGeometry(4.08, 4.08, 0.08, 64), feltMat)
  felt.position.y = -0.1
  root.add(felt)
  const goldRim = new THREE.Mesh(
    new THREE.TorusGeometry(4.18, 0.045, 8, 96),
    new THREE.MeshBasicMaterial({ color: cssVar('--s3-gold', 'gold'), transparent: true, opacity: 0.62 }),
  )
  goldRim.rotation.x = Math.PI / 2
  goldRim.position.y = -0.06
  root.add(goldRim)

  // center deck + floating marker
  const deckMat = new THREE.MeshStandardMaterial({ color: cssVar('--s3-pod', 'navy'), metalness: 0.35, roughness: 0.46, emissive: new THREE.Color(cssVar('--s3-cyan', 'white')), emissiveIntensity: 0.08 })
  for (let i = 0; i < 4; i += 1) {
    const card = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.045, 0.76), deckMat)
    card.position.set(0, -0.02 + i * 0.05, 0)
    root.add(card)
  }
  const deckRing = new THREE.Mesh(
    new THREE.TorusGeometry(0.52, 0.025, 8, 42),
    new THREE.MeshBasicMaterial({ color: cssVar('--s3-gold', 'gold'), transparent: true, opacity: 0.72 }),
  )
  deckRing.rotation.x = Math.PI / 2
  deckRing.position.y = 0.22
  root.add(deckRing)

  const markers = new THREE.Group()
  markers.position.set(0, 1.15, 0)
  root.add(markers)
  const markerMat = new THREE.MeshStandardMaterial({
    color: cssVar('--s3-gold', 'gold'), metalness: 0.7, roughness: 0.28,
    emissive: new THREE.Color(cssVar('--s3-gold', 'gold')), emissiveIntensity: 0.28,
  })
  const core = new THREE.Mesh(new THREE.OctahedronGeometry(0.32, 0), markerMat)
  markers.add(core)
  const orbit = new THREE.Mesh(
    new THREE.TorusGeometry(0.59, 0.018, 8, 56),
    new THREE.MeshBasicMaterial({ color: cssVar('--s3-cyan', 'white'), transparent: true, opacity: 0.65 }),
  )
  orbit.rotation.x = 1.12
  markers.add(orbit)

  // ---------- pooled seats (up to 6) ----------
  const teamTokens = ['--team-1', '--team-2', '--team-3', '--team-4', '--team-5', '--team-6']
  const slots = seatSlots(4)
  const seats = []
  const cushionGeo = new THREE.CylinderGeometry(0.76, 0.86, 0.09, 36)
  const rimGeo = new THREE.TorusGeometry(0.78, 0.03, 8, 40)
  const haloGeo = new THREE.TorusGeometry(0.96, 0.04, 8, 48)
  const cardGeo = new THREE.BoxGeometry(0.42, 0.05, 0.6)
  const chipGeo = new THREE.CylinderGeometry(0.11, 0.11, 0.035, 18)
  const hiddenMat = new THREE.MeshStandardMaterial({ color: cssVar('--coup-hidden', 'navy'), metalness: 0.38, roughness: 0.44, emissive: new THREE.Color(cssVar('--s3-cyan', 'white')), emissiveIntensity: 0.06 })
  const chipMat = new THREE.MeshStandardMaterial({ color: cssVar('--s3-gold', 'gold'), metalness: 0.6, roughness: 0.36, emissive: new THREE.Color(cssVar('--s3-gold', 'gold')), emissiveIntensity: 0.12 })
  for (let i = 0; i < 6; i += 1) {
    const group = new THREE.Group()
    group.visible = false
    const teamColor = cssVar(teamTokens[i % teamTokens.length], cssVar('--s3-cyan', 'white'))
    const cushionMat = new THREE.MeshStandardMaterial({ color: cssVar('--s3-pod', 'navy'), metalness: 0.44, roughness: 0.5, emissive: new THREE.Color(teamColor), emissiveIntensity: 0.16 })
    const cushion = new THREE.Mesh(cushionGeo, cushionMat)
    cushion.position.y = -0.02
    group.add(cushion)
    const teamRing = new THREE.Mesh(rimGeo, new THREE.MeshBasicMaterial({ color: teamColor, transparent: true, opacity: 0.8 }))
    teamRing.rotation.x = Math.PI / 2
    teamRing.position.y = 0.04
    group.add(teamRing)
    const halo = new THREE.Mesh(haloGeo, new THREE.MeshBasicMaterial({ color: cssVar('--s3-gold', 'gold'), transparent: true, opacity: 0.0 }))
    halo.rotation.x = Math.PI / 2
    halo.position.y = 0.07
    group.add(halo)
    const name = makeNameSprite(THREE, '')
    name.position.set(0, 1.85, 0.12)
    name.visible = false
    group.add(name)
    const cards = new THREE.Group()
    for (let c = 0; c < 2; c += 1) {
      const card = new THREE.Mesh(cardGeo, hiddenMat)
      card.position.set(-0.28 + c * 0.56, 0.08, 0.58)
      card.rotation.x = 0.02
      cards.add(card)
      const edge = new THREE.LineSegments(new THREE.EdgesGeometry(cardGeo), new THREE.LineBasicMaterial({ color: cssVar('--s3-gold', 'gold'), transparent: true, opacity: 0.5 }))
      edge.position.copy(card.position)
      cards.add(edge)
    }
    group.add(cards)
    const chips = new THREE.Group()
    for (let c = 0; c < 4; c += 1) {
      const chip = new THREE.Mesh(chipGeo, chipMat)
      chip.position.set(0.86, 0.05 + c * 0.038, 0.16)
      chips.add(chip)
    }
    group.add(chips)
    root.add(group)
    seats.push({ group, halo, name, cards, chips, cushionMat, teamColor, relY: 1.1 })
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
      seat.group.position.set(p.x, 0, p.z)
      seat.group.rotation.y = p.a
      seat.relY = 1.85
    })
  }

  // ---------- interaction state ----------
  const state = {
    yaw: -0.32,
    pitch: 0.58,
    dist: 13.4,
    targetYaw: -0.32,
    targetPitch: 0.58,
    targetDist: 13.4,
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
    if (w < 460) state.targetDist = Math.max(state.targetDist, 15.2)
  }

  function applyCamera() {
    const dist = state.dist
    const cp = Math.cos(state.pitch)
    camera.position.set(Math.sin(state.yaw) * cp * dist, Math.sin(state.pitch) * dist, Math.cos(state.yaw) * cp * dist)
    camera.lookAt(target)
  }

  function resetView() {
    state.targetYaw = -0.32
    state.targetPitch = 0.58
    state.targetDist = container.clientWidth < 460 ? 15.6 : 13.4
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
      markers.rotation.y = phase * 0.45
      markers.position.y = 1.15 + Math.sin(phase * 1.5) * 0.08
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
      const feltColor = loadArenaTex('felt-color.jpg', { srgb: true })
      const feltNormal = loadArenaTex('felt-normal.jpg')
      const feltRough = loadArenaTex('felt-roughness.jpg')
      feltMat.map = feltColor
      feltMat.normalMap = feltNormal
      feltMat.normalScale.set(0.45, 0.45)
      feltMat.roughnessMap = feltRough
      feltMat.roughness = 1
      feltMat.color.set(cssVar('--s3-cream', 'white'))

      const woodColor = loadArenaTex('wood-color.jpg', { srgb: true })
      const woodNormal = loadArenaTex('wood-normal.jpg')
      const woodRough = loadArenaTex('wood-roughness.jpg')
      railMat.map = woodColor
      railMat.normalMap = woodNormal
      railMat.normalScale.set(0.38, 0.38)
      railMat.roughnessMap = woodRough
      railMat.roughness = 1
      railMat.metalness = 0.18
      railMat.color.set(cssVar('--s3-cream', 'white'))

      const brassColor = loadArenaTex('brass-color.jpg', { srgb: true })
      const brassNormal = loadArenaTex('brass-normal.jpg')
      const brassRough = loadArenaTex('brass-roughness.jpg')
      deckMat.map = brassColor
      deckMat.normalMap = brassNormal
      deckMat.normalScale.set(0.3, 0.3)
      deckMat.roughnessMap = brassRough
      deckMat.roughness = 1
      deckMat.metalness = 0.62

      seats.forEach((seat) => {
        seat.cushionMat.normalMap = feltNormal
        seat.cushionMat.roughnessMap = feltRough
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
          if ('environmentIntensity' in scene) scene.environmentIntensity = 0.6
          pmrem.dispose()
        } catch { /* environment map is optional; texture maps still apply */ }
      }
      for (const material of [feltMat, railMat, deckMat, ...seats.map((seat) => seat.cushionMat)]) material.needsUpdate = true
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

// 3D 联合会诊演播：只读 GET /eval/consultations/{id}，把 2–6 个模型的实时会诊
// 状态映射成讲台核心、光环、进度弧和评分牌；不另造真相，不写数据库。
// 性能策略复用 arena3d-quality.js 五档画质 + auto 动态分辨率；无 WebGL 时回退到 DOM 列表。
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js'
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js'
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js'
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js'
import { configure, el, request } from './api.js'
import { applyI18n, resolveLang, setLang, t } from './i18n.js'
import { mountLangSwitch } from './nav.js'
import { mountThemeSwitch } from './theme.js'
import { installFatalHandlers } from './fatal.js'
import { readStored, writeStored } from './storage.js'
import { QUALITY_MODES, normalizeQualityMode, qualityEnvFromBrowser, qualitySettings, resolveQuality, smoothFrameMs, dynamicResolutionStep } from './arena3d-quality.js'

installFatalHandlers()
setLang(resolveLang())
applyI18n()
configure()

const params = new URLSearchParams(location.search)
let consultId = params.get('consultation') || ''
const QUALITY_KEY = 'melee.consult3d.quality'
const POD_NAMES = ['A', 'B', 'C', 'D', 'E', 'F']
const reducedMotionQuery = typeof matchMedia === 'function' ? matchMedia('(prefers-reduced-motion: reduce)') : null
const reducedMotion = Boolean(reducedMotionQuery?.matches)

let renderer = null
let scene = null
let camera = null
let controls = null
let composer = null
let bloomPass = null
let stageHost = null
let gpuInfo = null
let noWebgl = false
let qualityMode = 'auto'
let qualityLevel = 'high'
let qualityProfile = qualitySettings('high', 1)
let adaptiveRatio = 1
let frameMsAvg = 16.7
let fpsEstimate = 60
let frameCount = 0
let frameClock = 0
let rafId = 0
let running = false
let lastFrame = 0
let spinTime = 0
let frameSampleCounter = 0

let palette = null
let teamColors = []
let floorMesh = null
let floorRing = null
let coreOrb = null
let coreHaloA = null
let coreHaloB = null
let backdropRings = []
let dustField = null
let lights = null
let pods = []
let podHitMeshes = []
const bursts = []
let cameraTween = null
let autoOrbit = false
let currentPreset = 'broadcast'
let dragging = false

let detail = null
let lastConsultId = ''
let selectedIndex = -1
let winnerIndex = -1
let lastWinnerKey = ''
let lastSignature = ''
let pollTimer = null
let polling = false
let loadingHidden = false

function readPalette() {
  const style = getComputedStyle(document.documentElement)
  // 颜色一律读取 consult3d.css 的 --c3-* 令牌；缺失时退回 #000 兜底，绝不写死主题色。
  const read = (name) => style.getPropertyValue(name).trim() || '#000'
  const teams = [1, 2, 3, 4, 5, 6].map((index) => read(`--c3-team-${index}`))
  return {
    space: read('--c3-space'),
    fog: read('--c3-fog'),
    floor: read('--c3-floor'),
    floorRing: read('--c3-floor-ring'),
    metal: read('--c3-metal'),
    metalDark: read('--c3-metal-dark'),
    text: read('--c3-text'),
    muted: read('--c3-muted'),
    panel: read('--c3-panel-solid'),
    accent: read('--c3-accent'),
    gold: read('--c3-gold'),
    cyan: read('--c3-cyan'),
    green: read('--c3-green'),
    red: read('--c3-red'),
    sky: read('--c3-sky'),
    ground: read('--c3-ground'),
    key: read('--c3-key'),
    teams,
  }
}

function teamColor(index) {
  if (!teamColors.length) teamColors = palette.teams
  return teamColors[index % teamColors.length]
}

function statusLabel(status) {
  const map = {
    queued: 'eval.consultQueued', running: 'eval.consultRunning',
    completed: 'eval.consultCompleted', failed: 'eval.consultFailed', missing: 'eval.consultFailed',
  }
  return t(map[status] || 'eval.consultQueued')
}

function statusColor(status, passed) {
  if (status === 'running') return palette.cyan
  if (status === 'completed') return passed ? palette.green : palette.gold
  if (status === 'failed' || status === 'missing') return palette.red
  return palette.muted
}

function setLoading(text) {
  const node = el('c3Loading')
  if (!node) return
  node.textContent = text
  node.hidden = false
}

function hideLoading() {
  loadingHidden = true
  if (el('c3Loading')) el('c3Loading').hidden = true
}

function setConn(text) {
  if (el('c3Conn')) el('c3Conn').textContent = text
}

function hideError() {
  if (el('c3Error')) el('c3Error').hidden = true
}

function showError(error, kind = 'error', { showLogin = false } = {}) {
  hideLoading()
  const box = el('c3Error')
  if (!box) return
  const title = el('c3ErrorTitle')
  const text = el('c3ErrorText')
  const login = el('c3ErrorLogin')
  if (kind === 'empty') {
    title.textContent = t('consult3d.noConsult')
    text.textContent = t('consult3d.noConsultHint')
    if (showLogin) {
      const next = encodeURIComponent(location.pathname + location.search)
      login.href = `login.html?next=${next}`
      login.hidden = false
    } else {
      login.hidden = true
    }
  } else {
    const raw = String(error?.message || error || '')
    if (raw.startsWith('401')) {
      title.textContent = t('consult3d.authRequired')
      text.textContent = t('consult3d.authRequired')
      const next = encodeURIComponent(location.pathname + location.search)
      login.href = `login.html?next=${next}`
      login.hidden = false
    } else if (raw.startsWith('404')) {
      title.textContent = t('consult3d.notFound')
      text.textContent = t('consult3d.notFound')
      login.hidden = true
    } else {
      title.textContent = t('consult3d.errorTitle')
      text.textContent = t('consult3d.error', { msg: raw.slice(0, 240) })
      login.hidden = true
    }
  }
  box.hidden = false
}

function probeWebgl() {
  const test = document.createElement('canvas')
  let gl2 = null
  let gl = null
  try {
    gl2 = test.getContext('webgl2')
    gl = gl2 || test.getContext('webgl') || test.getContext('experimental-webgl')
  } catch {
    gl = null
  }
  if (!gl) {
    return {
      ok: false,
      env: qualityEnvFromBrowser(navigator, window.matchMedia ? window.matchMedia.bind(window) : null, false, {}),
      caps: { renderer: '', vendor: '', maxTextureSize: 0, maxAnisotropy: 1, maxSamples: 0 },
    }
  }
  const debugInfo = gl.getExtension('WEBGL_debug_renderer_info')
  const caps = {
    renderer: debugInfo ? gl.getParameter(debugInfo.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER) || '',
    vendor: debugInfo ? gl.getParameter(debugInfo.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR) || '',
    maxTextureSize: Number(gl.getParameter(gl.MAX_TEXTURE_SIZE) || 4096),
    maxAnisotropy: 1,
    maxSamples: Number(gl.getParameter(gl.SAMPLES) || 0),
  }
  const anisoExt = gl.getExtension('EXT_texture_filter_anisotropic') || gl.getExtension('WEBKIT_EXT_texture_filter_anisotropic')
  if (anisoExt) caps.maxAnisotropy = Number(gl.getParameter(anisoExt.MAX_TEXTURE_MAX_ANISOTROPY_EXT) || 1)
  return {
    ok: true,
    env: qualityEnvFromBrowser(navigator, window.matchMedia ? window.matchMedia.bind(window) : null, Boolean(gl2), caps),
  }
}

function setupQualitySelect() {
  const select = el('c3Quality')
  if (!select) return
  select.textContent = ''
  for (const mode of QUALITY_MODES) {
    const option = document.createElement('option')
    option.value = mode
    option.textContent = t(`consult3d.quality.${mode}`)
    select.appendChild(option)
  }
  const requested = params.get('quality') || readStored(QUALITY_KEY) || 'auto'
  qualityMode = normalizeQualityMode(requested)
  select.value = qualityMode
  select.addEventListener('change', () => {
    qualityMode = normalizeQualityMode(select.value)
    writeStored(QUALITY_KEY, qualityMode)
    qualityLevel = resolveQuality(qualityMode, gpuInfo ? gpuInfo.env : {})
    qualityProfile = qualitySettings(qualityLevel, window.devicePixelRatio || 1, gpuInfo ? gpuInfo.env : {})
    adaptiveRatio = qualityProfile.pixelRatio
    applyRendererQuality()
  })
}

function applyRendererQuality() {
  if (!renderer || !scene || !camera) return
  renderer.setPixelRatio(adaptiveRatio)
  renderer.shadowMap.enabled = Boolean(qualityProfile.shadows)
  renderer.shadowMap.type = qualityProfile.shadowFilter === 'soft' ? THREE.PCFSoftShadowMap : THREE.PCFShadowMap
  renderer.toneMappingExposure = qualityProfile.exposure
  if (lights?.key) {
    lights.key.castShadow = Boolean(qualityProfile.shadows)
    lights.key.shadow.mapSize.set(qualityProfile.shadowMapSize, qualityProfile.shadowMapSize)
    if (lights.key.shadow.map) {
      lights.key.shadow.map.dispose()
      lights.key.shadow.map = null
    }
  }
  if (dustField) dustField.visible = qualityProfile.level !== 'low'
  rebuildComposer()
  for (const pod of pods) ensureLabelResolution(pod)
  if (detail) syncPods(detail.columns || [])
}

function rebuildComposer() {
  if (composer) {
    composer.dispose?.()
    composer = null
    bloomPass = null
  }
  if (!renderer || !scene || !camera) return
  if (!qualityProfile.bloom || !qualityProfile.composer) return
  const size = new THREE.Vector2()
  renderer.getDrawingBufferSize(size)
  composer = new EffectComposer(renderer)
  composer.setPixelRatio(renderer.getPixelRatio())
  composer.setSize(window.innerWidth, window.innerHeight)
  composer.addPass(new RenderPass(scene, camera))
  bloomPass = new UnrealBloomPass(
    new THREE.Vector2(Math.max(1, window.innerWidth), Math.max(1, window.innerHeight)),
    qualityProfile.bloomStrength, qualityProfile.bloomRadius, qualityProfile.bloomThreshold,
  )
  composer.addPass(bloomPass)
  composer.addPass(new OutputPass())
}

function makeFloorTexture() {
  const size = 1024
  const canvas = document.createElement('canvas')
  canvas.width = size
  canvas.height = size
  const ctx = canvas.getContext('2d')
  if (!ctx) return null
  ctx.fillStyle = palette.floor
  ctx.fillRect(0, 0, size, size)
  const c = size / 2
  const ink = palette.floorRing
  ctx.save()
  ctx.globalAlpha = 0.12
  ctx.strokeStyle = ink
  for (let i = 1; i <= 7; i += 1) {
    ctx.lineWidth = i === 3 ? 3 : 1.5
    ctx.beginPath()
    ctx.arc(c, c, (size * 0.5 * i) / 7.6, 0, Math.PI * 2)
    ctx.stroke()
  }
  for (let i = 0; i < 48; i += 1) {
    const angle = (i / 48) * Math.PI * 2
    const r0 = size * 0.16
    const r1 = i % 4 === 0 ? size * 0.49 : size * 0.43
    ctx.lineWidth = i % 4 === 0 ? 2 : 1
    ctx.beginPath()
    ctx.moveTo(c + Math.cos(angle) * r0, c + Math.sin(angle) * r0)
    ctx.lineTo(c + Math.cos(angle) * r1, c + Math.sin(angle) * r1)
    ctx.stroke()
  }
  ctx.globalAlpha = 0.18
  for (let ring = 0; ring < 4; ring += 1) {
    const radius = size * (0.18 + ring * 0.085)
    const count = 12 + ring * 6
    for (let i = 0; i < count; i += 1) {
      const angle = (i / count) * Math.PI * 2 + ring * 0.15
      ctx.fillStyle = ink
      ctx.beginPath()
      ctx.arc(c + Math.cos(angle) * radius, c + Math.sin(angle) * radius, 2.1, 0, Math.PI * 2)
      ctx.fill()
    }
  }
  ctx.restore()
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.anisotropy = qualityProfile.anisotropy
  return texture
}

function makeLabelTextureCanvas(scale) {
  const canvas = document.createElement('canvas')
  canvas.width = 512 * scale
  canvas.height = 288 * scale
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.anisotropy = qualityProfile.anisotropy
  texture.minFilter = THREE.LinearFilter
  texture.magFilter = THREE.LinearFilter
  texture.generateMipmaps = false
  return { canvas, texture, scale }
}

function roundRect(ctx, x, y, w, h, r) {
  const radius = Math.min(r, w / 2, h / 2)
  ctx.beginPath()
  ctx.moveTo(x + radius, y)
  ctx.arcTo(x + w, y, x + w, y + h, radius)
  ctx.arcTo(x + w, y + h, x, y + h, radius)
  ctx.arcTo(x, y + h, x, y, radius)
  ctx.arcTo(x, y, x + w, y, radius)
  ctx.closePath()
}

function fitText(ctx, text, maxWidth) {
  const value = String(text || '')
  if (ctx.measureText(value).width <= maxWidth) return value
  let cut = value
  while (cut.length > 1 && ctx.measureText(`${cut}…`).width > maxWidth) cut = cut.slice(0, -1)
  return `${cut}…`
}

function createPod(index, position) {
  const accent = teamColor(index)
  const group = new THREE.Group()
  group.position.copy(position)
  scene.add(group)

  const metalMat = new THREE.MeshStandardMaterial({ color: palette.metal, metalness: 0.72, roughness: 0.28 })
  const darkMat = new THREE.MeshStandardMaterial({ color: palette.metalDark, metalness: 0.55, roughness: 0.42 })
  const accentMat = new THREE.MeshStandardMaterial({
    color: accent, emissive: accent, emissiveIntensity: 0.4, metalness: 0.35, roughness: 0.3,
  })

  const pedestal = new THREE.Mesh(new THREE.CylinderGeometry(1.02, 1.16, 0.42, 36), metalMat)
  pedestal.position.y = 0.21
  pedestal.castShadow = true
  pedestal.receiveShadow = true
  group.add(pedestal)

  const baseTrim = new THREE.Mesh(new THREE.TorusGeometry(1.08, 0.065, 10, 48), accentMat)
  baseTrim.rotation.x = Math.PI / 2
  baseTrim.position.y = 0.45
  group.add(baseTrim)

  const pedestalTop = new THREE.Mesh(new THREE.CylinderGeometry(0.82, 0.9, 0.1, 32), darkMat)
  pedestalTop.position.y = 0.45
  pedestalTop.receiveShadow = true
  group.add(pedestalTop)

  const glassMat = new THREE.MeshBasicMaterial({
    color: accent, transparent: true, opacity: 0.11, side: THREE.DoubleSide,
    depthWrite: false, blending: THREE.AdditiveBlending,
  })
  const column = new THREE.Mesh(new THREE.CylinderGeometry(0.66, 0.82, 1.5, 32, 1, true), glassMat)
  column.position.y = 1.25
  group.add(column)

  const holoRingMat = new THREE.MeshBasicMaterial({ color: accent, transparent: true, opacity: 0.5, toneMapped: false })
  const holoRing = new THREE.Mesh(new THREE.TorusGeometry(0.74, 0.018, 8, 48), holoRingMat)
  holoRing.rotation.x = Math.PI / 2
  holoRing.position.y = 1.62
  group.add(holoRing)

  const orbMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(accent), toneMapped: false })
  const orb = new THREE.Mesh(new THREE.IcosahedronGeometry(0.36, 2), orbMat)
  orb.position.y = 2.24
  group.add(orb)

  const orbShellMat = new THREE.MeshBasicMaterial({
    color: accent, transparent: true, opacity: 0.22, wireframe: true, toneMapped: false,
  })
  const orbShell = new THREE.Mesh(new THREE.IcosahedronGeometry(0.47, 1), orbShellMat)
  orbShell.position.y = 2.24
  group.add(orbShell)

  const haloMat = new THREE.MeshBasicMaterial({ color: accent, transparent: true, opacity: 0.7, toneMapped: false })
  const halo = new THREE.Mesh(new THREE.TorusGeometry(0.6, 0.028, 8, 56), haloMat)
  halo.position.y = 2.24
  halo.rotation.x = Math.PI / 2.45
  group.add(halo)

  const progressMat = new THREE.MeshBasicMaterial({ color: accent, toneMapped: false, side: THREE.DoubleSide })
  const progress = new THREE.Mesh(new THREE.RingGeometry(0.92, 1.08, 48, 1, Math.PI / 2, 0.001), progressMat)
  progress.rotation.x = -Math.PI / 2
  progress.position.y = 0.52
  progress.visible = false
  group.add(progress)

  const beamMat = new THREE.MeshBasicMaterial({
    color: accent, transparent: true, opacity: 0.12, depthWrite: false,
    blending: THREE.AdditiveBlending, side: THREE.DoubleSide, toneMapped: false,
  })
  const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.48, 0.88, 4.2, 28, 1, true), beamMat)
  beam.position.y = 4.45
  beam.visible = false
  group.add(beam)

  const crownMat = new THREE.MeshBasicMaterial({ color: palette.gold, transparent: true, opacity: 0.95, toneMapped: false })
  const crown = new THREE.Mesh(new THREE.TorusGeometry(0.64, 0.045, 10, 48), crownMat)
  crown.rotation.x = Math.PI / 2
  crown.position.y = 2.95
  crown.visible = false
  group.add(crown)

  const hitMat = new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false, colorWrite: false })
  const hitMesh = new THREE.Mesh(new THREE.CylinderGeometry(1.18, 1.28, 3.7, 14), hitMat)
  hitMesh.position.y = 1.95
  hitMesh.userData.podIndex = index
  group.add(hitMesh)

  const labelMesh = new THREE.Mesh(
    new THREE.PlaneGeometry(2.58, 1.45),
    new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, depthTest: false, toneMapped: false }),
  )
  labelMesh.position.set(0, 3.76, 0)
  labelMesh.renderOrder = 12
  group.add(labelMesh)

  const start = new THREE.Vector3(0, 2.24, 0).add(position)
  const end = new THREE.Vector3(0, 1.9, 0)
  const mid = start.clone().lerp(end, 0.5)
  mid.y += 1.25
  const curve = new THREE.QuadraticBezierCurve3(start, mid, end)
  const lineMat = new THREE.LineBasicMaterial({ color: accent, transparent: true, opacity: 0.15 })
  const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(curve.getPoints(28)), lineMat)
  scene.add(line)
  const packetMat = new THREE.MeshBasicMaterial({ color: accent, toneMapped: false })
  const packet = new THREE.Mesh(new THREE.SphereGeometry(0.065, 8, 8), packetMat)
  packet.visible = false
  scene.add(packet)

  const pod = {
    index, group, pedestal, pedestalTop, baseTrim, column, holoRing, orb, orbShell, halo, progress, beam, crown, hitMesh, labelMesh, line, packet,
    curve, row: null,
    materials: { metalMat, darkMat, accentMat, glassMat, holoRingMat, orbMat, orbShellMat, haloMat, progressMat, beamMat, crownMat, lineMat, packetMat },
    labelCanvas: null, labelCtx: null, labelTexture: null, labelScale: 0,
    columnData: null, teamHex: accent, statusHex: accent, isWinner: false,
  }
  const res = makeLabelTextureCanvas(1)
  pod.labelCanvas = res.canvas
  pod.labelCtx = res.canvas.getContext('2d')
  pod.labelTexture = res.texture
  pod.labelScale = res.scale
  pod.labelMesh.material.map = res.texture
  pod.labelMesh.material.needsUpdate = true
  return pod
}

function disposePod(pod) {
  scene.remove(pod.group)
  scene.remove(pod.line)
  scene.remove(pod.packet)
  pod.group.traverse((node) => {
    if (node.geometry) node.geometry.dispose()
    if (node.material) {
      const mats = Array.isArray(node.material) ? node.material : [node.material]
      for (const mat of mats) {
        if (mat.map) mat.map.dispose()
        mat.dispose()
      }
    }
  })
  pod.line.geometry.dispose()
  pod.line.material.dispose()
  pod.packet.geometry.dispose()
  pod.packet.material.dispose()
}

function clearPods() {
  for (const pod of pods) disposePod(pod)
  pods = []
  podHitMeshes = []
}

function podPosition(index, count) {
  if (count <= 1) return new THREE.Vector3(0, 0, -1.3)
  const spread = Math.min(1.34, 0.54 * (count - 1))
  const angle = -spread + (2 * spread * index) / (count - 1)
  const radius = count >= 5 ? 4.85 : 4.35
  return new THREE.Vector3(Math.sin(angle) * radius, 0, 1.15 - Math.cos(angle) * radius * 0.62)
}

function rebuildPods(columns) {
  clearPods()
  columns.forEach((column, index) => {
    const pod = createPod(index, podPosition(index, columns.length))
    pod.modelId = column.modelId || ''
    pods.push(pod)
    podHitMeshes.push(pod.hitMesh)
  })
}

function ensureLabelResolution(pod) {
  const target = Math.max(1, Math.min(2, Math.round(qualityProfile.textureScale || 1)))
  if (pod.labelCanvas && pod.labelScale === target) return
  const res = makeLabelTextureCanvas(target)
  pod.labelCanvas = res.canvas
  pod.labelCtx = res.canvas.getContext('2d')
  pod.labelTexture = res.texture
  pod.labelScale = res.scale
  pod.labelMesh.material.map = res.texture
  pod.labelMesh.material.needsUpdate = true
}

function drawPodLabel(pod, column, isWinner) {
  ensureLabelResolution(pod)
  const ctx = pod.labelCtx
  if (!ctx) return
  const scale = pod.labelScale || 1
  const W = 512
  const H = 288
  ctx.setTransform(scale, 0, 0, scale, 0, 0)
  ctx.clearRect(0, 0, W, H)

  const status = column.status || 'queued'
  const passed = Boolean(column.passed)
  const line = statusColor(status, passed)
  const team = pod.teamHex
  const percent = Math.max(0, Math.min(100, Math.round(Number(column.percent || 0))))
  const winner = Boolean(isWinner && status === 'completed')

  ctx.save()
  ctx.shadowColor = palette.metalDark
  ctx.shadowBlur = 18
  ctx.shadowOffsetY = 8
  roundRect(ctx, 10, 10, W - 20, H - 20, 30)
  ctx.fillStyle = palette.panel
  ctx.fill()
  ctx.restore()

  roundRect(ctx, 10, 10, W - 20, H - 20, 30)
  ctx.lineWidth = winner ? 7 : 3
  ctx.strokeStyle = winner ? palette.gold : line
  ctx.stroke()

  ctx.save()
  roundRect(ctx, 10, 10, W - 20, H - 20, 30)
  ctx.clip()
  ctx.fillStyle = team
  ctx.fillRect(10, 10, 14, H - 20)
  ctx.restore()

  ctx.textBaseline = 'alphabetic'
  ctx.fillStyle = palette.text
  ctx.font = '700 34px "Noto Sans SC", "Segoe UI", system-ui, sans-serif'
  const name = fitText(ctx, column.modelName || column.modelId || `Pod ${POD_NAMES[pod.index] || pod.index + 1}`, 400)
  ctx.fillText(name, 42, 70)

  ctx.fillStyle = palette.muted
  ctx.font = '500 19px "Noto Sans SC", "Segoe UI", system-ui, sans-serif'
  const sub = fitText(ctx, `${column.provider || 'custom'} · ${column.model || ''}`, 390)
  ctx.fillText(sub, 42, 103)

  ctx.fillStyle = status === 'queued' ? palette.muted : line
  ctx.font = '800 78px "IBM Plex Mono", "Cascadia Code", Consolas, monospace'
  ctx.fillText(`${percent}%`, 40, 194)

  const checks = Array.isArray(column.result?.checks) ? column.result.checks : []
  const passedChecks = checks.filter((item) => item.ok).length
  ctx.fillStyle = palette.muted
  ctx.font = '600 17px "Noto Sans SC", "Segoe UI", system-ui, sans-serif'
  const checksText = checks.length ? t('consult3d.checksSummary', { passed: passedChecks, total: checks.length }) : t('consult3d.noChecks')
  ctx.fillText(fitText(ctx, checksText, 250), 42, 242)

  // 状态徽章：右上角，长状态文案要缩进面板内。
  const badge = winner ? t('consult3d.winnerBadge') : statusLabel(status)
  ctx.font = '800 17px "Noto Sans SC", "Segoe UI", system-ui, sans-serif'
  const badgeWidth = Math.min(180, ctx.measureText(badge).width + 28)
  const badgeX = W - badgeWidth - 26
  roundRect(ctx, badgeX, 34, badgeWidth, 38, 19)
  ctx.fillStyle = winner ? palette.gold : line
  ctx.globalAlpha = winner ? 0.96 : 0.16
  ctx.fill()
  ctx.globalAlpha = 1
  ctx.fillStyle = winner ? palette.panel : line
  ctx.textAlign = 'center'
  ctx.fillText(fitText(ctx, badge, badgeWidth - 18), badgeX + badgeWidth / 2, 60)
  ctx.textAlign = 'left'

  ctx.fillStyle = palette.muted
  ctx.font = '700 14px "Noto Sans SC", "Segoe UI", system-ui, sans-serif'
  ctx.fillText(`POD ${POD_NAMES[pod.index] || String(pod.index + 1)}`, 42, 268)

  if (pod.labelTexture) pod.labelTexture.needsUpdate = true
}

function updatePodVisuals(pod, column, index, winner) {
  pod.columnData = column
  pod.isWinner = winner
  pod.teamHex = teamColor(index)
  const status = column.status || 'queued'
  const passed = Boolean(column.passed)
  const statusHex = statusColor(status, passed)
  pod.statusHex = statusHex
  const teamColorObj = new THREE.Color(pod.teamHex)
  const statusColorObj = new THREE.Color(statusHex)

  pod.materials.accentMat.color.copy(teamColorObj)
  pod.materials.accentMat.emissive.copy(teamColorObj)
  pod.materials.accentMat.emissiveIntensity = selectedIndex === index ? 0.85 : 0.42
  pod.materials.glassMat.color.copy(teamColorObj)
  pod.materials.holoRingMat.color.copy(teamColorObj)

  const orbColor = statusColorObj.clone().multiplyScalar(qualityLevel === 'low' ? 1.0 : 1.35)
  pod.materials.orbMat.color.copy(orbColor)
  pod.materials.orbShellMat.color.copy(statusColorObj)
  pod.materials.orbShellMat.opacity = status === 'running' ? 0.4 : status === 'completed' ? 0.2 : 0.14
  pod.materials.haloMat.color.copy(statusColorObj)
  pod.materials.haloMat.opacity = status === 'queued' ? 0.3 : 0.78
  pod.materials.progressMat.color.copy(statusColorObj)

  const percent = Math.max(0, Math.min(100, Number(column.percent || 0)))
  if (percent > 0.01) {
    pod.progress.geometry.dispose()
    pod.progress.geometry = new THREE.RingGeometry(0.92, 1.08, 48, 1, Math.PI / 2, Math.PI * 2 * (percent / 100))
    pod.progress.visible = true
  } else {
    pod.progress.visible = false
  }

  const beamOn = status === 'running' || winner
  pod.beam.visible = beamOn
  pod.materials.beamMat.color.copy(winner ? new THREE.Color(palette.gold) : statusColorObj)
  pod.materials.beamMat.opacity = winner ? 0.2 : 0.11
  pod.crown.visible = winner
  pod.materials.crownMat.color.set(palette.gold)

  pod.materials.lineMat.color.copy(statusColorObj)
  pod.materials.lineMat.opacity = status === 'running' ? 0.62 : status === 'queued' ? 0.12 : 0.24
  pod.packet.visible = status === 'running' && !noWebgl
  pod.materials.packetMat.color.copy(statusColorObj)

  drawPodLabel(pod, column, winner)
  pod.row = { status, percent, winner }
}

function syncPods(columns) {
  if (!scene || noWebgl) return
  if (pods.length !== columns.length || pods.some((pod, index) => pod.modelId !== (columns[index].modelId || ''))) {
    rebuildPods(columns)
  }
  columns.forEach((column, index) => updatePodVisuals(pods[index], column, index, index === winnerIndex))
}

function spawnWinnerBurst(pod) {
  if (!scene || !pod || noWebgl || reducedMotion || qualityLevel === 'low') return
  const count = qualityLevel === 'ultra' ? 160 : qualityLevel === 'high' ? 110 : 64
  const positions = new Float32Array(count * 3)
  const velocities = new Float32Array(count * 3)
  const origin = pod.group.position.clone().add(new THREE.Vector3(0, 2.65, 0))
  for (let i = 0; i < count; i += 1) {
    positions[i * 3] = origin.x
    positions[i * 3 + 1] = origin.y
    positions[i * 3 + 2] = origin.z
    const theta = Math.random() * Math.PI * 2
    const up = 1.4 + Math.random() * 3.2
    const spread = 0.7 + Math.random() * 2.3
    velocities[i * 3] = Math.cos(theta) * spread
    velocities[i * 3 + 1] = up
    velocities[i * 3 + 2] = Math.sin(theta) * spread
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3))
  const material = new THREE.PointsMaterial({
    color: palette.gold, size: qualityLevel === 'ultra' ? 0.11 : 0.085, transparent: true, opacity: 0.95,
    depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false,
  })
  const points = new THREE.Points(geometry, material)
  scene.add(points)
  bursts.push({ points, velocities, age: 0, life: 2.3 })
}

function buildStaticScene() {
  palette = readPalette()
  teamColors = palette.teams
  scene = new THREE.Scene()
  scene.background = new THREE.Color(palette.space)
  scene.fog = new THREE.Fog(palette.fog, 14, 46)

  camera = new THREE.PerspectiveCamera(42, window.innerWidth / Math.max(1, window.innerHeight), 0.1, 120)
  camera.position.set(0, 5.2, 10.8)
  camera.lookAt(0, 1.9, -0.35)

  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: 'high-performance' })
  renderer.setSize(window.innerWidth, window.innerHeight)
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.info.autoReset = false
  renderer.shadowMap.enabled = Boolean(qualityProfile.shadows)
  stageHost.appendChild(renderer.domElement)
  renderer.domElement.setAttribute('aria-hidden', 'true')

  controls = new OrbitControls(camera, renderer.domElement)
  controls.target.set(0, 1.9, -0.35)
  controls.enableDamping = true
  controls.dampingFactor = 0.085
  controls.minDistance = 4.2
  controls.maxDistance = qualityMode === 'auto' && camera.aspect < 0.75 ? 44 : 26
  controls.maxPolarAngle = Math.PI * 0.49
  controls.screenSpacePanning = true
  controls.addEventListener('start', () => { dragging = true; cameraTween = null })
  controls.addEventListener('end', () => { dragging = false })

  lights = {
    hemi: new THREE.HemisphereLight(new THREE.Color(palette.sky), new THREE.Color(palette.ground), 1.35),
    key: new THREE.DirectionalLight(new THREE.Color(palette.key), 2.9),
    fill: new THREE.PointLight(new THREE.Color(palette.cyan), 32, 24, 2),
    rim: new THREE.PointLight(new THREE.Color(palette.gold), 26, 24, 2),
  }
  lights.key.position.set(5.5, 9.5, 6.5)
  lights.key.castShadow = Boolean(qualityProfile.shadows)
  lights.key.shadow.mapSize.set(qualityProfile.shadowMapSize, qualityProfile.shadowMapSize)
  lights.key.shadow.camera.left = -9
  lights.key.shadow.camera.right = 9
  lights.key.shadow.camera.top = 9
  lights.key.shadow.camera.bottom = -9
  lights.key.shadow.camera.near = 0.5
  lights.key.shadow.camera.far = 28
  lights.key.shadow.bias = -0.0005
  lights.fill.position.set(-5.2, 4.2, 4.5)
  lights.rim.position.set(4.6, 3.8, -4.5)
  scene.add(lights.hemi, lights.key, lights.fill, lights.rim)

  const floorMat = new THREE.MeshStandardMaterial({
    color: '#FFFFFF', roughness: 0.58, metalness: 0.28,
    map: makeFloorTexture(),
  })
  floorMesh = new THREE.Mesh(new THREE.CircleGeometry(9.8, 96), floorMat)
  floorMesh.rotation.x = -Math.PI / 2
  floorMesh.receiveShadow = true
  scene.add(floorMesh)

  const floorRingMat = new THREE.MeshBasicMaterial({ color: palette.gold, transparent: true, opacity: 0.55, toneMapped: false })
  floorRing = new THREE.Mesh(new THREE.TorusGeometry(9.7, 0.035, 8, 120), floorRingMat)
  floorRing.rotation.x = Math.PI / 2
  floorRing.position.y = 0.02
  scene.add(floorRing)

  // 中心会诊核：底座 + 旋转环 + 发光核心 + 竖向光柱
  const daisMat = new THREE.MeshStandardMaterial({ color: palette.metalDark, metalness: 0.6, roughness: 0.34 })
  const dais = new THREE.Mesh(new THREE.CylinderGeometry(1.45, 1.62, 0.24, 48), daisMat)
  dais.position.y = 0.12
  dais.receiveShadow = true
  dais.castShadow = true
  scene.add(dais)
  const daisTrim = new THREE.Mesh(
    new THREE.TorusGeometry(1.56, 0.045, 8, 64),
    new THREE.MeshBasicMaterial({ color: palette.gold, transparent: true, opacity: 0.85, toneMapped: false }),
  )
  daisTrim.rotation.x = Math.PI / 2
  daisTrim.position.y = 0.26
  scene.add(daisTrim)

  const coreMat = new THREE.MeshBasicMaterial({
    color: new THREE.Color(palette.cyan).multiplyScalar(qualityLevel === 'low' ? 1.0 : 1.35), toneMapped: false,
  })
  coreOrb = new THREE.Mesh(new THREE.OctahedronGeometry(0.56, 1), coreMat)
  coreOrb.position.y = 1.95
  scene.add(coreOrb)
  const coreShell = new THREE.Mesh(
    new THREE.IcosahedronGeometry(0.76, 1),
    new THREE.MeshBasicMaterial({ color: palette.accent, wireframe: true, transparent: true, opacity: 0.32, toneMapped: false }),
  )
  coreShell.position.y = 1.95
  scene.add(coreShell)
  coreOrb.userData.shell = coreShell

  const haloMatA = new THREE.MeshBasicMaterial({ color: palette.cyan, transparent: true, opacity: 0.55, toneMapped: false })
  coreHaloA = new THREE.Mesh(new THREE.TorusGeometry(1.22, 0.026, 8, 72), haloMatA)
  coreHaloA.position.y = 1.95
  coreHaloA.rotation.x = 1.05
  scene.add(coreHaloA)
  const haloMatB = new THREE.MeshBasicMaterial({ color: palette.gold, transparent: true, opacity: 0.5, toneMapped: false })
  coreHaloB = new THREE.Mesh(new THREE.TorusGeometry(0.98, 0.022, 8, 64), haloMatB)
  coreHaloB.position.y = 1.95
  coreHaloB.rotation.y = 0.8
  coreHaloB.rotation.x = 0.45
  scene.add(coreHaloB)

  const coreBeamMat = new THREE.MeshBasicMaterial({
    color: palette.cyan, transparent: true, opacity: 0.1, depthWrite: false,
    blending: THREE.AdditiveBlending, side: THREE.DoubleSide, toneMapped: false,
  })
  const coreBeam = new THREE.Mesh(new THREE.CylinderGeometry(0.35, 0.95, 5.4, 28, 1, true), coreBeamMat)
  coreBeam.position.y = 4.9
  scene.add(coreBeam)
  coreOrb.userData.beam = coreBeam

  for (let i = 0; i < 2; i += 1) {
    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(3.5 + i * 0.85, 0.03, 8, 120),
      new THREE.MeshBasicMaterial({ color: i === 0 ? palette.accent : palette.gold, transparent: true, opacity: 0.28, toneMapped: false }),
    )
    ring.position.set(0, 2.75, -3.9 - i * 0.4)
    scene.add(ring)
    backdropRings.push(ring)
  }

  const dustCount = 220
  const dustPositions = new Float32Array(dustCount * 3)
  for (let i = 0; i < dustCount; i += 1) {
    const angle = Math.random() * Math.PI * 2
    const radius = 4.5 + Math.random() * 10
    dustPositions[i * 3] = Math.cos(angle) * radius
    dustPositions[i * 3 + 1] = 0.6 + Math.random() * 7.5
    dustPositions[i * 3 + 2] = Math.sin(angle) * radius - 2
  }
  const dustGeo = new THREE.BufferGeometry()
  dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPositions, 3))
  const dustMat = new THREE.PointsMaterial({
    color: palette.cyan, size: 0.045, transparent: true, opacity: 0.5, depthWrite: false, toneMapped: false,
  })
  dustField = new THREE.Points(dustGeo, dustMat)
  scene.add(dustField)

  renderer.domElement.addEventListener('pointerdown', (event) => {
    renderer.domElement.userData.downX = event.clientX
    renderer.domElement.userData.downY = event.clientY
  })
  renderer.domElement.addEventListener('pointerup', (event) => {
    const dx = event.clientX - (renderer.domElement.userData.downX || 0)
    const dy = event.clientY - (renderer.domElement.userData.downY || 0)
    if (Math.hypot(dx, dy) > 7 || !podHitMeshes.length) return
    const rect = renderer.domElement.getBoundingClientRect()
    const pointer = new THREE.Vector2(
      ((event.clientX - rect.left) / rect.width) * 2 - 1,
      -((event.clientY - rect.top) / rect.height) * 2 + 1,
    )
    const raycaster = new THREE.Raycaster()
    raycaster.setFromCamera(pointer, camera)
    const hits = raycaster.intersectObjects(podHitMeshes, false)
    if (hits.length) {
      const index = hits[0].object.userData.podIndex
      if (Number.isInteger(index)) selectPod(index)
    } else if (selectedIndex >= 0) {
      clearSelection()
    }
  })

  resize()
  applyRendererQuality()
  setCameraPreset('broadcast', { instant: true })
}

function resize() {
  if (!renderer || !camera) return
  const width = Math.max(1, window.innerWidth)
  const height = Math.max(1, window.innerHeight)
  renderer.setSize(width, height)
  camera.aspect = width / height
  camera.fov = camera.aspect < 0.75 ? 56 : camera.aspect < 1.1 ? 48 : 42
  camera.updateProjectionMatrix()
  if (controls) controls.maxDistance = camera.aspect < 0.75 ? 46 : 28
  if (composer) composer.setSize(width, height)
  if (detail && !cameraTween && currentPreset !== 'free') {
    // 宽高比变化后重算转播/俯视机位，避免手机竖屏把讲台裁出画面。
    setCameraPreset(currentPreset, { instant: true })
  }
}

function cameraView(preset) {
  const aspect = camera?.aspect || 1
  const fov = camera?.fov || 42
  const hFovTan = Math.tan(THREE.MathUtils.degToRad(fov / 2)) * aspect
  const fit = Math.min(34, Math.max(10.6, 6.4 / Math.max(0.16, hFovTan)))
  if (preset === 'top') {
    return { position: new THREE.Vector3(0, fit * 0.95, fit * 0.24), target: new THREE.Vector3(0, 0.3, -0.45) }
  }
  if (preset === 'side') {
    return { position: new THREE.Vector3(fit * 0.82, 4.4, fit * 0.5), target: new THREE.Vector3(0, 1.75, -0.4) }
  }
  return { position: new THREE.Vector3(0, 4.9, fit * 0.96), target: new THREE.Vector3(0, 1.9, -0.35) }
}

function updateCameraButtons() {
  for (const button of document.querySelectorAll('.c3-cam[data-camera]')) {
    const preset = button.dataset.camera
    button.classList.toggle('on', preset === currentPreset)
    if (preset === 'focus') button.disabled = selectedIndex < 0
  }
  const autoButton = el('c3Auto')
  if (autoButton) autoButton.setAttribute('aria-pressed', String(autoOrbit))
}

function tweenCamera(position, target, duration = 680) {
  if (!camera || !controls) return
  const actual = reducedMotion ? 0 : duration
  if (actual === 0) {
    camera.position.copy(position)
    controls.target.copy(target)
    cameraTween = null
    controls.update()
    return
  }
  cameraTween = {
    fromPos: camera.position.clone(),
    toPos: position.clone(),
    fromTarget: controls.target.clone(),
    toTarget: target.clone(),
    start: performance.now(),
    duration: actual,
  }
}

function setCameraPreset(preset, { instant = false } = {}) {
  if (!camera || noWebgl) return
  if (preset === 'free') {
    cameraTween = null
    currentPreset = 'free'
    updateCameraButtons()
    return
  }
  if (preset === 'focus') {
    if (selectedIndex < 0) return
    focusCameraOnPod(selectedIndex, { instant })
    return
  }
  if (!['broadcast', 'top', 'side'].includes(preset)) return
  autoOrbit = false
  currentPreset = preset
  const view = cameraView(preset)
  tweenCamera(view.position, view.target, instant ? 0 : 680)
  updateCameraButtons()
}

function focusCameraOnPod(index, { instant = false } = {}) {
  if (!camera || !pods[index] || noWebgl) return
  autoOrbit = false
  currentPreset = 'focus'
  const pos = pods[index].group.position
  const aspect = camera.aspect || 1
  const narrow = aspect < 0.75
  const zoom = narrow ? 1.28 : aspect < 1.1 ? 1.18 : 1
  // 宽屏把讲台略偏右让出左侧 HUD；竖屏则拉远居中，把讲台放在底部抽屉上方。
  const shiftX = narrow ? 0 : 0.95
  const toPos = new THREE.Vector3(pos.x - shiftX, narrow ? 3.25 : 2.85, pos.z + 8.4 * zoom)
  const toTarget = new THREE.Vector3(pos.x - shiftX, narrow ? 2.05 : 2.35, pos.z)
  tweenCamera(toPos, toTarget, instant ? 0 : 620)
  updateCameraButtons()
}

function toggleAutoOrbit() {
  if (reducedMotion || noWebgl) return
  autoOrbit = !autoOrbit
  if (autoOrbit) {
    cameraTween = null
    currentPreset = 'free'
  }
  updateCameraButtons()
}

function selectPod(index, { focus = true } = {}) {
  if (!detail || !Number.isInteger(index) || index < 0 || index >= detail.columns.length) return
  selectedIndex = index
  if (focus && !noWebgl) focusCameraOnPod(index)
  updateCameraButtons()
  if (detail && pods.length) {
    pods.forEach((pod, podIndex) => {
      pod.materials.accentMat.emissiveIntensity = selectedIndex === podIndex ? 0.85 : 0.42
    })
  }
  renderModelList()
  renderDetail()
}

function clearSelection() {
  selectedIndex = -1
  if (currentPreset === 'focus' && !noWebgl) setCameraPreset('broadcast')
  updateCameraButtons()
  renderModelList()
  renderDetail()
}

function renderModelList() {
  const list = el('c3Models')
  if (!list) return
  list.textContent = ''
  const columns = detail?.columns || []
  columns.forEach((column, index) => {
    const item = document.createElement('li')
    const button = document.createElement('button')
    button.type = 'button'
    button.className = `c3-model${selectedIndex === index ? ' on' : ''}${index === winnerIndex ? ' winner' : ''}`
    button.setAttribute('aria-pressed', String(selectedIndex === index))
    button.setAttribute('aria-label', t('consult3d.selectedAria', { name: column.modelName || column.modelId || '' }))

    const dot = document.createElement('span')
    dot.className = 'c3-dot'
    dot.style.background = teamColor(index)
    dot.style.color = teamColor(index)

    const main = document.createElement('span')
    main.className = 'c3-model-main'
    const name = document.createElement('b')
    name.textContent = column.modelName || column.modelId || '—'
    const meta = document.createElement('small')
    meta.textContent = `${column.provider || 'custom'} · ${column.model || ''}`
    main.append(name, meta)

    const score = document.createElement('span')
    score.className = 'c3-model-score'
    const pct = document.createElement('b')
    pct.textContent = `${Math.round(Number(column.percent || 0))}%`
    const state = document.createElement('small')
    state.textContent = statusLabel(column.status)
    score.append(pct, state)

    button.append(dot, main, score)
    button.addEventListener('click', () => selectPod(index))
    item.appendChild(button)
    list.appendChild(item)
  })
  if (!columns.length) {
    const empty = document.createElement('li')
    empty.className = 'c3-muted'
    empty.textContent = t('consult3d.focusHint')
    list.appendChild(empty)
  }
}

function renderDetail() {
  const column = detail && selectedIndex >= 0 ? detail.columns[selectedIndex] : null
  const empty = el('c3DetailEmpty')
  const body = el('c3DetailBody')
  if (!empty || !body) return
  if (!column) {
    empty.hidden = false
    body.hidden = true
    return
  }
  empty.hidden = true
  body.hidden = false
  const name = column.modelName || column.modelId || '—'
  el('c3DetailName').textContent = name
  const state = el('c3DetailState')
  state.textContent = column.status === 'completed'
    ? `${statusLabel(column.status)} · ${column.passed ? t('eval.consultPass') : t('eval.consultFail')}`
    : statusLabel(column.status)
  state.className = `c3-tag ${column.status === 'completed' ? (column.passed ? 'ok' : 'bad') : ''}`
  el('c3DetailPct').textContent = `${Math.round(Number(column.percent || 0))}%`
  const checks = Array.isArray(column.result?.checks) ? column.result.checks : []
  const passedCount = checks.filter((item) => item.ok).length
  el('c3DetailChecks').textContent = checks.length
    ? t('consult3d.checksSummary', { passed: passedCount, total: checks.length })
    : t('consult3d.noChecks')
  el('c3DetailTime').textContent = Number.isFinite(Number(column.elapsedMs)) && column.elapsedMs !== null
    ? t('consult3d.seconds', { s: (Number(column.elapsedMs) / 1000).toFixed(1) })
    : '—'

  const errorNode = el('c3DetailError')
  if (column.error) {
    errorNode.hidden = false
    errorNode.textContent = t('eval.consultError', { msg: String(column.error).slice(0, 240) })
  } else {
    errorNode.hidden = true
    errorNode.textContent = ''
  }

  const chips = el('c3DetailChips')
  chips.textContent = ''
  for (const check of checks) {
    const chip = document.createElement('span')
    chip.className = `c3-chip ${check.ok ? 'ok' : 'bad'}`
    chip.textContent = `${check.ok ? '✓' : '✗'} ${check.name}`
    chip.title = check.detail || ''
    chips.appendChild(chip)
  }

  const output = column.result?.output
  const trace = String(output || '')
  el('c3DetailTrace').textContent = trace
    ? (trace.length > 6000 ? `${trace.slice(0, 6000)}…` : trace)
    : t('consult3d.transcriptEmpty')
}

function computeWinner(columns) {
  let index = -1
  let best = -Infinity
  columns.forEach((column, position) => {
    if (column.status !== 'completed') return
    const percent = Number(column.percent || 0)
    if (percent > best) {
      best = percent
      index = position
    }
  })
  return { index, percent: best }
}

function detailSignature(data) {
  const columns = (data.columns || []).map((column) => {
    const checks = Array.isArray(column.result?.checks) ? column.result.checks.length : 0
    const output = String(column.result?.output || '')
    return `${column.modelId}:${column.status}:${column.passed ? 1 : 0}:${Math.round(Number(column.percent || 0))}:${checks}:${output.length}:${column.error ? 1 : 0}`
  }).join('|')
  return `${data.consultationId}:${data.status}:${data.completedModels || 0}:${data.totalModels || 0}:${columns}`
}

function applyDetail(data) {
  const isNew = data.consultationId !== lastConsultId
  if (isNew) {
    lastConsultId = data.consultationId
    selectedIndex = -1
    lastWinnerKey = ''
    lastSignature = ''
    currentPreset = 'broadcast'
    autoOrbit = false
    cameraTween = null
  }
  detail = data
  const columns = Array.isArray(data.columns) ? data.columns : []
  const signature = detailSignature(data)
  if (!isNew && signature === lastSignature) {
    hideError()
    hideLoading()
    setConn(`${statusLabel(data.status)} · ${t('eval.consultProgress', { done: data.completedModels || 0, total: data.totalModels || columns.length })}`)
    return
  }
  lastSignature = signature

  const total = columns.length || data.totalModels || 0
  const done = data.completedModels || columns.filter((column) => column.status === 'completed').length
  const winner = computeWinner(columns)
  winnerIndex = data.status === 'completed' ? winner.index : -1

  if (selectedIndex >= columns.length) selectedIndex = -1

  const title = data.task?.title || data.taskTitle || data.taskId || '—'
  if (el('c3Task')) el('c3Task').textContent = title
  document.title = `${title} · ${t('consult3d.title')}`

  const pill = el('c3Status')
  if (pill) {
    pill.className = `c3-pill ${data.status || 'queued'}`
    pill.textContent = statusLabel(data.status)
  }
  if (el('c3ProgressText')) {
    el('c3ProgressText').textContent = t('eval.consultProgress', { done, total })
  }
  if (el('c3ProgressBar')) el('c3ProgressBar').setAttribute('aria-valuenow', String(total ? Math.round((done / total) * 100) : 0))
  if (el('c3ProgressFill')) el('c3ProgressFill').style.width = `${total ? Math.round((done / total) * 100) : 0}%`
  setConn(`${statusLabel(data.status)} · ${t('eval.consultProgress', { done, total })}`)
  if (el('c3ModelCount')) el('c3ModelCount').textContent = t('consult3d.modelCount', { n: total })

  const winnerBox = el('c3Winner')
  if (winnerBox) {
    if (winnerIndex >= 0 && columns[winnerIndex]) {
      const winnerColumn = columns[winnerIndex]
      winnerBox.hidden = false
      el('c3WinnerName').textContent = t('consult3d.winnerMeta', {
        name: winnerColumn.modelName || winnerColumn.modelId || '—', pct: Math.round(winner.percent),
      })
      if (el('c3Feed')) {
        el('c3Feed').textContent = t('consult3d.feedCompleted', {
          done, total, winner: winnerColumn.modelName || winnerColumn.modelId || '—', pct: Math.round(winner.percent),
        })
      }
    } else {
      winnerBox.hidden = true
      if (el('c3Feed')) {
        const feedKey = data.status === 'running' ? 'consult3d.feedRunning' : data.status === 'completed' ? 'consult3d.feedCompletedTie' : data.status === 'failed' ? 'consult3d.feedFailed' : 'consult3d.feedQueued'
        el('c3Feed').textContent = t(feedKey, {
          done, total,
          winner: columns[0]?.modelName || columns[0]?.modelId || '—',
          pct: Math.round(Number(columns[0]?.percent || 0)),
        })
      }
    }
  }

  renderModelList()
  syncPods(columns)
  renderDetail()
  if (!noWebgl && selectedIndex >= 0) {
    // 轮询刷新中保持当前讲台近景，不打断用户视线。
    if (currentPreset !== 'focus') updateCameraButtons()
  }
  if (!isNew && currentPreset === 'broadcast' && selectedIndex < 0) {
    // 首次数据到达时重新居中（pod 数量决定宽度，构图保持稳定）。
    if (lastConsultId && !noWebgl) setCameraPreset('broadcast', { instant: true })
  }
  if (winnerIndex >= 0 && pods[winnerIndex]) {
    const winnerKey = `${data.consultationId}:${winnerIndex}:${winner.percent}`
    if (winnerKey !== lastWinnerKey) {
      lastWinnerKey = winnerKey
      spawnWinnerBurst(pods[winnerIndex])
    }
  }
  updateCameraButtons()
  hideError()
  hideLoading()
}

function schedulePoll() {
  clearPoll()
  if (!detail || !['queued', 'running'].includes(detail.status)) return
  pollTimer = setTimeout(refreshConsult, 2000)
}

function clearPoll() {
  if (pollTimer) clearTimeout(pollTimer)
  pollTimer = null
}

async function refreshConsult() {
  if (polling || !consultId) return
  polling = true
  try {
    const data = await request(`/eval/consultations/${encodeURIComponent(consultId)}`)
    applyDetail(data)
  } catch (error) {
    setConn(t('consult3d.error', { msg: String(error?.message || error).slice(0, 80) }))
    if (!detail) showError(error)
  } finally {
    polling = false
    schedulePoll()
  }
}

async function loadConsultation() {
  hideError()
  setLoading(t('consult3d.loadingConsult'))
  try {
    if (!consultId) {
      const list = await request('/eval/consultations?limit=20')
      const items = list.consultations || []
      if (!items.length) {
        let showLogin = false
        try {
          const me = await request('/me')
          showLogin = Boolean(me && me.auth === 'account' && me.authenticated === false)
        } catch {
          showLogin = false
        }
        showError(null, 'empty', { showLogin })
        return
      }
      consultId = items[0].consultationId
    }
    const data = await request(`/eval/consultations/${encodeURIComponent(consultId)}`)
    applyDetail(data)
    schedulePoll()
  } catch (error) {
    showError(error)
  }
}

function applyThemeToScene() {
  if (!scene || !palette) return
  palette = readPalette()
  teamColors = palette.teams
  scene.background.set(palette.space)
  scene.fog.color.set(palette.fog)
  if (lights) {
    lights.hemi.color.set(palette.sky)
    lights.hemi.groundColor.set(palette.ground)
    lights.key.color.set(palette.key)
    lights.fill.color.set(palette.cyan)
    lights.rim.color.set(palette.gold)
  }
  if (floorMesh) {
    floorMesh.material.color.set('#FFFFFF')
    if (floorMesh.material.map) floorMesh.material.map.dispose()
    floorMesh.material.map = makeFloorTexture()
    floorMesh.material.needsUpdate = true
  }
  if (floorRing) floorRing.material.color.set(palette.gold)
  if (coreOrb) {
    coreOrb.material.color.set(palette.cyan).multiplyScalar(qualityLevel === 'low' ? 1.0 : 1.35)
    coreOrb.userData.shell?.material.color.set(palette.accent)
    coreOrb.userData.beam?.material.color.set(palette.cyan)
  }
  if (coreHaloA) coreHaloA.material.color.set(palette.cyan)
  if (coreHaloB) coreHaloB.material.color.set(palette.gold)
  backdropRings.forEach((ring, index) => ring.material.color.set(index === 0 ? palette.accent : palette.gold))
  if (dustField) dustField.material.color.set(palette.cyan)
  if (detail) syncPods(detail.columns || [])
}

function updateAnimations(dt) {
  if (!scene) return
  spinTime += dt
  if (coreOrb) {
    coreOrb.rotation.y += dt * 0.55
    coreOrb.rotation.x += dt * 0.18
    coreOrb.position.y = 1.95 + Math.sin(spinTime * 1.4) * 0.06
    coreOrb.userData.shell.rotation.y -= dt * 0.32
    coreOrb.userData.shell.position.y = coreOrb.position.y
    coreOrb.userData.beam.material.opacity = 0.09 + Math.sin(spinTime * 1.7) * 0.025
  }
  if (coreHaloA) coreHaloA.rotation.z += dt * 0.42
  if (coreHaloB) coreHaloB.rotation.y += dt * 0.55
  backdropRings.forEach((ring, index) => { ring.rotation.z += dt * (index === 0 ? 0.05 : -0.035) })
  if (dustField) dustField.rotation.y += dt * 0.012

  for (const pod of pods) {
    pod.materials.accentMat.emissiveIntensity = selectedIndex === pod.index
      ? 0.85 + Math.sin(spinTime * 3.2) * 0.16
      : pod.isWinner ? 0.7 : 0.38
    const active = pod.row?.status === 'running'
    pod.orb.rotation.y += dt * (active ? 1.5 : 0.45)
    pod.orbShell.rotation.y -= dt * (active ? 0.9 : 0.25)
    pod.orbShell.rotation.x += dt * 0.18
    pod.halo.rotation.z += dt * (active ? 1.6 : 0.25)
    pod.holoRing.rotation.z += dt * 0.3
    pod.orb.position.y = 2.24 + Math.sin(spinTime * 1.8 + pod.index) * 0.055
    pod.orbShell.position.y = pod.orb.position.y
    pod.halo.position.y = pod.orb.position.y
    if (pod.crown.visible) {
      pod.crown.rotation.z += dt * 0.7
      pod.crown.position.y = 2.95 + Math.sin(spinTime * 2.2) * 0.04
    }
    if (selectedIndex === pod.index) {
      const pulse = 1 + Math.sin(spinTime * 3.2) * 0.02
      pod.group.scale.setScalar(pulse)
    } else if (pod.group.scale.x !== 1) {
      pod.group.scale.setScalar(1)
    }
    if (pod.packet.visible && pod.curve) {
      const u = (spinTime * 0.38 + pod.index * 0.13) % 1
      pod.packet.position.copy(pod.curve.getPointAt(u))
      const s = 0.85 + Math.sin(spinTime * 9 + pod.index) * 0.25
      pod.packet.scale.setScalar(s)
    }
    pod.labelMesh.quaternion.copy(camera.quaternion)
  }

  for (let i = bursts.length - 1; i >= 0; i -= 1) {
    const burst = bursts[i]
    burst.age += dt
    const positionAttr = burst.points.geometry.getAttribute('position')
    for (let j = 0; j < positionAttr.count; j += 1) {
      const idx = j * 3
      burst.velocities[idx + 1] -= 3.4 * dt
      positionAttr.array[idx] += burst.velocities[idx] * dt
      positionAttr.array[idx + 1] += burst.velocities[idx + 1] * dt
      positionAttr.array[idx + 2] += burst.velocities[idx + 2] * dt
    }
    positionAttr.needsUpdate = true
    burst.points.material.opacity = Math.max(0, 0.95 * (1 - burst.age / burst.life))
    if (burst.age >= burst.life) {
      scene.remove(burst.points)
      burst.points.geometry.dispose()
      burst.points.material.dispose()
      bursts.splice(i, 1)
    }
  }
}

function animate(now) {
  if (!running) return
  rafId = requestAnimationFrame(animate)
  if (!renderer || !scene || !camera) return
  const dt = lastFrame ? Math.min(0.05, Math.max(0.001, (now - lastFrame) / 1000)) : 0.016
  lastFrame = now
  frameCount += 1
  frameSampleCounter += 1
  frameClock += dt
  if (frameClock >= 0.5) {
    fpsEstimate = frameSampleCounter / frameClock
    if (qualityMode === 'auto' && frameSampleCounter > 10) {
      frameMsAvg = smoothFrameMs(frameMsAvg, 1000 / Math.max(1, fpsEstimate), 0.12)
      if (frameSampleCounter >= 30) {
        adaptiveRatio = dynamicResolutionStep(adaptiveRatio, frameMsAvg, {
          min: qualityProfile.minPixelRatio, max: qualityProfile.pixelRatio,
        })
        renderer.setPixelRatio(adaptiveRatio)
        if (composer) composer.setPixelRatio(adaptiveRatio)
        frameSampleCounter = 0
      }
    }
    frameClock = 0
    frameSampleCounter = 0
  }

  if (camera && controls) {
    if (cameraTween) {
      const t = Math.min(1, (now - cameraTween.start) / cameraTween.duration)
      const eased = 1 - Math.pow(1 - t, 3)
      camera.position.lerpVectors(cameraTween.fromPos, cameraTween.toPos, eased)
      controls.target.lerpVectors(cameraTween.fromTarget, cameraTween.toTarget, eased)
      if (t >= 1) cameraTween = null
    } else if (autoOrbit && !dragging && !reducedMotion) {
      const target = controls.target
      const offset = camera.position.clone().sub(target)
      offset.applyAxisAngle(new THREE.Vector3(0, 1, 0), dt * 0.16)
      camera.position.copy(target).add(offset)
    }
    controls.update()
  }

  updateAnimations(dt)
  renderer.info.reset()
  if (composer && qualityProfile.composer && qualityProfile.bloom) composer.render()
  else renderer.render(scene, camera)
}

function startLoop() {
  if (running || noWebgl) return
  running = true
  lastFrame = 0
  rafId = requestAnimationFrame(animate)
}

function stopLoop() {
  running = false
  if (rafId) cancelAnimationFrame(rafId)
  rafId = 0
}

function disposeAll() {
  stopLoop()
  clearPoll()
  if (renderer) {
    renderer.domElement.remove()
    renderer.dispose()
    renderer = null
  }
  controls?.dispose?.()
  controls = null
  if (composer) {
    composer.dispose?.()
    composer = null
  }
  if (scene) {
    for (const pod of pods) disposePod(pod)
    pods = []
    for (const burst of bursts) {
      scene.remove(burst.points)
      burst.points.geometry.dispose()
      burst.points.material.dispose()
    }
    bursts.length = 0
    scene.traverse((node) => {
      if (node.geometry) node.geometry.dispose()
      const mats = node.material ? (Array.isArray(node.material) ? node.material : [node.material]) : []
      for (const mat of mats) {
        if (mat.map) mat.map.dispose()
        mat.dispose()
      }
    })
    scene = null
  }
}

function bindControls() {
  document.querySelectorAll('.c3-cam[data-camera]').forEach((button) => {
    button.addEventListener('click', () => {
      const preset = button.dataset.camera
      if (preset === 'free') setCameraPreset('free')
      else setCameraPreset(preset)
    })
  })
  el('c3Auto')?.addEventListener('click', toggleAutoOrbit)
  el('c3Refresh')?.addEventListener('click', () => {
    if (detail) refreshConsult()
    else loadConsultation()
  })
  el('c3ErrorRetry')?.addEventListener('click', () => {
    if (consultId) loadConsultation()
    else location.reload()
  })
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) stopLoop()
    else startLoop()
  })
  document.addEventListener('melee:theme', () => {
    applyThemeToScene()
  })
  window.addEventListener('resize', resize)
  window.addEventListener('beforeunload', disposeAll)
  window.addEventListener('pagehide', disposeAll)
}

function init() {
  mountThemeSwitch(el('c3Lang'))
  mountLangSwitch(el('c3Lang'))
  document.title = t('consult3d.title')
  bindControls()

  stageHost = el('c3Stage')
  palette = readPalette()
  teamColors = palette.teams
  gpuInfo = probeWebgl()
  noWebgl = !gpuInfo.ok
  if (!noWebgl) {
    try {
      buildStaticScene()
    } catch (error) {
      noWebgl = true
      if (renderer) {
        renderer.domElement.remove()
        renderer.dispose()
        renderer = null
      }
      scene = null
    }
  }
  if (noWebgl) {
    if (el('c3WebglNote')) el('c3WebglNote').hidden = false
    document.body.classList.add('c3-no-webgl')
    document.querySelectorAll('.c3-cam').forEach((button) => { button.disabled = true })
  } else {
    startLoop()
  }

  qualityLevel = resolveQuality(qualityMode, gpuInfo.env)
  qualityProfile = qualitySettings(qualityLevel, window.devicePixelRatio || 1, gpuInfo.env)
  adaptiveRatio = qualityProfile.pixelRatio
  setupQualitySelect()
  // setupQualitySelect 会读取 URL/localStorage 覆盖 qualityMode；按最终档位重新解析一次。
  qualityLevel = resolveQuality(qualityMode, gpuInfo.env)
  qualityProfile = qualitySettings(qualityLevel, window.devicePixelRatio || 1, gpuInfo.env)
  adaptiveRatio = qualityProfile.pixelRatio
  if (!noWebgl) applyRendererQuality()

  window.__consult3dDebug = {
    get consultationId() { return consultId },
    get qualityMode() { return qualityMode },
    get qualityLevel() { return qualityLevel },
    get qualityProfile() { return qualityProfile.level },
    get pods() { return pods.length },
    get focus() { return selectedIndex },
    get winner() { return winnerIndex },
    get status() { return detail?.status || '' },
    get columns() { return detail?.columns?.length || 0 },
    get fps() { return Math.round(fpsEstimate) },
    get drawCalls() { return renderer ? renderer.info.render.calls : 0 },
    get triangles() { return renderer ? renderer.info.render.triangles : 0 },
    get noWebgl() { return noWebgl },
    get camera() { return currentPreset },
    get autoOrbit() { return autoOrbit },
    get spinning() { return Boolean(cameraTween) },
    select: (index) => selectPod(index),
    setCamera: (preset) => setCameraPreset(preset),
    setQuality: (mode) => {
      qualityMode = normalizeQualityMode(mode)
      const select = el('c3Quality')
      if (select) select.value = qualityMode
      writeStored(QUALITY_KEY, qualityMode)
      qualityLevel = resolveQuality(qualityMode, gpuInfo.env)
      qualityProfile = qualitySettings(qualityLevel, window.devicePixelRatio || 1, gpuInfo.env)
      adaptiveRatio = qualityProfile.pixelRatio
      applyRendererQuality()
      return qualityLevel
    },
  }

  loadConsultation()
}

init()

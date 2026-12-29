// 3D 观赛台：只消费与 2D 同一份事件流，不另造一套真相。
// 渲染栈复用 Three.js + OrbitControls（MIT），不引入游戏引擎。
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js'
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js'
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js'
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js'
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js'
import { SMAAPass } from 'three/addons/postprocessing/SMAAPass.js'
import { api, configure, el, gameMeta, token } from './api.js'
import { readStored, writeStored } from './storage.js'
import { connectEvents } from './sse.js'
import { createView, reduce, replayView } from './view.js'
import { appendTrace, makeTrace, traceText as formatTraceText } from './trace.js'
import { applyI18n, resolveLang, setLang, t } from './i18n.js'
import { mountLangSwitch } from './nav.js'
import { installFatalHandlers } from './fatal.js'
import { buildArenaScene } from './arena3d-scenes.js'
import { buildSpecialScene, clearSpriteCache, createArenaPod, CAMERA_YAW, SPECIAL_FOCUS_Y, SPECIAL_SCENE_SIZES, setModelTextureScale, spriteCacheStats } from './arena3d-models.js'
import { applyStagePack, fetchStagePack, stageFromQuery } from './stage-pack.js'
import { createHaloArena } from './arena3d-arena.js'
import { loadArenaTexturePack, setArenaTexturePack, setArenaTextureLevel, setArenaTextureAnisotropy, arenaTextureStatus, applyArenaMaps } from './arena3d-textures.js'
import { createSpring, stepSpring, springSettled, createBounce, stepBounce, createShockwave, stepShockwave } from './arena3d-physics.js'
import { QUALITY_MODES, normalizeQualityMode, qualityEnvFromBrowser, qualitySettings, resolveQuality, smoothFrameMs, dynamicResolutionStep } from './arena3d-quality.js'
import { cueSnapshot, specialCues, rotateStagePoint } from './arena3d-cues.js'
import { getStageSequence, sampleSequence, sampleTracksSum, sequenceCues as sequenceCrossedCues } from './arena3d-sequence.js'

installFatalHandlers()
setLang(resolveLang())
applyI18n()
configure()

const params = new URLSearchParams(location.search)
const matchId = params.get('match') || readStored('melee.currentMatch') || ''
const texturesDisabled = ['0', 'off', 'false'].includes(String(params.get('textures') || '').toLowerCase())
const stageHost = el('arenaStage')
const WHITE_GLYPHS = new Set(['♔', '♕', '♖', '♗', '♘', '♙'])
const BLACK_GLYPHS = new Set(['♚', '♛', '♜', '♝', '♞', '♟'])
const CHESS_GLYPHS = {
  '♔': 'k', '♕': 'q', '♖': 'r', '♗': 'b', '♘': 'n', '♙': 'p',
  '♚': 'k', '♛': 'q', '♜': 'r', '♝': 'b', '♞': 'n', '♟': 'p',
}
const VALUES = { p: 1, n: 3, b: 3, r: 5, q: 9, k: 0 }
let renderer = null
let scene = null
let camera = null
let controls = null
let composer = null
let bloomPass = null
let gradePass = null
let smaaPass = null
let rigidEffects = null
let rigidModulePromise = null
let rigidQuality = ''
let lastWinCelebratedKey = ''
let specialCueState = null
let specialCueKind = ''
let cameraBaseFov = 42
let impactPulse = 0
let impactActive = false
let keyLightBase = 1.55
const activeStageSequences = []
let stageTrackState = {}
let introStagePlayed = false
const playedStageSequences = []
let boardGroup = null
let stageGroup = null
let pieceLayer = null
let pieceMap = new Map()
let boardSize = 8
let stageSize = 0
let lastBoardKey = ''
let lastPlayersKey = ''
let lastThoughtKey = ''
let lastTimelineKey = ''
let traceEvents = []
const expandedThoughts = new Set()
let podGroup = null
let abstractGroup = null
let abstractLabel = null
let specialGroup = null
let arenaShell = null
let arenaTexturePack = null
let arenaTextureLoadMs = 0
let arenaEnvTexture = null
let arenaPmrem = null
let backdropState = { active: false, mode: 'off' }
const activeBouncers = new Set()
const shockwavePool = []
let shockwaves = []
let fxGroup = null
let lastFrameAt = 0
const seatAnchors = new Map()
let focusedSeatIndex = null
let playerSeatMap = []
let seatPlayerMap = []
let cameraTweenToken = 0
let cameraTween = null
let cameraFitScale = 1
let currentCameraPreset = 'broadcast'
const AUTO_ORBIT_SPEED = 0.8
let lastSceneKey = ''
let lastSpecialKind = ''
let sceneFocusY = 0.1
let keyLight = null
let qualityMode = 'auto'
let qualityLevel = 'high'
let qualityProfile = qualitySettings('high', 1)
let gpuEnv = null
let adaptiveRatio = 1
let frameMsAvg = 16.7
let loopFrames = 0
let adaptiveFrames = 0
let composerMsaa = -1
let rafPaused = false
const QUALITY_STORAGE_KEY = 'melee.arena3d.quality'
let view = createView()
let events = []
let closeStream = null
let loading = true
let sceneInfo = null
const tweens = []
let specialSpinners = []
let arenaStagePack = null
let disposed = false
let touchPointers = new Set()

/** 颜色只从 arena3d.css 的令牌读，主题/视觉调整不需要改 JS。 */
function css(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

const TEAM_COLORS = ['--a3-team-1', '--a3-team-2', '--a3-team-3', '--a3-team-4', '--a3-team-5', '--a3-team-6', '--a3-team-7', '--a3-team-8'].map(css)
const reducedMotionQuery = typeof matchMedia === 'function' ? matchMedia('(prefers-reduced-motion: reduce)') : null

// 电影感调色 Pass：暗角 + 轻胶片颗粒 + 边缘轻微色散；强度随画质档变化。
const GRADE_SHADER = {
  uniforms: {
    tDiffuse: { value: null },
    uTime: { value: 0 },
    uVignette: { value: 0.3 },
    uGrain: { value: 0.016 },
    uChroma: { value: 0 },
  },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: `
    uniform sampler2D tDiffuse;
    uniform float uTime;
    uniform float uVignette;
    uniform float uGrain;
    uniform float uChroma;
    varying vec2 vUv;
    float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
    void main(){
      vec2 c = vUv - 0.5;
      float r2 = dot(c, c);
      vec3 col;
      if (uChroma > 0.0001) {
        vec2 off = c * r2 * uChroma;
        col.r = texture2D(tDiffuse, vUv + off).r;
        col.g = texture2D(tDiffuse, vUv).g;
        col.b = texture2D(tDiffuse, vUv - off).b;
      } else {
        col = texture2D(tDiffuse, vUv).rgb;
      }
      float vig = 1.0 - smoothstep(0.16, 0.62, r2) * uVignette;
      col *= vig;
      float n = hash(vUv * vec2(1024.0, 640.0) + uTime * 60.0) - 0.5;
      col += n * uGrain * (1.0 - clamp(max(col.r, max(col.g, col.b)), 0.0, 1.0) * 0.45);
      gl_FragColor = vec4(col, 1.0);
    }
  `,
}

document.title = t('arena3d.title')

function fail(title, detail) {
  el('a3Loading').hidden = true
  el('a3Error').hidden = false
  el('a3ErrorTitle').textContent = title
  el('a3ErrorText').textContent = detail
  el('a3ErrorBack').href = watchHref()
}

function watchHref() {
  if (!matchId) return 'watch.html'
  const query = token() ? `&token=${encodeURIComponent(token())}` : ''
  return `watch.html?match=${encodeURIComponent(matchId)}${query}`
}

el('a3Back').href = watchHref()
el('a3ErrorBack').href = watchHref()
if (el('a3Lang')) mountLangSwitch(el('a3Lang'))

function supportsWebgl() {
  try {
    const probe = document.createElement('canvas')
    return Boolean(probe.getContext('webgl2') || probe.getContext('webgl'))
  } catch {
    return false
  }
}

if (!matchId) {
  fail(t('arena3d.noMatch'), '')
} else if (!supportsWebgl()) {
  fail(t('arena3d.noWebgl'), t('arena3d.noWebglHint'))
} else {
  try {
    initThree()
    loadMatch()
  } catch (error) {
    fail(t('arena3d.noWebgl'), String(error.message || error))
  }
}

function initThree() {
  // 画质档位在创建渲染器后统一套用：像素比、阴影像素、纹理超采样都由
  // arena3d-quality.js 的纯函数决定，页面只负责把参数落到 Three.js。
  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' })
  renderer.shadowMap.autoUpdate = false
  renderer.info.autoReset = false
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 1.04
  renderer.domElement.style.touchAction = 'none'
  stageHost.appendChild(renderer.domElement)

  scene = new THREE.Scene()
  scene.fog = new THREE.FogExp2(css('--a3-space'), 0.012)

  camera = new THREE.PerspectiveCamera(42, window.innerWidth / window.innerHeight, 0.1, 160)
  cameraBaseFov = camera.fov
  scene.add(new THREE.AmbientLight(css('--a3-ambient'), 0.14))
  const hemi = new THREE.HemisphereLight(css('--a3-hemi'), css('--a3-ground'), 0.32)
  scene.add(hemi)
  keyLight = new THREE.DirectionalLight(css('--a3-key'), 1.55)
  keyLightBase = keyLight.intensity
  keyLight.position.set(9, 17, 8)
  keyLight.shadow.camera.left = -17
  keyLight.shadow.camera.right = 17
  keyLight.shadow.camera.top = 17
  keyLight.shadow.camera.bottom = -17
  keyLight.shadow.camera.far = 60
  scene.add(keyLight)
  const fill = new THREE.PointLight(css('--a3-cyan'), 13, 34, 2)
  fill.position.set(-10, 4.5, -5)
  scene.add(fill)
  const warm = new THREE.PointLight(css('--a3-gold'), 9, 30, 2)
  warm.position.set(8, 3.8, -4)
  scene.add(warm)
  // 转播环顶部暖光：给黄铜环和选手舱打出电影感轮廓光，不额外增加阴影开销。
  const overhead = new THREE.PointLight(css('--a3-gold'), 10, 30, 2)
  overhead.position.set(0, 8.6, 0)
  scene.add(overhead)

  boardGroup = new THREE.Group()
  pieceLayer = new THREE.Group()
  boardGroup.add(pieceLayer)
  scene.add(boardGroup)
  podGroup = new THREE.Group()
  scene.add(podGroup)
  specialGroup = new THREE.Group()
  scene.add(specialGroup)
  fxGroup = new THREE.Group()
  fxGroup.name = 'arena-fx'
  scene.add(fxGroup)
  const ringGeo = new THREE.RingGeometry(0.62, 0.78, 64)
  for (let i = 0; i < 5; i += 1) {
    const mesh = new THREE.Mesh(
      ringGeo,
      new THREE.MeshBasicMaterial({ color: css('--a3-cyan'), transparent: true, opacity: 0, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending }),
    )
    mesh.rotation.x = -Math.PI / 2
    mesh.position.y = 0.04
    mesh.visible = false
    fxGroup.add(mesh)
    shockwavePool.push(mesh)
  }

  controls = new OrbitControls(camera, renderer.domElement)
  controls.enableDamping = true
  controls.dampingFactor = 0.075
  controls.enablePan = true
  controls.minDistance = 4
  controls.maxDistance = 72
  controls.maxPolarAngle = 1.16
  controls.autoRotate = true
  controls.autoRotateSpeed = AUTO_ORBIT_SPEED
  controls.target.set(0, 0.1, 0)
  // Mobile 3D: one finger orbits, two fingers pinch-zoom and pan. touch-action:none
  // on the canvas prevents the page itself from scrolling or browser-zooming.
  controls.touches = { ONE: THREE.TOUCH.ROTATE, TWO: THREE.TOUCH.DOLLY_PAN }
  controls.enableZoom = true

  setupComposer()
  updateCameraFit()
  attachCameraButtons()
  setupArenaExtras()
  attachQualityControl()
  applyRenderQuality(initialQualityMode(), { persist: false, rebuild: false })
  // 环穹外壳在 loadMatch 里等贴图包就绪后再挂载，避免无贴图闪一下再重编译。
  // 用户一上手拖动/滚轮就取消正在进行的镜头补间，避免和手势抢镜头。
  const cancelTween = () => { cameraTweenToken += 1; cameraTween = null }
  renderer.domElement.addEventListener('pointerdown', cancelTween)
  renderer.domElement.addEventListener('touchstart', cancelTween, { passive: true })
  renderer.domElement.addEventListener('wheel', cancelTween, { passive: true })
  renderer.domElement.addEventListener('touchstart', trackTouchPointers, { passive: true })
  renderer.domElement.addEventListener('touchend', trackTouchPointers, { passive: true })
  renderer.domElement.addEventListener('touchcancel', trackTouchPointers, { passive: true })
  window.addEventListener('resize', onResize)
  document.addEventListener('visibilitychange', syncVisibilityPause)
  window.addEventListener('pagehide', disposeArena)
  window.addEventListener('beforeunload', disposeArena)
  syncVisibilityPause()
  exposeDebugApi()
}

function trackTouchPointers(event) {
  touchPointers = new Set(Array.from(event.touches || []).map((touch) => touch.identifier))
  if (stageHost && event.touches && event.touches.length >= 2) stageHost.dataset.gesture = 'pinch'
  else if (stageHost) stageHost.dataset.gesture = event.touches && event.touches.length === 1 ? 'orbit' : 'none'
}

function disposeArena() {
  if (disposed) return
  disposed = true
  closeStream?.()
  closeStream = null
  window.removeEventListener('resize', onResize)
  document.removeEventListener('visibilitychange', syncVisibilityPause)
  window.removeEventListener('pagehide', disposeArena)
  window.removeEventListener('beforeunload', disposeArena)
  if (renderer) renderer.setAnimationLoop(null)
  controls?.dispose?.()
  if (scene) {
    scene.traverse((node) => {
      if (node.geometry) node.geometry.dispose?.()
      const material = node.material
      if (Array.isArray(material)) material.forEach((item) => item?.dispose?.())
      else if (material?.dispose) material.dispose()
    })
  }
  clearSpriteCache()
  activeBouncers.clear()
  for (const mesh of shockwavePool) { if (mesh?.parent) mesh.parent.remove(mesh) }
  shockwaves = []
  arenaEnvTexture?.dispose?.()
  arenaEnvTexture = null
  arenaPmrem?.dispose?.()
  arenaPmrem = null
  backdropState = { active: false, mode: 'off' }
  if (scene) {
    scene.environment = null
    scene.background = null
  }
  arenaShell?.dispose?.()
  arenaShell = null
  disposeRigidEffects()
  composer?.dispose?.()
  composer = null
  bloomPass = null
  gradePass = null
  composerMsaa = -1
  renderer?.dispose?.()
  renderer?.domElement?.remove?.()
  renderer = null
  if (stageHost) stageHost.dataset.lifecycle = 'disposed'
  touchPointers.clear()
}

function hasWebgl2() {
  try {
    return Boolean(document.createElement('canvas').getContext('webgl2'))
  } catch {
    return false
  }
}

function probeWebglCaps() {
  try {
    const gl = document.createElement('canvas').getContext('webgl2')
    if (!gl) return {}
    const debug = gl.getExtension('WEBGL_debug_renderer_info')
    const rendererName = debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER)
    const vendorName = debug ? gl.getParameter(debug.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR)
    const aniso = gl.getExtension('EXT_texture_filter_anisotropic') || gl.getExtension('WEBKIT_EXT_texture_filter_anisotropic')
    return {
      renderer: String(rendererName || ''),
      vendor: String(vendorName || ''),
      maxTextureSize: Number(gl.getParameter(gl.MAX_TEXTURE_SIZE) || 4096),
      maxAnisotropy: aniso ? Number(gl.getParameter(aniso.MAX_TEXTURE_MAX_ANISOTROPY_EXT) || 1) : 1,
      maxSamples: Number(gl.getParameter(gl.MAX_SAMPLES) || 0),
    }
  } catch {
    return {}
  }
}

function browserQualityEnv() {
  return qualityEnvFromBrowser(navigator, window.matchMedia ? window.matchMedia.bind(window) : null, hasWebgl2(), probeWebglCaps())
}

function initialQualityMode() {
  const fromUrl = String(params.get('quality') || '').toLowerCase()
  if (QUALITY_MODES.includes(fromUrl)) return fromUrl
  try {
    const saved = String(readStored(QUALITY_STORAGE_KEY) || '').toLowerCase()
    if (QUALITY_MODES.includes(saved)) return saved
  } catch {
    /* localStorage 不可用时退回 auto */
  }
  return 'auto'
}

function shadowTypeFor(filter) {
  if (filter === 'basic') return THREE.BasicShadowMap
  if (filter === 'pcf') return THREE.PCFShadowMap
  return THREE.PCFSoftShadowMap
}

function markShadowsDirty() {
  if (renderer?.shadowMap && qualityProfile?.shadows) renderer.shadowMap.needsUpdate = true
}

function syncQualitySelect() {
  const select = el('a3Quality')
  if (!select) return
  if (!select.options.length) {
    for (const mode of QUALITY_MODES) {
      const option = document.createElement('option')
      option.value = mode
      option.textContent = t(`arena3d.quality.${mode}`)
      select.appendChild(option)
    }
  }
  select.value = qualityMode
  select.dataset.level = qualityLevel
  select.title = `${t('arena3d.quality')} · ${t(`arena3d.quality.${qualityLevel}`)} · ${adaptiveRatio.toFixed(2)}x${qualityMode === 'auto' ? ' · auto' : ''}`
}

/** 套用画质档位：low 到 ultra 五档，GPU 能力决定 auto 档位，动态分辨率只在 auto 生效。 */
function applyRenderQuality(mode, { persist = true, rebuild = true } = {}) {
  qualityMode = normalizeQualityMode(mode)
  const env = browserQualityEnv()
  gpuEnv = env
  qualityLevel = resolveQuality(qualityMode, env)
  qualityProfile = qualitySettings(qualityLevel, window.devicePixelRatio || 1, env)
  adaptiveRatio = qualityProfile.pixelRatio
  frameMsAvg = 16.7
  loopFrames = 0
  adaptiveFrames = 0

  if (renderer) {
    renderer.setPixelRatio(adaptiveRatio)
    renderer.setSize(window.innerWidth, window.innerHeight)
    renderer.shadowMap.enabled = qualityProfile.shadows
    renderer.shadowMap.type = shadowTypeFor(qualityProfile.shadowFilter)
    renderer.shadowMap.needsUpdate = Boolean(qualityProfile.shadows)
    renderer.toneMappingExposure = qualityProfile.exposure || 1.04
  }
  if (keyLight) {
    keyLight.castShadow = qualityProfile.shadows
    if (keyLight.shadow.mapSize.x !== qualityProfile.shadowMapSize) {
      keyLight.shadow.mapSize.set(qualityProfile.shadowMapSize, qualityProfile.shadowMapSize)
      keyLight.shadow.map?.dispose?.()
      keyLight.shadow.map = null
    }
  }
  setModelTextureScale(qualityProfile.textureScale)
  setArenaTextureLevel(qualityLevel)
  setArenaTextureAnisotropy(qualityProfile.anisotropy)
  applyArenaBackdrop()
  setupComposer(true)
  syncRigidForQuality()
  if (stageHost) {
    stageHost.dataset.quality = qualityLevel
    stageHost.dataset.qualityMode = qualityMode
    stageHost.dataset.pixelRatio = adaptiveRatio.toFixed(2)
    stageHost.dataset.shadows = qualityProfile.shadows ? 'on' : 'off'
    stageHost.dataset.bloom = qualityProfile.bloom ? 'on' : 'off'
    stageHost.dataset.msaa = String(qualityProfile.msaa || 0)
    stageHost.dataset.anisotropy = String(qualityProfile.anisotropy || 1)
    stageHost.dataset.gpuClass = env.gpuClass || 'unknown'
  }
  if (persist) {
    try {
      writeStored(QUALITY_STORAGE_KEY, qualityMode)
    } catch {
      /* 隐私模式下只在本局生效 */
    }
  }
  syncQualitySelect()
  if (rebuild && !loading) {
    // 纹理超采样倍率与贴图档随画质变化：重建环穹外壳与当前场景，让贴图/文字同步切换。
    lastSceneKey = ''
    lastBoardKey = ''
    if (qualityLevel !== 'low' && !arenaTexturePack && !texturesDisabled) {
      loadArenaTexturesForCurrentQuality().then(() => {
        if (disposed) return
        applyArenaBackdrop()
        mountArenaShell()
        sync()
      })
    } else {
      mountArenaShell()
      sync()
    }
  }
}

/** 后期处理：按档位控制 Bloom 参数与 MSAA；low 直出，medium 起走 EffectComposer。 */
function setupComposer(forceProfile = false) {
  if (!renderer || !scene || !camera) return
  // low 档直出：不保留任何后期 RenderTarget / Bloom Pass，省下显存与带宽。
  if (qualityLevel === 'low' && qualityProfile?.composer === false) {
    if (composer) {
      composer.dispose?.()
      composer = null
      bloomPass = null
      gradePass = null
      smaaPass = null
      composerMsaa = -1
    }
    return
  }
  const wantMsaa = Math.max(0, Math.min(8, Number(qualityProfile?.msaa) || 0))
  if (composer && composerMsaa !== wantMsaa) {
    composer.dispose?.()
    composer = null
    bloomPass = null
    gradePass = null
    smaaPass = null
    composerMsaa = -1
  }
  if (!composer) {
    const target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: wantMsaa })
    composer = new EffectComposer(renderer, target)
    composer.addPass(new RenderPass(scene, camera))
    bloomPass = new UnrealBloomPass(new THREE.Vector2(window.innerWidth, window.innerHeight), 0.24, 0.4, 1.05)
    composer.addPass(bloomPass)
    gradePass = new ShaderPass(GRADE_SHADER)
    composer.addPass(gradePass)
    smaaPass = new SMAAPass()
    composer.addPass(smaaPass)
    composer.addPass(new OutputPass())
    composerMsaa = wantMsaa
  }
  if (typeof composer.setPixelRatio === 'function') composer.setPixelRatio(adaptiveRatio)
  composer.setSize(window.innerWidth, window.innerHeight)
  if (bloomPass) {
    bloomPass.enabled = Boolean(qualityProfile?.bloom) && qualityLevel !== 'low'
    if (qualityProfile) {
      bloomPass.strength = qualityProfile.bloomStrength
      bloomPass.radius = qualityProfile.bloomRadius
      bloomPass.threshold = qualityProfile.bloomThreshold
    }
  }
  if (gradePass) {
    gradePass.enabled = qualityLevel !== 'low'
    gradePass.uniforms.uVignette.value = qualityProfile?.vignette ?? 0
    gradePass.uniforms.uGrain.value = qualityProfile?.grain ?? 0
    gradePass.uniforms.uChroma.value = qualityProfile?.chroma ?? 0
  }
  if (smaaPass) {
    // MSAA 已开启的高/极致档不需要 SMAA；medium 没有 MSAA，用 SMAA 补抗锯齿。
    smaaPass.enabled = Boolean(qualityProfile?.smaa) && wantMsaa === 0 && qualityLevel !== 'low'
    if (stageHost) stageHost.dataset.smaa = smaaPass.enabled ? 'on' : 'off'
  }
}

/** 动态分辨率：仅 auto 模式启用，帧耗时偏高缓慢降像素比、回落时缓慢回升。 */
function adaptResolution(rawDt) {
  if (qualityMode !== 'auto' || !renderer || !qualityProfile) return
  loopFrames += 1
  if (loopFrames < 12) return
  frameMsAvg = smoothFrameMs(frameMsAvg, rawDt * 1000, 0.1)
  adaptiveFrames += 1
  if (adaptiveFrames < 20) return
  adaptiveFrames = 0
  const next = dynamicResolutionStep(adaptiveRatio, frameMsAvg, {
    min: qualityProfile.minPixelRatio ?? 0.75,
    max: qualityProfile.pixelRatio,
  })
  if (Math.abs(next - adaptiveRatio) < 0.04) return
  adaptiveRatio = next
  renderer.setPixelRatio(adaptiveRatio)
  if (composer) {
    if (typeof composer.setPixelRatio === 'function') composer.setPixelRatio(adaptiveRatio)
    composer.setSize(window.innerWidth, window.innerHeight)
  }
  if (stageHost) stageHost.dataset.pixelRatio = adaptiveRatio.toFixed(2)
  syncQualitySelect()
}

function disposeRigidEffects() {
  if (rigidEffects) {
    scene?.remove(rigidEffects.group)
    rigidEffects.dispose?.()
    rigidEffects = null
  }
  rigidQuality = ''
  if (stageHost) stageHost.dataset.physics = 'off'
}

/** 动态加载 cannon-es 物理层：low 档不 import，medium+ 才下载并启用。 */
async function ensureRigidEffects(level) {
  try {
    if (!rigidModulePromise) rigidModulePromise = import('./arena3d-rigid.js')
    const mod = await rigidModulePromise
    if (disposed || qualityLevel === 'low' || qualityLevel !== level) return
    disposeRigidEffects()
    rigidEffects = mod.createRigidEffects({
      css,
      quality: level,
      reducedMotion: Boolean(reducedMotionQuery?.matches),
    })
    rigidQuality = level
    scene?.add(rigidEffects.group)
    if (stageHost) stageHost.dataset.physics = 'ready'
    tryCelebrate()
  } catch {
    /* 物理层是增强效果：加载失败不影响主舞台 */
  }
}

function syncRigidForQuality() {
  if (qualityLevel === 'low') {
    disposeRigidEffects()
    return
  }
  if (rigidEffects && rigidQuality === qualityLevel) return
  ensureRigidEffects(qualityLevel)
}

function resetSpecialCues() {
  specialCueState = null
  specialCueKind = ''
}

/** 非棋类关键事件触发的短促镜头冲击：轻微 FOV 推近 + 曝光提亮，自动衰减。 */
function triggerImpact(strength = 0.5) {
  if (reducedMotionQuery?.matches) return
  const value = Math.max(0, Math.min(1, Number(strength) || 0))
  if (value <= 0) return
  impactPulse = Math.max(impactPulse, value)
  impactActive = true
  if (stageHost) stageHost.dataset.impact = impactPulse.toFixed(2)
}

function playStageSequence(id, options = {}) {
  if (reducedMotionQuery?.matches) return false
  const sequence = getStageSequence(id)
  if (!sequence) return false
  if (id === 'intro' && introStagePlayed && !options.force) return false
  if (id === 'intro') introStagePlayed = true
  if (!options.stacking) {
    const existing = activeStageSequences.findIndex((item) => item.id === id)
    if (existing >= 0) activeStageSequences.splice(existing, 1)
  }
  activeStageSequences.push({ id, sequence, elapsed: 0 })
  if (!playedStageSequences.includes(id)) playedStageSequences.push(id)
  if (stageHost) stageHost.dataset.sequence = activeStageSequences.map((item) => item.id).join(',')
  return true
}

function handleStageCue(cue) {
  if (!cue || reducedMotionQuery?.matches) return
  if (cue.type === 'burst' && rigidEffects && cue.payload) {
    const payload = cue.payload
    rigidEffects.burst(Number(payload.x) || 0, Number(payload.z) || 0, css(payload.colorToken || '--a3-gold'), Number(payload.count) || 7, {
      scale: Number(payload.scale) || 1,
      spread: Number(payload.spread) || 0.4,
      up: Number(payload.up) || 2.6,
      ttl: Number(payload.ttl) || 2.4,
      y: 0.5,
    })
  }
}

function stepStageSequences(dt) {
  const delta = Math.max(0, Number(dt) || 0)
  const samples = []
  for (let i = activeStageSequences.length - 1; i >= 0; i -= 1) {
    const item = activeStageSequences[i]
    const from = item.elapsed
    item.elapsed += delta
    const to = Math.min(item.elapsed, item.sequence.duration)
    const cueFrom = from === 0 ? -0.0001 : from
    if (delta > 0) for (const cue of sequenceCrossedCues(item.sequence, cueFrom, to)) handleStageCue(cue)
    if (item.elapsed >= item.sequence.duration) activeStageSequences.splice(i, 1)
    samples.push({ values: sampleSequence(item.sequence, to) })
  }
  stageTrackState = sampleTracksSum(samples)
  if (stageHost) {
    if (activeStageSequences.length) stageHost.dataset.sequence = activeStageSequences.map((item) => item.id).join(',')
    else delete stageHost.dataset.sequence
  }
}

function applyStageState() {
  const tracks = stageTrackState || {}
  const fov = cameraBaseFov + (Number(tracks.fovOffset) || 0) - impactPulse * 1.8
  if (camera && Math.abs(camera.fov - fov) > 0.001) {
    camera.fov = fov
    camera.updateProjectionMatrix()
  }
  if (renderer) {
    const amplitude = Math.max(0.2, 1 + impactPulse * 0.18 + (Number(tracks.exposure) || 0))
    renderer.toneMappingExposure = (qualityProfile.exposure || 1.04) * amplitude
  }
  if (keyLight) keyLight.intensity = keyLightBase * Math.max(0.2, 1 + (Number(tracks.light) || 0))
  arenaShell?.setVfxIntensity?.(Math.max(0.15, 1 + (Number(tracks.vfx) || 0)))
  if (stageHost) {
    if (impactPulse > 0.01) stageHost.dataset.impact = impactPulse.toFixed(2)
    else if (stageHost.dataset.impact) delete stageHost.dataset.impact
  }
}

function cueWorldPoint(cue) {
  if (!cue?.target) return null
  if (Number.isFinite(cue.target.seat)) {
    const anchor = seatAnchors.get(cue.target.seat)
    if (!anchor) return null
    return { x: anchor.x, z: anchor.z }
  }
  if (Array.isArray(cue.target.local)) {
    return rotateStagePoint(Number(cue.target.local[0]) || 0, Number(cue.target.local[1]) || 0, CAMERA_YAW)
  }
  return null
}

/** 对比本步前后快照：淘汰/命中/翻牌/掉骰 → 刚体碎屑 + 镜头冲击。 */
function applySpecialCues(kind) {
  const next = cueSnapshot(view, kind)
  if (!next) {
    resetSpecialCues()
    return
  }
  if (specialCueKind === kind && specialCueState && rigidEffects) {
    const cues = specialCues(specialCueState, next, kind)
    let fired = 0
    let maxImpact = 0
    for (const cue of cues) {
      const point = cueWorldPoint(cue)
      if (!point) continue
      const emitted = rigidEffects.burst(point.x, point.z, css(cue.colorToken), cue.count, {
        scale: cue.scale,
        spread: cue.spread,
        up: cue.up,
        ttl: cue.ttl,
        y: 0.5,
      })
      if (!emitted) continue
      fired += emitted
      maxImpact = Math.max(maxImpact, Number(cue.impact) || 0)
    }
    if (fired > 0) {
      if (stageHost) stageHost.dataset.physics = 'burst'
      if (maxImpact > 0) triggerImpact(maxImpact)
      playStageSequence('capture', { stacking: true })
    }
  }
  specialCueState = next
  specialCueKind = kind
}

/** 终局礼花只在 ended 状态触发一次；同一场重复 sync 不会反复抛洒。 */
function tryCelebrate() {
  if (!view || view.status !== 'ended') {
    lastWinCelebratedKey = ''
    return
  }
  if (!rigidEffects) return
  const key = `${matchId}:${view.winner || ''}`
  if (key === lastWinCelebratedKey) return
  lastWinCelebratedKey = key
  const n = rigidEffects.celebrate()
  if (stageHost) stageHost.dataset.physics = n > 0 ? 'celebrate' : 'reduced'
  if (n > 0) playStageSequence('winner')
}

/**
 * 夜空全景背景 + PMREM 环境反射：medium/high 使用生成的 2:1 全景图，
 * 让黄铜、玻璃与选手舱反射真实天光；low 或关闭贴图时回退 CSS 渐变保持轻量。
 */
function applyArenaBackdrop() {
  if (!scene) return
  const sky = arenaTexturePack?.skyPanorama || null
  if (!sky || texturesDisabled || qualityLevel === 'low') {
    scene.background = null
    scene.environment = null
    backdropState = { active: false, mode: 'off' }
    return
  }
  // Keep the CSS radial studio backdrop; sky is used only for reflections so
  // the scene stays dark, controlled and readable behind the HUD.
  scene.background = null
  if (renderer && THREE.PMREMGenerator) {
    try {
      if (!arenaPmrem) arenaPmrem = new THREE.PMREMGenerator(renderer)
      const target = arenaPmrem.fromEquirectangular(sky)
      arenaEnvTexture?.dispose?.()
      arenaEnvTexture = target.texture
      scene.environment = arenaEnvTexture
      scene.environmentIntensity = 0.42
      backdropState = { active: true, mode: 'sky+pmrem' }
    } catch {
      backdropState = { active: true, mode: 'sky' }
    }
  } else {
    backdropState = { active: true, mode: 'sky' }
  }
}

/** 挂载或按画质重建环穹擂台外壳；旧外壳只释放自己的几何/材质，不释放共享贴图。 */
function mountArenaShell() {
  if (arenaShell) {
    scene.remove(arenaShell.group)
    arenaShell.dispose?.()
    arenaShell = null
  }
  arenaShell = createHaloArena({ css, quality: qualityLevel, textures: arenaTexturePack })
  scene.add(arenaShell.group)
}

function attachQualityControl() {
  const select = el('a3Quality')
  if (!select) return
  syncQualitySelect()
  select.addEventListener('change', () => applyRenderQuality(select.value))
}

function syncVisibilityPause() {
  if (!renderer) return
  rafPaused = Boolean(document.hidden)
  stageHost.dataset.paused = rafPaused ? 'true' : 'false'
  // 隐藏标签页彻底停掉 RAF，回来再恢复；后台不再空烧 GPU。
  renderer.setAnimationLoop(rafPaused ? null : loop)
}

function exposeDebugApi() {
  // 自动化验收/性能测量用的只读窗口；不参与游戏逻辑。
  window.__arena3dDebug = {
    get quality() {
      return {
        mode: qualityMode,
        level: qualityLevel,
        pixelRatio: adaptiveRatio,
        maxPixelRatio: qualityProfile.pixelRatio,
        minPixelRatio: qualityProfile.minPixelRatio,
        adaptive: qualityMode === 'auto',
        frameMs: Number(frameMsAvg.toFixed(1)),
        fps: Number((1000 / Math.max(1, frameMsAvg)).toFixed(1)),
        shadows: qualityProfile.shadows,
        shadowMapSize: qualityProfile.shadowMapSize,
        shadowFilter: qualityProfile.shadowFilter,
        textureScale: qualityProfile.textureScale,
        textureAnisotropy: qualityProfile.anisotropy,
        bloom: qualityProfile.bloom,
        bloomStrength: qualityProfile.bloomStrength,
        msaa: qualityProfile.msaa,
        smaa: Boolean(qualityProfile.smaa),
        skyline: qualityProfile.skyline,
        exposure: qualityProfile.exposure,
        vignette: qualityProfile.vignette,
        grain: qualityProfile.grain,
        chroma: qualityProfile.chroma,
        gpu: gpuEnv ? {
          renderer: gpuEnv.gpuRenderer,
          vendor: gpuEnv.gpuVendor,
          gpuClass: gpuEnv.gpuClass,
          maxTextureSize: gpuEnv.maxTextureSize,
          maxAnisotropy: gpuEnv.maxAnisotropy,
          maxSamples: gpuEnv.maxSamples,
          webgpu: gpuEnv.webgpu,
        } : null,
        paused: rafPaused,
        canvasWidth: renderer?.domElement?.width || 0,
        canvasHeight: renderer?.domElement?.height || 0,
        spriteCache: spriteCacheStats(),
      }
    },
    get viewState() {
      return { status: view?.status || '', winner: view?.winner || '', game: view?.gameKind || '', events: events.length }
    },
    get rigid() {
      return {
        engine: 'cannon-es',
        ready: Boolean(rigidEffects),
        quality: rigidQuality,
        active: rigidEffects?.activeCount?.() ?? 0,
        reducedMotion: Boolean(reducedMotionQuery?.matches),
      }
    },
    get textures() {
      return { ...arenaTextureStatus(), loadMs: arenaTextureLoadMs }
    },
    get physics() {
      return {
        bouncers: activeBouncers.size,
        shockwaves: shockwaves.length,
        cameraSpring: Boolean(cameraTween),
        impact: Number(impactPulse.toFixed(2)),
        backdrop: backdropState,
      }
    },
    get sequence() {
      return {
        active: activeStageSequences.map((item) => item.id),
        played: [...playedStageSequences],
        tracks: { ...stageTrackState },
      }
    },
    get lifecycle() {
      return { disposed, paused: rafPaused, touchPointers: touchPointers.size, stage: arenaStagePack?.id || 'default' }
    },
    get stage() { return arenaStagePack },
    get stats() {
      if (!renderer) return null
      return {
        calls: renderer.info.render.calls,
        triangles: renderer.info.render.triangles,
        geometries: renderer.info.memory.geometries,
        textures: renderer.info.memory.textures,
      }
    },
    setQuality(mode) {
      applyRenderQuality(mode, { persist: true, rebuild: true })
    },
    get camera() {
      return {
        preset: currentCameraPreset,
        focusedSeat: focusedSeatIndex,
        anchors: [...seatAnchors.keys()],
        position: camera ? camera.position.toArray().map((v) => Number(v.toFixed(2))) : [],
        target: controls ? controls.target.toArray().map((v) => Number(v.toFixed(2))) : [],
        autoRotate: Boolean(controls?.autoRotate),
      }
    },
  }
}

function onResize() {
  if (!renderer || !camera) return
  const previous = camera.aspect
  camera.aspect = window.innerWidth / window.innerHeight
  camera.updateProjectionMatrix()
  // 跨屏拖动/缩放窗口时设备像素比可能变化，像素比跟着档位重算。
  qualityProfile = qualitySettings(qualityLevel, window.devicePixelRatio || 1, gpuEnv || {})
  adaptiveRatio = qualityProfile.pixelRatio
  renderer.setPixelRatio(adaptiveRatio)
  renderer.setSize(window.innerWidth, window.innerHeight)
  if (composer) {
    if (typeof composer.setPixelRatio === 'function') composer.setPixelRatio(adaptiveRatio)
    composer.setSize(window.innerWidth, window.innerHeight)
  }
  if (stageHost) stageHost.dataset.pixelRatio = adaptiveRatio.toFixed(2)
  syncQualitySelect()
  if (Math.abs(camera.aspect - previous) > 0.01) {
    updateCameraFit()
    if (!controls?.autoRotate && currentCameraPreset !== 'free') setCameraPreset(currentCameraPreset, true)
  }
}

/** 竖屏/窄窗口的水平视野更窄：按宽高比把机位整体后撤，别让卡桌或全息墙被裁掉。 */
function updateCameraFit() {
  const aspect = camera?.aspect || 1.6
  cameraFitScale = Math.min(2.5, Math.max(1, 1.55 / Math.max(aspect, 0.1)))
}

/** 按需加载贴图包：low 档直接跳过（省 2.7MB 与解码/显存），切到 medium 以上再懒加载。 */
async function loadArenaTexturesForCurrentQuality() {
  if (texturesDisabled || qualityLevel === 'low') {
    arenaTexturePack = null
    return false
  }
  if (arenaTexturePack) return true
  const textureStart = performance.now()
  arenaTexturePack = await Promise.race([
    loadArenaTexturePack(),
    new Promise((resolve) => { setTimeout(() => resolve(null), 6000) }),
  ])
  arenaTextureLoadMs = Math.round(performance.now() - textureStart)
  setArenaTexturePack(arenaTexturePack, qualityLevel)
  setArenaTextureAnisotropy(qualityProfile.anisotropy)
  return Boolean(arenaTexturePack)
}

async function loadMatch() {
  try {
    const stageId = stageFromQuery()
    if (stageId) {
      try {
        arenaStagePack = applyStagePack(await fetchStagePack(stageId))
      } catch {
        // Missing or invalid stage id falls back to the default look cleanly.
        arenaStagePack = null
      }
    }
    // 事件快照只取尾部 320 条用于动画；选手名单、赛制与终态以 /scene 为准，
    // 否则长对局（事件多过 320）会丢 match.created，3D 场景既没有选手也没有教练目标。
    sceneInfo = await api.scene(matchId)
    const snapshot = await api.events(matchId, -1, 320, true)
    events = snapshot.events || []
    traceEvents = makeTrace(events)
    view = replayView(events)
    view.players = (sceneInfo.players || []).length ? sceneInfo.players : view.players
    // createView 的默认皮肤是 twenty-questions；长对局尾部快照可能没有
    // match.created，因此赛制以 /scene 为准，不能等默认值兜底。
    view.gameKind = sceneInfo.game || view.gameKind
    // /scene 自带当前权威状态：直播开场第一条 state.changed 之前也能直接摆出专用桌台。
    if (sceneInfo.gameState) view.gameState = sceneInfo.gameState
    view.imported = Boolean(view.imported || sceneInfo.source === 'import' || sceneInfo.source?.imported)
    if (sceneInfo.finished) view.status = 'ended'
    else if (sceneInfo.status === 'live' && view.status === 'waiting') view.status = 'live'
    lastBoardKey = ''
    await loadArenaTexturesForCurrentQuality()
    applyArenaBackdrop()
    mountArenaShell()
    loading = false
    sync()
    attachCoachForm()
    el('a3Loading').hidden = true
    playStageSequence('intro')
    if (view.status !== 'ended') {
      closeStream = await connectEvents(matchId, {
        after: events.length ? events[events.length - 1].seq : -1,
        onEvent: (event) => {
          if (events.length && event.seq <= events[events.length - 1].seq) return
          events.push(event)
          traceEvents = appendTrace(traceEvents, event)
          view = reduce(view, event)
          sync()
          if (event.type === 'match.ended') {
            closeStream?.()
            closeStream = null
          }
        },
        onError: () => {
          el('a3Conn').textContent = t('overlay.disconnected')
        },
        onOpen: () => {
          el('a3Conn').textContent = t('overlay.live')
        },
      })
    }
  } catch (error) {
    fail('3D arena', String(error.message || error))
  }
}

function sync() {
  if (loading) return
  const special = buildArenaScene(view, t)
  if (special) {
    const key = JSON.stringify(special)
    if (key !== lastSceneKey) {
      lastSceneKey = key
      lastBoardKey = ''
      rebuildSpecial(special)
    }
    if (specialGroup) specialGroup.visible = true
    // 专用桌台自带选手座位与名字，不再叠一圈通用座位凳。
    if (podGroup) podGroup.visible = false
    stageHost.dataset.scene = special.kind
    stageHost.dataset.sceneItems = String(special.items ?? 0)
    applySpecialCues(special.kind)
  } else {
    resetSpecialCues()
    if (lastSceneKey) {
      lastSceneKey = ''
      lastSpecialKind = ''
      if (specialGroup) {
        clearGroup(specialGroup)
        specialGroup.visible = false
      }
      applyCameraConstraints('')
    }
    if (podGroup) podGroup.visible = true
    const board = currentBoard()
    const key = boardKey(board)
    if (key !== lastBoardKey) {
      setBoard(board)
      lastBoardKey = key
    }
    stageHost.dataset.scene = board.length ? 'grid' : 'abstract'
    stageHost.dataset.sceneItems = board.length
      ? String(board.reduce((sum, row) => sum + row.filter((cell) => cell != null && cell !== '' && cell !== '.' && cell !== '·').length, 0))
      : '0'
  }
  if (!special) updatePlayers(view.players || [])
  updateArenaState(special)
  tryCelebrate()
  setHud()
  renderCoachForm()
  renderTrace()
}

function rebuildSpecial(model) {
  if (!specialGroup) return
  if (boardGroup) boardGroup.visible = false
  if (stageGroup) stageGroup.visible = false
  if (abstractGroup) abstractGroup.visible = false
  clearGroup(specialGroup)
  specialSpinners = []
  specialGroup.visible = true
  seatAnchors.clear()
  lastPlayersKey = ''
  const kindChanged = lastSpecialKind !== model.kind
  if (kindChanged) resetSpecialCues()
  lastSpecialKind = model.kind
  boardSize = SPECIAL_SCENE_SIZES[model.kind] || 8
  sceneFocusY = SPECIAL_FOCUS_Y[model.kind] ?? 0.1
  applyCameraConstraints(model.kind)
  const playersNow = Array.isArray(view.players) ? view.players : []
  const teamForSeat = (index) => {
    if (model.kind === 'coup' && Array.isArray(model.seats) && model.seats[index]) {
      const order = playersNow.indexOf(model.seats[index].name)
      if (order >= 0) return TEAM_COLORS[order % TEAM_COLORS.length]
    }
    return TEAM_COLORS[index % TEAM_COLORS.length]
  }
  buildSpecialScene(specialGroup, model, {
    css,
    teamColors: TEAM_COLORS,
    teamForSeat,
    registerSeat: (index, world) => seatAnchors.set(index, world.clone()),
  })
  // 收集桌面自带动画（如 Coup 悬浮全息牌环），在渲染循环内推进，不另开 rAF。
  specialGroup.traverse((child) => {
    const spin = child.userData?.spin
    if (!spin) return
    specialSpinners.push({ node: child, baseRot: child.rotation.y, baseY: child.position.y, ...spin })
  })
  // 非 Coup 专用桌台仍使用旧的座椅逻辑：给它们补一圈近似锚点，座位聚焦与追光仍可用。
  const seatCount = Array.isArray(model.seats) ? model.seats.length : 0
  if (seatCount && seatAnchors.size < seatCount) {
    const radius = Math.min(6.6, Math.max(4.4, boardSize * 0.74))
    const offset = seatCount % 2 === 0 ? Math.PI / seatCount : 0
    for (let index = 0; index < seatCount; index += 1) {
      if (seatAnchors.has(index)) continue
      const angle = -Math.PI / 2 + offset + (index / seatCount) * Math.PI * 2
      seatAnchors.set(index, new THREE.Vector3(Math.cos(angle) * radius, 2.84, Math.sin(angle) * radius))
    }
  }
  // HUD 选手列表按原始名单排序，Coup 座位会按 seed 轮转：保存双向映射，点击列表才能聚焦到正确的选手舱。
  playerSeatMap = playersNow.map((_, playerIndex) => playerIndex)
  seatPlayerMap = playersNow.map((_, seatIndex) => seatIndex)
  if (model.kind === 'coup' && Array.isArray(model.seats) && model.seats.length) {
    playerSeatMap = playersNow.map((name, playerIndex) => {
      const seatIndex = model.seats.findIndex((seat) => seat.name === name)
      return seatIndex >= 0 ? seatIndex : playerIndex
    })
    seatPlayerMap = model.seats.map((seat, seatIndex) => {
      const playerIndex = playersNow.indexOf(seat.name)
      return playerIndex >= 0 ? playerIndex : seatIndex
    })
  }
  markShadowsDirty()
  // 同一桌赛制在直播中每步都会重建道具：在桌心扩散一圈轻量冲击波纹，提示状态变化。
  if (!kindChanged) spawnShockwave(0, 0, 1.15, css('--a3-gold'))
  // 同一桌赛制在直播中每步都会重建道具，但镜头不能跟着每步弹回广播位。
  if (kindChanged) setCameraPreset('broadcast', true)
}

function currentBoard() {
  const state = view.gameState || view.finalState?.gameState || {}
  const board = state.board
  if (!Array.isArray(board) || !board.length) return []
  // 代号用棋盘形状承载 25 张牌对象，不是二维字符棋盘；直接交给
  // setBoard/boardKey 会对对象调 join 抛错，整页停在“加载失败”。
  if (!board.every((row) => Array.isArray(row))) return []
  if (!board.every((row) => row.every((cell) => cell == null || typeof cell === 'string' || typeof cell === 'number'))) return []
  return board
}

function boardKey(board) {
  if (!Array.isArray(board) || !board.length) return 'empty'
  const cols = Array.isArray(board[0]) ? board[0].length : 0
  return board.length + 'x' + cols + ':' + board
    .map((row) => (Array.isArray(row) ? row.map((cell) => String(cell ?? '')).join('|') : ''))
    .join('/')
}

function setHud() {
  const status = view.status || 'waiting'
  const statusEl = el('a3Status')
  statusEl.textContent = t(`watch.status.${status}`)
  statusEl.className = 'a3-pill ' + status
  const meta = gameMeta(view.gameKind)
  el('a3Game').textContent = meta.label
  renderPlayerList()
  el('a3Turn').textContent = `${t('arena3d.turn')} ${view.turnIndex ?? 0}`
  el('a3Events').textContent = String(events.length)
  const last = view.gameState?.lastMove
  const lastValue = view.lastAction?.value && String(view.lastAction.value).trim().startsWith('<') ? `web page · ${String(view.lastAction.value).length} chars` : (view.lastAction?.value || '—')
  el('a3Last').textContent = last?.from ? `${last.from} → ${last.to}` : lastValue
  // 子力差只对国际象棋有意义；跳棋/黑白棋的字母不是棋子分值，
  // 拿 VALUES 硬算会得到 -39、+60 这类观众看不懂的数字。
  const material = view.gameKind === 'chess' ? materialOf(currentBoard()) : null
  el('a3Material').textContent = material ? `${material.diff >= 0 ? '+' : ''}${material.diff}` : '—'

  const narration = view.narration.length ? view.narration[view.narration.length - 1].text : t('watch.waitingFirst')
  el('a3Narration').textContent = narration
  el('a3Conn').textContent = view.status === 'ended' ? t('watch.conn.ended') : t('overlay.live')
  el('a3Conn').style.color = view.status === 'ended' ? 'var(--a3-green)' : 'var(--a3-red)'

  const coachEl = el('a3Coach')
  const rows = (view.coach || []).slice(-3)
  if (!rows.length) {
    coachEl.textContent = t('watch.coach.empty')
  } else {
    coachEl.replaceChildren(...rows.map((row) => {
      const line = document.createElement('div')
      const who = document.createElement('b')
      who.textContent = row.target
      const status = t(row.status === 'delivered' ? 'arena3d.coachDelivered' : 'arena3d.coachQueued')
      line.append(who, document.createTextNode(` · ${status} · ${row.instruction}`))
      return line
    }))
  }
}

function renderCoachForm() {
  const form = el('a3CoachForm')
  if (!form) return
  const live = view.status === 'live' && !view.imported
  form.hidden = !live
  if (!live) return
  const target = el('a3CoachTarget')
  const key = (view.players || []).join('|')
  if (target.dataset.key !== key) {
    target.dataset.key = key
    target.replaceChildren(...(view.players || []).map((player) => {
      const option = document.createElement('option')
      option.value = player
      option.textContent = player
      return option
    }))
  }
}

function renderTrace() {
  const thoughtsEl = el('a3Thoughts')
  const timelineEl = el('a3Timeline')
  if (!thoughtsEl || !timelineEl) return
  const players = view.players || []
  const thoughtKey = [
    view.status,
    view.activePlayer || '',
    ...players.map((player) => `${player}:${(view.lastThoughts?.[player] || '').length}`),
  ].join('|')
  if (thoughtKey !== lastThoughtKey) {
    lastThoughtKey = thoughtKey
    renderThoughts(thoughtsEl, players)
  }

  const lastSeq = traceEvents.length ? traceEvents[traceEvents.length - 1].seq : -1
  const timelineKey = `${view.status}|${traceEvents.length}|${lastSeq}`
  if (timelineKey === lastTimelineKey) return
  lastTimelineKey = timelineKey
  if (!traceEvents.length) {
    const empty = document.createElement('li')
    empty.className = 'a3-traceempty'
    empty.textContent = t('arena3d.traceEmpty')
    timelineEl.replaceChildren(empty)
    return
  }
  timelineEl.replaceChildren(...traceEvents.slice(-7).map((event) => {
    const item = document.createElement('li')
    const seq = document.createElement('span')
    seq.className = 'a3-tseq'
    seq.textContent = `#${event.seq}`
    const text = document.createElement('span')
    text.className = 'a3-ttext ' + (event.type === 'coach.message' ? 'coach' : event.type.split('.')[0])
    text.textContent = formatTraceText(event, t)
    text.title = text.textContent
    item.append(seq, text)
    return item
  }))
}

function renderThoughts(container, players) {
  const visible = players
    .map((player, index) => ({ player, index, text: (view.lastThoughts?.[player] || '').trim() }))
    .filter((row) => row.text || (view.status === 'live' && view.activePlayer === row.player))
  if (!visible.length) {
    const empty = document.createElement('p')
    empty.className = 'a3-traceempty'
    empty.textContent = t('arena3d.noThought')
    container.replaceChildren(empty)
    return
  }
  container.replaceChildren(...visible.map((row) => {
    const item = document.createElement('div')
    const active = view.activePlayer === row.player && view.status === 'live'
    const expanded = expandedThoughts.has(row.player)
    item.className = 'a3-thought' + (active ? ' active' : '') + (expanded ? ' expanded' : '')
    const head = document.createElement('div')
    head.className = 'a3-thoughthead'
    const dot = document.createElement('i')
    dot.style.background = TEAM_COLORS[row.index % TEAM_COLORS.length]
    const name = document.createElement('b')
    name.textContent = row.player
    head.append(dot, name)
    if (active) {
      const now = document.createElement('span')
      now.textContent = t('arena3d.thinking')
      head.append(now)
    }
    const text = document.createElement('p')
    text.id = `a3-thought-${row.index}`
    text.textContent = row.text || t('arena3d.thinkingNow')
    item.append(head, text)
    if (row.text.length > 80) {
      const more = document.createElement('button')
      more.type = 'button'
      more.className = 'a3-more'
      more.setAttribute('aria-controls', text.id)
      more.setAttribute('aria-expanded', String(expanded))
      more.textContent = t(expanded ? 'arena3d.collapse' : 'arena3d.expand')
      more.addEventListener('click', () => {
        const on = item.classList.toggle('expanded')
        if (on) expandedThoughts.add(row.player)
        else expandedThoughts.delete(row.player)
        more.setAttribute('aria-expanded', String(on))
        more.textContent = t(on ? 'arena3d.collapse' : 'arena3d.expand')
      })
      item.append(more)
    }
    return item
  }))
}


function attachCoachForm() {
  const form = el('a3CoachForm')
  if (!form || form.dataset.bound) return
  form.dataset.bound = '1'
  form.addEventListener('submit', async (event) => {
    event.preventDefault()
    const target = el('a3CoachTarget').value
    const instruction = el('a3CoachText').value.trim()
    const error = el('a3CoachError')
    error.hidden = true
    if (!target || !instruction) return
    const button = el('a3CoachSend')
    button.disabled = true
    try {
      const payload = await api.coach(matchId, target, instruction)
      el('a3CoachText').value = ''
      const commandEvent = payload.event
      if (commandEvent && !(events.length && commandEvent.seq <= events[events.length - 1].seq)) {
        events.push(commandEvent)
        traceEvents = appendTrace(traceEvents, commandEvent)
        view = reduce(view, commandEvent)
        sync()
      }
    } catch (err) {
      error.textContent = `${t('arena3d.coachFailed')}: ${String(err.message || err)}`
      error.hidden = false
    } finally {
      button.disabled = false
    }
  })
}

function updatePlayers(players) {
  const activeIndex = view.status === 'live' ? players.indexOf(view.activePlayer) : -1
  const winnerIndex = view.status === 'ended' ? players.indexOf(view.winner) : -1
  const key = `${players.join('|')}@${boardSize}@${view.status}@${activeIndex}@${winnerIndex}`
  if (key === lastPlayersKey && seatAnchors.size) return
  lastPlayersKey = key
  clearGroup(podGroup)
  seatAnchors.clear()
  playerSeatMap = players.map((_, index) => index)
  seatPlayerMap = players.map((_, index) => index)
  const cell = cellSize(boardSize, boardSize)
  const tableRadius = Math.max(boardSize * cell * 0.5 + 0.85, 3.4)
  const radius = Math.min(8.2, Math.max(5.4, tableRadius + 1.75))
  const count = players.length
  const offset = count % 2 === 0 ? Math.PI / count : 0
  const scale = count > 6 ? 0.9 : 1.06
  players.forEach((player, index) => {
    const angle = count === 1 ? 0 : -Math.PI / 2 + offset + (Math.PI * 2 * index) / count
    const x = Math.cos(angle) * radius
    const z = Math.sin(angle) * radius
    const team = TEAM_COLORS[index % TEAM_COLORS.length]
    const active = activeIndex === index
    const winner = winnerIndex === index
    const pod = createArenaPod({
      x, z, team, css,
      name: player,
      sub: active ? t('watch.playerThinking') : '',
      active,
      winner,
      scale,
    })
    podGroup.add(pod)
    seatAnchors.set(index, new THREE.Vector3(x, 2.35 * scale, z))
  })
  markShadowsDirty()
}

function updateArenaState(specialModel) {
  if (!arenaShell) return
  const players = Array.isArray(view.players) ? view.players : []
  let activeIndex = view.status === 'live' ? players.indexOf(view.activePlayer) : -1
  let winnerIndex = view.status === 'ended' ? players.indexOf(view.winner) : -1
  if (specialModel && Array.isArray(specialModel.seats)) {
    const activeSeat = specialModel.seats.findIndex((seat) => seat.active && !seat.winner)
    if (activeSeat >= 0) activeIndex = activeSeat
    const winnerSeat = specialModel.seats.findIndex((seat) => seat.winner)
    if (winnerSeat >= 0) winnerIndex = winnerSeat
  }
  if (winnerIndex < 0 && Number.isInteger(view.gameState?.winnerSeat)) winnerIndex = view.gameState.winnerSeat
  let duelInfo = null
  const pending = specialModel && specialModel.kind === 'coup' ? specialModel.pending : null
  if (pending && view.status === 'live') {
    if (pending.kind === 'challenge' && Number.isInteger(pending.claimSeat) && Number.isInteger(pending.responderSeat)) {
      duelInfo = { from: pending.claimSeat, to: pending.responderSeat }
    } else if (pending.kind === 'block' && Number.isInteger(pending.responderSeat)) {
      const target = Number.isInteger(pending.actorSeat) ? pending.actorSeat : pending.targetSeat
      if (Number.isInteger(target) && target !== pending.responderSeat) duelInfo = { from: pending.responderSeat, to: target }
    }
  }
  let colors = TEAM_COLORS
  if (specialModel && specialModel.kind === 'coup' && Array.isArray(specialModel.seats) && players.length) {
    colors = specialModel.seats.map((seat, index) => {
      const order = players.indexOf(seat.name)
      return order >= 0 ? TEAM_COLORS[order % TEAM_COLORS.length] : TEAM_COLORS[index % TEAM_COLORS.length]
    })
  }
  arenaShell.setScene({
    anchors: seatAnchors,
    colors,
    activeIndex,
    winnerIndex,
    status: view.status || 'waiting',
    duel: duelInfo,
  })
}
function materialOf(board) {
  if (!Array.isArray(board) || !board.length) return null
  let white = 0
  let black = 0
  for (const row of board) {
    if (!Array.isArray(row)) continue
    for (const cell of row) {
      const glyph = String(cell || '')
      const lower = glyph.toLowerCase()
      const value = VALUES[lower] || 0
      if (WHITE_GLYPHS.has(glyph) || (glyph && /[A-Z]/.test(glyph)) ) white += value
      else if (BLACK_GLYPHS.has(glyph) || (glyph && /[a-z]/.test(glyph)) ) black += value
    }
  }
  return { white, black, diff: white - black }
}

function pieceLook(glyph, game = '') {
  // 不同赛制的字母含义不一样：西洋跳棋 r/n 是双方棋子、黑白棋 W/B 是黑白、
  // 井字棋与四子棋 X/O 是双方、国际象棋只有大小写字母与 Unicode 棋子。
  // 不能拿国际象棋的 VALUES 表去套所有棋：之前跳棋双方全是同一种青色，
  // 黑白棋 B/W 的明暗还正好反了。
  if (game === 'othello' || game === 'reversi') return glyph === 'W' || glyph === 'w' ? 'light' : 'dark'
  if (game === 'checkers' || game === 'draughts') return glyph === 'r' || glyph === 'R' ? 'red' : 'dark'
  if (WHITE_GLYPHS.has(glyph)) return 'light'
  if (BLACK_GLYPHS.has(glyph)) return 'dark'
  if (glyph.toLowerCase() in VALUES) return /[A-Z]/.test(glyph) ? 'light' : 'dark'
  if (glyph === 'X' || glyph === 'x') return 'dark'
  if (glyph === 'O' || glyph === 'o') return 'light'
  return 'dark'
}

function setBoard(board) {
  if (!board.length) {
    if (boardGroup) boardGroup.visible = false
    showAbstractStage()
    lastBoardKey = 'empty'
    return
  }
  if (specialGroup) specialGroup.visible = false
  if (boardGroup) boardGroup.visible = true
  if (stageGroup) stageGroup.visible = true
  if (abstractGroup) abstractGroup.visible = false
  const rows = board.length
  const cols = board[0]?.length || rows
  if (!board.length || rows !== stageSize) {
    rebuildBoard(rows, cols)
  }
  const cell = cellSize(rows, cols)
  const originX = -((cols - 1) * cell) / 2
  const originZ = -((rows - 1) * cell) / 2
  const old = pieceMap
  const used = new Set()
  const nextMap = new Map()

  for (let r = 0; r < rows; r += 1) {
    for (let c = 0; c < cols; c += 1) {
      const glyph = String(board[r]?.[c] || '')
      if (!glyph || glyph === '·' || glyph === '.') continue
      const key = `${r}:${c}`
      const exact = old.get(key)
      if (exact && exact.userData.glyph === glyph) {
        used.add(key)
        nextMap.set(key, exact)
        continue
      }
      const matched = findNearest(old, used, glyph, r, c)
      if (matched) {
        used.add(matched.key)
        matched.group.userData.glyph = glyph
        nextMap.set(key, matched.group)
        const target = new THREE.Vector3(originX + c * cell, 0, originZ + r * cell)
        tweenPosition(matched.group, target, 620, () => spawnShockwave(target.x, target.z, 0.8, css('--a3-cyan')))
        continue
      }
      const group = makePiece(glyph, cell)
      group.position.set(originX + c * cell, 0.72, originZ + r * cell)
      group.scale.setScalar(0.01)
      pieceLayer.add(group)
      tweenScale(group, 1, 440)
      attachBounce(group, { y: 0.72, vy: 0, gravity: -12.5, restitution: 0.34 })
      nextMap.set(key, group)
    }
  }

  const removedPieces = []
  for (const [key, group] of old.entries()) {
    if (used.has(key) || nextMap.get(key) === group) continue
    if (group.userData.removing) continue
    removedPieces.push({ key, group })
    group.userData.removing = true
    tweenScale(group, 0.01, 300, () => {
      if (group.parent) group.parent.remove(group)
      disposeObject(group)
    })
  }
  // 吃子物理碎屑：live 状态单步消失 1–3 枚棋子时触发；跳转/重置导致的大量消失不触发。
  if (rigidEffects && view.status === 'live' && removedPieces.length > 0 && removedPieces.length <= 3) {
    for (const item of removedPieces) {
      const look = pieceLook(item.group.userData.glyph, view.gameKind)
      const token = look === 'light' ? '--a3-white-soft' : look === 'red' ? '--a3-red' : '--a3-cyan'
      rigidEffects.burst(item.group.position.x, item.group.position.z, css(token), 7)
    }
    if (stageHost) stageHost.dataset.physics = 'burst'
    playStageSequence('capture', { stacking: true })
  }
  pieceMap = nextMap
}

function findNearest(oldMap, used, glyph, row, col) {
  let best = null
  let distance = Infinity
  for (const [key, group] of oldMap.entries()) {
    if (used.has(key) || group.userData.glyph !== glyph || group.userData.removing) continue
    const [r, c] = key.split(':').map(Number)
    const d = Math.abs(r - row) + Math.abs(c - col)
    if (d < distance) {
      best = { key, group }
      distance = d
    }
  }
  return best
}

function cellSize(rows, cols) {
  const span = Math.max(rows, cols)
  return Math.min(1.2, 8.4 / span)
}

function rebuildBoard(rows, cols) {
  if (!boardGroup) return
  boardGroup.visible = true
  clearGroup(pieceLayer)
  for (const child of [...boardGroup.children]) {
    if (child !== pieceLayer) {
      boardGroup.remove(child)
      disposeObject(child)
    }
  }
  pieceMap = new Map()
  stageSize = rows
  boardSize = Math.max(rows, cols)
  sceneFocusY = 0.1
  const cell = cellSize(rows, cols)
  const originX = -((cols - 1) * cell) / 2
  const originZ = -((rows - 1) * cell) / 2
  const boardRadius = Math.max(boardSize * cell * 0.5 + 0.85, 3.4)

  // 木质棋盘框 + 黄铜压条：把棋格托起来，告别“贴纸格子浮在圆盘上”。
  const frameMat = new THREE.MeshStandardMaterial({ color: css('--a3-table-rail'), metalness: 0.28, roughness: 0.36 })
  applyArenaMaps(frameMat, {
    color: 'woodColor', normal: 'woodNormal', roughness: 'woodRough',
    normalScale: 0.35, white: css('--a3-white'),
  })
  const frameW = cols * cell + 0.58
  const frameD = rows * cell + 0.58
  const frame = new THREE.Mesh(new THREE.BoxGeometry(frameW, 0.22, frameD), frameMat)
  frame.position.y = -0.12
  frame.castShadow = true
  frame.receiveShadow = true
  boardGroup.add(frame)
  const trimMat = new THREE.MeshStandardMaterial({ color: css('--a3-brass-hi'), metalness: 0.86, roughness: 0.24 })
  for (const [w, d, x, z] of [
    [frameW + 0.04, 0.06, 0, frameD / 2 - 0.03],
    [frameW + 0.04, 0.06, 0, -frameD / 2 + 0.03],
    [0.06, frameD + 0.04, frameW / 2 - 0.03, 0],
    [0.06, frameD + 0.04, -frameW / 2 + 0.03, 0],
  ]) {
    const bar = new THREE.Mesh(new THREE.BoxGeometry(w, 0.045, d), trimMat)
    bar.position.set(x, -0.01, z)
    boardGroup.add(bar)
  }

  const tileGeo = new THREE.BoxGeometry(cell * 0.96, 0.12, cell * 0.96)
  const lightMat = new THREE.MeshStandardMaterial({ color: css('--a3-board-light'), roughness: 0.7, metalness: 0.05 })
  applyArenaMaps(lightMat, {
    color: 'marbleColor', normal: 'marbleNormal', roughness: 'marbleRough',
    normalScale: 0.2, white: css('--a3-white'),
  })
  const darkMat = new THREE.MeshStandardMaterial({ color: css('--a3-white'), roughness: 0.42, metalness: 0.06 })
  applyArenaMaps(darkMat, {
    color: 'woodColor', normal: 'woodNormal', roughness: 'woodRough',
    normalScale: 0.3, white: css('--a3-white'),
  })
  // 8×8 棋盘 64 块格砖如果各建一个 Mesh 就是 64 次 draw call；
  // 按深浅色归成两个 InstancedMesh（2 次 draw call），把预算留给棋子和转播。
  const tileBuckets = [[], []]
  for (let r = 0; r < rows; r += 1) {
    for (let c = 0; c < cols; c += 1) {
      tileBuckets[(r + c) % 2].push({ x: originX + c * cell, z: originZ + r * cell })
    }
  }
  const tileDummy = new THREE.Object3D()
  tileBuckets.forEach((items, parity) => {
    if (!items.length) return
    const instanced = new THREE.InstancedMesh(tileGeo, parity ? darkMat : lightMat, items.length)
    items.forEach((item, index) => {
      tileDummy.position.set(item.x, -0.06, item.z)
      tileDummy.updateMatrix()
      instanced.setMatrixAt(index, tileDummy.matrix)
    })
    instanced.instanceMatrix.needsUpdate = true
    instanced.receiveShadow = true
    boardGroup.add(instanced)
  })

  if (!stageGroup) {
    stageGroup = new THREE.Group()
    scene.add(stageGroup)
  }
  clearGroup(stageGroup)
  const discMat = new THREE.MeshStandardMaterial({ color: css('--a3-stage'), metalness: 0.5, roughness: 0.42 })
  applyArenaMaps(discMat, {
    color: 'floorColor', normal: 'floorNormal', roughness: 'floorRough',
    normalScale: 0.22, white: css('--a3-white'),
  })
  const disc = new THREE.Mesh(new THREE.CylinderGeometry(boardRadius + 0.78, boardRadius + 1.02, 0.34, 72), discMat)
  disc.position.y = -0.33
  disc.receiveShadow = true
  stageGroup.add(disc)
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(boardRadius + 0.66, 0.026, 8, 96),
    new THREE.MeshBasicMaterial({ color: css('--a3-cyan'), transparent: true, opacity: 0.38 }),
  )
  ring.rotation.x = Math.PI / 2
  ring.position.y = -0.08
  stageGroup.add(ring)
  const stars = new THREE.BufferGeometry()
  const positions = []
  for (let i = 0; i < 260; i += 1) {
    const angle = Math.random() * Math.PI * 2
    const radius = 7 + Math.random() * 16
    positions.push(Math.cos(angle) * radius, 1.5 + Math.random() * 9, Math.sin(angle) * radius)
  }
  stars.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  const starPoints = new THREE.Points(stars, new THREE.PointsMaterial({ color: css('--a3-star'), size: 0.04, transparent: true, opacity: 0.7 }))
  stageGroup.add(starPoints)
  if (rows === 8 && cols === 8) addCoordinates(cell, originX, originZ)

  // 主光源随棋盘大小移动，避免大棋盘边缘发黑。
  const key = keyLight || scene.children.find((item) => item.isDirectionalLight)
  if (key) key.position.set(boardRadius + 6, boardRadius * 1.9 + 2.5, boardRadius + 5)
  markShadowsDirty()
  setCameraPreset('broadcast', true)
}

function addCoordinates(cell, originX, originZ) {
  const y = 0.18
  for (let c = 0; c < 8; c += 1) {
    const label = textSprite(String.fromCharCode(97 + c), { color: css('--a3-coord'), height: 0.22, font: 600 })
    label.position.set(originX + c * cell, y, originZ + 8 * cell - 0.16)
    boardGroup.add(label)
  }
  for (let r = 0; r < 8; r += 1) {
    const label = textSprite(String(8 - r), { color: css('--a3-coord'), height: 0.22, font: 600 })
    label.position.set(originX - 0.22, y, originZ + r * cell)
    boardGroup.add(label)
  }
}

function showAbstractStage() {
  if (!scene) return
  if (!abstractGroup) {
    abstractGroup = new THREE.Group()
    const core = new THREE.Mesh(
      new THREE.OctahedronGeometry(1.15, 1),
      new THREE.MeshStandardMaterial({
        color: css('--a3-core'),
        metalness: 0.65,
        roughness: 0.22,
        emissive: css('--a3-cyan'),
        emissiveIntensity: 0.35,
        wireframe: true,
      }),
    )
    core.position.y = 1.9
    abstractGroup.add(core)
    const shell = new THREE.Mesh(
      new THREE.IcosahedronGeometry(1.55, 1),
      new THREE.MeshBasicMaterial({ color: css('--a3-cyan'), wireframe: true, transparent: true, opacity: 0.16 }),
    )
    shell.position.y = 1.9
    abstractGroup.add(shell)
    for (const [radius, y, color] of [[2.2, 0.35, css('--a3-gold')], [2.7, 1.9, css('--a3-cyan')]]) {
      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(radius, 0.025, 6, 72),
        new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.55 }),
      )
      ring.rotation.x = Math.PI / 2
      ring.position.y = y
      abstractGroup.add(ring)
    }
    abstractLabel = textSprite('ARENA', { color: css('--a3-white'), height: 0.42, maxWidth: 2.6, font: 800 })
    abstractLabel.position.set(0, 3.45, 0)
    abstractGroup.add(abstractLabel)
    scene.add(abstractGroup)
  }
  abstractGroup.visible = true
  const label = gameMeta(view.gameKind).label
  if (label && abstractLabel) {
    const next = textSprite(label.toUpperCase(), { color: css('--a3-white'), height: 0.42, maxWidth: 3.4, font: 800 })
    next.position.copy(abstractLabel.position)
    abstractGroup.remove(abstractLabel)
    disposeObject(abstractLabel)
    abstractGroup.add(next)
    abstractLabel = next
  }
  setCameraPreset('broadcast', true)
}

function chessKindOf(glyph) {
  const mapped = CHESS_GLYPHS[glyph]
  if (mapped) return mapped
  if (view.gameKind === 'chess' || view.gameKind === 'chess-openings') {
    const lower = String(glyph || '').toLowerCase()
    if (lower === 'k' || lower === 'q' || lower === 'r' || lower === 'b' || lower === 'n' || lower === 'p') return lower
  }
  return ''
}

function latheGeometry(profile, radius, height, segments = 32) {
  return new THREE.LatheGeometry(
    profile.map(([r, y]) => new THREE.Vector2(r * radius, y * height)),
    segments,
  )
}

/** Real 3D Staunton-style chess pieces: lathed bodies plus a sculpted knight head. */
function buildChessPiece(kind, look, cell) {
  const group = new THREE.Group()
  const R = cell * 0.31
  const isLight = look === 'light'
  const material = new THREE.MeshPhysicalMaterial({
    color: css(isLight ? '--a3-chess-white' : '--a3-chess-black'),
    metalness: isLight ? 0.04 : 0.42,
    roughness: isLight ? 0.3 : 0.16,
    clearcoat: isLight ? 0.35 : 0.75,
    clearcoatRoughness: 0.18,
    sheen: isLight ? 0.25 : 0,
    sheenColor: new THREE.Color(css('--a3-chess-edge')),
    sheenRoughness: 0.5,
  })
  const trim = new THREE.MeshStandardMaterial({
    color: css(isLight ? '--a3-chess-trim' : '--a3-gold'),
    metalness: 0.85,
    roughness: 0.24,
  })
  const pad = new THREE.Mesh(
    new THREE.CylinderGeometry(R * 1.1, R * 1.16, cell * 0.055, 28),
    new THREE.MeshStandardMaterial({ color: css('--a3-pod'), roughness: 0.85, metalness: 0.05 }),
  )
  pad.position.y = cell * 0.027
  pad.castShadow = true
  group.add(pad)

  const baseProfile = [[1, 0], [1.04, 0.04], [.98, 0.085], [.78, 0.13], [.56, 0.2]]
  const addLathe = (profile, height) => {
    const mesh = new THREE.Mesh(latheGeometry(profile, R, height, 36), material)
    mesh.castShadow = true
    mesh.receiveShadow = true
    group.add(mesh)
    return mesh
  }

  if (kind === 'p') {
    const h = cell * 0.98
    addLathe([...baseProfile, [.44, .32], [.34, .44], [.4, .5], [.55, .55], [.62, .64], [.58, .74], [.48, .82], [.34, .87], [.17, .9], [0, .92]], h)
  } else if (kind === 'r') {
    const h = cell * 1.05
    addLathe([...baseProfile, [.55, .28], [.52, .5], [.58, .57], [.82, .62], [.88, .69], [.88, .86], [.8, .9], [.62, .9], [.54, .86], [0, .86]], h)
    // Battlements around the rook crown.
    const battlementGeo = new THREE.BoxGeometry(R * 0.3, h * 0.12, R * 0.24)
    for (let i = 0; i < 6; i += 1) {
      const angle = (i / 6) * Math.PI * 2 + 0.2
      const merlon = new THREE.Mesh(battlementGeo, material)
      merlon.position.set(Math.cos(angle) * R * 0.74, h * 0.93, Math.sin(angle) * R * 0.74)
      merlon.rotation.y = -angle + Math.PI / 2
      merlon.castShadow = true
      group.add(merlon)
    }
  } else if (kind === 'n') {
    const baseH = cell * 0.25
    addLathe([...baseProfile, [.62, .8], [.56, 1.0]], baseH)
    // Horse head silhouette extruded and beveled; reads clearly from the broadcast angle.
    const shape = new THREE.Shape()
    const u = cell
    shape.moveTo(-0.10 * u, 0.25 * u)
    shape.lineTo(0.08 * u, 0.22 * u)
    shape.bezierCurveTo(0.15 * u, 0.36 * u, 0.18 * u, 0.5 * u, 0.27 * u, 0.62 * u)
    shape.bezierCurveTo(0.38 * u, 0.74 * u, 0.37 * u, 0.83 * u, 0.25 * u, 0.8 * u)
    shape.lineTo(0.19 * u, 0.98 * u)
    shape.lineTo(0.12 * u, 0.8 * u)
    shape.lineTo(0.02 * u, 0.96 * u)
    shape.lineTo(0.02 * u, 0.75 * u)
    shape.bezierCurveTo(-0.04 * u, 0.62 * u, -0.10 * u, 0.48 * u, -0.13 * u, 0.38 * u)
    shape.closePath()
    const headGeo = new THREE.ExtrudeGeometry(shape, {
      depth: R * 0.62, bevelEnabled: true, bevelThickness: R * 0.08, bevelSize: R * 0.07, bevelSegments: 2, curveSegments: 8,
    })
    headGeo.translate(0, 0, -R * 0.31)
    const head = new THREE.Mesh(headGeo, material)
    head.castShadow = true
    group.add(head)
    // Mane ridge.
    const mane = new THREE.Mesh(new THREE.CapsuleGeometry(R * 0.1, cell * 0.5, 4, 8), trim)
    mane.position.set(-0.07 * u, 0.52 * u, 0)
    mane.rotation.z = -0.24
    group.add(mane)
  } else if (kind === 'b') {
    const h = cell * 1.3
    addLathe([...baseProfile, [.42, .27], [.31, .42], [.34, .5], [.48, .56], [.53, .64], [.48, .72], [.36, .79], [.22, .86], [.08, .94], [0, .98]], h)
    const orb = new THREE.Mesh(new THREE.SphereGeometry(R * 0.13, 16, 12), trim)
    orb.position.y = h * 0.98
    orb.castShadow = true
    group.add(orb)
    // Mitre slit.
    const slit = new THREE.Mesh(new THREE.BoxGeometry(R * 0.08, h * 0.16, R * 0.66), trim)
    slit.position.set(R * 0.34, h * 0.7, 0)
    slit.rotation.z = -0.64
    group.add(slit)
  } else if (kind === 'q') {
    const h = cell * 1.46
    addLathe([...baseProfile, [.45, .28], [.32, .4], [.28, .5], [.42, .56], [.62, .63], [.72, .72], [.66, .8], [.5, .85], [.34, .88], [.2, .92], [0, .95]], h)
    const crownGeo = new THREE.TorusGeometry(R * 0.58, R * 0.08, 6, 36)
    const crown = new THREE.Mesh(crownGeo, trim)
    crown.rotation.x = Math.PI / 2
    crown.position.y = h * 0.8
    group.add(crown)
    const pearlGeo = new THREE.SphereGeometry(R * 0.11, 12, 10)
    for (let i = 0; i < 8; i += 1) {
      const angle = (i / 8) * Math.PI * 2
      const pearl = new THREE.Mesh(pearlGeo, trim)
      pearl.position.set(Math.cos(angle) * R * 0.72, h * 0.84, Math.sin(angle) * R * 0.72)
      pearl.castShadow = true
      group.add(pearl)
    }
    const top = new THREE.Mesh(new THREE.SphereGeometry(R * 0.16, 16, 12), trim)
    top.position.y = h * 0.98
    top.castShadow = true
    group.add(top)
  } else {
    const h = cell * 1.56
    addLathe([...baseProfile, [.47, .27], [.34, .4], [.3, .5], [.44, .56], [.6, .64], [.7, .74], [.64, .82], [.48, .86], [.3, .88], [.16, .92], [0, .95]], h)
    const crown = new THREE.Mesh(new THREE.TorusGeometry(R * 0.56, R * 0.08, 6, 36), trim)
    crown.rotation.x = Math.PI / 2
    crown.position.y = h * 0.8
    group.add(crown)
    const crossV = new THREE.Mesh(new THREE.BoxGeometry(R * 0.2, h * 0.2, R * 0.2), trim)
    crossV.position.y = h * 1.03
    group.add(crossV)
    const crossH = new THREE.Mesh(new THREE.BoxGeometry(R * 0.64, h * 0.075, R * 0.2), trim)
    crossH.position.y = h * 1.04
    group.add(crossH)
  }
  return group
}

function makePiece(glyph, cell) {
  const group = new THREE.Group()
  group.userData.glyph = glyph
  const look = pieceLook(glyph, view.gameKind)
  const chessKind = chessKindOf(glyph)
  if (chessKind) {
    const piece = buildChessPiece(chessKind, look, cell)
    group.add(piece)
    group.userData.chess = chessKind
    return group
  }
  const baseColor = look === 'light' ? '--a3-piece-light' : look === 'red' ? '--a3-piece-red' : '--a3-piece-dark'
  const accentColor = look === 'light' ? '--a3-white-soft' : look === 'red' ? '--a3-red' : '--a3-cyan'
  const accent = new THREE.Color(css(accentColor))
  const base = new THREE.Mesh(
    new THREE.CylinderGeometry(cell * 0.26, cell * 0.34, 0.16, 28),
    new THREE.MeshStandardMaterial({
      color: css(baseColor),
      metalness: 0.52,
      roughness: 0.27,
      emissive: accent,
      emissiveIntensity: look === 'light' ? 0.12 : look === 'red' ? 0.22 : 0.28,
    }),
  )
  base.position.y = 0.08
  base.castShadow = true
  group.add(base)
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(cell * 0.3, 0.022, 6, 40),
    new THREE.MeshBasicMaterial({ color: accent, transparent: true, opacity: 0.85 }),
  )
  ring.rotation.x = Math.PI / 2
  ring.position.y = 0.18
  group.add(ring)
  const label = textSprite(glyph, { color: look === 'dark' ? css('--a3-cyan-soft') : css('--a3-white-soft'), height: cell * 0.52, maxWidth: cell * 0.96, font: 800 })
  label.position.y = cell * 0.56
  group.add(label)
  return group
}

function textSprite(text, { color = '#fff', height = 0.5, maxWidth = 2.4, font = 700 } = {}) {
  const canvas = document.createElement('canvas')
  canvas.width = 256
  canvas.height = 128
  const size = 84
  let ctx = canvas.getContext('2d')
  ctx.font = `${font} ${size}px "Noto Sans Symbols 2","Segoe UI Symbol",system-ui,sans-serif`
  const measured = Math.max(1, ctx.measureText(text).width)
  // 固定 256px 画布会把长选手名（GPT-5.5、Gemini…）截掉左右；按实际字宽扩容。
  canvas.width = Math.min(1024, Math.ceil(measured + 32))
  canvas.height = 128
  ctx = canvas.getContext('2d')
  ctx.clearRect(0, 0, canvas.width, canvas.height)
  ctx.font = `${font} ${size}px "Noto Sans Symbols 2","Segoe UI Symbol",system-ui,sans-serif`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  const scale = Math.min(1, (canvas.width - 18) / measured)
  ctx.fillStyle = color
  ctx.shadowColor = color
  ctx.shadowBlur = 8
  ctx.fillText(text, canvas.width / 2, canvas.height / 2 + 2)
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.minFilter = THREE.LinearFilter
  const material = new THREE.SpriteMaterial({ map: texture, transparent: true, depthWrite: false, depthTest: false })
  const sprite = new THREE.Sprite(material)
  const width = Math.min(maxWidth, Math.max(height, (measured / size) * height * scale))
  sprite.scale.set(width, height, 1)
  sprite.renderOrder = 3
  return sprite
}

function attachBounce(node, { y = 0, vy = 0, gravity = -12, restitution = 0.35 } = {}) {
  if (!node) return
  node.userData.bounce = createBounce({ y, vy, floor: 0, gravity, restitution })
  activeBouncers.add(node)
}

function spawnShockwave(x, z, strength = 1, color = null) {
  if (!shockwavePool.length) return
  const mesh = shockwavePool.find((item) => !item.visible)
  if (!mesh) return
  mesh.visible = true
  mesh.position.set(x, 0.045, z)
  mesh.scale.setScalar(0.55)
  mesh.material.color.set(color || css('--a3-cyan'))
  mesh.material.opacity = 0.5
  const wave = createShockwave({ duration: 0.72, maxScale: Math.max(0.8, 2.25 * strength), alpha: 0.5 })
  shockwaves.push({ mesh, wave })
}

function tweenPosition(group, to, ms = 620, done = null) {
  const from = group.position.clone()
  if (Math.hypot(from.x - to.x, from.z - to.z) < 0.001) {
    done?.()
    return
  }
  for (let i = tweens.length - 1; i >= 0; i -= 1) {
    if (tweens[i].group === group && tweens[i].kind === 'pos') tweens.splice(i, 1)
  }
  // 弹簧而不是固定缓动：落子就位时会带一点自然的过冲再回弹。
  tweens.push({
    group,
    kind: 'pos',
    spring: createSpring({ value: 0, target: 1, stiffness: 170, damping: 15 }),
    from,
    to,
    done,
  })
}

function tweenScale(group, to, ms = 440, done = null) {
  const from = group.scale.x || 1
  if (Math.abs(from - to) < 0.001) {
    done?.()
    return
  }
  for (let i = tweens.length - 1; i >= 0; i -= 1) {
    if (tweens[i].group === group && tweens[i].kind === 'scale') tweens.splice(i, 1)
  }
  tweens.push({
    group,
    kind: 'scale',
    spring: createSpring({ value: 0, target: 1, stiffness: 230, damping: 14 }),
    from,
    to,
    done,
  })
}

function stepArenaPhysics(dt) {
  for (let i = tweens.length - 1; i >= 0; i -= 1) {
    const item = tweens[i]
    const p = stepSpring(item.spring, 1, dt)
    if (item.kind === 'pos') {
      item.group.position.x = item.from.x + (item.to.x - item.from.x) * p
      item.group.position.z = item.from.z + (item.to.z - item.from.z) * p
    } else {
      item.group.scale.setScalar(Math.max(0.001, item.from + (item.to - item.from) * p))
    }
    if (springSettled(item.spring, 0.004, 0.03)) {
      if (item.kind === 'pos') {
        item.group.position.x = item.to.x
        item.group.position.z = item.to.z
      } else {
        item.group.scale.setScalar(item.to)
      }
      tweens.splice(i, 1)
      item.done?.()
    }
  }
  for (const node of [...activeBouncers]) {
    const body = node.userData?.bounce
    if (!body || !node.parent) {
      activeBouncers.delete(node)
      continue
    }
    const result = stepBounce(body, dt)
    node.position.y = body.y
    if (result.impact) {
      spawnShockwave(node.position.x, node.position.z, 0.9, css('--a3-cyan'))
      markShadowsDirty()
    }
    if (result.resting) {
      node.position.y = 0
      activeBouncers.delete(node)
      delete node.userData.bounce
    }
  }
  for (let i = shockwaves.length - 1; i >= 0; i -= 1) {
    const item = shockwaves[i]
    const result = stepShockwave(item.wave, dt)
    item.mesh.scale.setScalar(result.scale)
    item.mesh.material.opacity = result.opacity
    if (result.done) {
      item.mesh.visible = false
      shockwaves.splice(i, 1)
    }
  }
  stepCameraTween(dt)
}

function loop() {
  const now = performance.now()
  const rawDt = lastFrameAt ? Math.max(0.001, Math.min(0.25, (now - lastFrameAt) / 1000)) : 0.016
  lastFrameAt = now
  // 软件渲染/低帧率时用子步推进物理，落子回弹和镜头弹簧不会因为掉帧变成慢动作。
  const steps = Math.max(1, Math.ceil(rawDt / 0.033))
  const stepDt = rawDt / steps
  for (let i = 0; i < steps; i += 1) stepArenaPhysics(stepDt)
  arenaShell?.update(now)
  if (backdropState.active && scene?.backgroundRotation) {
    scene.backgroundRotation.y = (now * 0.000004) % (Math.PI * 2)
  }
  const seconds = now * 0.001
  if (impactPulse > 0.003) impactPulse *= Math.exp(-rawDt * 8.5)
  else impactPulse = 0
  stepStageSequences(rawDt)
  applyStageState()
  if (rigidEffects) rigidEffects.update(rawDt)
  if (gradePass) gradePass.uniforms.uTime.value = seconds
  for (const item of specialSpinners) {
    item.node.rotation.y = item.baseRot + seconds * (item.speed || 0)
    if (item.bob) item.node.position.y = item.baseY + Math.sin(seconds * (item.bobSpeed || 1) + (item.phase || 0)) * item.bob
  }
  controls?.update()
  if ((tweens.length || activeBouncers.size || shockwaves.length) && qualityProfile.shadows) renderer.shadowMap.needsUpdate = true
  if (qualityMode === 'auto') adaptResolution(rawDt)
  if (renderer) {
    // EffectComposer 会多次调用 renderer.render（各后期 Pass），默认 autoReset 会让
    // renderer.info 只剩最后一个全屏四边形。这里手动归零，debug.stats 才能反映整帧负载。
    renderer.info.reset()
    if (composer && qualityProfile.composer !== false && qualityLevel !== 'low') composer.render()
    else renderer.render(scene, camera)
  }
}

function orbitPosition(yaw, horizontal, height, targetY) {
  return [Math.sin(yaw) * horizontal, targetY + height, Math.cos(yaw) * horizontal]
}

/** 二十问是全息墙，不能绕到背面或正上方把它看成一条线：限制方位/俯仰。 */
function applyCameraConstraints(kind) {
  if (!controls) return
  const quiz = kind === 'quiz'
  controls.minAzimuthAngle = quiz ? CAMERA_YAW - 0.92 : -Infinity
  controls.maxAzimuthAngle = quiz ? CAMERA_YAW + 0.92 : Infinity
  controls.minPolarAngle = quiz ? 0.65 : 0
  // 桌台场景别让人拖到贴着桌面平视：那样棋盘会压成一条线，卡牌与姓名也会互相遮挡。
  // 1.16 rad ≈ 距垂直方向 66°，即最低仍保留约 24° 俯角（各桌台预设都低于 1.11）。
  controls.maxPolarAngle = quiz ? 1.54 : 1.16
  controls.update()
}

/** 专用桌台用相对广播机位的镜头，避免从正侧面看扁卡桌/石盘/问答墙。 */
function presetPose(name) {
  const cell = lastSpecialKind ? 0 : cellSize(boardSize, boardSize)
  const gridR = Math.max(4.8, boardSize * cell * 0.5 + 1.15)
  // 专属桌台按旧尺寸表建模（如 Coup 外台 5.25），沿用其原来的取景半径，避免新机位把桌台裁出画面。
  const r = lastSpecialKind ? Math.max(5, boardSize * 0.8) : gridR
  const focus = sceneFocusY
  if (name === 'broadcast') {
    return { pos: [r * 1.26 - 0.8, r * 1.7, r * 2.55], target: [-0.8, focus + 0.22, 0] }
  }
  if (name === 'close' && focusedSeatIndex !== null) {
    const anchor = seatAnchors.get(playerSeatMap[focusedSeatIndex] ?? focusedSeatIndex)
    if (!anchor) return null
    // 反打机位：从对局桌内侧斜向看台，正对身份石碑与心智球，桌面和看台退成纵深。
    const radius = Math.hypot(anchor.x, anchor.z) || 5.95
    const seatAngle = Math.atan2(anchor.z, anchor.x)
    const camAngle = seatAngle + 0.36
    const camRadius = Math.max(0.5, radius * 0.14)
    return {
      pos: [Math.cos(camAngle) * camRadius, 3.15, Math.sin(camAngle) * camRadius],
      target: [Math.cos(seatAngle) * radius * 0.95, 1.7, Math.sin(seatAngle) * radius * 0.95],
    }
  }
  if (name === 'top') {
    if (lastSpecialKind === 'quiz') {
      return { pos: orbitPosition(CAMERA_YAW, r * 1.7, r * 2.4, focus), target: [0, focus, 0] }
    }
    if (lastSpecialKind) {
      // 环穹擂台顶视：机位抬到转播环上方足够高，让黄铜环在画面四周成圈而不遮挡桌心。
      const lower = lastSpecialKind === 'gops' || lastSpecialKind === 'kuhn'
      const pull = lastSpecialKind === 'codenames' ? 1.12 : 1
      return {
        pos: orbitPosition(CAMERA_YAW, r * (lower ? 0.95 : 0.78) * pull, r * (lower ? 3.55 : 3.75) * pull, focus),
        target: [0, focus, 0],
      }
    }
    return { pos: [0, r * 3.6, r * 0.95], target: [0, focus, 0] }
  }
  if (name === 'side') {
    if (lastSpecialKind === 'quiz') {
      return { pos: orbitPosition(Math.PI / 2, r * 2.4, r * 0.08, focus), target: [0, focus, 0] }
    }
    if (lastSpecialKind === 'nim') {
      // 三只石盘沿 X 排开，从 +X 看会叠成一根柱子；换到另一侧斜前方。
      return { pos: orbitPosition(-0.34, r * 2.45, r * 1.25, focus), target: [0, focus, 0] }
    }
    if (lastSpecialKind === 'gops' || lastSpecialKind === 'kuhn') {
      // 这两个桌台的选手分坐 ±X 两侧，从 +X 看会把人和标签叠在一起；改从左前方斜看。
      return { pos: orbitPosition(-0.58, r * 2.7, r * 1.45, focus), target: [0, focus, 0] }
    }
    if (lastSpecialKind === 'webcoding') {
      // 双屏工作台比圆桌小：拉近并略抬机位，让模型名与 38/40 分数读得出来。
      return { pos: orbitPosition(CAMERA_YAW + 0.7, r * 2.05, r * 1.28, focus + 0.62), target: [0, focus + 0.48, 0] }
    }
    if (lastSpecialKind === 'poker') {
      // 牌桌筹码与公共牌集中在中央，沿用广播方向但比通用专属桌台近一档。
      return { pos: orbitPosition(CAMERA_YAW + 0.86, r * 2.28, r * 1.38, focus + 0.18), target: [0, focus + 0.1, 0] }
    }
    if (lastSpecialKind) {
      return { pos: orbitPosition(CAMERA_YAW + 0.95, r * 2.8, r * 1.6, focus), target: [0, focus, 0] }
    }
    // 棋盘类：左前方高一点的侧视，避免贴地视角把后排棋子和名字挤成一团。
    return { pos: orbitPosition(-0.55, r * 2.55, r * 1.28, focus), target: [0, focus, 0] }
  }
  return null
}

function setCameraPreset(name, instant = false) {
  if (!camera || !controls) return
  controls.autoRotate = false
  cameraTweenToken += 1
  cameraTween = null
  el('a3Auto')?.setAttribute('aria-pressed', 'false')
  for (const button of document.querySelectorAll('.a3-cam[data-camera]')) {
    button.classList.toggle('on', button.dataset.camera === name)
  }
  currentCameraPreset = name
  if (name === 'free') return
  const pose = presetPose(name) || presetPose('broadcast')
  const target = new THREE.Vector3(...pose.target)
  const to = new THREE.Vector3(...pose.pos)
  // 竖屏时棋盘类需要整体后撤；专属桌台本身就是按屏幕宽度设计的，后撤太多
  // 会把海图/桌台缩成一小块（390×844 上只剩三分之一宽），因此只轻微补偿。
  const fit = name === 'close' ? 1 : Math.min(2.2, cameraFitScale)
  if (fit !== 1) to.sub(target).multiplyScalar(fit).add(target)
  if (instant) {
    camera.position.copy(to)
    controls.target.copy(target)
    controls.update()
    return
  }
  tweenCamera(to, target)
}

function tweenCamera(to, target) {
  cameraTween = {
    token: ++cameraTweenToken,
    from: camera.position.clone(),
    to: to.clone(),
    fromTarget: controls.target.clone(),
    toTarget: target.clone(),
    posSpring: createSpring({ value: 0, target: 1, stiffness: 120, damping: 21 }),
    targetSpring: createSpring({ value: 0, target: 1, stiffness: 120, damping: 21 }),
  }
}

function stepCameraTween(dt = 0.016) {
  if (!cameraTween || cameraTween.token !== cameraTweenToken) {
    cameraTween = null
    return
  }
  const p = stepSpring(cameraTween.posSpring, 1, dt)
  const t = stepSpring(cameraTween.targetSpring, 1, dt)
  camera.position.lerpVectors(cameraTween.from, cameraTween.to, p)
  controls.target.lerpVectors(cameraTween.fromTarget, cameraTween.toTarget, t)
  if (
    springSettled(cameraTween.posSpring, 0.0005, 0.01)
    && springSettled(cameraTween.targetSpring, 0.0005, 0.01)
  ) {
    camera.position.copy(cameraTween.to)
    controls.target.copy(cameraTween.toTarget)
    cameraTween = null
  }
}

function renderPlayerList() {
  const box = el('a3Players')
  if (!box) return
  const players = Array.isArray(view.players) ? view.players : []
  const rows = players.map((player, index) => {
    const button = document.createElement('button')
    button.type = 'button'
    button.className = 'a3-player'
    button.dataset.seat = String(index)
    if (view.activePlayer === player && view.status === 'live') button.classList.add('active')
    if (focusedSeatIndex === index) button.classList.add('focused')
    const dot = document.createElement('i')
    dot.style.background = TEAM_COLORS[index % TEAM_COLORS.length]
    const name = document.createElement('b')
    name.textContent = String(player)
    const meta = document.createElement('span')
    const isActive = view.activePlayer === player && view.status === 'live'
    const isWinner = view.status === 'ended' && view.winner === player
    meta.textContent = isActive ? t('watch.playerThinking') : isWinner ? t('arena3d.winner') : ''
    button.append(dot, name, meta)
    return button
  })
  box.replaceChildren(...rows)
}

function focusSeat(index) {
  const next = Number.isFinite(index) ? index : null
  const anchorKey = next === null ? null : (playerSeatMap[next] ?? next)
  focusedSeatIndex = anchorKey !== null && seatAnchors.has(anchorKey) ? next : null
  renderPlayerList()
  if (focusedSeatIndex !== null) setCameraPreset('close')
  else setCameraPreset('broadcast')
}

function toggleZen(force) {
  const on = typeof force === 'boolean' ? force : !document.body.classList.contains('a3-zen')
  document.body.classList.toggle('a3-zen', on)
  const button = el('a3HudToggle')
  if (button) {
    button.setAttribute('aria-pressed', String(on))
    button.textContent = t(on ? 'arena3d.exitZen' : 'arena3d.zen')
  }
}

function togglePanel(force) {
  const on = typeof force === 'boolean' ? force : !document.body.classList.contains('a3-panel-open')
  document.body.classList.toggle('a3-panel-open', on)
  el('a3InfoToggle')?.setAttribute('aria-pressed', String(on))
}

function setupArenaExtras() {
  el('a3HudToggle')?.addEventListener('click', () => toggleZen())
  // 直接点击 3D 擂台上的选手舱即可拉近反打；拖动镜头超过阈值时按环绕手势处理。
  let downX = 0
  let downY = 0
  let downAt = 0
  renderer?.domElement.addEventListener('pointerdown', (event) => {
    if (event.button !== 0) return
    downX = event.clientX
    downY = event.clientY
    downAt = performance.now()
  })
  renderer?.domElement.addEventListener('pointerup', (event) => {
    if (event.button !== 0 || !camera) return
    if (performance.now() - downAt > 420) return
    if (Math.hypot(event.clientX - downX, event.clientY - downY) > 9) return
    const rect = renderer.domElement.getBoundingClientRect()
    let best = null
    let bestDist = Infinity
    for (const [index, anchor] of seatAnchors.entries()) {
      const point = new THREE.Vector3(anchor.x, anchor.y - 1.0, anchor.z).project(camera)
      if (point.z < -1 || point.z > 1) continue
      const sx = (point.x * 0.5 + 0.5) * rect.width + rect.left
      const sy = (-point.y * 0.5 + 0.5) * rect.height + rect.top
      const dist = Math.hypot(event.clientX - sx, event.clientY - sy)
      const limit = Math.min(rect.width, rect.height) * 0.16
      if (dist <= limit && dist < bestDist) {
        best = index
        bestDist = dist
      }
    }
    if (best === null) return
    const playerIndex = seatPlayerMap[best] ?? best
    focusSeat(focusedSeatIndex === playerIndex ? null : playerIndex)
  })
  el('a3InfoToggle')?.addEventListener('click', () => togglePanel())
  el('a3Players')?.addEventListener('click', (event) => {
    const row = event.target.closest?.('.a3-player')
    if (!row) return
    const index = Number(row.dataset.seat)
    focusSeat(focusedSeatIndex === index ? null : index)
  })
  document.querySelectorAll('.a3-cam[data-camera]').forEach((button, index) => {
    button.title = `${button.textContent} (${index + 1})`
  })
  if (el('a3Auto')) el('a3Auto').title = `${el('a3Auto').textContent} (5)`
  document.addEventListener('keydown', (event) => {
    const target = event.target
    if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.tagName === 'SELECT' || target.isContentEditable)) return
    if (event.metaKey || event.ctrlKey || event.altKey) return
    const key = event.key.toLowerCase()
    if (key === '1') setCameraPreset('broadcast')
    else if (key === '2') setCameraPreset('top')
    else if (key === '3') setCameraPreset('side')
    else if (key === '4') setCameraPreset('free')
    else if (key === '5') el('a3Auto')?.click()
    else if (key === 'h') toggleZen()
    else if (key === 'p') togglePanel()
    else if (key === 'f') {
      try {
        if (document.fullscreenElement) document.exitFullscreen()
        else document.documentElement.requestFullscreen?.()
      } catch { /* fullscreen may be blocked; no-op */ }
    } else if (key === 'escape') {
      if (document.body.classList.contains('a3-zen')) toggleZen(false)
      if (document.body.classList.contains('a3-panel-open')) togglePanel(false)
      if (focusedSeatIndex !== null) focusSeat(null)
    } else return
    event.preventDefault()
  })
}

function attachCameraButtons() {
  for (const button of document.querySelectorAll('.a3-cam[data-camera]')) {
    button.addEventListener('click', () => setCameraPreset(button.dataset.camera))
  }
  el('a3Auto').addEventListener('click', () => {
    cameraTweenToken += 1
    cameraTween = null
    controls.autoRotate = !controls.autoRotate
    el('a3Auto').setAttribute('aria-pressed', String(controls.autoRotate))
    if (controls.autoRotate) controls.autoRotateSpeed = AUTO_ORBIT_SPEED
  })
}

function clearGroup(group) {
  if (!group) return
  for (const child of [...group.children]) {
    group.remove(child)
    disposeObject(child)
  }
}

function disposeObject(object) {
  object.traverse?.((child) => {
    child.geometry?.dispose?.()
    const materials = Array.isArray(child.material) ? child.material : [child.material]
    for (const material of materials) {
      // 文字精灵的 CanvasTexture 可能来自共享缓存：只清材质，不销毁复用纹理。
      if (material?.map && !material.map.userData?.shared) material.map.dispose?.()
      material?.dispose?.()
    }
  })
}

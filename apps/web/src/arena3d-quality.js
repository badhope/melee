// 3D 赛场画质档位与性能策略：纯函数、无 DOM 依赖，Node 里可直接测试。
// 五档从低到高：low（最低保障）→ medium → high → ultra（拉满 GPU 能力）；
// auto 依据设备内存 / 核心数 / 触屏 / Save-Data / WebGL2 与 GPU 型号分级；
// 运行时在 auto 模式下用动态分辨率缓慢降级/回升，避免掉帧。
//
// 渲染目标：
//   low    — 1x 像素比、无阴影、程序化贴图、无 Bloom/MSAA/天际线，直出渲染
//   medium — 1~1.5x、1024 阴影、基础 PBR + Bloom、无 MSAA
//   high   — 2~3x 超采样、2048 软阴影、全套 PBR/法线、Bloom、2x MSAA、8x 各向异性
//   ultra  — 2.5~4x、4096 软阴影、全套 PBR、强化 Bloom、4x MSAA、16x 各向异性、420 星尘
//
// auto 下动态分辨率落在 [minPixelRatio, pixelRatio] 之间，帧耗时偏高就缓慢降像素比，
// 有余量再缓慢升回；手动选择档位时保持该档固定，不会偷偷降级。

export const QUALITY_MODES = ['auto', 'low', 'medium', 'high', 'ultra']
export const QUALITY_LEVELS = ['low', 'medium', 'high', 'ultra']

export function normalizeQualityMode(value) {
  const mode = String(value || '').toLowerCase()
  return QUALITY_MODES.includes(mode) ? mode : 'auto'
}

/** 把 WebGL unmasked renderer / vendor 字符串归类为 GPU 类型。 */
export function classifyGpu(renderer = '', vendor = '') {
  const text = `${renderer} ${vendor}`.toLowerCase()
  if (!text.trim()) return 'unknown'
  if (/swiftshader|llvmpipe|softpipe|software|basic render|subzero/.test(text)) return 'software'
  if (/nvidia|geforce|rtx|gtx|quadro|titan|amd radeon|radeon rx|radeon pro|firepro/.test(text)) return 'discrete'
  if (/apple m\d|apple gpu|apple silicon|metal.*apple/.test(text)) return 'apple'
  if (/intel|uhd graphics|iris|hd graphics|mali|adreno|powervr|videocore/.test(text)) return 'integrated'
  return 'unknown'
}

/**
 * 按设备能力自动选档：
 * - WebGL2 不可用 / Save-Data / 内存≤2 / 核心≤2 / 低纹理上限 / 软件渲染 → low
 * - 触屏 / 内存≤4 / 核心≤4 / 集成显卡 → medium
 * - 独显或 Apple Silicon + 8 核 8G + 8K 纹理 → ultra
 * - 其余桌面 → high
 */
export function detectAutoQuality(env = {}) {
  const {
    coarse = false,
    saveData = false,
    memory = 8,
    cores = 8,
    webgl2 = true,
    maxTextureSize = 8192,
    webgpu = false,
  } = env
  const gpuClass = env.gpuClass || classifyGpu(env.gpuRenderer, env.gpuVendor)
  if (
    !webgl2 || saveData || Number(memory) <= 2 || Number(cores) <= 2
    || Number(maxTextureSize) < 4096 || gpuClass === 'software'
  ) return 'low'
  if (coarse || Number(memory) <= 4 || Number(cores) <= 4 || gpuClass === 'integrated') return 'medium'
  if ((gpuClass === 'discrete' || gpuClass === 'apple') && Number(memory) >= 8 && Number(cores) >= 8) return 'ultra'
  if (webgpu && gpuClass !== 'integrated' && Number(memory) >= 8 && Number(cores) >= 8) return 'ultra'
  return 'high'
}

export function resolveQuality(mode, env = {}) {
  const normalized = normalizeQualityMode(mode)
  return normalized === 'auto' ? detectAutoQuality(env) : normalized
}

/** 档位 → 具体渲染参数。dpr 是 devicePixelRatio，可带小数。 */
export function qualitySettings(level, dpr = 1, env = {}) {
  const ratio = Math.min(4, Math.max(1, Number(dpr) || 1))
  const maxAniso = Math.max(1, Math.min(16, Number(env.maxAnisotropy) || 16))
  const base = {
    level,
    exposure: 1.04,
    bloom: false,
    bloomStrength: 0,
    bloomRadius: 0,
    bloomThreshold: 1.2,
    msaa: 0,
    skyline: true,
    anisotropy: 1,
    composer: true,
    smaa: false,
    dust: 170,
    vignette: 0,
    grain: 0,
    chroma: 0,
    adaptive: false,
  }
  if (level === 'low') {
    return {
      ...base,
      level: 'low',
      pixelRatio: Math.min(ratio, 1),
      minPixelRatio: 0.65,
      shadows: false,
      shadowMapSize: 512,
      shadowFilter: 'basic',
      stars: 80,
      textureScale: 1,
      dust: 80,
      skyline: false,
      anisotropy: 1,
      composer: false,
      exposure: 0.98,
    }
  }
  if (level === 'medium') {
    return {
      ...base,
      level: 'medium',
      pixelRatio: Math.min(1.5, Math.max(1, ratio)),
      minPixelRatio: 0.75,
      shadows: true,
      shadowMapSize: 1024,
      shadowFilter: 'pcf',
      stars: 160,
      textureScale: 1,
      bloom: true,
      bloomStrength: 0.18,
      bloomRadius: 0.3,
      bloomThreshold: 1.12,
      msaa: 0,
      smaa: true,
      anisotropy: Math.min(4, maxAniso),
      dust: 170,
      vignette: 0.2,
    }
  }
  if (level === 'ultra') {
    return {
      ...base,
      level: 'ultra',
      pixelRatio: Math.min(4, Math.max(2.5, ratio * 1.5)),
      minPixelRatio: 1.25,
      shadows: true,
      shadowMapSize: 4096,
      shadowFilter: 'soft',
      stars: 420,
      textureScale: 2,
      bloom: true,
      bloomStrength: 0.3,
      bloomRadius: 0.48,
      bloomThreshold: 1.0,
      msaa: 4,
      anisotropy: Math.min(16, maxAniso),
      dust: 420,
      exposure: 1.08,
      vignette: 0.42,
      grain: 0.028,
      chroma: 0.0022,
    }
  }
  return {
    ...base,
    level: 'high',
    pixelRatio: Math.min(3, Math.max(2, ratio * 1.25)),
    minPixelRatio: 1.0,
    shadows: true,
    shadowMapSize: 2048,
    shadowFilter: 'soft',
    stars: 260,
    textureScale: 2,
    bloom: true,
    bloomStrength: 0.24,
    bloomRadius: 0.4,
    bloomThreshold: 1.05,
    msaa: 2,
    anisotropy: Math.min(8, maxAniso),
    dust: 260,
    vignette: 0.32,
    grain: 0.016,
  }
}

export function qualityEnvFromBrowser(navigatorLike, matchMediaLike, webgl2, gl = {}) {
  const nav = navigatorLike || {}
  const connection = nav.connection || nav.mozConnection || nav.webkitConnection || {}
  const coarse = Boolean(matchMediaLike && matchMediaLike('(pointer: coarse)')?.matches)
  const gpuRenderer = String(gl.renderer || '')
  const gpuVendor = String(gl.vendor || '')
  return {
    coarse,
    saveData: Boolean(connection.saveData),
    memory: Number(nav.deviceMemory || 8),
    cores: Number(nav.hardwareConcurrency || 8),
    webgl2: Boolean(webgl2),
    gpuRenderer,
    gpuVendor,
    gpuClass: classifyGpu(gpuRenderer, gpuVendor),
    maxTextureSize: Number(gl.maxTextureSize || 4096),
    maxAnisotropy: Number(gl.maxAnisotropy || 1),
    maxSamples: Number(gl.maxSamples || 0),
    webgpu: Boolean(nav.gpu),
  }
}

/** 帧耗时指数滑动平均（毫秒）。 */
export function smoothFrameMs(previous, sample, alpha = 0.08) {
  const prev = Number(previous) > 0 ? Number(previous) : 16.7
  const raw = Number(sample)
  if (!Number.isFinite(raw) || raw <= 0) return prev
  const clamped = Math.min(200, Math.max(1, raw))
  const k = Math.min(1, Math.max(0.01, Number(alpha) || 0.08))
  return prev + (clamped - prev) * k
}

/**
 * 动态分辨率步进：帧耗时 >18ms 缓慢降像素比，>21ms 降得更快；
 * <14.5ms 开始回升，<12ms 回升更快；带上下限与两位小数。
 */
export function dynamicResolutionStep(current, frameMs, { min = 0.75, max = 2 } = {}) {
  const value = Number(current) || Number(max) || 1
  const ms = Number(frameMs)
  const lo = Math.max(0.4, Math.min(Number(min) || 0.75, Number(max) || 2))
  const hi = Math.max(lo, Number(max) || 2)
  if (!Number.isFinite(ms) || ms <= 0) return Math.max(lo, Math.min(hi, value))
  let next = value
  if (ms > 21) next = value - Math.max(0.06, value * 0.1)
  else if (ms > 18) next = value - 0.05
  else if (ms < 12) next = value + 0.06
  else if (ms < 14.5) next = value + 0.03
  next = Math.max(lo, Math.min(hi, next))
  return Math.round(next * 100) / 100
}

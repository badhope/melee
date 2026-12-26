// 3D 赛场画质档位：纯函数、无 DOM 依赖，Node 里可直接测。
// 高画质优先“分辨率”：在 1x 屏上做 2x 超采样，在 Retina 上叠到 2.5x（封顶 3x）；
// 低画质换性能：把像素比压到 1.25 以内、关阴影并减少背景星点。

export const QUALITY_MODES = ['auto', 'low', 'medium', 'high']

export function normalizeQualityMode(value) {
  const mode = String(value || '').toLowerCase()
  return QUALITY_MODES.includes(mode) ? mode : 'auto'
}

/** 按设备能力自动选档：低内存/省流量/无 WebGL2 走 low，触屏或一般设备走 medium，桌面走向 high。 */
export function detectAutoQuality(env = {}) {
  const {
    coarse = false,
    saveData = false,
    memory = 8,
    cores = 8,
    webgl2 = true,
  } = env
  if (!webgl2 || saveData || Number(memory) <= 2 || Number(cores) <= 2) return 'low'
  if (coarse || Number(cores) <= 3) return 'medium'
  return 'high'
}

export function resolveQuality(mode, env = {}) {
  const normalized = normalizeQualityMode(mode)
  return normalized === 'auto' ? detectAutoQuality(env) : normalized
}

/** 档位 → 具体渲染参数。dpr 是 devicePixelRatio，可带小数。 */
export function qualitySettings(level, dpr = 1) {
  const ratio = Math.min(4, Math.max(1, Number(dpr) || 1))
  if (level === 'low') {
    return {
      level: 'low',
      pixelRatio: Math.min(ratio, 1.25),
      shadows: false,
      shadowMapSize: 512,
      shadowFilter: 'basic',
      stars: 80,
      textureScale: 1,
    }
  }
  if (level === 'medium') {
    return {
      level: 'medium',
      pixelRatio: Math.min(2, Math.max(1, ratio)),
      shadows: true,
      shadowMapSize: 1024,
      shadowFilter: 'pcf',
      stars: 160,
      textureScale: 1,
    }
  }
  return {
    level: 'high',
    pixelRatio: Math.min(3, Math.max(2, ratio * 1.25)),
    shadows: true,
    shadowMapSize: 2048,
    shadowFilter: 'soft',
    stars: 260,
    textureScale: 2,
  }
}

export function qualityEnvFromBrowser(navigatorLike, matchMediaLike, webgl2) {
  const nav = navigatorLike || {}
  const connection = nav.connection || nav.mozConnection || nav.webkitConnection || {}
  const coarse = Boolean(matchMediaLike && matchMediaLike('(pointer: coarse)')?.matches)
  return {
    coarse,
    saveData: Boolean(connection.saveData),
    memory: Number(nav.deviceMemory || 8),
    cores: Number(nav.hardwareConcurrency || 8),
    webgl2: Boolean(webgl2),
  }
}

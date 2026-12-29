// 舞台导演序列：借鉴 Theatre.js 的「关键帧轨道 + 缓动 + cue」思路，
// 用零依赖纯函数描述镜头 FOV、曝光、主光强度与 VFX 强度的舞台序列。
// arena3d.js 只负责把采样结果落到 Three.js 对象；纯函数可在 Node 直接测试。

export const EASINGS = Object.freeze({
  linear: (u) => u,
  easeInQuad: (u) => u * u,
  easeOutCubic: (u) => 1 - (1 - u) ** 3,
  easeInOutCubic: (u) => (u < 0.5 ? 4 * u * u * u : 1 - (-2 * u + 2) ** 3 / 2),
  easeOutBack: (u) => {
    const c1 = 1.70158
    const c3 = c1 + 1
    return 1 + c3 * (u - 1) ** 3 + c1 * (u - 1) ** 2
  },
})

export function applyEasing(name, u) {
  const fn = EASINGS[name] || EASINGS.linear
  const clamped = Math.min(1, Math.max(0, Number(u) || 0))
  return fn(clamped)
}

function lerpValue(a, b, u) {
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.map((value, index) => Number(value) + (Number(b[index]) - Number(value)) * u)
  }
  return Number(a) + (Number(b) - Number(a)) * u
}

/** 单条轨道采样：keyframes 为按时间升序的 [{ t, value, ease? }]。 */
export function sampleTrack(keyframes, t) {
  if (!Array.isArray(keyframes) || !keyframes.length) return 0
  const time = Number(t) || 0
  if (time <= keyframes[0].t) return keyframes[0].value
  const last = keyframes[keyframes.length - 1]
  if (time >= last.t) return last.value
  for (let i = 1; i < keyframes.length; i += 1) {
    const next = keyframes[i]
    if (time > next.t) continue
    const prev = keyframes[i - 1]
    const span = next.t - prev.t
    const u = span <= 0 ? 1 : (time - prev.t) / span
    const eased = applyEasing(next.ease || 'linear', u)
    return lerpValue(prev.value, next.value, eased)
  }
  return last.value
}

/** 采样整条序列在 t 秒时的全部轨道值。 */
export function sampleSequence(sequence, t) {
  const values = {}
  const tracks = sequence?.tracks || {}
  for (const [name, keyframes] of Object.entries(tracks)) {
    values[name] = sampleTrack(keyframes, t)
  }
  return values
}

/** 取 (from, to] 之间跨过的 cue（序列启动时用 from=-1 以包含 t=0 的 cue）。 */
export function sequenceCues(sequence, from, to) {
  const cues = Array.isArray(sequence?.cues) ? sequence.cues : []
  const start = Number(from)
  const end = Number(to)
  if (!Number.isFinite(end)) return []
  return cues.filter((cue) => cue && cue.at > start && cue.at <= end)
}

export function sampleTracksSum(entries) {
  const totals = {}
  for (const entry of entries || []) {
    if (!entry || !entry.values) continue
    for (const [name, value] of Object.entries(entry.values)) {
      if (Array.isArray(value)) {
        if (!Array.isArray(totals[name])) totals[name] = value.map(() => 0)
        value.forEach((component, index) => { totals[name][index] += Number(component) || 0 })
      } else {
        totals[name] = (Number(totals[name]) || 0) + (Number(value) || 0)
      }
    }
  }
  return totals
}

// 预设序列：所有轨道在结束时回到 0，因此可以任意叠加、被打断而不污染基准状态。
export const STAGE_SEQUENCES = Object.freeze({
  intro: Object.freeze({
    id: 'intro',
    duration: 1.6,
    tracks: {
      fovOffset: [{ t: 0, value: 4.5 }, { t: 1.6, value: 0, ease: 'easeOutCubic' }],
      exposure: [{ t: 0, value: -0.22 }, { t: 1.6, value: 0, ease: 'easeOutCubic' }],
      light: [{ t: 0, value: -0.45 }, { t: 1.6, value: 0, ease: 'easeOutCubic' }],
      vfx: [{ t: 0, value: -0.55 }, { t: 1.6, value: 0, ease: 'easeOutCubic' }],
    },
    cues: [],
  }),
  winner: Object.freeze({
    id: 'winner',
    duration: 3.2,
    tracks: {
      exposure: [{ t: 0, value: 0 }, { t: 0.45, value: 0.16, ease: 'easeOutCubic' }, { t: 3.2, value: 0, ease: 'easeInOutCubic' }],
      light: [{ t: 0, value: 0 }, { t: 0.4, value: 0.55, ease: 'easeOutCubic' }, { t: 3.2, value: 0, ease: 'easeInOutCubic' }],
      vfx: [{ t: 0, value: 0 }, { t: 0.4, value: 0.65, ease: 'easeOutCubic' }, { t: 3.2, value: 0, ease: 'easeInOutCubic' }],
      fovOffset: [{ t: 0, value: 0 }, { t: 0.9, value: -1.8, ease: 'easeOutCubic' }, { t: 3.2, value: 0, ease: 'easeInOutCubic' }],
    },
    cues: [
      {
        at: 0.06,
        type: 'burst',
        payload: { x: 0, z: 0, colorToken: '--a3-gold', count: 7, scale: 1.08, spread: 1.6, up: 3.6, ttl: 2.8 },
      },
    ],
  }),
  capture: Object.freeze({
    id: 'capture',
    duration: 0.9,
    tracks: {
      light: [{ t: 0, value: 0.28 }, { t: 0.9, value: 0, ease: 'easeOutCubic' }],
      vfx: [{ t: 0, value: 0.22 }, { t: 0.9, value: 0, ease: 'easeOutCubic' }],
    },
    cues: [],
  }),
})

export function getStageSequence(id) {
  return STAGE_SEQUENCES[id] || null
}
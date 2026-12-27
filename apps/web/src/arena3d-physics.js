// 轻量 3D 赛场的物理动画内核：弹簧跟随、落桌回弹与冲击波纹。
// 纯函数、不依赖 Three.js / DOM，可在 Node 里直接单测；画面层只负责把
// 数值写回 position / scale / material.opacity。
export function createSpring({ value = 0, target = value, stiffness = 160, damping = 16 } = {}) {
  return { value, target, velocity: 0, stiffness, damping }
}

/** Semi-implicit Euler spring step; dt is clamped so hidden-tab resumes do not explode. */
export function stepSpring(spring, target, dt) {
  if (!spring) return 0
  const h = Math.max(0.001, Math.min(0.033, Number(dt) || 0.016))
  if (target !== undefined) spring.target = target
  const force = -spring.stiffness * (spring.value - spring.target) - spring.damping * spring.velocity
  spring.velocity += force * h
  spring.value += spring.velocity * h
  return spring.value
}

export function springSettled(spring, valueEps = 0.002, velocityEps = 0.02) {
  if (!spring) return true
  return Math.abs(spring.value - spring.target) <= valueEps && Math.abs(spring.velocity) <= velocityEps
}

export function createBounce({ y = 0, vy = 0, floor = 0, gravity = -11.5, restitution = 0.36 } = {}) {
  return { y, vy, floor, gravity, restitution, resting: false }
}

/** Integrate a falling / bouncing body on a flat floor. Returns impact/resting flags. */
export function stepBounce(body, dt) {
  if (!body) return { impact: false, resting: true }
  if (body.resting) return { impact: false, resting: true }
  const h = Math.max(0.001, Math.min(0.033, Number(dt) || 0.016))
  body.vy += body.gravity * h
  body.y += body.vy * h
  let impact = false
  if (body.y <= body.floor) {
    body.y = body.floor
    if (Math.abs(body.vy) > 0.35) {
      body.vy = -body.vy * body.restitution
      impact = true
    } else {
      body.vy = 0
      body.resting = true
    }
  }
  return { impact, resting: body.resting }
}

export function createShockwave({ duration = 0.75, maxScale = 2.4, alpha = 0.5 } = {}) {
  return { age: 0, duration: Math.max(0.05, duration), maxScale, alpha, active: true }
}

/** Expand-and-fade ring; returns current scale/opacity and flips active=false when finished. */
export function stepShockwave(wave, dt) {
  if (!wave || !wave.active) return { scale: 0, opacity: 0, done: true }
  wave.age += Math.max(0.001, Math.min(0.033, Number(dt) || 0.016))
  const t = Math.min(1, wave.age / wave.duration)
  const eased = 1 - (1 - t) * (1 - t)
  wave.scale = Math.max(0.001, wave.maxScale * (0.35 + 0.65 * eased))
  wave.opacity = Math.max(0, wave.alpha * (1 - t) * (1 - t))
  if (t >= 1) {
    wave.active = false
    return { scale: wave.scale, opacity: 0, done: true }
  }
  return { scale: wave.scale, opacity: wave.opacity, done: false }
}

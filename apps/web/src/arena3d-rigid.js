// 真实刚体物理特效层：cannon-es（MIT）驱动胜利金箔礼花与吃子碎屑。
// 只在 medium 以上按需动态加载；low 档由 arena3d.js 完全不 import 本模块。
import * as THREE from 'three'
import * as CANNON from '../vendor/cannon-es/cannon-es.js'

const CAPACITY = { medium: 32, high: 64, ultra: 96 }

export function createRigidEffects({ css, quality = 'high', reducedMotion = false } = {}) {
  const group = new THREE.Group()
  group.name = 'rigid-fx'
  const capacity = CAPACITY[quality] || 32

  const world = new CANNON.World({ gravity: new CANNON.Vec3(0, -11.5, 0) })
  world.allowSleep = true
  world.broadphase = new CANNON.SAPBroadphase(world)
  world.defaultContactMaterial.restitution = 0.36
  world.defaultContactMaterial.friction = 0.42

  // 桌面/舞台平面：礼花落在桌面高度附近，避免掉出镜头。
  const floorBody = new CANNON.Body({ type: CANNON.Body.STATIC, shape: new CANNON.Plane() })
  floorBody.quaternion.setFromEuler(-Math.PI / 2, 0, 0)
  floorBody.position.set(0, 0.075, 0)
  world.addBody(floorBody)

  const geo = new THREE.BoxGeometry(0.12, 0.016, 0.19)
  const baseColor = css('--a3-white') || css('--a3-gold')
  const glowColor = css('--a3-gold')
  const mat = new THREE.MeshStandardMaterial({
    color: baseColor, metalness: 0.35, roughness: 0.32,
    emissive: glowColor, emissiveIntensity: 0.42, side: THREE.DoubleSide,
  })
  const mesh = new THREE.InstancedMesh(geo, mat, capacity)
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
  mesh.frustumCulled = false
  mesh.castShadow = false
  mesh.receiveShadow = false
  group.add(mesh)

  const dummy = new THREE.Object3D()
  const palette = [
    new THREE.Color(css('--a3-gold')),
    new THREE.Color(css('--a3-cyan')),
    new THREE.Color(css('--a3-white-soft') || css('--a3-white')),
    new THREE.Color(css('--a3-brass-hi') || css('--a3-gold')),
  ]
  const entries = []
  for (let i = 0; i < capacity; i += 1) {
    const body = new CANNON.Body({
      mass: 0.035,
      shape: new CANNON.Box(new CANNON.Vec3(0.06, 0.008, 0.095)),
      linearDamping: 0.28,
      angularDamping: 0.36,
      collisionResponse: false,
    })
    body.position.set(0, -80, 0)
    body.sleep()
    world.addBody(body)
    entries.push({ body, active: false, age: 0, ttl: 0, scale: 1, color: 0 })
    dummy.position.set(0, -80, 0)
    dummy.scale.setScalar(0.0001)
    dummy.updateMatrix()
    mesh.setMatrixAt(i, dummy.matrix)
    mesh.setColorAt(i, palette[0])
  }
  mesh.instanceMatrix.needsUpdate = true
  if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true

  let activeCount = 0
  let disposed = false

  function acquire() {
    for (let i = 0; i < entries.length; i += 1) {
      if (!entries[i].active) return { entry: entries[i], index: i }
    }
    return null
  }

  function deactivate(entry, index) {
    entry.active = false
    entry.body.collisionResponse = false
    entry.body.velocity.set(0, 0, 0)
    entry.body.angularVelocity.set(0, 0, 0)
    entry.body.position.set(0, -80, 0)
    entry.body.sleep()
    dummy.position.set(0, -80, 0)
    dummy.quaternion.identity()
    dummy.scale.setScalar(0.0001)
    dummy.updateMatrix()
    mesh.setMatrixAt(index, dummy.matrix)
    mesh.instanceMatrix.needsUpdate = true
    activeCount = Math.max(0, activeCount - 1)
  }

  function emit(list) {
    if (reducedMotion || disposed) return 0
    let emitted = 0
    for (const spec of list) {
      const slot = acquire()
      if (!slot) break
      const { entry, index } = slot
      const angle = Math.random() * Math.PI * 2
      const radius = Math.sqrt(Math.random()) * (spec.spread || 0.4)
      const body = entry.body
      body.position.set(
        (spec.x || 0) + Math.cos(angle) * radius,
        (spec.y || 0.6) + Math.random() * (spec.lift || 0.4),
        (spec.z || 0) + Math.sin(angle) * radius,
      )
      body.quaternion.setFromEuler(
        Math.random() * Math.PI,
        Math.random() * Math.PI,
        Math.random() * Math.PI,
      )
      const dir = spec.outward || 0
      const up = spec.up || 2.4
      body.velocity.set(
        Math.cos(angle) * dir * (0.45 + Math.random() * 0.6) + (spec.vx || 0),
        up * (0.6 + Math.random() * 0.55),
        Math.sin(angle) * dir * (0.45 + Math.random() * 0.6) + (spec.vz || 0),
      )
      body.angularVelocity.set(
        (Math.random() - 0.5) * 10,
        (Math.random() - 0.5) * 12,
        (Math.random() - 0.5) * 10,
      )
      body.collisionResponse = true
      body.wakeUp()
      entry.active = true
      entry.age = 0
      entry.ttl = spec.ttl || 4.5
      entry.scale = (spec.scale || 1) * (0.75 + Math.random() * 0.55)
      entry.color = Math.floor(Math.random() * palette.length)
      mesh.setColorAt(index, spec.tint || palette[entry.color])
      activeCount += 1
      emitted += 1
    }
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
    return emitted
  }

  /** 终局庆祝：从舞台上方抛洒金箔/青色礼花，真实重力+平面碰撞，落地后停留再淡出。 */
  function celebrate() {
    const count = quality === 'ultra' ? 76 : quality === 'high' ? 44 : 18
    const list = []
    for (let i = 0; i < count; i += 1) {
      list.push({
        x: (Math.random() - 0.5) * 2.4,
        y: 4.4 + Math.random() * 2.6,
        z: (Math.random() - 0.5) * 2.0,
        spread: 2.6,
        outward: 2.4 + Math.random() * 2.2,
        up: 1.2 + Math.random() * 2.0,
        ttl: 6.8 + Math.random() * 2.2,
        scale: 0.8 + Math.random() * 0.8,
      })
    }
    return emit(list)
  }

  /** 吃子/关键事件碎屑：在舞台位置炸开少量金/青色碎片；options 可按事件调大/调散。 */
  function burst(x, z, color = null, count = 7, options = {}) {
    const opts = options && typeof options === 'object' ? options : {}
    const n = quality === 'ultra' ? Math.ceil(count * 1.5) : quality === 'high' ? count : Math.max(2, Math.floor(count * 0.6))
    const tint = color ? new THREE.Color(color) : null
    const lift = Number.isFinite(opts.up) ? opts.up : 2.6
    const ttl = Number.isFinite(opts.ttl) ? opts.ttl : 2.2
    const scaleBase = Number.isFinite(opts.scale) ? opts.scale : 1
    const spread = Number.isFinite(opts.spread) ? opts.spread : 0.24
    const outward = Number.isFinite(opts.outward) ? opts.outward : 1.8
    const y = Number.isFinite(opts.y) ? opts.y : 0.42
    const list = []
    for (let i = 0; i < n; i += 1) {
      list.push({
        x, y, z, spread, outward, up: lift + Math.random() * 0.9,
        ttl: ttl + Math.random() * 0.6, scale: scaleBase * (0.55 + Math.random() * 0.6),
        tint: tint && i % 2 === 0 ? tint : null,
      })
    }
    return emit(list)
  }

  function update(dt) {
    if (disposed || activeCount === 0) return
    const step = Math.min(0.05, Math.max(0.001, Number(dt) || 0.016))
    world.step(1 / 60, step, 3)
    let dirty = false
    for (let i = 0; i < entries.length; i += 1) {
      const entry = entries[i]
      if (!entry.active) continue
      entry.age += step
      if (entry.age >= entry.ttl || entry.body.position.y < -3) {
        deactivate(entry, i)
        dirty = true
        continue
      }
      const fade = Math.min(1, (entry.ttl - entry.age) / 0.7)
      const body = entry.body
      dummy.position.set(body.position.x, body.position.y, body.position.z)
      dummy.quaternion.set(body.quaternion.x, body.quaternion.y, body.quaternion.z, body.quaternion.w)
      dummy.scale.setScalar(Math.max(0.0001, entry.scale * fade))
      dummy.updateMatrix()
      mesh.setMatrixAt(i, dummy.matrix)
      dirty = true
    }
    if (dirty) mesh.instanceMatrix.needsUpdate = true
  }

  function dispose() {
    disposed = true
    for (const entry of entries) {
      if (entry.active) {
        entry.active = false
        world.removeBody(entry.body)
      } else {
        world.removeBody(entry.body)
      }
    }
    world.removeBody(floorBody)
    activeCount = 0
    geo.dispose?.()
    mat.dispose?.()
    group.clear()
  }

  return {
    group,
    celebrate,
    burst,
    update,
    dispose,
    activeCount: () => activeCount,
    quality,
  }
}

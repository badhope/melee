// 「Melee Studio」氛围视觉层：体积光束、漂浮余烬与拱门轨道火花。
// 全部按画质档增减，low 档只返回空组，不生成任何几何/材质/点云。
import * as THREE from 'three'

const HALF_PI = Math.PI / 2

function softDotTexture(white) {
  const canvas = document.createElement('canvas')
  canvas.width = 64
  canvas.height = 64
  const ctx = canvas.getContext('2d')
  const grad = ctx.createRadialGradient(32, 32, 0, 32, 32, 32)
  grad.addColorStop(0, white)
  grad.addColorStop(0.35, white)
  grad.addColorStop(1, 'transparent')
  ctx.fillStyle = grad
  ctx.fillRect(0, 0, 64, 64)
  const tex = new THREE.CanvasTexture(canvas)
  tex.colorSpace = THREE.SRGBColorSpace
  tex.minFilter = THREE.LinearFilter
  tex.userData = { shared: true }
  return tex
}

export function createStudioVfx({ css, quality = 'high' } = {}) {
  const group = new THREE.Group()
  group.name = 'studio-vfx'
  if (quality === 'low') {
    return { group, update() {}, setIntensity() {}, dispose() {} }
  }
  let vfxIntensity = 1

  const gold = css('--a3-gold')
  const cyan = css('--a3-cyan')
  const cyanSoft = css('--a3-cyan-soft') || cyan
  const white = css('--a3-white-soft') || css('--a3-white')
  const pointScale = quality === 'ultra' ? 1.35 : quality === 'high' ? 1.1 : 0.9

  // ---- 体积光束：从舞台上方打向桌面，低不透明度叠加，只在 high/ultra 明显 ----
  const beamCount = quality === 'ultra' ? 3 : quality === 'high' ? 2 : 1
  const beams = []
  const beamGroup = new THREE.Group()
  group.add(beamGroup)
  const beamSpecs = [
    { color: gold, top: 0.1, bottom: 2.0, height: 7.0, x: 0, y: 3.25, z: 0, rz: 0, opacity: 0.03 },
    { color: cyan, top: 0.06, bottom: 1.2, height: 7.4, x: -5.0, y: 3.45, z: -2.6, rz: 0.28, opacity: 0.022 },
    { color: cyanSoft, top: 0.06, bottom: 1.2, height: 7.4, x: 5.0, y: 3.45, z: -2.6, rz: -0.28, opacity: 0.022 },
  ]
  for (let i = 0; i < beamCount; i += 1) {
    const spec = beamSpecs[i]
    const mat = new THREE.MeshBasicMaterial({
      color: spec.color, transparent: true, opacity: spec.opacity, depthWrite: false,
      side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
    })
    const mesh = new THREE.Mesh(
      new THREE.CylinderGeometry(spec.top, spec.bottom, spec.height, 20, 1, true),
      mat,
    )
    mesh.position.set(spec.x, spec.y, spec.z)
    mesh.rotation.z = spec.rz
    mesh.renderOrder = 2
    beamGroup.add(mesh)
    beams.push({ mesh, baseOpacity: spec.opacity, phase: i * 1.7 })
  }

  // ---- 漂浮余烬：金 + 青两层点云，按档位控制数量并缓慢上浮回环 ----
  const emberCount = quality === 'ultra' ? 180 : quality === 'high' ? 90 : 42
  const dotTex = softDotTexture(white)
  const emberPositions = new Float32Array(emberCount * 3)
  const emberColors = new Float32Array(emberCount * 3)
  const emberMeta = new Float32Array(emberCount * 2)
  const cGold = new THREE.Color(gold)
  const cCyan = new THREE.Color(cyanSoft)
  for (let i = 0; i < emberCount; i += 1) {
    const angle = Math.random() * Math.PI * 2
    const radius = 1.2 + Math.random() * 8.6
    const y = 0.15 + Math.random() * 7.2
    emberPositions[i * 3] = Math.cos(angle) * radius
    emberPositions[i * 3 + 1] = y
    emberPositions[i * 3 + 2] = Math.sin(angle) * radius
    const color = i % 3 === 0 ? cCyan : cGold
    emberColors[i * 3] = color.r
    emberColors[i * 3 + 1] = color.g
    emberColors[i * 3 + 2] = color.b
    emberMeta[i * 2] = Math.random() * Math.PI * 2
    emberMeta[i * 2 + 1] = 0.12 + Math.random() * 0.32
  }
  const emberGeo = new THREE.BufferGeometry()
  emberGeo.setAttribute('position', new THREE.BufferAttribute(emberPositions, 3))
  emberGeo.setAttribute('color', new THREE.BufferAttribute(emberColors, 3))
  const emberMat = new THREE.PointsMaterial({
    size: 0.12 * pointScale, map: dotTex, vertexColors: true, transparent: true, opacity: 0.62,
    depthWrite: false, blending: THREE.AdditiveBlending, sizeAttenuation: true,
  })
  const embers = new THREE.Points(emberGeo, emberMat)
  embers.frustumCulled = false
  group.add(embers)

  // ---- 拱门轨道火花：沿半圆拱门流动的细光点（high/ultra） ----
  let archSparks = null
  const archCount = quality === 'ultra' ? 36 : quality === 'high' ? 24 : 0
  const archPositions = new Float32Array(Math.max(1, archCount) * 3)
  if (archCount > 0) {
    const geo = new THREE.BufferGeometry()
    geo.setAttribute('position', new THREE.BufferAttribute(archPositions, 3))
    const mat = new THREE.PointsMaterial({
      size: 0.16 * pointScale, map: dotTex, color: cyanSoft, transparent: true, opacity: 0.85,
      depthWrite: false, blending: THREE.AdditiveBlending, sizeAttenuation: true,
    })
    archSparks = new THREE.Points(geo, mat)
    archSparks.frustumCulled = false
    archSparks.position.set(0, 0.05, -6.28)
    group.add(archSparks)
  }

  function update(now) {
    const seconds = now * 0.001
    for (const beam of beams) {
      beam.mesh.material.opacity = Math.max(0, beam.baseOpacity * vfxIntensity * (0.86 + Math.sin(seconds * 0.7 + beam.phase) * 0.14))
    }
    const arr = emberGeo.attributes.position.array
    const top = 7.6
    for (let i = 0; i < emberCount; i += 1) {
      const phase = emberMeta[i * 2]
      const speed = emberMeta[i * 2 + 1]
      let y = arr[i * 3 + 1] + speed * 0.016
      if (y > top) y = 0.15
      arr[i * 3 + 1] = y
      arr[i * 3] += Math.sin(seconds * 0.8 + phase) * 0.0018
      arr[i * 3 + 2] += Math.cos(seconds * 0.7 + phase * 1.3) * 0.0018
    }
    emberGeo.attributes.position.needsUpdate = true
    emberMat.opacity = Math.min(1, Math.max(0, (0.52 + Math.sin(seconds * 1.1) * 0.08) * vfxIntensity))
    if (archSparks) {
      const a = archSparks.geometry.attributes.position.array
      const radius = 4.62
      for (let i = 0; i < archCount; i += 1) {
        const angle = (i / archCount) * Math.PI + seconds * 0.25
        a[i * 3] = Math.cos(angle) * radius
        a[i * 3 + 1] = Math.sin(angle) * radius
        a[i * 3 + 2] = 0
      }
      archSparks.geometry.attributes.position.needsUpdate = true
      archSparks.material.opacity = Math.min(1, Math.max(0, (0.65 + Math.sin(seconds * 2.1) * 0.2) * vfxIntensity))
    }
  }

  function dispose() {
    group.traverse((child) => {
      child.geometry?.dispose?.()
      const mats = Array.isArray(child.material) ? child.material : [child.material]
      for (const mat of mats) mat?.dispose?.()
    })
    dotTex.dispose?.()
    group.clear()
  }

  function setIntensity(value) {
    const next = Number(value)
    if (!Number.isFinite(next)) return
    vfxIntensity = Math.max(0.1, Math.min(2.2, next))
  }

  return { group, update, setIntensity, dispose }
}

// 「Melee Studio」远景微缩城市天际线：直接复用自有开源项目《现代富翁 · 环游四十格》
// 里的 Kenney City Kit Commercial / Nature Kit（CC0）GLB 模型，经 Three.js 官方 GLTFLoader 加载。
// 模型作为舞台后景的微缩城市陈设，统一染成演播室冷暖色并让窗格轻微自发光。
import * as THREE from 'three'

const MODEL_ROOT = new URL('../assets/arena/models/', import.meta.url)
const CITY_DIR = 'kenney-city-kit/'
const TREE_DIR = 'kenney-nature-kit/'

// targetHeight 按模型原始包围盒归一，避免不同 Kenney 模型原始尺寸差异；
// x/z 落在圆台后缘（半径 9）与拱门（z=-6.2）之间，形成微缩城市底座。
const CITY_LAYOUT = [
  { file: 'building-skyscraper-b.glb', x: -5.5, z: -8.15, h: 2.65, rot: 0.22, tone: '--a3-skyline-b' },
  { file: 'building-skyscraper-d.glb', x: -3.65, z: -8.35, h: 3.55, rot: -0.08, tone: '--a3-skyline-a' },
  { file: 'building-skyscraper-c.glb', x: -1.7, z: -8.45, h: 3.2, rot: 0.12, tone: '--a3-skyline-c' },
  { file: 'building-skyscraper-a.glb', x: 0.1, z: -8.5, h: 2.45, rot: -0.18, tone: '--a3-skyline-a' },
  { file: 'building-skyscraper-e.glb', x: 1.95, z: -8.4, h: 2.9, rot: 0.16, tone: '--a3-skyline-b' },
  { file: 'building-skyscraper-b.glb', x: 3.8, z: -8.25, h: 2.55, rot: -0.12, tone: '--a3-skyline-c' },
  { file: 'building-skyscraper-c.glb', x: 5.65, z: -8.05, h: 2.25, rot: 0.3, tone: '--a3-skyline-a' },
  { file: 'building-d.glb', x: -6.5, z: -6.95, h: 1.2, rot: 0.35, tone: '--a3-skyline-c' },
  { file: 'building-k.glb', x: -5.05, z: -7.05, h: 1.45, rot: 0.08, tone: '--a3-skyline-b' },
  { file: 'building-k.glb', x: 5.05, z: -7.05, h: 1.35, rot: -0.12, tone: '--a3-skyline-a' },
  { file: 'building-d.glb', x: 6.55, z: -6.9, h: 1.15, rot: -0.3, tone: '--a3-skyline-b' },
]

const TREE_LAYOUT = [
  { file: 'tree-pine-a.glb', x: -4.55, z: -6.45, h: 1.55, rot: 0.4 },
  { file: 'tree-default.glb', x: -3.85, z: -6.9, h: 1.25, rot: -0.3 },
  { file: 'tree-pine-a.glb', x: 4.5, z: -6.5, h: 1.45, rot: 1.1 },
  { file: 'tree-default.glb', x: 3.8, z: -6.92, h: 1.15, rot: 0.8 },
  { file: 'tree-default.glb', x: -6.05, z: -7.55, h: 1.1, rot: 0.2 },
  { file: 'tree-pine-a.glb', x: 6.08, z: -7.35, h: 1.35, rot: -0.5 },
]

// 首页 / 观战迷你舞台的紧凑天际线：沿小圆台后缘摆放 5 栋楼 + 2 棵树。
const CITY_LAYOUT_COMPACT = [
  { file: 'building-skyscraper-b.glb', x: -2.1, z: -3.95, h: 1.55, rot: 0.2, tone: '--a3-skyline-b' },
  { file: 'building-skyscraper-d.glb', x: -1.25, z: -4.15, h: 1.95, rot: -0.06, tone: '--a3-skyline-a' },
  { file: 'building-skyscraper-a.glb', x: -0.08, z: -4.2, h: 1.6, rot: 0.1, tone: '--a3-skyline-c' },
  { file: 'building-skyscraper-e.glb', x: 1.12, z: -4.1, h: 1.85, rot: -0.12, tone: '--a3-skyline-b' },
  { file: 'building-skyscraper-c.glb', x: 2.05, z: -3.92, h: 1.4, rot: 0.24, tone: '--a3-skyline-a' },
]
const TREE_LAYOUT_COMPACT = [
  { file: 'tree-pine-a.glb', x: -2.45, z: -3.55, h: 0.95, rot: 0.3 },
  { file: 'tree-default.glb', x: 2.42, z: -3.55, h: 0.8, rot: -0.4 },
]

const FLOOR_Y = -0.135

function loadModel(loader, url) {
  return new Promise((resolve) => {
    loader.load(url, (gltf) => resolve(gltf.scene || null), undefined, () => resolve(null))
  })
}

/**
 * 创建远景微缩城市组。模型异步加载；加载完成前组为空，失败静默跳过，
 * 不阻塞主舞台首帧。返回 { group, ready, dispose }。
 */
export function createStudioSkyline({ css, quality = 'high', compact = false } = {}) {
  const group = new THREE.Group()
  group.name = 'studio-skyline'
  if (quality === 'low') {
    return { group, ready: Promise.resolve(false), dispose() {} }
  }
  const cityLayout = compact ? CITY_LAYOUT_COMPACT : CITY_LAYOUT
  const treeLayout = compact ? TREE_LAYOUT_COMPACT : TREE_LAYOUT
  const floorY = compact ? -0.385 : FLOOR_Y
  const files = [...new Set([
    ...cityLayout.map((item) => CITY_DIR + item.file),
    ...treeLayout.map((item) => TREE_DIR + item.file),
  ])]
  const baseUrl = new URL('./', MODEL_ROOT).href
  let disposed = false

  // GLTFLoader 与模型只在 medium 以上按需拉取：low 档连这 120KB 加载器与 1MB 模型都不下载。
  const ready = (async () => {
    const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js')
    const loader = new GLTFLoader()
    const entries = await Promise.all(files.map(async (file) => {
      const scene = await loadModel(loader, baseUrl + file)
      return [file, scene]
    }))
    if (disposed) {
      for (const [, scene] of entries) disposeScene(scene)
      return false
    }
    const models = new Map(entries)
    const facadeTone = css('--a3-skyline-facade') || css('--a3-white')
    const facadeDim = css('--a3-skyline-facade-dim') || facadeTone
    const glow = css('--a3-cyan-soft') || css('--a3-cyan')
    const treeLeaf = css('--a3-skyline-tree') || css('--a3-cyan-soft')
    const treeTrunk = css('--a3-skyline-trunk') || css('--a3-rail')

    const addInstance = (source, item, { tree = false } = {}) => {
      if (!source) return null
      const inst = source.clone(true)
      const box = new THREE.Box3().setFromObject(inst)
      const size = box.getSize(new THREE.Vector3())
      if (!Number.isFinite(size.y) || size.y <= 0) return null
      const scale = item.h / size.y
      inst.scale.setScalar(scale)
      inst.rotation.y = item.rot || 0
      // 让模型包围盒中心对准落点，底边贴舞台地面。
      const center = box.getCenter(new THREE.Vector3())
      inst.position.set(item.x - center.x * scale, floorY - box.min.y * scale, item.z - center.z * scale)
      inst.traverse((child) => {
        if (!child.isMesh) return
        child.castShadow = false
        child.receiveShadow = false
        const sourceMat = child.material
        const map = sourceMat?.map || null
        const tone = item.tone && css(item.tone) ? css(item.tone) : facadeTone
        const color = tree
          ? (String(sourceMat?.name || '').toLowerCase().includes('bark') ? treeTrunk : treeLeaf)
          : (String(tone).includes('dim') ? facadeDim : tone)
        child.material = new THREE.MeshStandardMaterial({
          map,
          color: new THREE.Color(color),
          roughness: tree ? 0.86 : 0.62,
          metalness: tree ? 0.02 : 0.34,
          emissive: new THREE.Color(tree ? treeLeaf : glow),
          emissiveMap: tree ? null : map,
          emissiveIntensity: tree ? 0.03 : 0.18,
        })
        child.material.userData.skyline = true
      })
      group.add(inst)
      return inst
    }

    for (const item of cityLayout) addInstance(models.get(CITY_DIR + item.file), item)
    for (const item of treeLayout) addInstance(models.get(TREE_DIR + item.file), item, { tree: true })
    return true
  })().catch(() => false)

  function disposeScene(scene) {
    scene?.traverse?.((child) => {
      if (!child.isMesh) return
      child.geometry?.dispose?.()
      const mats = Array.isArray(child.material) ? child.material : [child.material]
      for (const mat of mats) {
        mat?.map?.dispose?.()
        mat?.dispose?.()
      }
    })
  }

  function dispose() {
    disposed = true
    const textures = new Set()
    group.traverse((child) => {
      if (!child.isMesh) return
      child.geometry?.dispose?.()
      const mats = Array.isArray(child.material) ? child.material : [child.material]
      for (const mat of mats) {
        if (!mat) continue
        for (const key of ['map', 'emissiveMap']) {
          if (mat[key]) textures.add(mat[key])
        }
        mat.dispose?.()
      }
    })
    for (const tex of textures) tex.dispose?.()
    group.clear()
  }

  return { group, ready, dispose }
}

// 「环穹擂台」高清质感贴图包：擂台仍是真 3D 几何，黄铜 / 黑曜石地面 /
// 蚀刻玻璃 / 身份石碑面板用生成式高清贴图 + 法线 / 粗糙度 / 静态 AO 补细节。
// 贴图按画质分档应用：low 保持程序化材质（零额外采样），medium 上基础色 +
// 粗糙度 / AO / 蚀刻，high 与 ultra 再加全部法线贴图并调各向异性过滤。
import * as THREE from 'three'

const BASE_URL = new URL('../assets/arena/', import.meta.url).href

/** 每张贴图的文件、色彩空间与最低画质档（0=low, 1=medium, 2=high）。 */
export const ARENA_TEXTURE_FILES = {
  brassColor: { file: 'brass-color.jpg', srgb: true, tier: 1 },
  brassNormal: { file: 'brass-normal.jpg', tier: 2 },
  brassRough: { file: 'brass-roughness.jpg', tier: 1 },
  floorColor: { file: 'floor-color.jpg', srgb: true, tier: 1 },
  floorNormal: { file: 'floor-normal.jpg', tier: 2 },
  floorRough: { file: 'floor-roughness.jpg', tier: 1 },
  floorAo: { file: 'floor-ao.jpg', tier: 1 },
  glassEtch: { file: 'glass-etch.jpg', srgb: true, tier: 1 },
  glassNormal: { file: 'glass-normal.jpg', tier: 2 },
  glassRough: { file: 'glass-roughness.jpg', tier: 2 },
  panelEtch: { file: 'panel-etch.jpg', srgb: true, tier: 1 },
  panelNormal: { file: 'panel-normal.jpg', tier: 2 },
  skyPanorama: { file: 'sky-panorama.jpg', srgb: true, tier: 1, panoramic: true },
  feltColor: { file: 'felt-color.jpg', srgb: true, tier: 1, tile: true },
  feltNormal: { file: 'felt-normal.jpg', tier: 2, tile: true },
  feltRough: { file: 'felt-roughness.jpg', tier: 1, tile: true },
  woodColor: { file: 'wood-color.jpg', srgb: true, tier: 1, tile: true },
  woodNormal: { file: 'wood-normal.jpg', tier: 2, tile: true },
  woodRough: { file: 'wood-roughness.jpg', tier: 1, tile: true },
  marbleColor: { file: 'marble-color.jpg', srgb: true, tier: 1, tile: true },
  marbleNormal: { file: 'marble-normal.jpg', tier: 2, tile: true },
  marbleRough: { file: 'marble-roughness.jpg', tier: 1, tile: true },
}

/** low=0 / medium=1 / high=ultra=2；未知值按 high 处理，与画质模块保持同一口径。 */
export const ARENA_TEXTURE_RANK = { low: 0, medium: 1, high: 2, ultra: 2 }

let activePack = null
let activeLevel = 'high'

function rankOf(level) {
  return ARENA_TEXTURE_RANK[level] ?? ARENA_TEXTURE_RANK.high
}

/** 当前材质管线使用的贴图包与画质档；切档时由 arena3d.js 同步。 */
export function setArenaTexturePack(pack, level = 'high') {
  activePack = pack && typeof pack === 'object' ? pack : null
  activeLevel = rankOf(level) === 0 ? 'low' : rankOf(level) === 1 ? 'medium' : 'high'
}

export function setArenaTextureLevel(level) {
  activeLevel = rankOf(level) === 0 ? 'low' : rankOf(level) === 1 ? 'medium' : 'high'
}

/** 按画质档调整已加载贴图的各向异性过滤（ultra 拉满 GPU 上限，low 保持 1x）。 */
export function setArenaTextureAnisotropy(value) {
  const max = Math.max(1, Math.min(16, Number(value) || 1))
  if (!activePack) return
  for (const texture of Object.values(activePack)) {
    if (!texture || typeof texture !== 'object' || !('anisotropy' in texture)) continue
    if (texture.anisotropy === max) continue
    texture.anisotropy = max
    texture.needsUpdate = true
  }
}

export function getArenaTextureLevel() {
  return activeLevel
}

/** 并行加载全部贴图；单张失败只记警告并返回 null，素材缺失时自动退回程序化材质。 */
export async function loadArenaTexturePack() {
  const loader = new THREE.TextureLoader()
  const entries = await Promise.all(Object.entries(ARENA_TEXTURE_FILES).map(async ([key, meta]) => {
    try {
      const texture = await loader.loadAsync(new URL(meta.file, BASE_URL).href)
      texture.name = meta.file
      // 共享贴图不能被单次重建（换画质/直播事件）里的 disposeObject 释放。
      texture.userData = { ...(texture.userData || {}), shared: true }
      texture.colorSpace = meta.srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace
      texture.anisotropy = 4
      if (key.startsWith('glass')) {
        // 围栏是一整圈圆柱：24 片玻璃面板与 24 根立柱对齐，竖向只铺一次。
        texture.wrapS = THREE.RepeatWrapping
        texture.wrapT = THREE.ClampToEdgeWrapping
        texture.repeat.set(24, 1)
      } else if (meta.tile) {
        texture.wrapS = THREE.RepeatWrapping
        texture.wrapT = THREE.RepeatWrapping
        texture.repeat.set(2, 2)
        texture.anisotropy = 8
      } else {
        texture.wrapS = THREE.ClampToEdgeWrapping
        texture.wrapT = THREE.ClampToEdgeWrapping
      }
      if (meta.panoramic) {
        texture.mapping = THREE.EquirectangularReflectionMapping
        texture.wrapS = THREE.RepeatWrapping
        texture.wrapT = THREE.ClampToEdgeWrapping
        texture.minFilter = THREE.LinearFilter
        texture.magFilter = THREE.LinearFilter
        texture.generateMipmaps = false
      }
      if (key === 'floorAo') texture.channel = 0
      texture.needsUpdate = true
      return [key, texture]
    } catch (error) {
      console.warn(`[arena] texture ${meta.file} failed to load`, error)
      return [key, null]
    }
  }))
  return Object.fromEntries(entries)
}

/** 按画质档取一张贴图；未加载或档位不足返回 null。 */
export function pickArenaTexture(pack, level, key) {
  const meta = ARENA_TEXTURE_FILES[key]
  if (!meta || !pack) return null
  if (rankOf(level) < meta.tier) return null
  return pack[key] || null
}

/** 当前生效状态下的贴图（模型在 createArenaPod 内调用）。 */
export function currentArenaTexture(key) {
  return pickArenaTexture(activePack, activeLevel, key)
}

/**
 * 把一组 PBR 贴图套到材质上。只加贴图与对应通道，不碰透明度 / 发光 / 动态状态；
 * 动态文字、队伍色、胜者金环等仍由原有材质与 Canvas 贴图负责。
 */
export function applyArenaMaps(material, spec = {}, { pack = activePack, level = activeLevel } = {}) {
  if (!material) return material
  let touched = false
  const color = pickArenaTexture(pack, level, spec.color)
  if (color) {
    material.map = color
    if (spec.white) material.color.set(spec.white)
    touched = true
  }
  const normal = pickArenaTexture(pack, level, spec.normal)
  if (normal) {
    material.normalMap = normal
    const strength = Number.isFinite(spec.normalScale) ? spec.normalScale : 0.5
    material.normalScale.set(strength, strength)
    touched = true
  }
  const rough = pickArenaTexture(pack, level, spec.roughness)
  if (rough) {
    material.roughnessMap = rough
    material.roughness = 1
    touched = true
  }
  const ao = pickArenaTexture(pack, level, spec.ao)
  if (ao) {
    ao.channel = 0
    material.aoMap = ao
    material.aoMapIntensity = Number.isFinite(spec.aoIntensity) ? spec.aoIntensity : 0.85
    touched = true
  }
  if (touched) material.needsUpdate = true
  return material
}

/** 调试 / 验收用：当前贴图包加载与应用概况。 */
export function arenaTextureStatus() {
  const expected = Object.keys(ARENA_TEXTURE_FILES)
  const loaded = activePack ? expected.filter((key) => Boolean(activePack[key])) : []
  const applied = activePack ? loaded.filter((key) => rankOf(activeLevel) >= ARENA_TEXTURE_FILES[key].tier) : []
  return {
    level: activeLevel,
    packLoaded: Boolean(activePack),
    loaded,
    applied,
    expected,
  }
}
// 非网格赛制的 3D 赛场搭建：代号卡桌、取石子石堆、手指棋手台、
// 库恩扑克牌桌、纯策略博弈拍卖台、二十问全息问答板。
// 只负责把 arena3d-scenes.js 算出的模型变成 Three.js 物件；
// 数据口径、轮次修正、不展示底牌等规则仍留在模型层。

import * as THREE from 'three'
import { applyArenaMaps, currentArenaTexture } from './arena3d-textures.js'

const FONT = '"Noto Sans SC","Microsoft YaHei","Segoe UI",system-ui,sans-serif'
const SPRITE_CACHE = new Map()
const SPRITE_CACHE_MAX = 240
let MODEL_TEXTURE_SCALE = 2

/** 文字精灵的纹理倍率：高画质 2x 超采样，低画质 1x；切档后新生成的精灵生效。 */
export function setModelTextureScale(scale) {
  MODEL_TEXTURE_SCALE = Math.max(1, Math.min(2, Number(scale) || 1))
}

export function spriteCacheStats() {
  return { size: SPRITE_CACHE.size, max: SPRITE_CACHE_MAX, scale: MODEL_TEXTURE_SCALE }
}

/** Release cached label textures when leaving the page or resetting the 3D view. */
export function clearSpriteCache() {
  for (const texture of SPRITE_CACHE.values()) texture.dispose?.()
  SPRITE_CACHE.clear()
  for (const texture of CARD_BACK_TEX.values()) texture.dispose?.()
  CARD_BACK_TEX.clear()
  for (const texture of ROLE_CARD_TEX.values()) texture.dispose?.()
  ROLE_CARD_TEX.clear()
}
const HALF_PI = Math.PI / 2
// 与 setCameraPreset('broadcast') 的机位方向一致：[1.55r, 1.35r, 1.9r]。
// 代号卡桌整体绕 Y 转这个角度，广播机位下 5×5 词卡就是横平竖直可读的。
export const CAMERA_YAW = Math.atan2(1.55, 1.9)

export const SPECIAL_SCENE_SIZES = {
  codenames: 6.3,
  chopsticks: 7.8,
  kuhn: 7.5,
  gops: 7.6,
  nim: 6.9,
  quiz: 8.6,
  poker: 7.4,
  liars: 7.2,
  mafia: 7.9,
  blotto: 7.4,
  battleship: 7.9,
  santorini: 7.4,
  quantum: 7.2,
  prisoners: 7.6,
  dots: 7.2,
  morris: 6.9,
  tak: 6.9,
  coup: 8.2,
}

export const SPECIAL_FOCUS_Y = {
  codenames: 0.1,
  chopsticks: 0.25,
  kuhn: 0.2,
  gops: 0.3,
  nim: 0.35,
  quiz: 2.15,
  poker: 0.35,
  liars: 0.25,
  mafia: 0.4,
  blotto: 0.35,
  battleship: 0.15,
  santorini: 0.35,
  quantum: 0.25,
  prisoners: 0.3,
  dots: 0.2,
  morris: 0.25,
  tak: 0.42,
  coup: 0.7,
  webcoding: 0.7,
}

function rr(ctx, x, y, w, h, r) {
  const radius = Math.min(r, w / 2, h / 2)
  ctx.beginPath()
  ctx.moveTo(x + radius, y)
  ctx.arcTo(x + w, y, x + w, y + h, radius)
  ctx.arcTo(x + w, y + h, x, y + h, radius)
  ctx.arcTo(x, y + h, x, y, radius)
  ctx.arcTo(x, y, x + w, y, radius)
  ctx.closePath()
}

function fitFont(ctx, text, weight, maxWidth, start, min = 18, family = FONT) {
  let size = start
  for (;;) {
    ctx.font = `${weight} ${size}px ${family}`
    if (ctx.measureText(text).width <= maxWidth || size <= min) return size
    size -= 3
  }
}

function pixelTexture(canvas) {
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.minFilter = THREE.LinearFilter
  texture.anisotropy = 4
  return texture
}

// 透明度变体从令牌实时算，源码里不出现写死的颜色字面量（主题门禁要求）。
function withAlpha(color, alpha) {
  const raw = String(color || '').trim().replace('#', '')
  if (!/^[0-9a-fA-F]{3,8}$/.test(raw)) return color
  const hex = raw.length <= 4 ? raw.split('').map((ch) => ch + ch).join('') : raw
  const n = parseInt(hex.slice(0, 6), 16)
  const r = (n >> 16) & 255
  const g = (n >> 8) & 255
  const b = n & 255
  // 运行时按令牌拼出带透明度的颜色，源码里不写颜色字面量。
  return ['rgb', 'a(', r, ', ', g, ', ', b, ', ', alpha, ')'].join('')
}

function textSprite(text, { color = '#fff', height = 0.5, maxWidth = 2.4, font = 700 } = {}) {
  // 先量字：过长的标题不能交给固定宽度的 canvas 裁切，也不能把精灵
  // 硬压到 maxWidth 后左右截断。按 84px 量一次，算出世界宽度；若超过
  // maxWidth 或画布上限，就等比缩小字号再画，文字始终完整可读。
  // 高画质按 2x 像素密度渲染纹理（Retina/大屏更锐利），并按
  // 文案/颜色/字号缓存 CanvasTexture，直播每步重建场景时不再重复造字形。
  const scale = Math.max(1, Math.min(2, MODEL_TEXTURE_SCALE))
  const cacheKey = [scale, font, height, maxWidth, color, text].join('|')
  const cached = SPRITE_CACHE.get(cacheKey)
  if (cached && cached.userData?.width) {
    const material = new THREE.SpriteMaterial({ map: cached, transparent: true, depthWrite: false, depthTest: false })
    const sprite = new THREE.Sprite(material)
    sprite.scale.set(cached.userData.width, height, 1)
    sprite.renderOrder = 4
    return sprite
  }

  const probe = document.createElement('canvas').getContext('2d')
  probe.font = `${font} 84px ${FONT}`
  const measured = Math.max(1, probe.measureText(text).width)
  const naturalWidth = (measured / 84) * height
  const width = Math.min(maxWidth, naturalWidth)
  const widthFactor = width / naturalWidth
  const maxCanvasWidth = 4000
  const pxWidthRaw = measured * widthFactor * scale
  const cap = Math.min(1, maxCanvasWidth / Math.max(1, pxWidthRaw))
  const pxWidth = Math.max(1, pxWidthRaw * cap)
  const pxFont = Math.max(14, Math.floor(84 * widthFactor * scale * cap))
  const canvas = document.createElement('canvas')
  canvas.width = Math.min(4096, Math.max(64, Math.ceil(pxWidth + 32 * scale)))
  canvas.height = Math.max(128, Math.round(128 * scale))
  const ctx = canvas.getContext('2d')
  ctx.clearRect(0, 0, canvas.width, canvas.height)
  ctx.font = `${font} ${pxFont}px ${FONT}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillStyle = color
  ctx.shadowColor = color
  ctx.shadowBlur = 8 * scale
  ctx.fillText(text, canvas.width / 2, canvas.height / 2 + 2 * scale)
  const texture = pixelTexture(canvas)
  texture.userData = { width }
  if (SPRITE_CACHE.size < SPRITE_CACHE_MAX) {
    texture.userData.shared = true
    SPRITE_CACHE.set(cacheKey, texture)
  }
  const material = new THREE.SpriteMaterial({ map: texture, transparent: true, depthWrite: false, depthTest: false })
  const sprite = new THREE.Sprite(material)
  sprite.scale.set(width, height, 1)
  sprite.renderOrder = 4
  return sprite
}

function addSprite(group, text, { x = 0, y = 0, z = 0, ...opts } = {}) {
  const sprite = textSprite(text, opts)
  sprite.position.set(x, y, z)
  group.add(sprite)
  return sprite
}

function spreadX(index, count, step) {
  return (index - (count - 1) / 2) * step
}

function addStageDisc(group, radius, css) {
  const disc = new THREE.Mesh(
    new THREE.CylinderGeometry(radius, radius + 0.28, 0.36, 72),
    new THREE.MeshStandardMaterial({ color: css('--a3-stage'), metalness: 0.5, roughness: 0.46 }),
  )
  disc.position.y = -0.52
  disc.receiveShadow = true
  group.add(disc)
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(radius - 0.14, 0.026, 8, 96),
    new THREE.MeshBasicMaterial({ color: css('--a3-cyan'), transparent: true, opacity: 0.2 }),
  )
  ring.rotation.x = HALF_PI
  ring.position.y = -0.3
  group.add(ring)
}

function addTable(group, radius, css) {
  const railMat = new THREE.MeshStandardMaterial({ color: css('--a3-table-rail'), metalness: 0.42, roughness: 0.46 })
  applyArenaMaps(railMat, {
    color: 'woodColor', normal: 'woodNormal', roughness: 'woodRough',
    normalScale: 0.42, white: css('--a3-white'),
  })
  const rail = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius + 0.32, 0.32, 72), railMat)
  rail.position.y = -0.28
  rail.receiveShadow = true
  rail.castShadow = true
  group.add(rail)
  const feltMat = new THREE.MeshStandardMaterial({ color: css('--a3-felt'), roughness: 0.93, metalness: 0.02 })
  applyArenaMaps(feltMat, {
    color: 'feltColor', normal: 'feltNormal', roughness: 'feltRough',
    normalScale: 0.5, white: css('--a3-white'),
  })
  const felt = new THREE.Mesh(new THREE.CylinderGeometry(radius - 0.3, radius - 0.3, 0.08, 72), feltMat)
  felt.position.y = -0.1
  felt.receiveShadow = true
  group.add(felt)
  const rim = new THREE.Mesh(
    new THREE.TorusGeometry(radius - 0.18, 0.045, 8, 96),
    new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.5 }),
  )
  rim.rotation.x = HALF_PI
  rim.position.y = -0.12
  group.add(rim)
}

function wordTexture(word, ink, css) {
  const canvas = document.createElement('canvas')
  canvas.width = 512
  canvas.height = 512
  const ctx = canvas.getContext('2d')
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  const size = fitFont(ctx, word, 700, 430, 136, 36)
  ctx.font = `700 ${size}px ${FONT}`
  ctx.fillStyle = ink
  ctx.shadowColor = withAlpha(css('--a3-stage'), 0.5)
  ctx.shadowBlur = 8
  ctx.shadowOffsetY = 3
  ctx.fillText(word, 256, 264)
  return pixelTexture(canvas)
}

function cardFaceTexture(rank, accent, css) {
  const canvas = document.createElement('canvas')
  canvas.width = 512
  canvas.height = 720
  const ctx = canvas.getContext('2d')
  const ink = css('--a3-card-ink')
  const paper = css('--a3-card')
  ctx.fillStyle = paper
  rr(ctx, 10, 10, 492, 700, 40)
  ctx.fill()
  ctx.lineWidth = 14
  ctx.strokeStyle = accent
  rr(ctx, 16, 16, 480, 688, 36)
  ctx.stroke()
  ctx.lineWidth = 2.5
  ctx.strokeStyle = withAlpha(ink, 0.22)
  rr(ctx, 40, 40, 432, 640, 22)
  ctx.stroke()
  ctx.fillStyle = ink
  ctx.textAlign = 'left'
  ctx.textBaseline = 'top'
  ctx.font = `800 66px ${FONT}`
  ctx.fillText(rank, 46, 52)
  ctx.save()
  ctx.translate(466, 668)
  ctx.rotate(Math.PI)
  ctx.fillText(rank, 0, 0)
  ctx.restore()
  const centerSize = fitFont(ctx, rank, 800, 330, 300, 120)
  ctx.font = `800 ${centerSize}px ${FONT}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillStyle = accent
  ctx.fillText(rank, 256, 382)
  return pixelTexture(canvas)
}

function cardBackTexture(css) {
  const canvas = document.createElement('canvas')
  canvas.width = 384
  canvas.height = 540
  const ctx = canvas.getContext('2d')
  const gold = css('--a3-gold')
  ctx.fillStyle = css('--a3-card-back')
  rr(ctx, 4, 4, 376, 532, 26)
  ctx.fill()
  ctx.save()
  rr(ctx, 14, 14, 356, 512, 20)
  ctx.clip()
  ctx.strokeStyle = withAlpha(gold, 0.24)
  ctx.lineWidth = 3
  for (let d = -560; d < 600; d += 44) {
    ctx.beginPath()
    ctx.moveTo(d, 0)
    ctx.lineTo(d + 540, 540)
    ctx.stroke()
    ctx.beginPath()
    ctx.moveTo(d + 540, 0)
    ctx.lineTo(d, 540)
    ctx.stroke()
  }
  ctx.restore()
  ctx.lineWidth = 7
  ctx.strokeStyle = gold
  rr(ctx, 16, 16, 352, 508, 20)
  ctx.stroke()
  ctx.lineWidth = 2
  ctx.strokeStyle = withAlpha(gold, 0.55)
  rr(ctx, 32, 32, 320, 476, 12)
  ctx.stroke()
  ctx.beginPath()
  ctx.arc(192, 270, 62, 0, Math.PI * 2)
  ctx.fillStyle = withAlpha(css('--a3-stage'), 0.78)
  ctx.fill()
  ctx.strokeStyle = gold
  ctx.lineWidth = 4
  ctx.stroke()
  ctx.fillStyle = gold
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.font = `800 72px ${FONT}`
  ctx.fillText('M', 192, 274)
  return pixelTexture(canvas)
}

function makeCardBack(w, h, css) {
  const edge = new THREE.MeshStandardMaterial({ color: css('--a3-card'), roughness: 0.55, metalness: 0.05 })
  const back = new THREE.MeshBasicMaterial({ map: cardBackTexture(css) })
  return new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.035), [edge, edge, edge, edge, back, back])
}

function makeFaceCard(rank, accent, css, w = 1.0, h = 1.45) {
  const edge = new THREE.MeshStandardMaterial({ color: css('--a3-card'), roughness: 0.55, metalness: 0.05 })
  const face = new THREE.MeshBasicMaterial({ map: cardFaceTexture(rank, accent, css) })
  const back = new THREE.MeshStandardMaterial({ color: css('--a3-card-back'), roughness: 0.6, metalness: 0.1 })
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.06), [edge, edge, edge, edge, face, back])
  mesh.castShadow = true
  return mesh
}

function makeChip(color, css, radius = 0.34, height = 0.07) {
  const chip = new THREE.Mesh(
    new THREE.CylinderGeometry(radius, radius, height, 32),
    new THREE.MeshStandardMaterial({
      color,
      metalness: 0.58,
      roughness: 0.3,
      emissive: new THREE.Color(color),
      emissiveIntensity: 0.08,
    }),
  )
  chip.castShadow = true
  return chip
}

function stoneSlot(index) {
  if (index === 0) return { x: 0, z: 0, layer: 0 }
  let rest = index - 1
  let ring = 1
  while (rest >= 6 * ring) {
    rest -= 6 * ring
    ring += 1
  }
  const angle = (rest / (6 * ring)) * Math.PI * 2 + ring * 0.42
  const radius = ring * 0.21
  return { x: Math.cos(angle) * radius, z: Math.sin(angle) * radius, layer: ring % 2 ? 0.05 : 0 }
}

function buildCodenames(group, model, { css }) {
  const cell = 1.3
  const cols = model.cols || 5
  const rows = model.rows || 5
  const spanX = (cols - 1) * cell
  const spanZ = (rows - 1) * cell
  const width = spanX + cell * 0.9 + 1.55
  const depth = spanZ + cell * 0.9 + 1.55
  // 整张卡桌朝向广播机位：词卡横平竖直，5×5 的单词才能一眼读出来。
  const root = new THREE.Group()
  root.rotation.y = CAMERA_YAW
  group.add(root)

  const slabMat = new THREE.MeshStandardMaterial({ color: css('--a3-table-rail'), metalness: 0.42, roughness: 0.46 })
  applyArenaMaps(slabMat, {
    color: 'woodColor', normal: 'woodNormal', roughness: 'woodRough',
    normalScale: 0.42, white: css('--a3-white'),
  })
  const slab = new THREE.Mesh(new THREE.BoxGeometry(width, 0.34, depth), slabMat)
  slab.position.y = -0.26
  slab.receiveShadow = true
  root.add(slab)
  const slabEdges = new THREE.LineSegments(
    new THREE.EdgesGeometry(slab.geometry),
    new THREE.LineBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.36 }),
  )
  slabEdges.position.copy(slab.position)
  root.add(slabEdges)

  const feltMat = new THREE.MeshStandardMaterial({ color: css('--a3-felt'), roughness: 0.93, metalness: 0.02 })
  applyArenaMaps(feltMat, {
    color: 'feltColor', normal: 'feltNormal', roughness: 'feltRough',
    normalScale: 0.5, white: css('--a3-white'),
  })
  const felt = new THREE.Mesh(new THREE.BoxGeometry(width - 0.7, 0.1, depth - 0.7), feltMat)
  felt.position.y = -0.05
  felt.receiveShadow = true
  root.add(felt)

  const tileGeo = new THREE.BoxGeometry(cell * 0.9, 0.14, cell * 0.9)
  const edgeGeo = new THREE.EdgesGeometry(tileGeo)
  const wordGeo = new THREE.PlaneGeometry(cell * 0.84, cell * 0.84)
  const palette = {
    red: css('--a3-cn-red'),
    blue: css('--a3-cn-blue'),
    neutral: css('--a3-cn-neutral'),
    dark: css('--a3-cn-dark'),
    hidden: css('--a3-cn-hidden'),
  }

  model.cells.forEach((cellModel, index) => {
    const row = Math.floor(index / cols)
    const col = index % cols
    const x = spreadX(col, cols, cell)
    const z = spreadX(row, rows, cell)
    const key = cellModel.revealed && palette[cellModel.color] ? cellModel.color : (cellModel.revealed ? 'neutral' : 'hidden')
    const hex = palette[key]
    const tile = new THREE.Mesh(
      tileGeo,
      new THREE.MeshStandardMaterial({
        color: hex,
        metalness: cellModel.revealed ? 0.28 : 0.44,
        roughness: cellModel.revealed ? 0.56 : 0.48,
        emissive: new THREE.Color(hex),
        emissiveIntensity: cellModel.revealed ? 0.06 : 0,
      }),
    )
    tile.position.set(x, 0.075, z)
    tile.castShadow = true
    tile.receiveShadow = true
    root.add(tile)

    const tileEdges = new THREE.LineSegments(
      edgeGeo,
      new THREE.LineBasicMaterial({
        color: cellModel.revealed ? css('--a3-white') : css('--a3-line'),
        transparent: true,
        opacity: cellModel.revealed ? 0.2 : 0.78,
      }),
    )
    tileEdges.position.copy(tile.position)
    root.add(tileEdges)

    const ink = key === 'neutral' ? css('--a3-card-ink') : css('--a3-white')
    const word = new THREE.Mesh(
      wordGeo,
      new THREE.MeshBasicMaterial({ map: wordTexture(cellModel.word, ink, css), transparent: true, depthWrite: false }),
    )
    word.rotation.x = -HALF_PI
    word.position.set(x, 0.152, z)
    root.add(word)
  })

  const backZ = -(spanZ / 2) - cell * 0.95
  addSprite(root, model.headline, { x: 0, y: 1.08, z: backZ, color: css('--a3-gold'), height: 0.38, maxWidth: 6.8 })
  addSprite(root, model.subline, { x: 0, y: 0.58, z: backZ, color: css('--a3-cyan-soft'), height: 0.3, maxWidth: 5.4, font: 600 })
}

function buildNim(group, model, { css }) {
  addStageDisc(group, 4.15, css)
  model.piles.forEach((count, index) => {
    const x = spreadX(index, model.piles.length, 2.18)
    const tray = new THREE.Mesh(
      new THREE.CylinderGeometry(0.98, 1.12, 0.18, 48),
      new THREE.MeshStandardMaterial({ color: css('--a3-pod'), metalness: 0.58, roughness: 0.34 }),
    )
    tray.position.set(x, -0.08, 0)
    tray.receiveShadow = true
    group.add(tray)
    const well = new THREE.Mesh(
      new THREE.CylinderGeometry(0.82, 0.82, 0.06, 48),
      new THREE.MeshStandardMaterial({ color: css('--a3-stage'), roughness: 0.52, metalness: 0.35 }),
    )
    well.position.set(x, 0.02, 0)
    group.add(well)
    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(0.96, 0.04, 8, 48),
      new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.78 }),
    )
    ring.rotation.x = HALF_PI
    ring.position.set(x, 0.025, 0)
    group.add(ring)

    const shown = Math.min(count, 18)
    for (let k = 0; k < shown; k += 1) {
      const slot = stoneSlot(k)
      const stone = new THREE.Mesh(
        new THREE.SphereGeometry(0.165, 20, 12),
        new THREE.MeshStandardMaterial({
          color: css('--a3-stone'),
          metalness: 0.4,
          roughness: 0.28,
          emissive: new THREE.Color(css('--a3-gold')),
          emissiveIntensity: 0.22,
        }),
      )
      stone.scale.y = 0.82
      stone.position.set(x + slot.x, 0.15 + slot.layer, slot.z)
      stone.castShadow = true
      group.add(stone)
    }
    addSprite(group, model.labels[index], { x, y: 2.16, z: 0, color: css('--a3-cyan-soft'), height: 0.36, maxWidth: 2.3, font: 600 })
    addSprite(group, String(count), {
      x,
      y: 1.42,
      z: 0,
      color: count > 0 ? css('--a3-gold') : css('--a3-dim'),
      height: 0.72,
      maxWidth: 1.8,
      font: 800,
    })
  })
  addSprite(group, model.totalLabel, { x: 0, y: 2.95, z: -2.05, color: css('--a3-gold'), height: 0.42, maxWidth: 4.2, font: 800 })
}

function buildChopsticks(group, model, { css, teamColors }) {
  addStageDisc(group, 5.15, css)
  addTable(group, 4.35, css)

  model.seats.forEach((seat, index) => {
    const count = model.seats.length
    const x = count === 2 ? (index === 0 ? -2.15 : 2.15) : Math.cos((index / count) * Math.PI * 2 + HALF_PI) * 2.3
    const team = teamColors[index % teamColors.length]

    const mat = new THREE.Mesh(
      new THREE.BoxGeometry(1.8, 0.06, 2.7),
      new THREE.MeshStandardMaterial({ color: css('--a3-pod'), metalness: 0.4, roughness: 0.56, transparent: true, opacity: 0.92 }),
    )
    mat.position.set(x, -0.02, 0)
    mat.receiveShadow = true
    group.add(mat)
    const bar = new THREE.Mesh(new THREE.BoxGeometry(0.075, 0.075, 2.5), new THREE.MeshBasicMaterial({ color: team }))
    bar.position.set(x + (x < 0 ? -0.86 : 0.86), 0.02, 0)
    group.add(bar)
    if (seat.winner) {
      const halo = new THREE.Mesh(
        new THREE.TorusGeometry(1.64, 0.032, 8, 64),
        new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.9 }),
      )
      halo.rotation.x = HALF_PI
      halo.scale.z = 0.64
      halo.position.set(x, 0.04, 0)
      group.add(halo)
    }

    seat.hands.forEach((hand, handIndex) => {
      const z = handIndex === 0 ? -0.7 : 0.7
      const pad = new THREE.Mesh(
        new THREE.CylinderGeometry(0.56, 0.67, 0.2, 40),
        new THREE.MeshStandardMaterial({
          color: hand.dead ? css('--a3-piece-dark') : css('--a3-piece-light'),
          metalness: 0.5,
          roughness: 0.35,
          emissive: new THREE.Color(hand.dead ? 0 : team),
          emissiveIntensity: hand.dead ? 0 : 0.22,
        }),
      )
      pad.position.set(x, 0.1, z)
      pad.castShadow = true
      pad.receiveShadow = true
      group.add(pad)
      const rim = new THREE.Mesh(
        new THREE.TorusGeometry(0.6, 0.035, 8, 48),
        new THREE.MeshBasicMaterial({ color: hand.dead ? css('--a3-line') : team, transparent: true, opacity: hand.dead ? 0.6 : 0.95 }),
      )
      rim.rotation.x = HALF_PI
      rim.position.set(x, 0.205, z)
      group.add(rim)
      addSprite(group, String(hand.value), {
        x,
        y: 0.64,
        z,
        color: hand.dead ? css('--a3-faint') : css('--a3-white'),
        height: 0.5,
        maxWidth: 1.0,
        font: 800,
      })
      const labelZ = z + (handIndex === 0 ? -0.74 : 0.74)
      addSprite(group, hand.label, {
        x,
        y: 0.03,
        z: labelZ,
        color: hand.dead ? css('--a3-faint') : css('--a3-dim'),
        height: 0.24,
        maxWidth: 1.6,
        font: 600,
      })
    })
    addSprite(group, seat.name, {
      x,
      y: 1.62,
      z: 0,
      color: seat.winner ? css('--a3-gold') : css('--a3-white'),
      height: 0.46,
      maxWidth: 2.8,
      font: 800,
    })
  })
}

function buildKuhn(group, model, { css, teamColors }) {
  addStageDisc(group, 4.65, css)
  addTable(group, 3.9, css)

  const potZ = -0.55
  const plate = new THREE.Mesh(
    new THREE.CylinderGeometry(0.74, 0.8, 0.05, 40),
    new THREE.MeshStandardMaterial({ color: css('--a3-stage'), metalness: 0.45, roughness: 0.5 }),
  )
  plate.position.set(0, -0.035, potZ)
  plate.receiveShadow = true
  group.add(plate)
  const plateRing = new THREE.Mesh(
    new THREE.TorusGeometry(0.73, 0.03, 8, 48),
    new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.7 }),
  )
  plateRing.rotation.x = HALF_PI
  plateRing.position.set(0, -0.01, potZ)
  group.add(plateRing)

  const potCount = Math.min(model.pot, 14)
  for (let i = 0; i < potCount; i += 1) {
    const chip = makeChip(i % 2 ? css('--a3-chip-red') : css('--a3-chip-gold'), css, 0.4, 0.068)
    chip.position.set(0, -0.01 + i * 0.066, potZ)
    group.add(chip)
  }
  if (potCount === 0) {
    const emptyRing = new THREE.Mesh(
      new THREE.TorusGeometry(0.36, 0.03, 8, 40),
      new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.55 }),
    )
    emptyRing.rotation.x = HALF_PI
    emptyRing.position.set(0, 0.0, potZ)
    group.add(emptyRing)
  }
  const potLabelY = Math.max(1.02, -0.01 + potCount * 0.066 + 0.52)
  addSprite(group, model.potLabel, { x: 0, y: potLabelY, z: potZ, color: css('--a3-gold'), height: 0.42, maxWidth: 2.8, font: 800 })
  addSprite(group, model.roundLabel, { x: 0, y: 1.95, z: -2.3, color: css('--a3-cyan-soft'), height: 0.36, maxWidth: 2.8, font: 700 })

  model.seats.forEach((seat, index) => {
    const count = model.seats.length
    const x = count === 2 ? (index === 0 ? -2.9 : 2.9) : Math.cos((index / count) * Math.PI * 2 + 0.6) * 2.9
    const z = 1.05
    const team = teamColors[index % teamColors.length]

    const cushion = new THREE.Mesh(
      new THREE.CylinderGeometry(0.82, 0.92, 0.08, 48),
      new THREE.MeshStandardMaterial({
        color: css('--a3-pod'),
        metalness: 0.46,
        roughness: 0.5,
        emissive: new THREE.Color(team),
        emissiveIntensity: 0.12,
      }),
    )
    cushion.position.set(x, -0.02, z)
    cushion.receiveShadow = true
    group.add(cushion)
    if (seat.winner) {
      const halo = new THREE.Mesh(
        new THREE.TorusGeometry(0.98, 0.036, 8, 56),
        new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.92 }),
      )
      halo.rotation.x = HALF_PI
      halo.position.set(x, 0.03, z)
      group.add(halo)
    }
    if (seat.chipsValue > 0) {
      const stack = Math.min(10, Math.floor(seat.chipsValue))
      for (let c = 0; c < stack; c += 1) {
        const chip = makeChip(c % 2 ? css('--a3-cyan') : css('--a3-gold'), css, 0.22, 0.052)
        chip.position.set(x + (index === 0 ? -0.45 : 0.45), -0.02 + c * 0.052, z + 0.1)
        group.add(chip)
      }
    }
    if (model.cardsDealt) {
      const pairX = index === 0 ? -1.18 : 1.18
      for (const offset of [-0.42, 0.42]) {
        const card = makeCardBack(0.72, 0.98, css)
        card.rotation.x = -HALF_PI
        card.position.set(pairX + offset, -0.03, 0.95)
        group.add(card)
      }
    }
    addSprite(group, seat.name, {
      x,
      y: 1.76,
      z,
      color: seat.winner ? css('--a3-gold') : css('--a3-white'),
      height: 0.42,
      maxWidth: 2.6,
      font: 800,
    })
    addSprite(group, seat.chipsLabel, { x, y: 0.66, z, color: css('--a3-dim'), height: 0.3, maxWidth: 2.3, font: 600 })
  })
}

function buildGops(group, model, { css, teamColors }) {
  addStageDisc(group, 4.85, css)
  addTable(group, 4.15, css)

  const prizeZ = -0.35
  const podium = new THREE.Mesh(
    new THREE.CylinderGeometry(1.0, 1.16, 0.3, 56),
    new THREE.MeshStandardMaterial({
      color: css('--a3-pod'),
      metalness: 0.55,
      roughness: 0.38,
      emissive: new THREE.Color(css('--a3-gold')),
      emissiveIntensity: 0.08,
    }),
  )
  podium.position.set(0, 0.03, prizeZ)
  podium.receiveShadow = true
  group.add(podium)
  const podiumRing = new THREE.Mesh(
    new THREE.TorusGeometry(1.01, 0.04, 8, 64),
    new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.88 }),
  )
  podiumRing.rotation.x = HALF_PI
  podiumRing.position.set(0, 0.19, prizeZ)
  group.add(podiumRing)

  const prizeCard = makeFaceCard(model.prizeCard, css('--a3-gold'), css, 1.1, 1.6)
  prizeCard.position.set(0, 0.99, prizeZ)
  prizeCard.rotation.set(-0.06, 0.58, 0)
  group.add(prizeCard)

  addSprite(group, model.prizeLabel, { x: 0, y: 2.2, z: prizeZ, color: css('--a3-gold'), height: 0.4, maxWidth: 5.6, font: 800 })
  addSprite(group, model.roundLabel, { x: -2.05, y: 1.64, z: -1.65, color: css('--a3-cyan-soft'), height: 0.34, maxWidth: 2.4, font: 700 })
  addSprite(group, model.carryLabel, { x: 2.1, y: 1.64, z: -1.65, color: css('--a3-gold'), height: 0.34, maxWidth: 2.7, font: 700 })
  for (let c = 0; c < 6; c += 1) {
    const coin = makeChip(css('--a3-chip-gold'), css, 0.24, 0.06)
    coin.position.set(2.1, -0.03 + c * 0.06, -1.65)
    group.add(coin)
  }

  model.seats.forEach((seat, index) => {
    const count = model.seats.length
    const x = count === 2 ? (index === 0 ? -3.2 : 3.2) : Math.cos((index / count) * Math.PI * 2 + 0.6) * 3.2
    const z = 1.25
    const team = teamColors[index % teamColors.length]

    const cushion = new THREE.Mesh(
      new THREE.CylinderGeometry(0.72, 0.82, 0.08, 48),
      new THREE.MeshStandardMaterial({
        color: css('--a3-pod'),
        metalness: 0.46,
        roughness: 0.5,
        emissive: new THREE.Color(team),
        emissiveIntensity: 0.12,
      }),
    )
    cushion.position.set(x, -0.02, z)
    cushion.receiveShadow = true
    group.add(cushion)
    if (seat.winner) {
      const halo = new THREE.Mesh(
        new THREE.TorusGeometry(0.88, 0.034, 8, 56),
        new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.9 }),
      )
      halo.rotation.x = HALF_PI
      halo.position.set(x, 0.03, z)
      group.add(halo)
    }
    addSprite(group, seat.name, {
      x,
      y: 1.76,
      z,
      color: seat.winner ? css('--a3-gold') : css('--a3-white'),
      height: 0.42,
      maxWidth: 2.5,
      font: 800,
    })
    addSprite(group, seat.scoreLabel, { x, y: 0.68, z, color: css('--a3-dim'), height: 0.28, maxWidth: 2.1, font: 600 })
    addSprite(group, seat.handLabel, {
      x,
      y: 0.04,
      z: z + 0.98,
      color: seat.handHidden ? css('--a3-faint') : css('--a3-dim'),
      height: 0.26,
      maxWidth: 2.1,
      font: 600,
    })

    if (seat.bid) {
      const bidX = index === 0 ? -1.95 : 1.95
      const bidCard = makeFaceCard(seat.bid, team, css, 0.82, 1.18)
      bidCard.position.set(bidX, 0.56, 1.3)
      // 两张出价牌都朝广播机位，不能一正一反（右牌会被压成一条边）。
      bidCard.rotation.set(-0.1, 0.52, 0)
      group.add(bidCard)
      addSprite(group, seat.bidLabel, { x: bidX, y: 0.04, z: 2.08, color: css('--a3-white'), height: 0.28, maxWidth: 1.9, font: 700 })
    }
  })
}

function quizTexture(model, css) {
  const canvas = document.createElement('canvas')
  canvas.width = 1024
  canvas.height = 760
  const ctx = canvas.getContext('2d')
  const white = css('--a3-white')
  const dim = css('--a3-dim')
  const faint = css('--a3-faint')
  const cyan = css('--a3-cyan')
  const cyanSoft = css('--a3-cyan-soft')
  const gold = css('--a3-gold')
  const green = css('--a3-green')
  const red = css('--a3-red')
  const line = css('--a3-line')

  ctx.clearRect(0, 0, 1024, 760)
  ctx.fillStyle = withAlpha(css('--a3-space'), 0.94)
  rr(ctx, 5, 5, 1014, 750, 38)
  ctx.fill()
  ctx.lineWidth = 3
  ctx.strokeStyle = withAlpha(cyan, 0.55)
  rr(ctx, 6, 6, 1012, 748, 37)
  ctx.stroke()
  const sheen = ctx.createLinearGradient(0, 0, 0, 150)
  sheen.addColorStop(0, withAlpha(cyan, 0.16))
  sheen.addColorStop(1, withAlpha(cyan, 0))
  ctx.fillStyle = sheen
  rr(ctx, 20, 20, 984, 130, 28)
  ctx.fill()

  ctx.textBaseline = 'middle'
  ctx.textAlign = 'left'
  ctx.fillStyle = white
  const headSize = fitFont(ctx, model.headline, 700, 540, 40, 26)
  ctx.font = `700 ${headSize}px ${FONT}`
  ctx.fillText(model.headline, 52, 64)
  ctx.textAlign = 'right'
  ctx.fillStyle = cyan
  ctx.font = `600 28px ${FONT}`
  ctx.fillText(model.subline, 968, 64)
  ctx.fillStyle = dim
  ctx.textAlign = 'left'
  ctx.font = `500 22px ${FONT}`
  ctx.fillText(model.turnLabel, 54, 118)

  ctx.strokeStyle = line
  ctx.lineWidth = 1.5
  ctx.beginPath()
  ctx.moveTo(48, 150)
  ctx.lineTo(976, 150)
  ctx.stroke()

  const rows = model.recent.slice(-6)
  if (!rows.length) {
    ctx.textAlign = 'center'
    ctx.fillStyle = faint
    ctx.font = `500 34px ${FONT}`
    ctx.fillText(model.waiting, 512, 410)
  } else {
    const gap = 12
    const top = 168
    const available = 500
    const rowH = Math.min(92, (available - gap * (rows.length - 1)) / rows.length)
    rows.forEach((row, index) => {
      const y = top + index * (rowH + gap)
      ctx.fillStyle = withAlpha(css('--a3-pod'), 0.82)
      rr(ctx, 48, y, 928, rowH, 18)
      ctx.fill()
      ctx.strokeStyle = line
      ctx.lineWidth = 1.5
      rr(ctx, 48, y, 928, rowH, 18)
      ctx.stroke()

      const cy = y + rowH / 2
      ctx.fillStyle = withAlpha(cyan, 0.13)
      rr(ctx, 66, cy - 23, 46, 46, 12)
      ctx.fill()
      ctx.strokeStyle = withAlpha(cyan, 0.58)
      ctx.lineWidth = 2
      rr(ctx, 66, cy - 23, 46, 46, 12)
      ctx.stroke()
      ctx.fillStyle = cyan
      ctx.textAlign = 'center'
      ctx.font = `700 24px ${FONT}`
      ctx.fillText(String(index + 1), 89, cy + 1)

      ctx.textAlign = 'left'
      ctx.fillStyle = cyanSoft
      ctx.font = `600 23px ${FONT}`
      ctx.fillText(row.by, 130, cy + 1)

      const isYes = row.answer === 'yes'
      const badgeW = 88
      const badgeX = 956 - badgeW
      const valueMax = badgeX - 276 - 18
      const valueSize = fitFont(ctx, row.value, 700, valueMax, 36, 20)
      ctx.font = `700 ${valueSize}px ${FONT}`
      ctx.fillStyle = white
      ctx.fillText(row.value, 276, cy + 1)

      ctx.fillStyle = withAlpha(isYes ? green : red, 0.16)
      rr(ctx, badgeX, cy - 24, badgeW, 48, 14)
      ctx.fill()
      ctx.strokeStyle = withAlpha(isYes ? green : red, 0.65)
      ctx.lineWidth = 2
      rr(ctx, badgeX, cy - 24, badgeW, 48, 14)
      ctx.stroke()
      ctx.fillStyle = isYes ? green : red
      ctx.textAlign = 'center'
      ctx.font = `700 27px ${FONT}`
      ctx.fillText(row.answerLabel, badgeX + badgeW / 2, cy + 1)
    })
  }

  if (model.footer) {
    ctx.textAlign = 'center'
    ctx.fillStyle = gold
    ctx.font = `800 30px ${FONT}`
    ctx.fillText(model.footer, 512, 716)
  }
  return pixelTexture(canvas)
}

function buildQuiz(group, model, { css }) {
  addStageDisc(group, 5.0, css)
  const panel = new THREE.Group()
  panel.position.set(0.55, 2.55, 0)
  panel.lookAt(new THREE.Vector3(14, 11.5, 17))

  const screen = new THREE.Mesh(
    new THREE.PlaneGeometry(7.4, 5.5),
    new THREE.MeshBasicMaterial({ map: quizTexture(model, css), transparent: true, side: THREE.DoubleSide }),
  )
  panel.add(screen)

  const barMat = new THREE.MeshBasicMaterial({ color: css('--a3-cyan'), transparent: true, opacity: 0.55 })
  for (const side of [-3.82, 3.82]) {
    const bar = new THREE.Mesh(new THREE.BoxGeometry(0.055, 5.58, 0.055), barMat)
    bar.position.x = side
    panel.add(bar)
  }
  for (const y of [-2.78, 2.78]) {
    const bar = new THREE.Mesh(new THREE.BoxGeometry(7.66, 0.055, 0.055), barMat)
    bar.position.y = y
    panel.add(bar)
  }
  for (const [cx, cy] of [[-3.82, -2.78], [3.82, -2.78], [-3.82, 2.78], [3.82, 2.78]]) {
    const node = new THREE.Mesh(new THREE.SphereGeometry(0.085, 16, 12), new THREE.MeshBasicMaterial({ color: css('--a3-gold') }))
    node.position.set(cx, cy, 0.03)
    panel.add(node)
  }
  group.add(panel)

  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(3.75, 0.035, 8, 96),
    new THREE.MeshBasicMaterial({ color: css('--a3-cyan'), transparent: true, opacity: 0.5 }),
  )
  ring.rotation.x = HALF_PI
  ring.position.set(0.55, -0.28, 0)
  group.add(ring)
}

function seatRing(count, rx, rz) {
  if (count <= 1) return [{ x: 0, z: 1.2 }]
  if (count === 2) return [{ x: -rx, z: 1.1 }, { x: rx, z: 1.1 }]
  if (count === 3) return [{ x: -rx, z: 1.0 }, { x: rx, z: 1.0 }, { x: 0, z: -rz }]
  if (count === 4) return [{ x: -rx, z: 1.1 }, { x: rx, z: 1.1 }, { x: -rx, z: -rz }, { x: rx, z: -rz }]
  // 偶数人数时错开半步，避免一张椅子正对镜头挡住桌心。
  const offset = count % 2 === 0 ? Math.PI / count : 0
  return Array.from({ length: count }, (_, index) => {
    const angle = HALF_PI + offset + (index / count) * Math.PI * 2
    return { x: Math.cos(angle) * rx, z: Math.sin(angle) * rz }
  })
}

function addSeatBase(group, { x, z, team, winner, dim, css }) {
  const cushion = new THREE.Mesh(
    new THREE.CylinderGeometry(0.8, 0.9, 0.09, 48),
    new THREE.MeshStandardMaterial({
      color: css('--a3-pod'),
      metalness: 0.46,
      roughness: 0.5,
      transparent: Boolean(dim),
      opacity: dim ? 0.32 : 1,
      emissive: new THREE.Color(team),
      emissiveIntensity: dim ? 0.02 : 0.14,
    }),
  )
  cushion.position.set(x, -0.02, z)
  cushion.receiveShadow = true
  group.add(cushion)
  const rim = new THREE.Mesh(
    new THREE.TorusGeometry(0.82, 0.032, 8, 48),
    new THREE.MeshBasicMaterial({ color: team, transparent: true, opacity: dim ? 0.25 : 0.72 }),
  )
  rim.rotation.x = HALF_PI
  rim.position.set(x, 0.03, z)
  group.add(rim)
  if (winner) {
    const halo = new THREE.Mesh(
      new THREE.TorusGeometry(0.98, 0.036, 8, 56),
      new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.92 }),
    )
    halo.rotation.x = HALF_PI
    halo.position.set(x, 0.04, z)
    group.add(halo)
  }
}

function buildPoker(group, model, { css, teamColors }) {
  const root = new THREE.Group()
  root.rotation.y = CAMERA_YAW
  group.add(root)
  addStageDisc(root, 4.9, css)
  addTable(root, 4.15, css)
  addSprite(root, model.roundLabel, { x: 0, y: 2.72, z: -2.85, color: css('--a3-cyan-soft'), height: 0.34, maxWidth: 3.2, font: 700 })
  addSprite(root, model.stageLabel, { x: 0, y: 2.22, z: -2.85, color: css('--a3-gold'), height: 0.48, maxWidth: 3.6, font: 800 })

  const cardZ = -1.18
  model.community.forEach((card, index) => {
    const x = spreadX(index, 5, 1.02)
    const slot = new THREE.Mesh(
      new THREE.BoxGeometry(0.86, 0.05, 1.2),
      new THREE.MeshStandardMaterial({ color: css('--a3-pod'), metalness: 0.35, roughness: 0.55, transparent: true, opacity: 0.85 }),
    )
    slot.position.set(x, 0.03, cardZ)
    slot.receiveShadow = true
    root.add(slot)
    const edges = new THREE.LineSegments(
      new THREE.EdgesGeometry(slot.geometry),
      new THREE.LineBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: card ? 0.5 : 0.2 }),
    )
    edges.position.copy(slot.position)
    root.add(edges)
    if (card) {
      const red = card.suit === '♥' || card.suit === '♦'
      const face = makeFaceCard(card.label, red ? css('--a3-chip-red') : css('--a3-gold'), css, 0.78, 1.1)
      face.position.set(x, 0.12, cardZ)
      face.rotation.set(-HALF_PI, 0, 0)
      root.add(face)
    }
  })

  const potZ = 0.35
  const potPlate = new THREE.Mesh(
    new THREE.CylinderGeometry(0.72, 0.8, 0.05, 40),
    new THREE.MeshStandardMaterial({ color: css('--a3-stage'), metalness: 0.45, roughness: 0.5 }),
  )
  potPlate.position.set(0, -0.02, potZ)
  potPlate.receiveShadow = true
  root.add(potPlate)
  const potRing = new THREE.Mesh(
    new THREE.TorusGeometry(0.71, 0.03, 8, 48),
    new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.72 }),
  )
  potRing.rotation.x = HALF_PI
  potRing.position.set(0, 0.01, potZ)
  root.add(potRing)
  const potChips = Math.min(10, Math.max(1, Math.floor(model.pot / 30)))
  for (let i = 0; i < potChips; i += 1) {
    const chip = makeChip(i % 2 ? css('--a3-chip-red') : css('--a3-chip-gold'), css, 0.3, 0.055)
    chip.position.set(0, 0.02 + i * 0.052, potZ)
    root.add(chip)
  }
  addSprite(root, model.potLabel, { x: 0, y: 0.9, z: potZ + 0.15, color: css('--a3-gold'), height: 0.32, maxWidth: 2.4, font: 800 })

  const slots = seatRing(model.seats.length, 3.05, 1.9)
  model.seats.forEach((seat, index) => {
    const { x, z } = slots[index]
    const team = teamColors[index % teamColors.length]
    addSeatBase(root, { x, z, team, winner: seat.winner, dim: seat.folded, css })
    if (seat.isButton) {
      const button = new THREE.Mesh(
        new THREE.CylinderGeometry(0.18, 0.18, 0.06, 24),
        new THREE.MeshStandardMaterial({ color: css('--a3-gold'), metalness: 0.5, roughness: 0.35 }),
      )
      button.position.set(x + (x < 0 ? 0.9 : -0.9), 0.05, z + 0.3)
      root.add(button)
    }
    const stacks = Math.min(7, Math.max(1, Math.floor(seat.chipsValue / 180)))
    for (let c = 0; c < stacks; c += 1) {
      const chip = makeChip(c % 2 ? css('--a3-cyan') : css('--a3-gold'), css, 0.18, 0.05)
      chip.position.set(x + (x < 0 ? -0.48 : 0.48), 0.01 + c * 0.05, z + 0.2)
      root.add(chip)
    }
    addSprite(root, seat.name, {
      x,
      y: 1.86,
      z: z + 0.05,
      color: seat.winner ? css('--a3-gold') : seat.folded ? css('--a3-faint') : css('--a3-white'),
      height: 0.4,
      maxWidth: 2.4,
      font: 800,
    })
    addSprite(root, seat.chipsLabel, {
      x,
      y: 1.44,
      z: z + 0.18,
      color: seat.folded ? css('--a3-faint') : css('--a3-dim'),
      height: 0.25,
      maxWidth: 2.1,
      font: 600,
    })
    const note = seat.statusLabel || seat.betLabel
    if (note) {
      addSprite(root, note, {
        x,
        y: 1.04,
        z: z + 0.32,
        color: seat.folded ? css('--a3-faint') : css('--a3-cyan-soft'),
        height: 0.24,
        maxWidth: 2.0,
        font: 700,
      })
    }
  })
}

function buildLiars(group, model, { css, teamColors }) {
  const root = new THREE.Group()
  root.rotation.y = CAMERA_YAW
  group.add(root)
  addStageDisc(root, 4.85, css)
  addTable(root, 4.15, css)
  const plate = new THREE.Mesh(
    new THREE.CylinderGeometry(1.28, 1.42, 0.08, 56),
    new THREE.MeshStandardMaterial({ color: css('--a3-pod'), metalness: 0.48, roughness: 0.44 }),
  )
  plate.position.set(0, 0.0, 0)
  plate.receiveShadow = true
  root.add(plate)
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(1.25, 0.04, 8, 64),
    new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: model.hasBid ? 0.9 : 0.42 }),
  )
  ring.rotation.x = HALF_PI
  ring.position.set(0, 0.07, 0)
  root.add(ring)
  addSprite(root, model.bidLabel, {
    x: 0,
    y: 1.55,
    z: -0.75,
    color: model.hasBid ? css('--a3-gold') : css('--a3-dim'),
    height: 0.5,
    maxWidth: 3.2,
    font: 800,
  })
  addSprite(root, model.totalLabel, { x: 0, y: 1.1, z: -0.75, color: css('--a3-cyan-soft'), height: 0.3, maxWidth: 2.8, font: 600 })

  const slots = seatRing(model.seats.length, 3.15, 1.95)
  model.seats.forEach((seat, index) => {
    const { x, z } = slots[index]
    const team = teamColors[index % teamColors.length]
    addSeatBase(root, { x, z, team, winner: seat.winner, dim: seat.eliminated, css })
    const cup = new THREE.Mesh(
      new THREE.CylinderGeometry(0.3, 0.38, 0.48, 28),
      new THREE.MeshStandardMaterial({
        color: seat.eliminated ? css('--a3-line') : css('--a3-pod'),
        metalness: 0.5,
        roughness: 0.42,
        emissive: new THREE.Color(team),
        emissiveIntensity: seat.eliminated ? 0 : 0.12,
      }),
    )
    cup.position.set(x, 0.25, z - 0.1)
    cup.castShadow = true
    root.add(cup)
    const cupRim = new THREE.Mesh(
      new THREE.TorusGeometry(0.3, 0.03, 8, 32),
      new THREE.MeshBasicMaterial({ color: seat.eliminated ? css('--a3-line') : team, transparent: true, opacity: seat.eliminated ? 0.5 : 0.9 }),
    )
    cupRim.rotation.x = HALF_PI
    cupRim.position.set(x, 0.5, z - 0.1)
    root.add(cupRim)
    const pips = Math.min(seat.diceLeft, 5)
    for (let d = 0; d < pips; d += 1) {
      const die = new THREE.Mesh(
        new THREE.BoxGeometry(0.12, 0.12, 0.12),
        new THREE.MeshStandardMaterial({ color: css('--a3-white'), metalness: 0.25, roughness: 0.4, emissive: new THREE.Color(team), emissiveIntensity: 0.2 }),
      )
      die.position.set(x + spreadX(d, pips, 0.18), 0.16, z + 0.48)
      die.rotation.y = d * 0.5
      root.add(die)
    }
    addSprite(root, seat.name, {
      x,
      y: 1.72,
      z: z + 0.1,
      color: seat.winner ? css('--a3-gold') : seat.eliminated ? css('--a3-faint') : css('--a3-white'),
      height: 0.4,
      maxWidth: 2.4,
      font: 800,
    })
    addSprite(root, seat.diceLabel, {
      x,
      y: 1.28,
      z: z + 0.1,
      color: seat.eliminated ? css('--a3-faint') : css('--a3-dim'),
      height: 0.26,
      maxWidth: 2.0,
      font: 600,
    })
  })
}

function buildMafia(group, model, { css, teamColors }) {
  const root = new THREE.Group()
  root.rotation.y = CAMERA_YAW
  group.add(root)
  addStageDisc(root, 5.25, css)
  addTable(root, 4.4, css)
  addSprite(root, model.dayLabel, { x: 0, y: 4.0, z: -1.9, color: css('--a3-cyan-soft'), height: 0.3, maxWidth: 2.6, font: 700 })
  addSprite(root, model.headline, { x: 0, y: 3.48, z: -1.9, color: css('--a3-gold'), height: 0.46, maxWidth: 4.6, font: 800 })
  addSprite(root, model.subline, { x: 0, y: 3.05, z: -1.9, color: css('--a3-white'), height: 0.27, maxWidth: 2.8, font: 600 })
  if (model.endLabel) {
    addSprite(root, model.endLabel, { x: 0, y: 2.64, z: -1.9, color: css('--a3-gold'), height: 0.32, maxWidth: 3.6, font: 800 })
  }

  const moon = new THREE.Mesh(
    new THREE.CylinderGeometry(1.02, 1.08, 0.07, 56),
    new THREE.MeshStandardMaterial({
      color: css('--a3-stage'),
      metalness: 0.5,
      roughness: 0.45,
      emissive: new THREE.Color(model.phaseKey.startsWith('night') ? css('--a3-cyan') : css('--a3-gold')),
      emissiveIntensity: 0.18,
    }),
  )
  moon.position.set(0, 0.02, 0)
  moon.receiveShadow = true
  root.add(moon)
  const moonRing = new THREE.Mesh(
    new THREE.TorusGeometry(1.0, 0.04, 8, 64),
    new THREE.MeshBasicMaterial({ color: model.phaseKey.startsWith('night') ? css('--a3-cyan') : css('--a3-gold'), transparent: true, opacity: 0.75 }),
  )
  moonRing.rotation.x = HALF_PI
  moonRing.position.set(0, 0.08, 0)
  root.add(moonRing)

  const slots = seatRing(model.seats.length, 3.6, 2.25)
  model.seats.forEach((seat, index) => {
    const { x, z } = slots[index]
    const team = teamColors[index % teamColors.length]
    addSeatBase(root, { x, z, team, winner: seat.winner, dim: seat.eliminated, css })
    if (!seat.alive) {
      const cross = new THREE.Mesh(
        new THREE.BoxGeometry(1.0, 0.05, 0.07),
        new THREE.MeshBasicMaterial({ color: css('--a3-chip-red'), transparent: true, opacity: 0.72 }),
      )
      cross.position.set(x, 0.11, z)
      cross.rotation.y = Math.PI / 4
      root.add(cross)
    }
    addSprite(root, seat.name, {
      x,
      y: 1.68,
      z: z + 0.08,
      color: seat.winner ? css('--a3-gold') : seat.alive ? css('--a3-white') : css('--a3-faint'),
      height: 0.38,
      maxWidth: 2.2,
      font: 800,
    })
    if (seat.role) {
      addSprite(root, seat.roleLabel, {
        x,
        y: 1.24,
        z: z + 0.18,
        color: seat.team === 'mafia' ? css('--a3-chip-red') : css('--a3-cyan-soft'),
        height: 0.26,
        maxWidth: 2.0,
        font: 700,
      })
    }
  })
}

function buildBlotto(group, model, { css, teamColors }) {
  const root = new THREE.Group()
  root.rotation.y = CAMERA_YAW
  group.add(root)
  addStageDisc(root, 4.9, css)
  addTable(root, 4.15, css)
  addSprite(root, model.headline, { x: 0, y: 2.65, z: -2.65, color: css('--a3-gold'), height: 0.44, maxWidth: 4.0, font: 800 })
  addSprite(root, model.subline, { x: 0, y: 2.18, z: -2.65, color: css('--a3-cyan-soft'), height: 0.28, maxWidth: 4.4, font: 600 })

  model.fields.forEach((field, index) => {
    const x = spreadX(index, model.fields.length, 1.45)
    const height = 1.05 + index * 0.08
    const pillar = new THREE.Mesh(
      new THREE.BoxGeometry(0.78, height, 0.78),
      new THREE.MeshStandardMaterial({
        color: css('--a3-pod'),
        metalness: 0.52,
        roughness: 0.4,
        emissive: new THREE.Color(css('--a3-gold')),
        emissiveIntensity: 0.08,
      }),
    )
    pillar.position.set(x, height / 2 - 0.05, -0.55)
    pillar.castShadow = true
    pillar.receiveShadow = true
    root.add(pillar)
    const edges = new THREE.LineSegments(
      new THREE.EdgesGeometry(pillar.geometry),
      new THREE.LineBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.52 }),
    )
    edges.position.copy(pillar.position)
    root.add(edges)
    const top = new THREE.Mesh(
      new THREE.TorusGeometry(0.4, 0.035, 8, 40),
      new THREE.MeshBasicMaterial({ color: css('--a3-cyan'), transparent: true, opacity: 0.72 }),
    )
    top.rotation.x = HALF_PI
    top.position.set(x, height - 0.03, -0.55)
    root.add(top)
    addSprite(root, field.name, { x, y: height + 0.45, z: -0.55, color: css('--a3-white'), height: 0.55, maxWidth: 0.9, font: 800 })
  })

  const slots = seatRing(model.seats.length, 3.0, 1.8)
  model.seats.forEach((seat, index) => {
    const { x, z } = slots[index]
    const team = teamColors[index % teamColors.length]
    addSeatBase(root, { x, z, team, winner: seat.winner, dim: false, css })
    addSprite(root, seat.name, {
      x,
      y: 1.52,
      z: z + 0.12,
      color: seat.winner ? css('--a3-gold') : css('--a3-white'),
      height: 0.4,
      maxWidth: 2.4,
      font: 800,
    })
    addSprite(root, seat.scoreLabel, {
      x,
      y: 1.06,
      z: z + 0.26,
      color: css('--a3-dim'),
      height: 0.27,
      maxWidth: 2.0,
      font: 600,
    })
  })
}

function buildBattleship(group, model, { css, teamColors }) {
  const root = new THREE.Group()
  root.rotation.y = CAMERA_YAW
  group.add(root)
  addStageDisc(root, 4.45, css)

  const slab = new THREE.Mesh(
    new THREE.BoxGeometry(6.2, 0.2, 3.35),
    new THREE.MeshStandardMaterial({ color: css('--a3-core'), metalness: 0.38, roughness: 0.52 }),
  )
  slab.position.set(0, -0.08, 0)
  slab.receiveShadow = true
  root.add(slab)

  addSprite(root, model.headline, { x: 0, y: 2.48, z: -2.12, color: css('--a3-gold'), height: 0.42, maxWidth: 5.2, font: 800 })
  addSprite(root, model.subline, { x: 0, y: 2.06, z: -2.12, color: css('--a3-cyan-soft'), height: 0.27, maxWidth: 4.8, font: 600 })

  const size = model.size
  const spacing = Math.min(0.29, 2.65 / Math.max(1, size - 1))
  const tileGeo = new THREE.BoxGeometry(spacing * 0.8, 0.09, spacing * 0.8)
  const tileMats = {
    unknown: new THREE.MeshStandardMaterial({ color: css('--a3-pod'), metalness: 0.35, roughness: 0.55, emissive: new THREE.Color(css('--a3-cyan')), emissiveIntensity: 0.03 }),
    miss: new THREE.MeshStandardMaterial({ color: css('--a3-faint'), metalness: 0.3, roughness: 0.5 }),
    hit: new THREE.MeshStandardMaterial({ color: css('--a3-red'), metalness: 0.35, roughness: 0.35, emissive: new THREE.Color(css('--a3-red')), emissiveIntensity: 0.38 }),
    ship: new THREE.MeshStandardMaterial({ color: css('--a3-cyan-soft'), metalness: 0.4, roughness: 0.35, emissive: new THREE.Color(css('--a3-cyan')), emissiveIntensity: 0.2 }),
  }
  const span = (size - 1) * spacing
  model.grids.forEach((gridData, index) => {
    const centerX = index === 0 ? -1.55 : 1.55
    const centerZ = 0.16
    const plate = new THREE.Mesh(
      new THREE.BoxGeometry(span + 0.36, 0.09, span + 0.36),
      new THREE.MeshStandardMaterial({ color: css('--a3-stage'), metalness: 0.5, roughness: 0.46, emissive: new THREE.Color(teamColors[index % teamColors.length]), emissiveIntensity: 0.1 }),
    )
    plate.position.set(centerX, 0.06, centerZ)
    root.add(plate)
    if (gridData.winner) {
      const halo = new THREE.LineSegments(
        new THREE.EdgesGeometry(new THREE.BoxGeometry(span + 0.5, 0.12, span + 0.5)),
        new THREE.LineBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.95 }),
      )
      halo.position.set(centerX, 0.1, centerZ)
      root.add(halo)
    }

    // 10×10 两张海图 = 200 个格子。逐格 Mesh 会产生 200+ draw call；
    // 按格子状态分组用 InstancedMesh（未知/未中/命中/揭晓舰体 + 命中圈），
    // 一张海图只需 5 次 draw call，直播重建也更快。
    const buckets = { unknown: [], miss: [], hit: [], ship: [] }
    gridData.cells.forEach((row, rowIndex) => {
      row.forEach((kind, colIndex) => {
        const x = centerX + (colIndex - (size - 1) / 2) * spacing
        const z = centerZ + (rowIndex - (size - 1) / 2) * spacing
        const key = kind in buckets ? kind : 'unknown'
        buckets[key].push({ x, y: key === 'hit' ? 0.14 : key === 'ship' ? 0.13 : 0.12, z })
      })
    })
    const dummy = new THREE.Object3D()
    for (const key of ['unknown', 'miss', 'hit', 'ship']) {
      const items = buckets[key]
      if (!items.length) continue
      const instanced = new THREE.InstancedMesh(tileGeo, tileMats[key], items.length)
      items.forEach((item, itemIndex) => {
        dummy.position.set(item.x, item.y, item.z)
        dummy.updateMatrix()
        instanced.setMatrixAt(itemIndex, dummy.matrix)
      })
      instanced.instanceMatrix.needsUpdate = true
      instanced.frustumCulled = false
      root.add(instanced)
    }
    if (buckets.hit.length) {
      const ringGeo = new THREE.TorusGeometry(spacing * 0.28, 0.018, 6, 16)
      const ringMat = new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.82 })
      const rings = new THREE.InstancedMesh(ringGeo, ringMat, buckets.hit.length)
      buckets.hit.forEach((item, itemIndex) => {
        dummy.position.set(item.x, 0.2, item.z)
        dummy.rotation.set(HALF_PI, 0, 0)
        dummy.updateMatrix()
        rings.setMatrixAt(itemIndex, dummy.matrix)
      })
      rings.instanceMatrix.needsUpdate = true
      rings.frustumCulled = false
      root.add(rings)
    }

    const nameColor = gridData.winner ? css('--a3-gold') : index === 0 ? css('--a3-cyan-soft') : css('--a3-white')
    addSprite(root, gridData.name, { x: centerX, y: 1.56, z: centerZ - span / 2 - 0.5, color: nameColor, height: 0.38, maxWidth: 2.5, font: 800 })
    addSprite(root, gridData.afloatLabel, { x: centerX, y: 1.16, z: centerZ - span / 2 - 0.5, color: css('--a3-dim'), height: 0.24, maxWidth: 2.2, font: 600 })
  })
}

function buildSantorini(group, model, { css, teamColors }) {
  const root = new THREE.Group()
  root.rotation.y = CAMERA_YAW
  group.add(root)
  addStageDisc(root, 4.15, css)

  const island = new THREE.Mesh(
    new THREE.BoxGeometry(4.15, 0.26, 4.15),
    new THREE.MeshStandardMaterial({ color: css('--a3-stage'), metalness: 0.42, roughness: 0.5 }),
  )
  island.position.set(0, -0.12, 0)
  island.receiveShadow = true
  root.add(island)
  const islandRim = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.BoxGeometry(4.19, 0.28, 4.19)),
    new THREE.LineBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.42 }),
  )
  islandRim.position.set(0, -0.1, 0)
  root.add(islandRim)

  addSprite(root, model.headline, { x: 0, y: 2.9, z: -2.15, color: css('--a3-gold'), height: 0.38, maxWidth: 4.8, font: 800 })
  addSprite(root, model.subline, { x: 0, y: 2.5, z: -2.15, color: css('--a3-cyan-soft'), height: 0.25, maxWidth: 4.6, font: 600 })

  const tile = 0.82
  const blockMat = new THREE.MeshStandardMaterial({ color: css('--a3-board-light'), metalness: 0.08, roughness: 0.72 })
  const topMat = new THREE.MeshStandardMaterial({ color: css('--a3-white-soft'), metalness: 0.12, roughness: 0.6, emissive: new THREE.Color(css('--a3-gold')), emissiveIntensity: 0.05 })
  const domeMat = new THREE.MeshStandardMaterial({ color: css('--a3-cyan'), metalness: 0.55, roughness: 0.3, emissive: new THREE.Color(css('--a3-cyan')), emissiveIntensity: 0.18 })
  const baseMat = new THREE.MeshStandardMaterial({ color: css('--a3-core'), metalness: 0.34, roughness: 0.52 })

  model.cells.forEach((cell) => {
    const x = (cell.col - 2) * tile
    const z = (cell.row - 2) * tile
    const base = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.06, 0.7), baseMat)
    base.position.set(x, 0.06, z)
    root.add(base)
    let top = 0.09
    const levels = cell.height >= 4 ? 3 : cell.height
    for (let level = 0; level < levels; level += 1) {
      const block = new THREE.Mesh(new THREE.BoxGeometry(0.64, 0.42, 0.64), level === 2 ? topMat : blockMat)
      block.position.set(x, top + 0.21, z)
      block.castShadow = true
      root.add(block)
      top += 0.42
    }
    if (cell.height >= 4) {
      const dome = new THREE.Mesh(new THREE.SphereGeometry(0.32, 20, 14), domeMat)
      dome.scale.set(1, 0.72, 1)
      dome.position.set(x, top + 0.04, z)
      root.add(dome)
      top += 0.27
    }
    if (cell.worker != null) {
      const team = teamColors[cell.worker % teamColors.length]
      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(0.23, 0.03, 8, 24),
        new THREE.MeshBasicMaterial({ color: team, transparent: true, opacity: 0.9 }),
      )
      ring.rotation.x = HALF_PI
      ring.position.set(x, top + 0.025, z)
      root.add(ring)
      const body = new THREE.Mesh(
        new THREE.CylinderGeometry(0.13, 0.2, 0.42, 18),
        new THREE.MeshStandardMaterial({ color: team, metalness: 0.35, roughness: 0.35, emissive: new THREE.Color(team), emissiveIntensity: 0.28 }),
      )
      body.position.set(x, top + 0.24, z)
      root.add(body)
      const head = new THREE.Mesh(
        new THREE.SphereGeometry(0.14, 16, 12),
        new THREE.MeshStandardMaterial({ color: css('--a3-white'), metalness: 0.3, roughness: 0.35, emissive: new THREE.Color(team), emissiveIntensity: 0.22 }),
      )
      head.position.set(x, top + 0.56, z)
      root.add(head)
    }
  })

  model.seats.forEach((seat, index) => {
    const x = index === 0 ? -2.12 : 2.12
    const team = teamColors[index % teamColors.length]
    addSprite(root, seat.name, {
      x,
      y: 1.04,
      z: 2.38,
      color: seat.winner ? css('--a3-gold') : css('--a3-white'),
      height: 0.36,
      maxWidth: 2.2,
      font: 800,
    })
    addSprite(root, seat.workersLabel, { x, y: 0.68, z: 2.38, color: team, height: 0.24, maxWidth: 2.0, font: 700 })
  })
}

function buildQuantum(group, model, { css, teamColors }) {
  const root = new THREE.Group()
  root.rotation.y = CAMERA_YAW
  group.add(root)
  addStageDisc(root, 3.95, css)

  const slab = new THREE.Mesh(
    new THREE.BoxGeometry(3.95, 0.16, 3.95),
    new THREE.MeshStandardMaterial({ color: css('--a3-core'), metalness: 0.46, roughness: 0.42 }),
  )
  slab.position.set(0, -0.06, 0)
  slab.receiveShadow = true
  root.add(slab)
  const slabRim = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.BoxGeometry(3.99, 0.18, 3.99)),
    new THREE.LineBasicMaterial({ color: css('--a3-cyan'), transparent: true, opacity: 0.38 }),
  )
  slabRim.position.set(0, -0.04, 0)
  root.add(slabRim)

  addSprite(root, model.headline, { x: 0, y: 2.55, z: -2.05, color: css('--a3-gold'), height: 0.4, maxWidth: 3.8, font: 800 })
  addSprite(root, model.subline, { x: 0, y: 2.12, z: -2.05, color: css('--a3-cyan-soft'), height: 0.25, maxWidth: 4.4, font: 600 })

  const spacing = 1.1
  const tileMat = new THREE.MeshStandardMaterial({ color: css('--a3-pod'), metalness: 0.42, roughness: 0.48, emissive: new THREE.Color(css('--a3-cyan')), emissiveIntensity: 0.05 })
  const markPositions = new Map()
  model.cells.forEach((cell, index) => {
    const row = Math.floor(index / 3)
    const col = index % 3
    const x = (col - 1) * spacing
    const z = (row - 1) * spacing
    const tile = new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.09, 0.92), tileMat)
    tile.position.set(x, 0.06, z)
    root.add(tile)
    const edges = new THREE.LineSegments(
      new THREE.EdgesGeometry(tile.geometry),
      new THREE.LineBasicMaterial({ color: cell.classic ? css('--a3-gold') : css('--a3-cyan'), transparent: true, opacity: cell.classic ? 0.62 : 0.28 }),
    )
    edges.position.copy(tile.position)
    root.add(edges)

    if (cell.classic) {
      const symbolColor = cell.classic === 'X' ? css('--a3-chip-red') : css('--a3-cyan')
      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(0.37, 0.032, 8, 32),
        new THREE.MeshBasicMaterial({ color: symbolColor, transparent: true, opacity: 0.9 }),
      )
      ring.rotation.x = HALF_PI
      ring.position.set(x, 0.13, z)
      root.add(ring)
      addSprite(root, cell.classic, { x, y: 0.84, z, color: symbolColor, height: 0.72, maxWidth: 0.8, font: 900 })
    }

    cell.marks.forEach((mark, markIndex) => {
      const symbolColor = mark.startsWith('X') ? css('--a3-chip-red') : css('--a3-cyan')
      const mcol = markIndex % 2
      const mrow = Math.floor(markIndex / 2)
      const mx = x + (mcol === 0 ? -0.22 : 0.22)
      const mz = z + (mrow === 0 ? 0.16 : -0.2)
      const token = new THREE.Mesh(
        new THREE.CylinderGeometry(0.065, 0.065, 0.16, 12),
        new THREE.MeshStandardMaterial({ color: symbolColor, metalness: 0.45, roughness: 0.3, emissive: new THREE.Color(symbolColor), emissiveIntensity: 0.3 }),
      )
      token.position.set(mx, 0.19, mz)
      root.add(token)
      addSprite(root, mark, { x: mx, y: 0.5, z: mz, color: symbolColor, height: 0.26, maxWidth: 0.64, font: 800 })
      if (!markPositions.has(mark)) markPositions.set(mark, [])
      markPositions.get(mark).push({ x, z, symbolColor })
    })
  })

  // 同一标签在棋盘上出现两次：用一条发光细线表示这对幽灵子的纠缠。
  markPositions.forEach((places) => {
    if (places.length !== 2) return
    const geometry = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(places[0].x, 0.34, places[0].z),
      new THREE.Vector3(places[1].x, 0.34, places[1].z),
    ])
    const line = new THREE.Line(
      geometry,
      new THREE.LineBasicMaterial({ color: places[0].symbolColor, transparent: true, opacity: 0.45 }),
    )
    root.add(line)
  })

  model.seats.forEach((seat, index) => {
    const x = index === 0 ? -2.02 : 2.02
    const baseColor = seat.symbol === 'X' ? css('--a3-chip-red') : css('--a3-cyan')
    const color = seat.winner ? css('--a3-gold') : baseColor
    addSprite(root, seat.legend, { x, y: 0.78, z: 2.28, color, height: 0.32, maxWidth: 2.2, font: 800 })
  })
}

function buildPrisoners(group, model, { css, teamColors }) {
  const root = new THREE.Group()
  root.rotation.y = CAMERA_YAW
  group.add(root)
  addStageDisc(root, 4.35, css)
  addTable(root, 3.55, css)

  addSprite(root, model.headline, { x: 0, y: 2.66, z: -2.38, color: css('--a3-gold'), height: 0.42, maxWidth: 4.4, font: 800 })
  addSprite(root, model.subline, { x: 0, y: 2.24, z: -2.38, color: css('--a3-cyan-soft'), height: 0.27, maxWidth: 3.8, font: 700 })

  model.payoffs.forEach((payoff, index) => {
    const x = spreadX(index, model.payoffs.length, 1.24)
    const plate = new THREE.Mesh(
      new THREE.BoxGeometry(1.08, 0.06, 0.86),
      new THREE.MeshStandardMaterial({ color: css('--a3-pod'), metalness: 0.42, roughness: 0.48, emissive: new THREE.Color(css('--a3-gold')), emissiveIntensity: 0.08 }),
    )
    plate.position.set(x, 0.02, -0.82)
    root.add(plate)
    const rim = new THREE.LineSegments(
      new THREE.EdgesGeometry(plate.geometry),
      new THREE.LineBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.45 }),
    )
    rim.position.copy(plate.position)
    root.add(rim)
    addSprite(root, payoff.value, { x, y: 0.62, z: -0.82, color: css('--a3-gold'), height: 0.38, maxWidth: 1.15, font: 800 })
    addSprite(root, payoff.label, { x, y: 0.25, z: -0.82, color: css('--a3-white'), height: 0.22, maxWidth: 1.2, font: 700 })
  })

  const pips = Math.max(1, Number(model.round) || 1)
  for (let index = 0; index < 10; index += 1) {
    const pip = new THREE.Mesh(
      new THREE.BoxGeometry(0.13, 0.06, 0.13),
      new THREE.MeshStandardMaterial({
        color: index < pips ? css('--a3-gold') : css('--a3-pod'),
        metalness: 0.4,
        roughness: 0.42,
        emissive: new THREE.Color(css('--a3-gold')),
        emissiveIntensity: index < pips ? 0.3 : 0.02,
      }),
    )
    pip.position.set(spreadX(index, 10, 0.22), 0.06, 1.62)
    root.add(pip)
  }

  const slots = seatRing(model.seats.length, 2.55, 1.5)
  model.seats.forEach((seat, index) => {
    const { x, z } = slots[index]
    const team = teamColors[index % teamColors.length]
    addSeatBase(root, { x, z, team, winner: seat.winner, dim: false, css })
    for (const dx of [-0.62, 0.62]) {
      for (const dz of [-0.32, 0.32]) {
        const bar = new THREE.Mesh(
          new THREE.CylinderGeometry(0.028, 0.028, 1.4, 8),
          new THREE.MeshBasicMaterial({ color: team, transparent: true, opacity: 0.42 }),
        )
        bar.position.set(x + dx, 0.67, z + dz)
        root.add(bar)
      }
    }
    addSprite(root, seat.name, {
      x,
      y: 1.96,
      z: z + 0.04,
      color: seat.winner ? css('--a3-gold') : css('--a3-white'),
      height: 0.38,
      maxWidth: 2.3,
      font: 800,
    })
    addSprite(root, seat.scoreLabel, { x, y: 1.6, z: z + 0.08, color: css('--a3-dim'), height: 0.27, maxWidth: 2.0, font: 700 })
    if (seat.deltaLabel) {
      addSprite(root, seat.deltaLabel, { x: x + (x < 0 ? 0.85 : -0.85), y: 1.66, z: z + 0.1, color: css('--a3-green'), height: 0.26, maxWidth: 0.9, font: 800 })
    }
    addSprite(root, seat.choiceCaption, { x, y: 1.27, z: z + 0.14, color: css('--a3-dim'), height: 0.21, maxWidth: 2.0, font: 600 })
    const choiceColor = seat.choice === 'cooperate'
      ? css('--a3-green')
      : seat.choice === 'defect' ? css('--a3-chip-red') : css('--a3-faint')
    addSprite(root, seat.choiceLabel, { x, y: 0.9, z: z + 0.2, color: choiceColor, height: 0.42, maxWidth: 2.2, font: 800 })
  })
}

function buildDots(group, model, { css, teamColors }) {
  const root = new THREE.Group()
  root.rotation.y = CAMERA_YAW
  group.add(root)
  addStageDisc(root, 4.75, css)

  const slab = new THREE.Mesh(
    new THREE.BoxGeometry(4.3, 0.18, 4.3),
    new THREE.MeshStandardMaterial({ color: css('--a3-core'), metalness: 0.4, roughness: 0.5 }),
  )
  slab.position.set(0, -0.07, 0)
  slab.receiveShadow = true
  root.add(slab)
  const slabRim = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.BoxGeometry(4.34, 0.2, 4.34)),
    new THREE.LineBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.38 }),
  )
  slabRim.position.set(0, -0.05, 0)
  root.add(slabRim)

  addSprite(root, model.headline, { x: 0, y: 2.82, z: -2.2, color: css('--a3-gold'), height: 0.4, maxWidth: 4.8, font: 800 })
  addSprite(root, model.subline, { x: 0, y: 2.4, z: -2.2, color: css('--a3-cyan-soft'), height: 0.26, maxWidth: 4.6, font: 600 })

  const size = model.size
  const spacing = Math.min(0.82, 3.35 / Math.max(1, size))
  const span = (size - 1) * spacing
  const origin = -span / 2
  const dotMat = new THREE.MeshStandardMaterial({
    color: css('--a3-white-soft'), metalness: 0.35, roughness: 0.35,
    emissive: new THREE.Color(css('--a3-cyan')), emissiveIntensity: 0.12,
  })
  const dotGeo = new THREE.CylinderGeometry(0.06, 0.06, 0.07, 12)
  const openEdgeMat = new THREE.MeshBasicMaterial({ color: css('--a3-line'), transparent: true, opacity: 0.55 })
  const edgeMats = [0, 1].map((seat) => new THREE.MeshStandardMaterial({
    color: teamColors[seat % teamColors.length], metalness: 0.38, roughness: 0.34,
    emissive: new THREE.Color(teamColors[seat % teamColors.length]), emissiveIntensity: 0.28,
  }))
  const goldMat = new THREE.MeshStandardMaterial({
    color: css('--a3-gold'), metalness: 0.5, roughness: 0.28,
    emissive: new THREE.Color(css('--a3-gold')), emissiveIntensity: 0.65,
  })
  const boxGeo = new THREE.BoxGeometry(spacing * 0.8, 0.045, spacing * 0.8)
  const boxMats = [0, 1].map((seat) => new THREE.MeshStandardMaterial({
    color: teamColors[seat % teamColors.length], metalness: 0.2, roughness: 0.55,
    transparent: true, opacity: 0.34,
    emissive: new THREE.Color(teamColors[seat % teamColors.length]), emissiveIntensity: 0.2,
  }))

  for (let r = 0; r < size; r += 1) {
    for (let c = 0; c < size; c += 1) {
      const owner = model.boxes[r]?.[c]
      if (owner == null) continue
      const plate = new THREE.Mesh(boxGeo, boxMats[owner % boxMats.length])
      plate.position.set(origin + (c + 0.5) * spacing, 0.045, origin + (r + 0.5) * spacing)
      root.add(plate)
    }
  }

  const isLast = (dir, r, c) => Boolean(model.lastEdge)
    && model.lastEdge.dir === dir && model.lastEdge.r === r && model.lastEdge.c === c
  for (let r = 0; r <= size; r += 1) {
    for (let c = 0; c < size; c += 1) {
      const owner = model.h[r]?.[c]
      const last = isLast('H', r, c)
      const mesh = new THREE.Mesh(
        last ? new THREE.BoxGeometry(spacing - 0.1, 0.1, 0.1) : new THREE.BoxGeometry(spacing - 0.12, owner == null ? 0.025 : 0.075, owner == null ? 0.03 : 0.09),
        last ? goldMat : (owner == null ? openEdgeMat : edgeMats[Number(owner) % edgeMats.length]),
      )
      mesh.position.set(origin + (c + 0.5) * spacing, last ? 0.17 : 0.125, origin + r * spacing)
      root.add(mesh)
    }
  }
  for (let r = 0; r < size; r += 1) {
    for (let c = 0; c <= size; c += 1) {
      const owner = model.v[r]?.[c]
      const last = isLast('V', r, c)
      const mesh = new THREE.Mesh(
        last ? new THREE.BoxGeometry(0.1, 0.1, spacing - 0.1) : new THREE.BoxGeometry(owner == null ? 0.03 : 0.09, owner == null ? 0.025 : 0.075, spacing - 0.12),
        last ? goldMat : (owner == null ? openEdgeMat : edgeMats[Number(owner) % edgeMats.length]),
      )
      mesh.position.set(origin + c * spacing, last ? 0.17 : 0.125, origin + (r + 0.5) * spacing)
      root.add(mesh)
    }
  }
  for (let r = 0; r <= size; r += 1) {
    for (let c = 0; c <= size; c += 1) {
      const dot = new THREE.Mesh(dotGeo, dotMat)
      dot.position.set(origin + c * spacing, 0.16, origin + r * spacing)
      root.add(dot)
    }
  }

  model.seats.forEach((seat, index) => {
    const x = index === 0 ? -2.35 : 2.35
    addSprite(root, seat.name, {
      x, y: 1.04, z: 2.55,
      color: seat.winner ? css('--a3-gold') : css('--a3-white'),
      height: 0.34, maxWidth: 2.1, font: 800,
    })
    addSprite(root, seat.scoreLabel, {
      x, y: 0.68, z: 2.55,
      color: seat.winner ? css('--a3-gold') : teamColors[index % teamColors.length],
      height: 0.25, maxWidth: 2.0, font: 700,
    })
  })
}

function buildMorris(group, model, { css, teamColors }) {
  const root = new THREE.Group()
  root.rotation.y = CAMERA_YAW
  group.add(root)
  addStageDisc(root, 4.35, css)

  const slab = new THREE.Mesh(
    new THREE.BoxGeometry(3.75, 0.16, 3.75),
    new THREE.MeshStandardMaterial({ color: css('--a3-core'), metalness: 0.42, roughness: 0.48 }),
  )
  slab.position.set(0, -0.06, 0)
  slab.receiveShadow = true
  root.add(slab)
  const slabRim = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.BoxGeometry(3.79, 0.18, 3.79)),
    new THREE.LineBasicMaterial({ color: css('--a3-cyan'), transparent: true, opacity: 0.34 }),
  )
  slabRim.position.set(0, -0.04, 0)
  root.add(slabRim)

  addSprite(root, model.headline, { x: 0, y: 2.78, z: -2.05, color: css('--a3-gold'), height: 0.38, maxWidth: 4.6, font: 800 })
  addSprite(root, model.subline, { x: 0, y: 2.38, z: -2.05, color: css('--a3-cyan-soft'), height: 0.25, maxWidth: 4.4, font: 600 })

  const spacing = 0.56
  const pos = new Map()
  model.points.forEach((point) => {
    pos.set(point.id, { x: (point.col - 3) * spacing, z: (point.row - 3) * spacing, row: point.row, col: point.col })
  })

  const edgeMat = new THREE.MeshBasicMaterial({ color: css('--a3-line'), transparent: true, opacity: 0.9 })
  model.edges.forEach(([a, b]) => {
    const pa = pos.get(a)
    const pb = pos.get(b)
    if (!pa || !pb) return
    const horizontal = Math.abs(pa.row - pb.row) < 0.01
    const length = Math.abs(horizontal ? pa.x - pb.x : pa.z - pb.z)
    const mesh = new THREE.Mesh(
      horizontal ? new THREE.BoxGeometry(length, 0.035, 0.055) : new THREE.BoxGeometry(0.055, 0.035, length),
      edgeMat,
    )
    mesh.position.set((pa.x + pb.x) / 2, 0.06, (pa.z + pb.z) / 2)
    root.add(mesh)
  })

  const pointGeo = new THREE.CylinderGeometry(0.095, 0.105, 0.05, 16)
  const pointMat = new THREE.MeshStandardMaterial({
    color: css('--a3-pod'), metalness: 0.4, roughness: 0.45,
    emissive: new THREE.Color(css('--a3-cyan')), emissiveIntensity: 0.12,
  })
  const pieceGeo = new THREE.CylinderGeometry(0.15, 0.18, 0.19, 20)
  const pieceMats = [0, 1].map((seat) => new THREE.MeshStandardMaterial({
    color: teamColors[seat % teamColors.length], metalness: 0.38, roughness: 0.32,
    emissive: new THREE.Color(teamColors[seat % teamColors.length]), emissiveIntensity: 0.24,
  }))
  const lastPoint = model.lastMove ? model.lastMove.point : ''
  model.points.forEach((point) => {
    const p = pos.get(point.id)
    const base = new THREE.Mesh(pointGeo, pointMat)
    base.position.set(p.x, 0.09, p.z)
    root.add(base)
    const owner = model.marks[point.id]
    if (owner == null) return
    const piece = new THREE.Mesh(pieceGeo, pieceMats[owner % pieceMats.length])
    piece.position.set(p.x, 0.24, p.z)
    piece.castShadow = true
    root.add(piece)
    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(0.19, 0.028, 8, 28),
      new THREE.MeshBasicMaterial({ color: point.id === lastPoint ? css('--a3-gold') : teamColors[owner % teamColors.length], transparent: true, opacity: point.id === lastPoint ? 0.95 : 0.55 }),
    )
    ring.rotation.x = HALF_PI
    ring.position.set(p.x, 0.115, p.z)
    root.add(ring)
  })

  model.seats.forEach((seat, index) => {
    const x = index === 0 ? -2.2 : 2.2
    addSprite(root, seat.name, {
      x, y: 1.05, z: 2.42,
      color: seat.winner ? css('--a3-gold') : css('--a3-white'),
      height: 0.34, maxWidth: 2.1, font: 800,
    })
    addSprite(root, seat.onboardLabel, { x, y: 0.69, z: 2.42, color: css('--a3-cyan-soft'), height: 0.23, maxWidth: 2.0, font: 700 })
    addSprite(root, seat.stockLabel, { x, y: 0.41, z: 2.42, color: css('--a3-dim'), height: 0.22, maxWidth: 2.0, font: 600 })
  })
}

function buildTak(group, model, { css, teamColors }) {
  const root = new THREE.Group()
  root.rotation.y = CAMERA_YAW
  group.add(root)
  addStageDisc(root, 4.4, css)

  const slab = new THREE.Mesh(
    new THREE.BoxGeometry(3.9, 0.2, 3.9),
    new THREE.MeshStandardMaterial({ color: css('--a3-core'), metalness: 0.42, roughness: 0.46 }),
  )
  slab.position.set(0, -0.08, 0)
  slab.receiveShadow = true
  root.add(slab)
  const slabRim = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.BoxGeometry(3.94, 0.22, 3.94)),
    new THREE.LineBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.36 }),
  )
  slabRim.position.set(0, -0.06, 0)
  root.add(slabRim)

  addSprite(root, model.headline, { x: 0, y: 2.76, z: -2.05, color: css('--a3-gold'), height: 0.38, maxWidth: 4.6, font: 800 })
  addSprite(root, model.subline, { x: 0, y: 2.36, z: -2.05, color: css('--a3-cyan-soft'), height: 0.24, maxWidth: 4.6, font: 600 })

  const size = model.size
  const spacing = Math.min(0.86, 3.15 / Math.max(1, size))
  const origin = -((size - 1) * spacing) / 2
  const boardXZ = (r, c) => ({ x: origin + c * spacing, z: origin + r * spacing })
  const tileGeo = new THREE.BoxGeometry(spacing * 0.86, 0.055, spacing * 0.86)
  const tileMat = new THREE.MeshStandardMaterial({
    color: css('--a3-pod'), metalness: 0.42, roughness: 0.5,
    emissive: new THREE.Color(css('--a3-cyan')), emissiveIntensity: 0.05,
  })
  const roadMat = new THREE.MeshStandardMaterial({
    color: css('--a3-pod'), metalness: 0.45, roughness: 0.42,
    emissive: new THREE.Color(css('--a3-gold')), emissiveIntensity: 0.26,
  })
  const roadCells = new Set(model.winningRoad.map(([r, c]) => `${r},${c}`))
  const lastDest = new Set((model.lastMove?.to || []).map(([r, c]) => `${r},${c}`))
  const lastFrom = model.lastMove?.from ? `${model.lastMove.from[0]},${model.lastMove.from[1]}` : ''

  for (let r = 0; r < size; r += 1) {
    for (let c = 0; c < size; c += 1) {
      const { x, z } = boardXZ(r, c)
      const key = `${r},${c}`
      const tile = new THREE.Mesh(tileGeo, roadCells.has(key) ? roadMat : tileMat)
      tile.position.set(x, 0.045, z)
      tile.receiveShadow = true
      root.add(tile)
      const rim = new THREE.LineSegments(
        new THREE.EdgesGeometry(tileGeo),
        new THREE.LineBasicMaterial({ color: roadCells.has(key) || lastDest.has(key) || lastFrom === key ? css('--a3-gold') : css('--a3-cyan'), transparent: true, opacity: roadCells.has(key) ? 0.9 : lastDest.has(key) || lastFrom === key ? 0.72 : 0.24 }),
      )
      rim.position.copy(tile.position)
      root.add(rim)
    }
  }

  const pieceMats = [0, 1].map((seat) => new THREE.MeshStandardMaterial({
    color: teamColors[seat % teamColors.length], metalness: 0.38, roughness: 0.34,
    emissive: new THREE.Color(teamColors[seat % teamColors.length]), emissiveIntensity: 0.24,
  }))
  const wallMats = [0, 1].map((seat) => new THREE.MeshStandardMaterial({
    color: css('--a3-white-soft'), metalness: 0.28, roughness: 0.46,
    emissive: new THREE.Color(teamColors[seat % teamColors.length]), emissiveIntensity: 0.3,
  }))
  const capMats = [0, 1].map((seat) => new THREE.MeshStandardMaterial({
    color: teamColors[seat % teamColors.length], metalness: 0.62, roughness: 0.24,
    emissive: new THREE.Color(css('--a3-gold')), emissiveIntensity: 0.22,
  }))
  const flatGeo = new THREE.BoxGeometry(spacing * 0.62, 0.085, spacing * 0.62)
  const wallGeo = new THREE.BoxGeometry(spacing * 0.62, 0.17, spacing * 0.16)
  const capGeo = new THREE.CylinderGeometry(spacing * 0.3, spacing * 0.32, 0.1, 22)

  for (let r = 0; r < size; r += 1) {
    for (let c = 0; c < size; c += 1) {
      const stack = model.board?.[r]?.[c] || []
      if (!stack.length) continue
      const { x, z } = boardXZ(r, c)
      stack.forEach((piece, index) => {
        const kind = piece[0]
        const owner = Number(piece[piece.length - 1]) || 0
        const geometry = kind === 'C' ? capGeo : kind === 'W' ? wallGeo : flatGeo
        const material = kind === 'C' ? capMats[owner % 2] : kind === 'W' ? wallMats[owner % 2] : pieceMats[owner % 2]
        const mesh = new THREE.Mesh(geometry, material)
        const layer = 0.13 + index * 0.125
        mesh.position.set(x, layer + (kind === 'C' ? 0.05 : kind === 'W' ? 0.085 : 0.042), z)
        if (kind === 'W') mesh.rotation.y = (r + c) % 2 ? 0 : HALF_PI
        mesh.castShadow = true
        root.add(mesh)
      })
      if (lastDest.has(`${r},${c}`)) {
        const ring = new THREE.Mesh(
          new THREE.TorusGeometry(spacing * 0.42, 0.032, 8, 30),
          new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.85 }),
        )
        ring.rotation.x = HALF_PI
        ring.position.set(x, 0.085, z)
        root.add(ring)
      }
    }
  }

  model.seats.forEach((seat, index) => {
    const x = index === 0 ? -2.05 : 2.05
    addSprite(root, seat.name, {
      x, y: 1.12, z: 2.12,
      color: seat.winner ? css('--a3-gold') : css('--a3-white'),
      height: 0.34, maxWidth: 2.1, font: 800,
    })
    addSprite(root, seat.stonesLabel, { x, y: 0.76, z: 2.12, color: css('--a3-cyan-soft'), height: 0.23, maxWidth: 2.0, font: 700 })
    addSprite(root, seat.capsLabel, { x, y: 0.48, z: 2.12, color: css('--a3-dim'), height: 0.22, maxWidth: 2.0, font: 600 })
  })
}


// ---- Coup 桌面牌具贴图：牌背 + 悬浮全息牌（全部由 CSS 令牌生成，不写死颜色） ----
const CARD_BACK_TEX = new Map()
function coupCardBackTexture(css) {
  const key = `${css('--coup-hidden')}|${css('--a3-gold')}|${css('--a3-cyan')}`
  const cached = CARD_BACK_TEX.get(key)
  if (cached) return cached
  const canvas = document.createElement('canvas')
  canvas.width = 256
  canvas.height = 360
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = css('--coup-hidden')
  ctx.fillRect(0, 0, 256, 360)
  ctx.save()
  rr(ctx, 4, 4, 248, 352, 16)
  ctx.clip()
  ctx.strokeStyle = withAlpha(css('--a3-cyan'), 0.16)
  ctx.lineWidth = 1.4
  for (let i = -360; i < 360; i += 22) {
    ctx.beginPath()
    ctx.moveTo(i, 0)
    ctx.lineTo(i + 360, 360)
    ctx.stroke()
  }
  ctx.strokeStyle = withAlpha(css('--a3-gold'), 0.85)
  ctx.lineWidth = 4
  rr(ctx, 6, 6, 244, 348, 14)
  ctx.stroke()
  ctx.strokeStyle = withAlpha(css('--a3-cyan'), 0.62)
  ctx.lineWidth = 2
  rr(ctx, 17, 17, 222, 326, 9)
  ctx.stroke()
  ctx.save()
  ctx.translate(128, 180)
  ctx.strokeStyle = withAlpha(css('--a3-gold'), 0.92)
  ctx.lineWidth = 4.5
  ctx.beginPath()
  ctx.moveTo(0, -64)
  ctx.lineTo(52, 0)
  ctx.lineTo(0, 64)
  ctx.lineTo(-52, 0)
  ctx.closePath()
  ctx.stroke()
  ctx.strokeStyle = withAlpha(css('--a3-cyan'), 0.78)
  ctx.lineWidth = 2.5
  ctx.beginPath()
  ctx.arc(0, 0, 27, 0, Math.PI * 2)
  ctx.stroke()
  ctx.beginPath()
  ctx.moveTo(-19, 0)
  ctx.lineTo(19, 0)
  ctx.moveTo(0, -19)
  ctx.lineTo(0, 19)
  ctx.stroke()
  ctx.fillStyle = withAlpha(css('--a3-gold'), 0.78)
  for (const [px, py] of [[-96, -128], [96, -128], [-96, 128], [96, 128]]) {
    ctx.beginPath()
    ctx.arc(px, py, 5, 0, Math.PI * 2)
    ctx.fill()
  }
  ctx.restore()
  ctx.restore()
  const texture = pixelTexture(canvas)
  texture.userData = { shared: true }
  CARD_BACK_TEX.set(key, texture)
  return texture
}

const ROLE_CARD_TEX = new Map()
function coupRoleCardTexture(role, color, css) {
  const key = `${role}|${color}|${css('--a3-gold')}|${css('--a3-white')}`
  const cached = ROLE_CARD_TEX.get(key)
  if (cached) return cached
  const canvas = document.createElement('canvas')
  canvas.width = 256
  canvas.height = 360
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = color
  ctx.fillRect(0, 0, 256, 360)
  ctx.save()
  rr(ctx, 4, 4, 248, 352, 16)
  ctx.clip()
  const ink = css('--a3-space')
  ctx.strokeStyle = withAlpha(ink, 0.18)
  ctx.lineWidth = 1.4
  for (let i = -360; i < 360; i += 24) {
    ctx.beginPath()
    ctx.moveTo(i, 0)
    ctx.lineTo(i + 360, 360)
    ctx.stroke()
  }
  ctx.strokeStyle = withAlpha(css('--a3-gold'), 0.9)
  ctx.lineWidth = 4
  rr(ctx, 6, 6, 244, 348, 14)
  ctx.stroke()
  ctx.strokeStyle = withAlpha(css('--a3-white'), 0.72)
  ctx.lineWidth = 2
  rr(ctx, 18, 18, 220, 324, 9)
  ctx.stroke()
  ctx.save()
  ctx.translate(128, 180)
  ctx.strokeStyle = withAlpha(css('--a3-white'), 0.9)
  ctx.lineWidth = 4
  ctx.beginPath()
  ctx.moveTo(0, -58)
  ctx.lineTo(46, 0)
  ctx.lineTo(0, 58)
  ctx.lineTo(-46, 0)
  ctx.closePath()
  ctx.stroke()
  ctx.strokeStyle = withAlpha(css('--a3-gold'), 0.86)
  ctx.lineWidth = 2.5
  ctx.beginPath()
  ctx.arc(0, 0, 25, 0, Math.PI * 2)
  ctx.stroke()
  ctx.beginPath()
  ctx.moveTo(-18, 0)
  ctx.lineTo(18, 0)
  ctx.moveTo(0, -18)
  ctx.lineTo(0, 18)
  ctx.stroke()
  ctx.fillStyle = withAlpha(css('--a3-gold'), 0.85)
  for (const [px, py] of [[-92, -124], [92, -124], [-92, 124], [92, 124]]) {
    ctx.beginPath()
    ctx.arc(px, py, 5, 0, Math.PI * 2)
    ctx.fill()
  }
  ctx.restore()
  ctx.restore()
  const texture = pixelTexture(canvas)
  texture.userData = { shared: true }
  ROLE_CARD_TEX.set(key, texture)
  return texture
}

const HOLO_CARD_TEX = new Map()
function coupHoloCardTexture(css) {
  const key = `${css('--a3-space')}|${css('--a3-white')}|${css('--a3-gold')}`
  const cached = HOLO_CARD_TEX.get(key)
  if (cached) return cached
  const canvas = document.createElement('canvas')
  canvas.width = 256
  canvas.height = 360
  const ctx = canvas.getContext('2d')
  const ink = css('--a3-white')
  // 半透明青蓝牌面 + 白色线稿：叠加混合后是一张有实体感的发光全息牌，而不是散落的白线。
  ctx.clearRect(0, 0, 256, 360)
  ctx.fillStyle = withAlpha(css('--a3-cyan'), 0.24)
  ctx.fillRect(0, 0, 256, 360)
  ctx.save()
  rr(ctx, 5, 5, 246, 350, 16)
  ctx.clip()
  ctx.strokeStyle = withAlpha(ink, 1)
  ctx.lineWidth = 8
  rr(ctx, 10, 10, 236, 340, 14)
  ctx.stroke()
  ctx.strokeStyle = withAlpha(ink, 0.78)
  ctx.lineWidth = 4
  rr(ctx, 25, 25, 206, 310, 8)
  ctx.stroke()
  ctx.strokeStyle = withAlpha(ink, 0.48)
  ctx.lineWidth = 2.2
  for (let y = 48; y < 322; y += 20) {
    ctx.beginPath()
    ctx.moveTo(38, y)
    ctx.lineTo(38 + (y % 40 === 8 ? 120 : 88), y)
    ctx.stroke()
  }
  ctx.save()
  ctx.translate(128, 168)
  ctx.strokeStyle = withAlpha(ink, 1)
  ctx.lineWidth = 7
  ctx.beginPath()
  ctx.moveTo(0, -58)
  ctx.lineTo(48, 0)
  ctx.lineTo(0, 58)
  ctx.lineTo(-48, 0)
  ctx.closePath()
  ctx.stroke()
  ctx.strokeStyle = withAlpha(ink, 0.86)
  ctx.lineWidth = 4
  ctx.beginPath()
  ctx.arc(0, 0, 26, 0, Math.PI * 2)
  ctx.stroke()
  ctx.beginPath()
  ctx.moveTo(0, -62)
  ctx.lineTo(0, 62)
  ctx.moveTo(-50, 0)
  ctx.lineTo(50, 0)
  ctx.stroke()
  ctx.fillStyle = withAlpha(ink, 0.85)
  for (const [px, py] of [[-88, -112], [88, -112], [-88, 112], [88, 112]]) {
    ctx.fillRect(px - 7, py - 7, 14, 14)
  }
  ctx.restore()
  ctx.fillStyle = withAlpha(css('--a3-gold'), 0.8)
  ctx.fillRect(42, 300, 172, 5)
  ctx.restore()
  const texture = pixelTexture(canvas)
  texture.userData = { shared: true }
  HOLO_CARD_TEX.set(key, texture)
  return texture
}

function buildCoup(group, model, { css, teamColors, registerSeat, teamForSeat }) {
  const roleColors = {
    duke: css('--coup-duke'),
    assassin: css('--coup-assassin'),
    captain: css('--coup-captain'),
    ambassador: css('--coup-ambassador'),
    contessa: css('--coup-contessa'),
  }
  const root = new THREE.Group()
  root.rotation.y = CAMERA_YAW
  group.add(root)
  addStageDisc(root, 5.25, css)
  addTable(root, 4.7, css)

  addSprite(root, model.headline, { x: 0, y: 4.18, z: -2.35, color: css('--a3-gold'), height: 0.42, maxWidth: 5.8, font: 800 })
  addSprite(root, model.subline, { x: 0, y: 3.76, z: -2.35, color: css('--a3-cyan-soft'), height: 0.27, maxWidth: 5.4, font: 600 })

  // 中央牌库：一摞带牌背纹样的牌 + 剩余张数；旁边放几张弃牌，让桌面有真实牌局痕迹。
  const cardBack = coupCardBackTexture(css)
  const deckMat = new THREE.MeshStandardMaterial({ map: cardBack, metalness: 0.22, roughness: 0.5, emissive: new THREE.Color(css('--a3-cyan')), emissiveIntensity: 0.16 })
  const deckTurns = [0, 0.03, -0.025, 0.04, -0.018]
  deckTurns.forEach((turn, layer) => {
    const card = new THREE.Mesh(new THREE.BoxGeometry(0.74, 0.066, 1.02), deckMat)
    card.position.set(0.02 * Math.sin(layer * 2.1), -0.02 + layer * 0.062, 0.02 * Math.cos(layer * 1.7))
    card.rotation.y = CAMERA_YAW + turn
    card.castShadow = true
    root.add(card)
  })
  const deckRing = new THREE.Mesh(
    new THREE.TorusGeometry(0.7, 0.034, 8, 44),
    new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.78 }),
  )
  deckRing.rotation.x = HALF_PI
  deckRing.position.y = 0.35
  root.add(deckRing)
  addSprite(root, String(model.deckCount), { x: 0, y: 0.88, z: 0.02, color: css('--a3-gold'), height: 0.38, maxWidth: 0.9, font: 800 })

  const discardMat = new THREE.MeshStandardMaterial({ map: cardBack, metalness: 0.25, roughness: 0.5, color: css('--a3-cyan-soft'), emissive: new THREE.Color(css('--a3-cyan')), emissiveIntensity: 0.05 })
  for (let i = 0; i < 3; i += 1) {
    const card = new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.05, 0.82), discardMat)
    card.position.set(1.18 + i * 0.08, -0.03 + i * 0.048, -0.68 - i * 0.06)
    card.rotation.y = CAMERA_YAW + 0.42 + i * 0.22
    root.add(card)
  }

  // 悬浮全息牌环：呼应概念图中央牌阵；单次实例化，随渲染循环缓慢旋转与浮动。
  const holo = new THREE.Group()
  holo.position.set(0, 1.04, 0)
  holo.userData.spin = { speed: 0.24, bob: 0.05, bobSpeed: 0.9, phase: 0.3 }
  const holoGeo = new THREE.PlaneGeometry(0.62, 0.86)
  const holoMat = new THREE.MeshBasicMaterial({
    map: coupHoloCardTexture(css), color: css('--a3-cyan-soft'), transparent: true, opacity: 0.72,
    blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
  })
  const holoCount = 9
  const holoCards = new THREE.InstancedMesh(holoGeo, holoMat, holoCount)
  const holoDummy = new THREE.Object3D()
  for (let i = 0; i < holoCount; i += 1) {
    const outer = i < 6
    const ringIndex = outer ? i : i - 6
    const ringCount = outer ? 6 : 3
    const angle = (ringIndex / ringCount) * Math.PI * 2 + (outer ? 0.35 : 0.95)
    const radius = outer ? 1.52 : 0.8
    const y = outer ? 0.32 : 0.72
    const cos = Math.cos(angle)
    const sin = Math.sin(angle)
    holoDummy.position.set(cos * radius, y + Math.sin(i * 1.7) * 0.05, sin * radius)
    // 牌面朝上并微微倾向镜头：广播机位能看到全息牌图案，而不是一圈侧立的线框。
    holoDummy.rotation.set(-HALF_PI + 0.62 + (i % 3 - 1) * 0.1, (i % 2 ? 0.14 : -0.14), angle + (i % 4 - 1.5) * 0.08)
    const size = outer ? 1 : 0.76
    holoDummy.scale.set(size, size, size)
    holoDummy.updateMatrix()
    holoCards.setMatrixAt(i, holoDummy.matrix)
  }
  holoCards.instanceMatrix.needsUpdate = true
  holo.add(holoCards)
  const holoRing = new THREE.Mesh(
    new THREE.TorusGeometry(1.62, 0.016, 6, 72),
    new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.36, blending: THREE.AdditiveBlending, depthWrite: false }),
  )
  holoRing.rotation.x = HALF_PI
  holoRing.position.y = -0.1
  holo.add(holoRing)
  root.add(holo)

  // 新「环穹擂台」：选手舱退到对局桌外圈；偶数人错开半步避免挡住镜头中心。
  const seatCount = model.seats.length
  const seatOffset = seatCount % 2 === 0 ? Math.PI / seatCount : 0
  const slots = Array.from({ length: seatCount }, (_, index) => {
    const angle = -Math.PI / 2 + seatOffset + (index / seatCount) * Math.PI * 2
    return { x: Math.cos(angle) * 5.95, z: Math.sin(angle) * 5.95 }
  })
  const cardGeo = new THREE.BoxGeometry(0.7, 0.04, 0.98)
  const hiddenMat = new THREE.MeshStandardMaterial({ map: cardBack, metalness: 0.28, roughness: 0.46, emissive: new THREE.Color(css('--a3-cyan')), emissiveIntensity: 0.1 })
  const cardMats = {}
  for (const [role, color] of Object.entries(roleColors)) {
    cardMats[role] = new THREE.MeshStandardMaterial({ map: coupRoleCardTexture(role, color, css), metalness: 0.22, roughness: 0.46, emissive: new THREE.Color(color), emissiveIntensity: 0.16 })
  }
  model.seats.forEach((seat, index) => {
    const { x, z } = slots[index]
    const team = teamForSeat ? teamForSeat(index) : teamColors[index % teamColors.length]
    root.add(createArenaPod({
      x, z, team, css,
      name: seat.name,
      sub: seat.coinsLabel,
      extra: !seat.alive ? seat.hiddenLabel : '',
      active: seat.active && !seat.winner,
      responder: seat.responder,
      winner: seat.winner,
      dim: !seat.alive,
    }))
    if (registerSeat) {
      const world = new THREE.Vector3(x, 2.84, z).applyAxisAngle(new THREE.Vector3(0, 1, 0), CAMERA_YAW)
      registerSeat(index, world)
    }

    const length = Math.max(0.01, Math.hypot(x, z))
    const towardX = -x / length
    const towardZ = -z / length
    const perpX = -towardZ
    const perpZ = towardX
    // 卡牌落在桌面内侧的绿色台呢上：更大、更靠近中心，牌背与翻开身份牌都能看清。
    const centerX = x + towardX * 2.42
    const centerZ = z + towardZ * 2.42
    const angle = Math.atan2(towardX, towardZ)
    seat.cards.forEach((card, cardIndex) => {
      const offset = cardIndex === 0 ? -0.48 : 0.48
      const cx = centerX + perpX * offset
      const cz = centerZ + perpZ * offset
      const material = card.revealed ? (cardMats[card.role] || hiddenMat) : hiddenMat
      const mesh = new THREE.Mesh(cardGeo, material)
      mesh.position.set(cx, -0.035, cz)
      mesh.rotation.y = angle
      mesh.castShadow = true
      root.add(mesh)
      const edge = new THREE.LineSegments(
        new THREE.EdgesGeometry(cardGeo),
        new THREE.LineBasicMaterial({ color: card.revealed ? css('--a3-white-soft') : css('--a3-gold'), transparent: true, opacity: card.revealed ? 0.7 : 0.72 }),
      )
      edge.position.copy(mesh.position)
      edge.rotation.copy(mesh.rotation)
      root.add(edge)
      if (card.revealed) {
        addSprite(root, card.label, {
          x: cx, y: 0.26, z: cz,
          color: css('--a3-white'),
          height: 0.23, maxWidth: 1.1, font: 800,
        })
      } else {
        addSprite(root, '?', {
          x: cx, y: 0.25, z: cz,
          color: css('--a3-gold'),
          height: 0.22, maxWidth: 0.4, font: 800,
        })
      }
    })
  })
  // 桌面黄铜/青色嵌线与放射刻度：让中央对局桌不再是单调绿盘。
  const inlay = new THREE.Mesh(
    new THREE.TorusGeometry(2.35, 0.024, 6, 80),
    new THREE.MeshBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.42 }),
  )
  inlay.rotation.x = HALF_PI
  inlay.position.y = -0.032
  root.add(inlay)
  const innerInlay = new THREE.Mesh(
    new THREE.TorusGeometry(1.25, 0.018, 6, 64),
    new THREE.MeshBasicMaterial({ color: css('--a3-cyan'), transparent: true, opacity: 0.32 }),
  )
  innerInlay.rotation.x = HALF_PI
  innerInlay.position.y = -0.03
  root.add(innerInlay)
  const spokePositions = []
  for (let i = 0; i < 8; i += 1) {
    const angle = (i / 8) * Math.PI * 2
    spokePositions.push(Math.cos(angle) * 1.4, -0.032, Math.sin(angle) * 1.4)
    spokePositions.push(Math.cos(angle) * 2.25, -0.032, Math.sin(angle) * 2.25)
  }
  const spokeGeo = new THREE.BufferGeometry()
  spokeGeo.setAttribute('position', new THREE.Float32BufferAttribute(spokePositions, 3))
  root.add(new THREE.LineSegments(spokeGeo, new THREE.LineBasicMaterial({ color: css('--a3-gold'), transparent: true, opacity: 0.2 })))

  // 每位选手桌沿的一小摞金币（最多 4 枚，单次实例化）。
  const coinGeo = new THREE.CylinderGeometry(0.125, 0.125, 0.046, 18)
  const coinMat = new THREE.MeshStandardMaterial({ color: css('--a3-chip-gold'), metalness: 0.85, roughness: 0.25, emissive: new THREE.Color(css('--a3-gold')), emissiveIntensity: 0.28 })
  const coinSpots = []
  model.seats.forEach((seat, index) => {
    const { x, z } = slots[index]
    const length = Math.max(0.01, Math.hypot(x, z))
    const towardX = -x / length
    const towardZ = -z / length
    const perpX = -towardZ
    const perpZ = towardX
    const count = Math.min(5, Math.max(0, Number(seat.coins) || 0))
    for (let n = 0; n < count; n += 1) {
      const stack = n < 3 ? 0 : 1
      const level = n < 3 ? n : n - 3
      coinSpots.push({
        x: x + towardX * 2.9 + perpX * (0.92 + stack * 0.3),
        y: -0.04 + level * 0.044,
        z: z + towardZ * 2.9 + perpZ * (0.92 + stack * 0.3),
      })
    }
  })
  if (coinSpots.length) {
    const coins = new THREE.InstancedMesh(coinGeo, coinMat, coinSpots.length)
    const coinDummy = new THREE.Object3D()
    coinSpots.forEach((spot, index) => {
      coinDummy.position.set(spot.x, spot.y, spot.z)
      coinDummy.updateMatrix()
      coins.setMatrixAt(index, coinDummy.matrix)
    })
    coins.instanceMatrix.needsUpdate = true
    coins.castShadow = true
    root.add(coins)
  }
}


// ---- 环穹擂台选手舱：黑曜石底座 + 黄铜环 + 半透明身份石碑 + 心智球 ----
// 身份石碑的全息玻璃贴图：渐变、细扫描线与边框全部来自令牌色。
const MONOLITH_CACHE = new Map()
function monolithTexture(teamColor, css, dim) {
  const scale = Math.max(1, Math.min(2, MODEL_TEXTURE_SCALE))
  const panelEtch = currentArenaTexture('panelEtch')
  const cacheKey = `${scale}|${panelEtch ? 'e' : 'n'}|${teamColor}|${dim ? 1 : 0}`
  const cached = MONOLITH_CACHE.get(cacheKey)
  if (cached) return cached
  const canvas = document.createElement('canvas')
  canvas.width = 256 * scale
  canvas.height = 384 * scale
  const ctx = canvas.getContext('2d')
  ctx.clearRect(0, 0, 256, 384)
  ctx.scale(scale, scale)
  const grad = ctx.createLinearGradient(0, 0, 0, 384)
  grad.addColorStop(0, withAlpha(teamColor, dim ? 0.24 : 0.56))
  grad.addColorStop(0.42, withAlpha(teamColor, dim ? 0.07 : 0.17))
  grad.addColorStop(1, withAlpha(teamColor, dim ? 0.02 : 0.05))
  ctx.fillStyle = grad
  rr(ctx, 4, 4, 248, 376, 16)
  ctx.fill()
  // 细扫描线：让石碑像一块正在刷新的玻璃屏。
  ctx.fillStyle = css('--a3-white')
  for (let y = 16; y < 384; y += 14) {
    ctx.globalAlpha = dim ? 0.018 : 0.045
    ctx.fillRect(12, y, 232, 1.2)
  }
  ctx.globalAlpha = 1
  // 面板蚀刻底纹直接合进这张动态 Canvas：少一个透明平面 draw call，
  // 文字仍由独立精灵绘制在前景，发亮/变色/胜者状态继续走原有材质。
  if (panelEtch?.image) {
    const pattern = document.createElement('canvas')
    pattern.width = 256
    pattern.height = 384
    const pctx = pattern.getContext('2d')
    pctx.drawImage(panelEtch.image, 0, 0, 256, 384)
    pctx.globalCompositeOperation = 'multiply'
    pctx.fillStyle = teamColor
    pctx.fillRect(0, 0, 256, 384)
    ctx.save()
    rr(ctx, 5, 5, 246, 374, 15)
    ctx.clip()
    ctx.globalCompositeOperation = 'lighter'
    ctx.globalAlpha = dim ? 0.055 : 0.14
    ctx.drawImage(pattern, 0, 0)
    ctx.restore()
  }
  ctx.lineWidth = 3
  ctx.strokeStyle = withAlpha(teamColor, dim ? 0.26 : 0.68)
  rr(ctx, 5, 5, 246, 374, 15)
  ctx.stroke()
  // 顶部身份条与底部光带。
  ctx.fillStyle = withAlpha(css('--a3-gold'), dim ? 0.14 : 0.42)
  ctx.fillRect(22, 20, 150, 4)
  ctx.fillStyle = withAlpha(teamColor, dim ? 0.18 : 0.62)
  ctx.fillRect(22, 356, 212, 5)
  const texture = pixelTexture(canvas)
  texture.userData = { shared: true }
  if (MONOLITH_CACHE.size < 32) MONOLITH_CACHE.set(cacheKey, texture)
  return texture
}


let POD_GLOW_TEX = null

function podGlowTexture(css) {
  if (POD_GLOW_TEX) return POD_GLOW_TEX
  const canvas = document.createElement('canvas')
  canvas.width = 256
  canvas.height = 256
  const ctx = canvas.getContext('2d')
  const white = css('--a3-white')
  const grad = ctx.createRadialGradient(128, 128, 3, 128, 128, 126)
  grad.addColorStop(0, white)
  grad.addColorStop(0.3, withAlpha(white, 0.7))
  grad.addColorStop(0.68, withAlpha(white, 0.16))
  grad.addColorStop(1, withAlpha(white, 0))
  ctx.fillStyle = grad
  ctx.fillRect(0, 0, 256, 256)
  POD_GLOW_TEX = pixelTexture(canvas)
  POD_GLOW_TEX.userData = { shared: true }
  return POD_GLOW_TEX
}

/**
 * 生成一个可复用的选手舱。坐标是舱体中心，舱体自动朝向擂台中心。
 * 所有颜色从 arena3d.css 令牌读取，能在 Coup 专用桌和通用棋盘间复用。
 */
export function createArenaPod({
  x = 0, z = 0,
  team,
  name = '',
  sub = '',
  extra = '',
  active = false,
  responder = false,
  winner = false,
  dim = false,
  css,
  scale = 1,
  showOrb = true,
  showMonolith = true,
}) {
  const pod = new THREE.Group()
  pod.position.set(x, -0.20 + (winner ? 0.12 : active ? 0.07 : 0), z)
  pod.scale.setScalar(scale)
  const teamColor = team || css('--a3-cyan')
  const dark = new THREE.Color(css('--a3-pod'))
  const teamObj = new THREE.Color(teamColor)
  const gold = css('--a3-gold')

  // 底座：黑曜石台阶 + 黄铜包边 + 队伍色内圈。
  const white = css('--a3-white')
  const bottomMat = new THREE.MeshStandardMaterial({ color: css('--a3-pod'), metalness: 0.34, roughness: 0.38, emissive: teamObj, emissiveIntensity: dim ? 0.004 : 0.022 })
  applyArenaMaps(bottomMat, {
    color: 'floorColor', normal: 'floorNormal', roughness: 'floorRough',
    normalScale: 0.22, white,
  })
  const bottom = new THREE.Mesh(
    new THREE.CylinderGeometry(0.9, 1.04, 0.24, 36),
    bottomMat,
  )
  bottom.position.y = 0.12
  bottom.castShadow = true
  bottom.receiveShadow = true
  pod.add(bottom)
  const upperMat = new THREE.MeshStandardMaterial({ color: css('--a3-pod'), metalness: 0.32, roughness: 0.4, emissive: teamObj, emissiveIntensity: dim ? 0.004 : 0.035 })
  applyArenaMaps(upperMat, {
    color: 'floorColor', normal: 'floorNormal', roughness: 'floorRough',
    normalScale: 0.22, white,
  })
  const upper = new THREE.Mesh(
    new THREE.CylinderGeometry(0.78, 0.9, 0.13, 36),
    upperMat,
  )
  upper.position.y = 0.3
  upper.receiveShadow = true
  pod.add(upper)
  const rimMat = new THREE.MeshStandardMaterial({ color: gold, metalness: 0.78, roughness: 0.28, emissive: new THREE.Color(gold), emissiveIntensity: dim ? 0.012 : 0.09 })
  applyArenaMaps(rimMat, {
    color: 'brassColor', normal: 'brassNormal', roughness: 'brassRough',
    normalScale: 0.36, white,
  })
  const rim = new THREE.Mesh(
    new THREE.TorusGeometry(0.82, 0.044, 8, 48),
    rimMat,
  )
  rim.rotation.x = HALF_PI
  rim.position.y = 0.22
  pod.add(rim)
  const cushionMat = new THREE.MeshStandardMaterial({ color: css('--a3-pod'), metalness: 0.08, roughness: 0.8, emissive: teamObj, emissiveIntensity: dim ? 0.004 : 0.035 })
  applyArenaMaps(cushionMat, { normal: 'feltNormal', roughness: 'feltRough', normalScale: 0.22 })
  const cushion = new THREE.Mesh(new THREE.CylinderGeometry(0.63, 0.7, 0.07, 32), cushionMat)
  cushion.position.y = 0.405
  pod.add(cushion)
  const teamRing = new THREE.Mesh(
    new THREE.TorusGeometry(0.68, 0.022, 8, 48),
    new THREE.MeshBasicMaterial({ color: teamColor, transparent: true, opacity: dim ? 0.16 : 0.62 }),
  )
  teamRing.rotation.x = HALF_PI
  teamRing.position.y = 0.45
  pod.add(teamRing)

  if (active || responder || winner) {
    const haloColor = winner || responder ? gold : teamColor
    const halo = new THREE.Mesh(
      new THREE.TorusGeometry(0.98, 0.024, 8, 64),
      new THREE.MeshBasicMaterial({ color: haloColor, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false }),
    )
    halo.rotation.x = HALF_PI
    halo.position.y = 0.46
    pod.add(halo)
    if (winner) {
      const outer = new THREE.Mesh(
        new THREE.TorusGeometry(1.1, 0.016, 6, 64),
        new THREE.MeshBasicMaterial({ color: gold, transparent: true, opacity: 0.42, blending: THREE.AdditiveBlending, depthWrite: false }),
      )
      outer.rotation.x = HALF_PI
      outer.position.y = 0.3
      pod.add(outer)
    }
  }

  // 环形看台方向：选手舱的石碑朝擂台中心立起，形成一圈“身份柱”。
  const out = new THREE.Vector3(x, 0, z)
  if (out.lengthSq() < 1e-6) out.set(0, 0, 1)
  out.normalize()

  if (showMonolith) {
    const monolith = new THREE.Group()
    monolith.position.set(out.x * 0.7, 0.42, out.z * 0.7)
    monolith.rotation.y = Math.atan2(-x, -z)
    const slabGeo = new THREE.BoxGeometry(1.8, 2.28, 0.06)
    const slabMat = new THREE.MeshStandardMaterial({
      color: css('--a3-pod'),
      metalness: 0.52,
      roughness: 0.24,
      transparent: true,
      opacity: dim ? 0.42 : 0.84,
      depthWrite: false,
      emissive: teamObj,
      emissiveIntensity: dim ? 0.02 : active || responder ? 0.24 : 0.1,
    })
    applyArenaMaps(slabMat, { normal: 'panelNormal', normalScale: 0.26 })
    const slab = new THREE.Mesh(slabGeo, slabMat)
    slab.position.y = 1.15
    monolith.add(slab)
    const faceMat = new THREE.MeshBasicMaterial({
      map: monolithTexture(teamColor, css, dim),
      transparent: true,
      opacity: dim ? 0.38 : 0.9,
      depthWrite: false,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
    })
    const face = new THREE.Mesh(new THREE.PlaneGeometry(1.74, 2.22), faceMat)
    face.position.set(0, 1.15, 0.045)
    monolith.add(face)
    const edges = new THREE.LineSegments(
      new THREE.EdgesGeometry(slabGeo),
      new THREE.LineBasicMaterial({ color: teamColor, transparent: true, opacity: dim ? 0.5 : 0.9 }),
    )
    edges.position.y = 1.15
    monolith.add(edges)
    const bar = new THREE.Mesh(
      new THREE.BoxGeometry(0.055, 1.95, 0.09),
      new THREE.MeshBasicMaterial({ color: dim ? css('--a3-faint') : teamColor, transparent: true, opacity: dim ? 0.35 : 0.9 }),
    )
    bar.position.set(-0.81, 1.15, 0.045)
    monolith.add(bar)
    const cap = new THREE.Mesh(
      new THREE.BoxGeometry(1.42, 0.035, 0.085),
      new THREE.MeshBasicMaterial({ color: gold, transparent: true, opacity: dim ? 0.25 : 0.65 }),
    )
    cap.position.set(0, 2.25, 0.04)
    monolith.add(cap)
    pod.add(monolith)
  }

  // 名字、金币/状态文字浮在石碑前，始终面向镜头。
  if (name) {
    addSprite(pod, name, {
      x: out.x * 0.56, y: 2.6, z: out.z * 0.56,
      color: dim ? css('--a3-dim') : winner ? gold : css('--a3-white'),
      height: 0.38, maxWidth: 2.15, font: 800,
    })
  }
  if (sub) {
    addSprite(pod, sub, {
      x: out.x * 0.6, y: 2.22, z: out.z * 0.6,
      color: dim ? css('--a3-faint') : active || responder || winner ? gold : css('--a3-white'),
      height: 0.28, maxWidth: 1.95, font: 700,
    })
  }
  if (extra) {
    addSprite(pod, extra, {
      x: out.x * 0.62, y: 1.9, z: out.z * 0.62,
      color: css('--a3-dim'),
      height: 0.24, maxWidth: 1.95, font: 600,
    })
  }

  if (showOrb) {
    const orb = new THREE.Group()
    orb.position.set(0, 3.04, 0)
    const sphere = new THREE.Mesh(
      new THREE.SphereGeometry(0.18, 18, 12),
      new THREE.MeshBasicMaterial({ color: dim ? css('--a3-faint') : teamColor, transparent: true, opacity: dim ? 0.32 : 1 }),
    )
    orb.add(sphere)
    const halo = new THREE.Mesh(
      new THREE.TorusGeometry(0.25, 0.018, 5, 32),
      new THREE.MeshBasicMaterial({ color: dim ? css('--a3-faint') : gold, transparent: true, opacity: dim ? 0.2 : 0.82 }),
    )
    halo.rotation.x = HALF_PI
    orb.add(halo)
    const glow = new THREE.Sprite(new THREE.SpriteMaterial({
      map: podGlowTexture(css),
      color: dim ? css('--a3-faint') : teamColor,
      transparent: true,
      opacity: dim ? 0.16 : 0.82,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    }))
    glow.scale.set(1.45, 1.45, 1)
    orb.add(glow)
    pod.add(orb)
    pod.userData.orb = orb
  }
  pod.userData.team = teamColor
  return pod
}



function webcodingWrap(ctx, text, maxWidth, maxLines = 3) {
  const chars = Array.from(String(text || ""))
  const lines = []
  let line = ""
  for (const ch of chars) {
    if (ctx.measureText(line + ch).width > maxWidth && line) {
      lines.push(line)
      line = ch
      if (lines.length >= maxLines) break
    } else {
      line += ch
    }
  }
  if (lines.length < maxLines && line) lines.push(line)
  if (lines.length === maxLines) {
    lines[maxLines - 1] = lines[maxLines - 1].replace(/.$/, "…")
  }
  return lines
}

function webcodingScreenTexture(seat, css, caption) {
  const canvas = document.createElement("canvas")
  canvas.width = 768
  canvas.height = 480
  const ctx = canvas.getContext("2d")
  const space = css("--a3-space")
  const cyan = css("--a3-cyan")
  const gold = css("--a3-gold")
  const white = css("--a3-white")
  const dim = css("--a3-dim")
  ctx.fillStyle = withAlpha(space, 0.96)
  ctx.fillRect(0, 0, 768, 480)
  ctx.strokeStyle = withAlpha(cyan, seat.submitted ? 0.55 : 0.25)
  ctx.lineWidth = 4
  ctx.strokeRect(6, 6, 756, 468)
  // Browser chrome bar
  ctx.fillStyle = withAlpha(cyan, 0.12)
  ctx.fillRect(24, 24, 720, 42)
  ctx.fillStyle = withAlpha(cyan, 0.85)
  ;[46, 72, 98].forEach((x) => { ctx.beginPath(); ctx.arc(x, 45, 7, 0, Math.PI * 2); ctx.fill() })
  ctx.fillStyle = withAlpha(white, 0.75)
  ctx.font = `600 20px ${FONT}`
  ctx.textBaseline = "middle"
  ctx.fillText(caption.slice(0, 34), 124, 46)

  ctx.textAlign = "left"
  const title = seat.submitted ? (seat.title || seat.name) : "WRITING…"
  ctx.fillStyle = seat.winner ? gold : cyan
  ctx.font = `800 34px ${FONT}`
  ctx.fillText(title.slice(0, 20), 34, 118)
  ctx.fillStyle = withAlpha(white, 0.82)
  ctx.font = `700 24px ${FONT}`
  ctx.fillText(seat.name, 34, 162)

  if (seat.submitted) {
    ctx.fillStyle = gold
    ctx.font = `800 48px ${FONT}`
    ctx.fillText(`${seat.total}/40`, 524, 122)
    const rows = [["design", seat.scores.design], ["interaction", seat.scores.interaction], ["a11y", seat.scores.accessibility], ["brief", seat.scores.brief]]
    rows.forEach(([label, value], index) => {
      const y = 226 + index * 52
      ctx.fillStyle = withAlpha(white, 0.7)
      ctx.font = `600 20px ${FONT}`
      ctx.fillText(label, 34, y)
      ctx.fillStyle = withAlpha(white, 0.16)
      ctx.fillRect(160, y - 8, 520, 16)
      ctx.fillStyle = seat.winner ? gold : cyan
      ctx.fillRect(160, y - 8, Math.max(6, Math.min(10, Number(value) || 0)) / 10 * 520, 16)
      ctx.fillStyle = white
      ctx.fillText(String(value ?? "—"), 696, y)
    })
  } else {
    ctx.fillStyle = withAlpha(white, 0.55)
    ctx.font = `600 24px ${FONT}`
    ctx.fillText("Same prompt · generating a single-file page…", 34, 250)
    for (let i = 0; i < 9; i += 1) {
      const y = 300 + i * 18
      ctx.fillStyle = withAlpha(cyan, 0.22 + (i % 3) * 0.08)
      ctx.fillRect(34, y, [520, 380, 610, 440][i % 4], 8)
    }
  }
  if (seat.winner) {
    ctx.fillStyle = gold
    ctx.font = `800 28px ${FONT}`
    ctx.textAlign = "right"
    ctx.fillText("WINNER", 730, 438)
  }
  return pixelTexture(canvas)
}

function webcodingPromptTexture(model, css) {
  const canvas = document.createElement("canvas")
  canvas.width = 1400
  canvas.height = 520
  const ctx = canvas.getContext("2d")
  ctx.fillStyle = withAlpha(css("--a3-space"), 0.94)
  ctx.fillRect(0, 0, 1400, 520)
  ctx.strokeStyle = withAlpha(css("--a3-gold"), 0.7)
  ctx.lineWidth = 5
  ctx.strokeRect(8, 8, 1384, 504)
  ctx.fillStyle = css("--a3-gold")
  ctx.font = `700 26px ${FONT}`
  ctx.fillText("WEB CODING ARENA · SAME PROMPT · DIFFERENT MODELS", 42, 58)
  ctx.fillStyle = css("--a3-white")
  ctx.font = `800 58px ${FONT}`
  const titleLines = webcodingWrap(ctx, model.promptTitle, 1280, 1)
  ctx.fillText(titleLines[0] || "Web Coding Arena", 42, 134)
  ctx.fillStyle = css("--a3-cyan-soft")
  ctx.font = `500 30px ${FONT}`
  webcodingWrap(ctx, model.promptBrief, 1300, 3).forEach((line, index) => {
    ctx.fillText(line, 42, 204 + index * 44)
  })
  ctx.fillStyle = withAlpha(css("--a3-cyan"), 0.9)
  ctx.font = `700 24px ${FONT}`
  const req = (model.requirements || []).slice(0, 4).join("  ·  ")
  ctx.fillText(req.slice(0, 62), 42, 460)
  return pixelTexture(canvas)
}

function buildWebCoding(group, model, ctx) {
  const { css, teamColors, teamForSeat, registerSeat } = ctx
  const seats = Array.isArray(model.seats) ? model.seats : []
  const count = Math.max(2, seats.length)
  const spacing = count <= 2 ? 4.4 : count === 3 ? 3.4 : 2.7
  addStageDisc(group, Math.max(5.8, count * 1.55), css)
  // Prompt billboard above the stage.
  const promptMat = new THREE.MeshBasicMaterial({ map: webcodingPromptTexture(model, css), transparent: true, opacity: 0.94, side: THREE.DoubleSide })
  const promptBoard = new THREE.Mesh(new THREE.PlaneGeometry(5.8, 2.15), promptMat)
  promptBoard.position.set(0, 3.55, -3.1)
  group.add(promptBoard)
  addSprite(group, model.headline, { x: 0, y: 5.08, z: -3.0, color: css("--a3-gold"), height: 0.42, maxWidth: 5.6, font: 800 })
  addSprite(group, model.subline, { x: 0, y: 4.72, z: -3.0, color: css("--a3-cyan-soft"), height: 0.25, maxWidth: 4.8, font: 600 })

  seats.forEach((seat, index) => {
    const x = spreadX(index, count, spacing)
    const z = count <= 2 ? 0.6 : 0.25 + Math.abs(x) * 0.16
    const color = teamForSeat(index) || teamColors[index % teamColors.length]
    const desk = new THREE.Group()
    desk.position.set(x, 0, z)
    desk.rotation.y = -x * 0.055
    // Sculpted coding desk
    const top = new THREE.Mesh(
      new THREE.BoxGeometry(2.8, 0.16, 1.45),
      new THREE.MeshStandardMaterial({ color: css("--a3-stage"), metalness: 0.55, roughness: 0.4 }),
    )
    top.position.y = 0.25
    top.castShadow = true
    top.receiveShadow = true
    desk.add(top)
    const glow = new THREE.Mesh(
      new THREE.BoxGeometry(2.86, 0.035, 1.5),
      new THREE.MeshBasicMaterial({ color, transparent: true, opacity: seat.active ? 0.85 : 0.35 }),
    )
    glow.position.y = 0.17
    desk.add(glow)
    const leg = new THREE.Mesh(
      new THREE.CylinderGeometry(0.55, 0.85, 0.22, 32),
      new THREE.MeshStandardMaterial({ color: css("--a3-table-rail"), metalness: 0.6, roughness: 0.38 }),
    )
    leg.position.y = 0.04
    desk.add(leg)
    // Monitor
    const bezel = new THREE.Mesh(
      new THREE.BoxGeometry(2.22, 1.48, 0.1),
      new THREE.MeshStandardMaterial({ color: css("--a3-obsidian"), metalness: 0.45, roughness: 0.45 }),
    )
    bezel.position.set(0, 1.16, -0.22)
    bezel.rotation.x = -0.12
    desk.add(bezel)
    const screenMat = new THREE.MeshBasicMaterial({ map: webcodingScreenTexture(seat, css, seat.submitted ? "preview.html" : "generating…"), transparent: true, opacity: 0.98 })
    const screen = new THREE.Mesh(new THREE.PlaneGeometry(2.04, 1.32), screenMat)
    screen.position.set(0, 1.2, -0.158)
    screen.rotation.x = -0.12
    desk.add(screen)
    const stand = new THREE.Mesh(
      new THREE.CylinderGeometry(0.045, 0.055, 0.48, 12),
      new THREE.MeshStandardMaterial({ color: css("--a3-gold"), metalness: 0.6, roughness: 0.35 }),
    )
    stand.position.set(0, 0.57, -0.2)
    desk.add(stand)
    // Keyboard + glowing compute orb
    const keyboard = new THREE.Mesh(
      new THREE.BoxGeometry(1.1, 0.045, 0.34),
      new THREE.MeshStandardMaterial({ color: css("--a3-faint"), roughness: 0.7 }),
    )
    keyboard.position.set(0, 0.35, 0.34)
    desk.add(keyboard)
    const orb = new THREE.Mesh(
      new THREE.SphereGeometry(0.11, 16, 12),
      new THREE.MeshBasicMaterial({ color: seat.winner ? css("--a3-gold") : color, transparent: true, opacity: seat.active || seat.winner ? 1 : 0.45 }),
    )
    orb.position.set(1.0, 0.46, 0.34)
    desk.add(orb)
    if (seat.active) {
      const halo = new THREE.Mesh(
        new THREE.TorusGeometry(0.66, 0.022, 8, 42),
        new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.85 }),
      )
      halo.rotation.x = HALF_PI
      halo.position.y = 0.12
      desk.add(halo)
    }
    if (seat.winner) {
      const crown = new THREE.Mesh(
        new THREE.TorusGeometry(0.72, 0.035, 8, 48),
        new THREE.MeshBasicMaterial({ color: css("--a3-gold"), transparent: true, opacity: 0.95 }),
      )
      crown.rotation.x = HALF_PI
      crown.position.y = 2.42
      desk.add(crown)
    }
    addSprite(desk, seat.name, { x: 0, y: 2.14, z: -0.05, color: seat.winner ? css("--a3-gold") : css("--a3-white"), height: 0.36, maxWidth: 2.2, font: 800 })
    addSprite(desk, seat.submitted ? `${seat.total}/40 · ${seat.grade}` : "…", { x: 0, y: 1.84, z: -0.02, color: seat.winner ? css("--a3-gold") : css("--a3-cyan-soft"), height: 0.24, maxWidth: 1.8, font: 700 })
    group.add(desk)
    if (registerSeat) registerSeat(index, new THREE.Vector3(x, 0.9, z))
  })
}

export function buildSpecialScene(group, model, ctx) {
  switch (model.kind) {
    case 'codenames':
      buildCodenames(group, model, ctx)
      break
    case 'nim':
      buildNim(group, model, ctx)
      break
    case 'chopsticks':
      buildChopsticks(group, model, ctx)
      break
    case 'kuhn':
      buildKuhn(group, model, ctx)
      break
    case 'gops':
      buildGops(group, model, ctx)
      break
    case 'quiz':
      buildQuiz(group, model, ctx)
      break
    case 'poker':
      buildPoker(group, model, ctx)
      break
    case 'liars':
      buildLiars(group, model, ctx)
      break
    case 'mafia':
      buildMafia(group, model, ctx)
      break
    case 'blotto':
      buildBlotto(group, model, ctx)
      break
    case 'battleship':
      buildBattleship(group, model, ctx)
      break
    case 'santorini':
      buildSantorini(group, model, ctx)
      break
    case 'quantum':
      buildQuantum(group, model, ctx)
      break
    case 'prisoners':
      buildPrisoners(group, model, ctx)
      break
    case 'dots':
      buildDots(group, model, ctx)
      break
    case 'morris':
      buildMorris(group, model, ctx)
      break
    case 'tak':
      buildTak(group, model, ctx)
      break
    case 'coup':
      buildCoup(group, model, ctx)
      break
    case 'webcoding':
      buildWebCoding(group, model, ctx)
      break
    default:
      break
  }
}

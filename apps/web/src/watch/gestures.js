// 观战页手势的纯函数：缩放夹取、双指距离换算、横滑方向、切场选邻。
// 不碰 DOM，node --test 可以直接验证；触控接线在 touch.js。

export const ZOOM_MIN = 1
export const ZOOM_MAX = 2.5
export const SWIPE_MIN_X = 64
export const SWIPE_MAX_DY = 56
export const SWIPE_MAX_MS = 900

export function clampZoom(value, min = ZOOM_MIN, max = ZOOM_MAX) {
  const number = Number(value)
  if (!Number.isFinite(number)) return min
  return Math.min(max, Math.max(min, number))
}

export function distanceBetween(a, b) {
  if (!a || !b) return 0
  const dx = Number(a.x) - Number(b.x)
  const dy = Number(a.y) - Number(b.y)
  if (!Number.isFinite(dx) || !Number.isFinite(dy)) return 0
  return Math.hypot(dx, dy)
}

/** 双指捏合：起始缩放 ×（当前两指距离 / 起始两指距离），夹在 [1, 2.5]。 */
export function zoomFromPinch(startZoom, startDistance, currentDistance) {
  const start = Number(startDistance)
  const current = Number(currentDistance)
  if (!Number.isFinite(start) || !Number.isFinite(current) || start <= 0 || current <= 0) {
    return clampZoom(startZoom)
  }
  return clampZoom(Number(startZoom) * (current / start))
}

/** 触控板/按住 Ctrl 滚轮：向上滚放大，向下滚缩小。 */
export function zoomFromWheel(currentZoom, deltaY) {
  const delta = Number(deltaY)
  if (!Number.isFinite(delta)) return clampZoom(currentZoom)
  return clampZoom(Number(currentZoom) * Math.exp(-delta * 0.0025))
}

/**
 * 单指横滑判定：
 * - 左滑（dx 为负）→ 'next'，右滑 → 'previous'；
 * - 太短、太慢、竖向位移过大或斜向为主都返回 null，交给原生滚动。
 */
export function swipeDirection(dx, dy, elapsedMs, options = {}) {
  const minX = options.minX ?? SWIPE_MIN_X
  const maxDy = options.maxDy ?? SWIPE_MAX_DY
  const maxMs = options.maxMs ?? SWIPE_MAX_MS
  const x = Number(dx)
  const y = Number(dy)
  const ms = Number(elapsedMs)
  if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(ms)) return null
  if (ms < 0 || ms > maxMs) return null
  if (Math.abs(x) < minX) return null
  if (Math.abs(y) > maxDy) return null
  if (Math.abs(y) > Math.abs(x)) return null
  return x < 0 ? 'next' : 'previous'
}

/**
 * 捏合围绕焦点缩放：焦点（双指中点）下的那块棋盘内容保持不动。
 * 坐标都是屏幕坐标；tx/ty 是当前平移量，中心点是缩放原点（transform-origin: center）。
 */
export function zoomPanAtFocal(current, nextScale) {
  const scale = Number(current.scale)
  const target = clampZoom(nextScale)
  const tx = Number(current.tx) || 0
  const ty = Number(current.ty) || 0
  if (!Number.isFinite(scale) || scale <= 0) return { tx: 0, ty: 0 }
  const ratio = target / scale
  const ux = (Number(current.focalX) || 0) - (Number(current.centerX) || 0)
  const uy = (Number(current.focalY) || 0) - (Number(current.centerY) || 0)
  return { tx: ux - (ux - tx) * ratio, ty: uy - (uy - ty) * ratio }
}

/** 限制平移量：不让内容被拖出视口留下一片空白（未溢出的轴固定居中）。 */
export function clampPan(tx, ty, scale, contentWidth, contentHeight, viewportWidth, viewportHeight) {
  const limitX = Math.max(0, (Number(contentWidth) * scale - Number(viewportWidth)) / 2)
  const limitY = Math.max(0, (Number(contentHeight) * scale - Number(viewportHeight)) / 2)
  const clampAxis = (value, limit) => {
    if (!Number.isFinite(limit) || limit <= 0) return 0
    const number = Number(value)
    if (!Number.isFinite(number)) return 0
    return Math.min(limit, Math.max(-limit, number))
  }
  return { tx: clampAxis(tx, limitX), ty: clampAxis(ty, limitY) }
}

/**
 * 从赛事库列表（按时间倒序，最新在前）里挑相邻的一场。
 * - 'next'（左滑）：更新的那一场；到顶则回绕到最旧。
 * - 'previous'（右滑）：更旧的那一场；到底则回绕到最新。
 * 列表里只有当前这一场时返回 null；当前场不在列表里时返回两端。
 */
export function pickAdjacent(items, currentId, direction) {
  const ids = (Array.isArray(items) ? items : [])
    .map((item) => (typeof item === 'string' ? item : item && item.matchId))
    .filter(Boolean)
  if (ids.length < 2) return null
  const index = ids.indexOf(currentId)
  if (index < 0) return direction === 'next' ? ids[0] : ids[ids.length - 1]
  const step = direction === 'next' ? -1 : 1
  return ids[(index + step + ids.length) % ids.length]
}


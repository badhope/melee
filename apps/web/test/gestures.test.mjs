// 观战手势纯函数测试：捏合换算、横滑判定、相邻切场。
import test from 'node:test'
import assert from 'node:assert/strict'
import {
  ZOOM_MAX, clampZoom, distanceBetween, zoomFromPinch, zoomFromWheel, swipeDirection, pickAdjacent,
  zoomPanAtFocal, clampPan,
} from '../src/watch/gestures.js'

test('clampZoom 夹在 1×–2.5×，非法输入回到 1×', () => {
  assert.equal(ZOOM_MAX, 2.5)
  assert.equal(clampZoom(1.5), 1.5)
  assert.equal(clampZoom(0.2), 1)
  assert.equal(clampZoom(9), 2.5)
  assert.equal(clampZoom(NaN), 1)
  assert.equal(clampZoom(Infinity), 1)
})

test('双指距离换算缩放：两指拉开一倍 → 放大一倍，并夹上限', () => {
  assert.equal(distanceBetween({ x: 0, y: 0 }, { x: 3, y: 4 }), 5)
  assert.equal(distanceBetween(null, { x: 1, y: 1 }), 0)
  assert.ok(Math.abs(zoomFromPinch(1, 100, 150) - 1.5) < 1e-9)
  assert.ok(Math.abs(zoomFromPinch(1.5, 100, 50) - 1) < 1e-9)
  assert.equal(zoomFromPinch(1, 100, 1000), 2.5)
  // 起手距离为 0（两指落在同一点）不能除零变成 NaN/Infinity
  assert.equal(zoomFromPinch(1.2, 0, 50), 1.2)
  assert.equal(zoomFromPinch(1.2, 50, 0), 1.2)
})

test('触控板 ctrl+wheel 缩放：上滚放大、下滚缩小、不会越界', () => {
  assert.ok(zoomFromWheel(1, -100) > 1)
  assert.ok(zoomFromWheel(2, 100) < 2)
  assert.equal(zoomFromWheel(1, 100), 1)
  assert.equal(zoomFromWheel(2, -100), 2.5)
  assert.equal(zoomFromWheel(1.5, NaN), 1.5)
})

test('横滑判定：左滑 next、右滑 previous，竖向/太短/太慢不算', () => {
  assert.equal(swipeDirection(-90, 8, 220), 'next')
  assert.equal(swipeDirection(90, -8, 220), 'previous')
  assert.equal(swipeDirection(-90, 70, 220), null) // 主要是竖滑
  assert.equal(swipeDirection(-90, 90, 220), null) // 斜向
  assert.equal(swipeDirection(-40, 0, 200), null) // 太短
  assert.equal(swipeDirection(-90, 0, 1200), null) // 太慢，可能是在拖动
  assert.equal(swipeDirection(NaN, 0, 200), null)
  // 刚好达到阈值算，刚好超时不算
  assert.equal(swipeDirection(-64, 0, 300), 'next')
  assert.equal(swipeDirection(-90, 0, 900), 'next')
  assert.equal(swipeDirection(-90, 0, 901), null)
})

test('捏合围绕焦点缩放：焦点下的内容保持不动', () => {
  // 以视口中心 (100,100) 为缩放原点；焦点在 (100,100) 且无平移 → 放大后平移仍为 0。
  const center = { focalX: 100, focalY: 100, centerX: 100, centerY: 100 }
  assert.deepEqual(zoomPanAtFocal({ scale: 1, tx: 0, ty: 0, ...center }, 2), { tx: 0, ty: 0 })
  // 焦点在中心右侧 50px（屏幕坐标 x=150）：放大 2× 后内容右半部分被推开，平移应为 -50。
  const right = zoomPanAtFocal({ scale: 1, tx: 0, ty: 0, focalX: 150, focalY: 100, centerX: 100, centerY: 100 }, 2)
  assert.ok(Math.abs(right.tx - -50) < 1e-9)
  assert.ok(Math.abs(right.ty) < 1e-9)
  // 从 2× 缩回 1× 时平移回到 0（同一焦点）
  const back = zoomPanAtFocal(
    { scale: 2, tx: -50, ty: 0, focalX: 150, focalY: 100, centerX: 100, centerY: 100 }, 1,
  )
  assert.ok(Math.abs(back.tx) < 1e-9)
  assert.deepEqual(zoomPanAtFocal({ scale: 0, tx: 9, ty: 9, ...center }, 2), { tx: 0, ty: 0 })
})

test('平移夹取：只允许溢出部分被拖动，不溢出则固定居中', () => {
  // 内容 336×160，视口 336×160，2× 后横向最多拖 168，纵向最多拖 80
  assert.deepEqual(clampPan(500, -500, 2, 336, 160, 336, 160), { tx: 168, ty: -80 })
  assert.deepEqual(clampPan(-999, 999, 2, 336, 160, 336, 160), { tx: -168, ty: 80 })
  // 1× 时两边都没有溢出，任何平移都归零
  assert.deepEqual(clampPan(30, -10, 1, 336, 160, 336, 160), { tx: 0, ty: 0 })
  // 棋盘宽 336 铺满视口、高 120 小于视口：1.5× 后横向可拖，纵向必须固定居中
  assert.deepEqual(clampPan(10, 40, 1.5, 336, 120, 336, 200), { tx: 10, ty: 0 })
  assert.deepEqual(clampPan(NaN, 5, 2, 400, 400, 300, 300), { tx: 0, ty: 5 })
})

test('pickAdjacent：按最新在前的时间线前后切换并回绕', () => {
  const items = [{ matchId: 'm3' }, { matchId: 'm2' }, { matchId: 'm1' }]
  assert.equal(pickAdjacent(items, 'm2', 'next'), 'm3')
  assert.equal(pickAdjacent(items, 'm2', 'previous'), 'm1')
  assert.equal(pickAdjacent(items, 'm3', 'next'), 'm1') // 最新再左滑回到最旧
  assert.equal(pickAdjacent(items, 'm1', 'previous'), 'm3') // 最旧再右滑回到最新
  // 当前直播不在已结束列表里：next 取最新，previous 取最旧
  assert.equal(pickAdjacent(items, 'live-x', 'next'), 'm3')
  assert.equal(pickAdjacent(items, 'live-x', 'previous'), 'm1')
  // 只有一场（不管是不是当前场）无法切换
  assert.equal(pickAdjacent([{ matchId: 'm1' }], 'm1', 'next'), null)
  assert.equal(pickAdjacent([{ matchId: 'm1' }], 'live', 'previous'), null)
  assert.equal(pickAdjacent([], 'm1', 'next'), null)
  assert.equal(pickAdjacent(null, 'm1', 'next'), null)
})
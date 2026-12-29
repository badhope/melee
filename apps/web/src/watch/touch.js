// 观战页触控接线：双指捏合缩放棋盘（#zoomContent），放大后单指拖动查看，
// 单指左右横滑切换比赛。纯计算在 gestures.js，这里只负责事件与样式。
import {
  clampPan, clampZoom, distanceBetween, swipeDirection, zoomFromPinch, zoomFromWheel, zoomPanAtFocal,
} from './gestures.js'

// 这些区域里的横滑是在操作控件或滚动内容，不当作切场手势。
const SWIPE_IGNORE = 'input,button,select,textarea,a,video,audio,[contenteditable="true"],.tlrow,.coachbox,#clipPanel,#endcard'

export function createTouchControls({
  viewport,
  content,
  resetButton = null,
  swipeRoot = null,
  onSwipe = null,
  onZoomChange = null,
  canSwipe = null,
} = {}) {
  if (!viewport || !content) {
    return { getScale: () => 1, reset: () => {}, destroy: () => {} }
  }

  // 不用 CSS zoom：它不扩大滚动区域，2.5× 后棋盘会被裁住且拖不动。
  // 用 transform: translate(tx,ty) scale(scale) + 自行平移，背景透明、焦点跟随手指。
  let scale = 1
  let tx = 0
  let ty = 0
  let pinch = null // { startDistance, startScale, startTx, startTy }
  let drag = null // { id, x, y, tx, ty, moved }
  let tap = null // { x, y, at }
  let lastTap = null
  let swipeStart = null

  const metrics = () => {
    const rect = viewport.getBoundingClientRect()
    return {
      width: viewport.clientWidth || rect.width,
      height: viewport.clientHeight || rect.height,
      centerX: rect.left + rect.width / 2,
      centerY: rect.top + rect.height / 2,
    }
  }

  const clampToViewport = (nextTx, nextTy, nextScale) => {
    const box = metrics()
    return clampPan(nextTx, nextTy, nextScale, content.offsetWidth, content.offsetHeight, box.width, box.height)
  }

  const paint = () => {
    const active = scale > 1.001
    content.style.transform = active || Math.abs(tx) > 0.01 || Math.abs(ty) > 0.01
      ? `translate(${tx.toFixed(2)}px, ${ty.toFixed(2)}px) scale(${Number(scale.toFixed(3))})`
      : ''
    // 放大后由 JS 接管单指拖动，必须阻止浏览器把手指移动当作页面滚动/缩放。
    content.style.touchAction = active ? 'none' : 'pan-y'
    content.dataset.zoom = String(Number(scale.toFixed(3)))
    viewport.classList.toggle('zoomed', active)
    if (resetButton) {
      resetButton.hidden = !active
      resetButton.textContent = `${scale.toFixed(1)}×`
    }
    if (typeof onZoomChange === 'function') onZoomChange(scale)
  }

  const setView = (nextScale, nextTx = 0, nextTy = 0) => {
    const clampedScale = clampZoom(nextScale)
    if (clampedScale <= 1.0005) {
      scale = 1
      tx = 0
      ty = 0
    } else {
      scale = clampedScale
      const limited = clampToViewport(nextTx, nextTy, scale)
      tx = limited.tx
      ty = limited.ty
    }
    paint()
  }

  const reset = () => setView(1, 0, 0)

  const touchPoint = (touch) => ({ x: touch.clientX, y: touch.clientY })

  const beginPinch = (touches) => {
    pinch = {
      startDistance: distanceBetween(touchPoint(touches[0]), touchPoint(touches[1])),
      startScale: scale,
      startTx: tx,
      startTy: ty,
    }
    drag = null
    tap = null
  }

  const onTouchStart = (event) => {
    if (event.touches.length === 2) {
      beginPinch(event.touches)
      if (event.cancelable) event.preventDefault()
      return
    }
    if (event.touches.length === 1) {
      const touch = event.touches[0]
      const point = { x: touch.clientX, y: touch.clientY }
      if (scale > 1.001) {
        // 放大后单指在棋盘上拖动查看；不让页面跟着滚。
        drag = { id: touch.identifier, x: point.x, y: point.y, tx, ty, moved: 0 }
        if (event.cancelable) event.preventDefault()
      }
      tap = { ...point, at: performance.now() }
    }
  }

  const onTouchMove = (event) => {
    if (event.touches.length === 2 && pinch) {
      if (event.cancelable) event.preventDefault()
      const a = touchPoint(event.touches[0])
      const b = touchPoint(event.touches[1])
      const distance = distanceBetween(a, b)
      const nextScale = zoomFromPinch(pinch.startScale, pinch.startDistance, distance)
      const box = metrics()
      const focalX = (a.x + b.x) / 2
      const focalY = (a.y + b.y) / 2
      const moved = zoomPanAtFocal(
        { scale: pinch.startScale, tx: pinch.startTx, ty: pinch.startTy, focalX, focalY, centerX: box.centerX, centerY: box.centerY },
        nextScale,
      )
      setView(nextScale, moved.tx, moved.ty)
      return
    }
    if (event.touches.length === 1 && drag && drag.id === event.touches[0].identifier) {
      const touch = event.touches[0]
      const dx = touch.clientX - drag.x
      const dy = touch.clientY - drag.y
      drag.moved = Math.max(drag.moved, Math.hypot(dx, dy))
      if (drag.moved >= 3 && event.cancelable) event.preventDefault()
      setView(scale, drag.tx + dx, drag.ty + dy)
    }
  }

  const onTouchEnd = (event) => {
    if (event.touches.length < 2) pinch = null
    if (event.touches.length !== 0) {
      // 两指变一指：结束捏合，避免剩下那根手指被当成拖拽起点误判。
      drag = null
      return
    }
    const touch = event.changedTouches && event.changedTouches[0]
    drag = null
    if (!tap) return
    const now = performance.now()
    const point = touch ? { x: touch.clientX, y: touch.clientY } : tap
    const wasTap = Math.hypot(point.x - tap.x, point.y - tap.y) < 12 && now - tap.at < 350
    tap = null
    if (!wasTap) {
      lastTap = null
      return
    }
    // 放大后双击棋盘空白处回到 1×；1× 时不拦截双击，避免影响链接/文本选择。
    if (scale > 1.001 && lastTap && now - lastTap.at < 350 && Math.hypot(point.x - lastTap.x, point.y - lastTap.y) < 24) {
      reset()
      lastTap = null
      return
    }
    lastTap = { ...point, at: now }
  }

  const onTouchCancel = () => {
    pinch = null
    drag = null
    tap = null
  }

  const onWheel = (event) => {
    // 触控板捏合在浏览器里表现为 ctrl+wheel；普通滚轮仍然滚页面。
    if (!event.ctrlKey && !event.metaKey) return
    if (event.cancelable) event.preventDefault()
    const box = metrics()
    const nextScale = zoomFromWheel(scale, event.deltaY)
    const moved = zoomPanAtFocal(
      { scale, tx, ty, focalX: event.clientX, focalY: event.clientY, centerX: box.centerX, centerY: box.centerY },
      nextScale,
    )
    setView(nextScale, moved.tx, moved.ty)
  }

  const onResetClick = () => reset()

  // 监听挂在 viewport（#historyList）上：内容重绘不丢监听。
  viewport.addEventListener('touchstart', onTouchStart, { passive: false })
  viewport.addEventListener('touchmove', onTouchMove, { passive: false })
  viewport.addEventListener('touchend', onTouchEnd, { passive: true })
  viewport.addEventListener('touchcancel', onTouchCancel, { passive: true })
  viewport.addEventListener('wheel', onWheel, { passive: false })
  if (resetButton) resetButton.addEventListener('click', onResetClick)

  // ---- 横滑切场 ----
  const ignored = (target) => {
    if (!target || typeof target.closest !== 'function') return false
    if (target.closest(SWIPE_IGNORE)) return true
    // 棋盘放大后，在棋盘区域左右滑是在平移查看，而不是切场。
    if (scale > 1.001 && target.closest('#historyList')) return true
    return false
  }

  const onSwipeStart = (event) => {
    if (!swipeRoot || event.touches.length !== 1) {
      swipeStart = null
      return
    }
    if (ignored(event.target)) {
      swipeStart = null
      return
    }
    const touch = event.touches[0]
    swipeStart = { x: touch.clientX, y: touch.clientY, at: performance.now(), id: touch.identifier }
  }

  const onSwipeEnd = (event) => {
    if (!swipeStart) return
    const start = swipeStart
    if (event.touches && event.touches.length > 0) return
    swipeStart = null
    const touch = event.changedTouches && event.changedTouches[0]
    if (!touch || touch.identifier !== start.id) return
    const direction = swipeDirection(touch.clientX - start.x, touch.clientY - start.y, performance.now() - start.at)
    if (!direction) return
    if (typeof canSwipe === 'function' && !canSwipe(direction)) return
    if (typeof onSwipe === 'function') onSwipe(direction)
  }

  const onSwipeCancel = () => {
    swipeStart = null
  }

  if (swipeRoot) {
    swipeRoot.addEventListener('touchstart', onSwipeStart, { passive: true })
    swipeRoot.addEventListener('touchend', onSwipeEnd, { passive: true })
    swipeRoot.addEventListener('touchcancel', onSwipeCancel, { passive: true })
  }

  // iOS Safari 的旧 gesture 事件会抢在 touch 之前把整页缩放。
  const onGestureStart = (event) => {
    if (event.cancelable) event.preventDefault()
  }
  content.addEventListener('gesturestart', onGestureStart, { passive: false })

  content.style.touchAction = 'pan-y'
  content.dataset.zoom = '1'
  const onResize = () => {
    if (scale > 1.001) setView(scale, tx, ty)
  }
  window.addEventListener('resize', onResize)

  return {
    getScale: () => scale,
    reset,
    destroy: () => {
      window.removeEventListener('resize', onResize)
      viewport.removeEventListener('touchstart', onTouchStart)
      viewport.removeEventListener('touchmove', onTouchMove)
      viewport.removeEventListener('touchend', onTouchEnd)
      viewport.removeEventListener('touchcancel', onTouchCancel)
      viewport.removeEventListener('wheel', onWheel)
      content.removeEventListener('gesturestart', onGestureStart)
      if (resetButton) resetButton.removeEventListener('click', onResetClick)
      if (swipeRoot) {
        swipeRoot.removeEventListener('touchstart', onSwipeStart)
        swipeRoot.removeEventListener('touchend', onSwipeEnd)
        swipeRoot.removeEventListener('touchcancel', onSwipeCancel)
      }
    },
  }
}
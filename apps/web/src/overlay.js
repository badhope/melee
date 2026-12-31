// OBS / 直播叠加层：只读事件流，画一张给镜头看的记分牌。
// 与观战页共用 view.js 的 reducer；不复制一套规则，避免直播和叠加层各说各话。
// 同时实现 CasparCG HTML 模板常见的生命周期契约：
//   window.meleeOverlay.update(data, debug) / play() / stop() / getState()
import { api, configure, gameMeta } from './api.js'
import { readStored } from './storage.js'
import { connectEvents } from './sse.js'
import { createView, reduce, replayView } from './view.js'
import { getLang, resolveLang, setLang, t } from './i18n.js'

export const OVERLAY_API_VERSION = 1

const params = new URLSearchParams(location.search)
if (params.get('preview') === '1') document.body.classList.add('preview')
setLang(resolveLang())
configure()

const root = document.getElementById('overlay')
let matchId = params.get('match') || readStored('melee.currentMatch') || ''
let view = createView()
let events = []
let closeStream = null
let reconnectTimer = null
let playing = true
let loadGeneration = 0
root.dataset.playing = 'true'

const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
}[ch]))

const PIECE_VALUES = { p: 1, n: 3, b: 3, r: 5, q: 9, k: 0 }

function material(board) {
  if (!Array.isArray(board)) return null
  let white = 0
  let black = 0
  for (const row of board) {
    if (!Array.isArray(row)) continue
    for (const cell of row) {
      const piece = String(cell || '')
      if (!piece) continue
      const value = PIECE_VALUES[piece.toLowerCase()] ?? 0
      if (piece === piece.toUpperCase()) white += value
      else black += value
    }
  }
  return { white, black, diff: white - black }
}

function boardMarkup(board, lastMove) {
  if (!Array.isArray(board)) {
    return `<div class="ob-empty">${esc(t('overlay.noBoard'))}</div>`
  }
  const rows = board.length
  const cols = Array.isArray(board[0]) ? board[0].length : 0
  const marked = new Set()
  if (lastMove && typeof lastMove === 'object' && rows === 8 && cols === 8) {
    for (const key of ['from', 'to']) {
      const value = String(lastMove[key] || '')
      if (/^[a-h][1-8]$/.test(value)) marked.add(`${8 - Number(value[1])}:${value.charCodeAt(0) - 97}`)
    }
  }
  return `<div class="ob-board" style="--cols:${Math.max(1, cols)}">${board.map((row, r) => {
    const cells = Array.isArray(row) ? row : []
    return `
    <div class="ob-row">${cells.map((cell, c) => `
      <span class="ob-cell ${((r + c) % 2 === 0) ? 'light' : 'dark'} ${marked.has(`${r}:${c}`) ? 'last' : ''}">${esc(cell || '')}</span>`).join('')}
    </div>`
  }).join('')}</div>`
}

function playerLine(name, index, active, winner) {
  const label = winner && winner === name ? '<b class="ob-win">WIN</b>' : ''
  return `<div class="ob-player ${active ? 'active' : ''}">
    <span class="ob-seat">${index + 1}</span><span class="ob-name">${esc(name)}</span>${label}
  </div>`
}

function render() {
  if (!matchId) {
    root.innerHTML = `<div class="ob-panel ob-bottom"><span class="ob-kicker">melee</span>
      <span class="ob-muted">${esc(t('overlay.waiting'))} · match=…</span></div>`
    return
  }
  const status = view.status === 'ended' ? t('overlay.ended') : view.status === 'live' ? t('overlay.live') : t('overlay.waiting')
  const active = view.currentPlayer || view.activePlayer
  const board = view.gameState && view.gameState.board
  const lastMove = view.gameState && view.gameState.lastMove
  const mat = material(board)
  const last = view.lastAction
  const narrationList = Array.isArray(view.narration) ? view.narration : []
  const lastNarration = narrationList.length ? narrationList[narrationList.length - 1] : null
  const narration = lastNarration && typeof lastNarration === 'object' ? (lastNarration.text || '') : ''
  const players = Array.isArray(view.players) ? view.players : []
  const source = view.imported ? (view.sourceLabel || view.source || 'external') : ''
  const game = gameMeta(view.gameKind).label
  const eventCount = view.seq >= 0 ? view.seq + 1 : 0
  const moveText = lastMove ? `${lastMove.from || '—'} → ${lastMove.to || '—'}` : (last ? `${last.player} ${last.value || ''}` : '—')
  const matText = mat && (mat.diff !== 0)
    ? `${mat.diff > 0 ? 'WHITE' : 'BLACK'} +${Math.abs(mat.diff)}`
    : t('overlay.material')

  root.innerHTML = `
    <div class="ob-top ob-panel">
      <div class="ob-headline"><span class="ob-dot ${view.status}"></span><b>${esc(status)}</b><span class="ob-game">${esc(game)}</span></div>
      <div class="ob-players">${players.map((name, index) => playerLine(name, index, active === name, view.winner)).join('')}</div>
    </div>
    ${board ? `<div class="ob-boardWrap ob-panel">${boardMarkup(board, lastMove)}
      <div class="ob-boardFoot"><span>${esc(t('overlay.board'))}</span><span>${esc(matText)}</span></div></div>` : ''}
    <div class="ob-bottom ob-panel">
      <div class="ob-kicker">${esc(source || 'melee')}${view.episodeId ? ` · #${esc(view.episodeId)}` : ''}</div>
      <div class="ob-last"><span>${esc(t('overlay.lastMove'))}</span><b>${esc(moveText)}</b><span class="ob-events">${esc(t('overlay.events', { n: eventCount }))}</span></div>
      <div class="ob-narr">${esc(narration || '—')}</div>
    </div>`
}

function disconnect() {
  if (reconnectTimer) {
    clearTimeout(reconnectTimer)
    reconnectTimer = null
  }
  if (closeStream) {
    const close = closeStream
    closeStream = null
    try {
      close()
    } catch {
      /* 流已经断开时清理函数可能抛错，不影响后续重连 */
    }
  }
}

async function load() {
  const generation = ++loadGeneration
  disconnect()
  if (!playing || !matchId) {
    render()
    return
  }
  try {
    const batch = (await api.events(matchId, -1, 320)).events || []
    if (generation !== loadGeneration || !playing) return
    events = batch
    view = replayView(events)
    render()
    const stream = await connectEvents(matchId, {
      after: events.length ? events[events.length - 1].seq : null,
      onEvent: (event) => {
        if (generation !== loadGeneration || !playing) return
        if (events.length && event.seq <= events[events.length - 1].seq) return
        events.push(event)
        view = reduce(view, event)
        render()
      },
      onError: () => {
        if (generation !== loadGeneration) return
        root.dataset.error = '1'
      },
      onOpen: () => {
        if (generation !== loadGeneration) return
        delete root.dataset.error
      },
    })
    if (generation !== loadGeneration || !playing) {
      try {
        stream?.()
      } catch {
        /* 加载期间被 stop() 取消：丢弃已经建立的流 */
      }
      return
    }
    closeStream = stream
  } catch (error) {
    if (generation !== loadGeneration || !playing) return
    root.innerHTML = `<div class="ob-panel ob-bottom"><span class="ob-kicker">melee</span>
      <span class="ob-muted">${esc(t('overlay.disconnected'))}</span></div>`
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null
      if (playing) load()
    }, 5000)
  }
}

function getState() {
  return {
    ok: true,
    version: OVERLAY_API_VERSION,
    playing,
    matchId,
    lang: getLang(),
    status: view.status,
    seq: view.seq,
    events: events.length,
    connected: Boolean(closeStream),
  }
}

/**
 * CasparCG / 控制室下发的数据入口（同步返回当前状态）。
 * 支持字段：
 *   matchId  切换比赛（会重新拉取事件流）
 *   lang     'zh' | 'en'，切换后立即重绘
 *   preview  boolean，切换预览底色
 *   visible  boolean，false 时保留状态但隐藏面板
 *   event    单条事件，直接经 reducer 合并进当前画面
 *   view     完整视图快照（控制室离线回放时使用）
 */
function update(data = {}, debug = false) {
  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    return { ...getState(), ok: false, error: 'invalid-data' }
  }
  const previousMatch = matchId
  let needsReload = false
  let needsRender = false
  if (typeof data.matchId === 'string' && data.matchId.trim() && data.matchId.trim() !== matchId) {
    matchId = data.matchId.trim()
    events = []
    view = createView()
    needsReload = true
    needsRender = true
  }
  if (typeof data.lang === 'string' && data.lang !== getLang()) {
    setLang(data.lang)
    needsRender = true
  }
  if (typeof data.preview === 'boolean') {
    document.body.classList.toggle('preview', data.preview)
  }
  if (typeof data.visible === 'boolean') {
    root.hidden = !data.visible
    root.dataset.visible = data.visible ? 'true' : 'false'
  }
  if (data.view && typeof data.view === 'object') {
    view = data.view
    needsRender = true
  }
  if (data.event && typeof data.event === 'object') {
    view = reduce(view, data.event)
    needsRender = true
  }
  if (needsReload) {
    if (playing) load()
    else render()
  } else if (needsRender) {
    render()
  }
  if (typeof CustomEvent === 'function') {
    window.dispatchEvent(new CustomEvent('meleeoverlay:update', {
      detail: { keys: Object.keys(data), debug: Boolean(debug), matchChanged: previousMatch !== matchId },
    }))
  }
  return getState()
}

function play() {
  const wasPlaying = playing
  playing = true
  root.dataset.playing = 'true'
  if (!wasPlaying) {
    if (matchId) load()
    else render()
  }
  if (typeof CustomEvent === 'function') {
    window.dispatchEvent(new CustomEvent('meleeoverlay:play', { detail: { resumed: !wasPlaying } }))
  }
  return getState()
}

function stop() {
  const wasPlaying = playing
  playing = false
  loadGeneration += 1
  disconnect()
  root.dataset.playing = 'false'
  if (typeof CustomEvent === 'function') {
    window.dispatchEvent(new CustomEvent('meleeoverlay:stop', { detail: { wasPlaying } }))
  }
  return getState()
}

// 与 CasparCG HTML 模板的 window.update/play/stop 约定同时兼容；
// 新接入方优先使用带命名空间的 window.meleeOverlay，避免和其它模板脚本撞名。
const meleeOverlay = Object.freeze({
  version: OVERLAY_API_VERSION,
  update,
  play,
  stop,
  getState,
})
window.meleeOverlay = meleeOverlay
window.update = update
window.play = play
window.stop = stop

window.addEventListener('beforeunload', () => {
  playing = false
  loadGeneration += 1
  disconnect()
})

if (!matchId) render()
else load()
// Web Coding Arena broadcast page: same prompt, different models, live previews.
import { api, apiBase, authHeaders, configure, gameMeta, propagateQuery, el, pageUrl, token } from './api.js'
import { readStored, writeStored } from './storage.js'
import { connectEvents } from './sse.js'
import { createView, reduce, replayView } from './view.js'
import { applyI18n, resolveLang, setLang, t } from './i18n.js'
import { mountLangSwitch } from './nav.js'
import { mountThemeSwitch } from './theme.js'
import { initRoleGuard } from './role.js'

installChrome()
configure()
propagateQuery()
initRoleGuard()
applyI18n()

const params = new URLSearchParams(location.search)
let matchId = params.get('match') || ''
let view = createView()
let events = []
let closeStream = null
let attachToken = 0
let focusedPlayer = null
let layout = 'grid'
let modalPlayer = null
let modalItem = null
let replayLibPromise = null
const replayState = { events: [], recording: false, stopping: false, started: false, player: '', replayer: null }

function installChrome() {
  setLang(resolveLang())
  const actions = document.querySelector('.wcActions')
  if (!actions) return
  const themeSpan = document.createElement('span')
  themeSpan.className = 'langbox'
  const langSpan = document.createElement('span')
  langSpan.className = 'langbox'
  actions.prepend(langSpan)
  actions.prepend(themeSpan)
  mountThemeSwitch(themeSpan)
  mountLangSwitch(langSpan)
}

function previewSrc(player) {
  const suffix = token() ? `?token=${encodeURIComponent(token())}` : ''
  return `${apiBase()}/matches/${encodeURIComponent(matchId)}/preview/${encodeURIComponent(player)}${suffix}`
}

function submissions() {
  return Array.isArray(view.submissions) ? view.submissions : []
}

function players() {
  if (
    Array.isArray(view.players) &&
    view.players.length
  ) return view.players
  return (view.prompt && view.prompt.order) || []
}

function scoreAwards() {
  const subs = submissions()
  if (!subs.length) return []
  const categories = [
    ['design', 'wc.awardDesign'],
    ['interaction', 'wc.awardInteraction'],
    ['accessibility', 'wc.awardA11y'],
    ['brief', 'wc.awardBrief'],
  ]
  const out = []
  for (const [key, label] of categories) {
    const best = [...subs].sort((a, b) => ((b.scores || {})[key] || 0) - ((a.scores || {})[key] || 0))[0]
    if (best) out.push({ key, label: t(label), player: best.player, value: (best.scores || {})[key] || 0 })
  }
  return out
}

function render() {
  const list = players()
  const subs = submissions()
  if (layout === 'focus' && (!focusedPlayer || !list.includes(focusedPlayer))) {
    focusedPlayer = subs[0]?.player || list[0] || null
  }
  const byPlayer = new Map(subs.map((item) => [item.player, item]))
  const prompt = view.prompt
  el('wcMatch').textContent = matchId || '—'
  el('wcStatus').textContent = view.status === 'ended' ? t('wc.statusEnded') : view.status === 'live' ? t('wc.statusLive') : t('wc.statusWaiting')
  el('wcCount').textContent = `${subs.length} / ${list.length || view.playerCount || 0}`
  el('wcPromptTitle').textContent = prompt?.title || t('wc.waitingPrompt')
  el('wcPromptText').textContent = prompt?.brief || t('wc.waitingHint')
  el('wcReqs').textContent = ''
  ;(prompt?.requirements || []).forEach((req) => {
    const span = document.createElement('span')
    span.textContent = req
    el('wcReqs').appendChild(span)
  })
  // Winner banner
  const winnerBanner = el('wcWinner')
  if (view.status === 'ended' && view.winner) {
    winnerBanner.hidden = false
    el('wcWinnerName').textContent = view.winner
    const w = byPlayer.get(view.winner)
    el('wcWinnerLine').textContent = w
      ? `${w.title} · ${w.total}/40 · ${t('wc.grade', { grade: w.grade || '—' })} · ${(w.bytes / 1024).toFixed(1)} KB`
      : ''
    const confetti = el('wcConfetti')
    if (!confetti.childElementCount) {
      for (let i = 0; i < 22; i += 1) {
        const bit = document.createElement('i')
        bit.style.left = `${(i * 4.7) % 100}%`
        bit.style.animationDelay = `${(i % 7) * 0.18}s`
        bit.style.background = i % 2 ? 'var(--accent)' : 'var(--accent-b)'
        confetti.appendChild(bit)
      }
    }
  } else {
    winnerBanner.hidden = true
  }
  // Awards strip
  const awards = el('wcAwards')
  awards.textContent = ''
  scoreAwards().forEach((award) => {
    const wrap = document.createElement('div')
    wrap.className = 'wcAward'
    const label = document.createElement('em')
    label.textContent = award.label
    const name = document.createElement('b')
    name.textContent = award.player
    const value = document.createElement('em')
    value.textContent = `${award.value}/10`
    wrap.append(label, name, value)
    awards.appendChild(wrap)
  })
  // Grid
  const grid = el('wcGrid')
  grid.classList.toggle('focus', layout === 'focus')
  const existing = new Map([...grid.children].map((node) => [node.dataset.player, node]))
  const seen = new Set()
  const colors = ['var(--accent)', 'var(--accent-b)', 'var(--game-2, var(--accent))', 'var(--game-3, var(--accent))']
  list.forEach((player, index) => {
    const item = byPlayer.get(player)
    const active = view.activePlayer === player && view.status !== 'ended'
    const winner = view.winner === player
    let card = existing.get(player)
    if (!card) {
      card = document.createElement('article')
      card.className = 'wcCard'
      card.dataset.player = player
      card.innerHTML = `
        <header class="wcCardHead">
          <div class="wcWho"><i></i><div><b class="wcName"></b><small class="wcTitle"></small></div></div>
          <div class="wcScoreBadge"><b class="wcTotal">…</b><small class="wcGrade"></small></div>
        </header>
        <div class="wcMeters"></div>
        <div class="wcFrame"></div>
        <footer class="wcCardFoot">
          <span class="wcMeta"></span>
          <div class="wcCardBtns">
            <button class="wcMini wcInspect" type="button">${t('wc.inspect')}</button>
            <a class="wcMini wcOpen" target="_blank" rel="noopener noreferrer">${t('wc.openTab')}</a>
            <button class="wcMini wcFocus" type="button">${t('wc.focus')}</button>
          </div>
        </footer>`
      card.querySelector('.wcInspect').addEventListener('click', () => openModal(player))
      card.querySelector('.wcFocus').addEventListener('click', () => {
        if (layout === 'focus') {
          layout = 'grid'
          el('wcLayoutGrid').classList.add('on')
          el('wcLayoutFocus').classList.remove('on')
          render()
          return
        }
        focusedPlayer = player
        layout = 'focus'
        el('wcLayoutFocus').classList.add('on')
        el('wcLayoutGrid').classList.remove('on')
        render()
      })
      grid.appendChild(card)
    }
    seen.add(player)
    card.classList.toggle('winner', winner)
    card.classList.toggle('active', active)
    card.classList.toggle('focused', focusedPlayer === player || layout === 'grid')
    card.querySelector('.wcWho i').style.background = colors[index % colors.length]
    const nameNode = card.querySelector('.wcName')
    nameNode.textContent = player
    if (winner) {
      // 每次轮询重绘都重建徽标：旧的 insertAdjacentHTML('beforeend', ...)
      // 会不断叠加「赢家」标签，重复渲染 N 次会出现 N 个徽标。
      const ribbon = document.createElement('span')
      ribbon.className = 'wcRibbon'
      ribbon.textContent = t('wc.winnerShort')
      nameNode.appendChild(ribbon)
    }
    card.querySelector('.wcTitle').textContent = item?.title || (active ? t('wc.coding') : t('wc.waiting'))
    card.querySelector('.wcTotal').textContent = item ? String(item.total) : active ? '…' : '—'
    card.querySelector('.wcGrade').textContent = item ? t('wc.grade', { grade: item.grade || '—' }) : ''
    const meters = card.querySelector('.wcMeters')
    meters.textContent = ''
    const defs = [
      ['design', t('wc.design')],
      ['interaction', t('wc.interaction')],
      ['accessibility', t('wc.accessibility')],
      ['brief', t('wc.briefFit')],
    ]
    defs.forEach(([key, label]) => {
      const value = item ? (item.scores || {})[key] ?? 0 : 0
      const meter = document.createElement('div')
      meter.className = 'wcMeter'
      const line = document.createElement('span')
      line.innerHTML = `<em>${label}</em><b>${item ? value : '—'}</b>`
      const bar = document.createElement('i')
      bar.style.setProperty('--v', `${value * 10}%`)
      meter.append(line, bar)
      meters.appendChild(meter)
    })
    const frame = card.querySelector('.wcFrame')
    if (item) {
      let iframe = frame.querySelector('iframe')
      if (!iframe) {
        frame.textContent = ''
        iframe = document.createElement('iframe')
        iframe.setAttribute('sandbox', 'allow-scripts')
        iframe.title = `${player} preview`
        iframe.src = previewSrc(player)
        frame.appendChild(iframe)
      }
    } else {
      frame.innerHTML = `<div class="wcWaiting"><i aria-hidden="true"></i><span>${active ? t('wc.coding') : t('wc.queued')}</span></div>`
    }
    const auditBrief = item && item.accessibilityAudit
      ? ` · ${t('wc.a11yAudit', { mode: item.accessibilityAudit.mode || 'static', count: (item.accessibilityAudit.violationIds || []).length })}`
      : ''
    const meta = item
      ? `${(item.bytes / 1024).toFixed(1)} KB · ${item.title}${auditBrief}`
      : active
        ? t('wc.liveWriting')
        : t('wc.queued')
    card.querySelector('.wcMeta').textContent = meta
    const open = card.querySelector('.wcOpen')
    open.href = previewSrc(player)
  })
  ;[...grid.children].forEach((node) => {
    if (!seen.has(node.dataset.player)) node.remove()
  })
  const link = el('wc3d')
  if (link && matchId) {
    link.disabled = false
    link.onclick = () => { location.href = pageUrl('arena3d.html', { match: matchId }) }
  }
}

function a11yAuditText(item) {
  const audit = item?.accessibilityAudit
  if (!audit) return ''
  const ids = Array.isArray(audit.violationIds) ? audit.violationIds : []
  const base = t('wc.a11yAudit', { mode: audit.mode || 'static', count: ids.length })
  return ids.length ? `${base} · ${ids.join(', ')}` : base
}

function replayStatus(key, params) {
  const node = el('wcReplayStatus')
  if (node) node.textContent = params ? t(key, params) : t(key)
}

function cleanupReplay() {
  if (replayState.replayer) {
    try {
      replayState.replayer.pause?.()
    } catch {
      /* 回放器可能已自行结束 */
    }
    replayState.replayer = null
  }
  const stage = el('wcReplayStage')
  if (stage) {
    stage.innerHTML = ''
    stage.hidden = true
  }
  const frame = el('wcReplayFrame')
  if (frame) {
    frame.hidden = true
    frame.src = 'about:blank'
  }
  const panel = el('wcReplayPanel')
  if (panel) panel.hidden = true
  const modalFrame = el('wcModalFrame')
  if (modalFrame) modalFrame.hidden = false
  replayState.events = []
  replayState.recording = false
  replayState.stopping = false
  replayState.started = false
  replayState.player = ''
}

function loadRrweb() {
  if (window.rrweb) return Promise.resolve(window.rrweb)
  if (!replayLibPromise) {
    replayLibPromise = new Promise((resolve, reject) => {
      const script = document.createElement('script')
      script.src = './vendor/rrweb/rrweb.umd.min.js'
      script.async = true
      script.onload = () => (window.rrweb ? resolve(window.rrweb) : reject(new Error('rrweb unavailable')))
      script.onerror = () => reject(new Error('rrweb load failed'))
      document.head.appendChild(script)
    }).catch((error) => {
      replayLibPromise = null
      throw error
    })
  }
  return replayLibPromise
}

function fitReplay(stage) {
  const wrapper = stage.querySelector('.replayer-wrapper')
  if (!wrapper) return
  // rrweb 的 Replayer 按原始视口宽度排 DOM；舞台窄时等比缩小，避免横向溢出。
  const width = wrapper.scrollWidth || wrapper.offsetWidth || 1
  const scale = Math.min(1, (stage.clientWidth - 8) / width)
  if (scale > 0 && scale < 1) wrapper.style.transform = `scale(${scale})`
}

async function playReplay() {
  if (replayState.started) return
  replayState.started = true
  const stage = el('wcReplayStage')
  const frame = el('wcReplayFrame')
  const stopBtn = el('wcReplayStop')
  if (stopBtn) stopBtn.hidden = true
  if (!stage || !replayState.events.length) {
    replayStatus('wc.replayEmpty')
    return
  }
  try {
    const lib = await loadRrweb()
    const Replayer = lib.Replayer || (lib.default && lib.default.Replayer)
    if (!Replayer) throw new Error('Replayer missing')
    if (frame) {
      frame.hidden = true
      frame.src = 'about:blank'
    }
    stage.hidden = false
    stage.innerHTML = ''
    const replayer = new Replayer(replayState.events, {
      root: stage,
      speed: 2,
      showDebug: false,
      mouseTail: true,
      skipInactive: false,
    })
    replayState.replayer = replayer
    replayer.play()
    replayStatus('wc.replayPlaying', { count: replayState.events.length })
    requestAnimationFrame(() => fitReplay(stage))
  } catch (error) {
    replayStatus('wc.replayFailed', { error: String(error.message || error) })
  }
}

function stopRecording() {
  if (!replayState.recording || replayState.stopping) return
  replayState.stopping = true
  const frame = el('wcReplayFrame')
  const button = el('wcReplayStop')
  if (button) button.disabled = true
  try {
    frame?.contentWindow?.postMessage({ source: 'melee-webcoding-host', type: 'stop' }, '*')
  } catch (error) {
    replayState.stopping = false
    replayState.recording = false
    replayStatus('wc.replayFailed', { error: String(error.message || error) })
    return
  }
  // 极端情况下录制页还没接上桥接脚本：不要永远卡在“停止中”。
  setTimeout(() => {
    if (!replayState.stopping) return
    replayState.stopping = false
    replayState.recording = false
    if (replayState.events.length) playReplay()
    else replayStatus('wc.replayEmpty')
  }, 1200)
}

function startRecording() {
  if (!modalPlayer || !modalItem) return
  cleanupReplay()
  const panel = el('wcReplayPanel')
  const frame = el('wcReplayFrame')
  const stage = el('wcReplayStage')
  if (!panel || !frame || !stage) return
  panel.hidden = false
  el('wcModalFrame').hidden = true
  frame.hidden = false
  stage.hidden = true
  stage.innerHTML = ''
  const stopBtn = el('wcReplayStop')
  if (stopBtn) {
    stopBtn.hidden = false
    stopBtn.disabled = false
  }
  replayState.events = []
  replayState.recording = true
  replayState.stopping = false
  replayState.started = false
  replayState.player = modalPlayer
  replayStatus('wc.replayRecording', { count: 0 })
  const base = previewSrc(modalPlayer)
  frame.src = `${base}${base.includes('?') ? '&' : '?'}record=1`
  loadRrweb().catch((error) => {
    if (replayState.recording) replayStatus('wc.replayFailed', { error: String(error.message || error) })
  })
}

function onReplayMessage(event) {
  const frame = el('wcReplayFrame')
  if (!frame || frame.hidden || event.source !== frame.contentWindow) return
  const data = event.data || {}
  if (data.source !== 'melee-webcoding-record') return
  if (data.matchId !== matchId || data.player !== replayState.player) return
  if (data.type === 'ready') {
    replayStatus('wc.replayRecording', { count: replayState.events.length })
    return
  }
  if (data.type === 'event' && data.event) {
    if (!replayState.recording) return
    if (replayState.events.length < 4000) replayState.events.push(data.event)
    replayStatus('wc.replayRecording', { count: replayState.events.length })
    return
  }
  if (data.type === 'stopped') {
    replayState.recording = false
    replayState.stopping = false
    playReplay()
    return
  }
  if (data.type === 'error') {
    replayState.recording = false
    replayState.stopping = false
    replayStatus('wc.replayFailed', { error: String(data.message || 'rrweb') })
  }
}

function openModal(player) {
  const item = submissions().find((row) => row.player === player)
  if (!item) return
  modalPlayer = player
  modalItem = item
  cleanupReplay()
  const auditText = a11yAuditText(item)
  el('wcModalTitle').textContent = `${player} · ${item.title}`
  el('wcModalMeta').textContent = `${item.total}/40 · ${t('wc.grade', { grade: item.grade || '—' })} · ${(item.bytes / 1024).toFixed(1)} KB${auditText ? ` · ${auditText}` : ''}`
  el('wcModalFrame').src = previewSrc(player)
  el('wcModalLink').href = previewSrc(player)
  el('wcModal').hidden = false
  el('wcModalClose').focus()
}

function closeModal() {
  cleanupReplay()
  modalPlayer = null
  modalItem = null
  el('wcModal').hidden = true
  el('wcModalFrame').src = 'about:blank'
}

el('wcReplayBtn').addEventListener('click', startRecording)
el('wcReplayStop').addEventListener('click', stopRecording)
el('wcReplayReset').addEventListener('click', startRecording)
window.addEventListener('message', onReplayMessage)

el('wcModalClose').addEventListener('click', closeModal)
el('wcModal').addEventListener('click', (event) => { if (event.target === el('wcModal')) closeModal() })
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && !el('wcModal').hidden) closeModal()
})
el('wcLayoutGrid').addEventListener('click', () => { layout = 'grid'; el('wcLayoutGrid').classList.add('on'); el('wcLayoutFocus').classList.remove('on'); render() })
el('wcLayoutFocus').addEventListener('click', () => {
  layout = 'focus'
  el('wcLayoutFocus').classList.add('on')
  el('wcLayoutGrid').classList.remove('on')
  const list = players()
  if (!focusedPlayer || !list.includes(focusedPlayer)) {
    focusedPlayer = submissions()[0]?.player || list[0] || null
  }
  render()
})

async function attach(id) {
  const token = ++attachToken
  closeStream?.()
  closeStream = null
  matchId = id
  writeStored('melee.webcoding.match', id)
  // Keep token/api/lang query params; dropping them broke reloads in
  // split-origin or token-auth deployments.
  const url = new URL(location.href)
  url.searchParams.set('match', id)
  history.replaceState(null, '', `${url.pathname}${url.search}${url.hash}`)
  try {
    const snapshot = await api.events(id, -1, 500)
    if (token !== attachToken) return
    events = snapshot.events || []
    view = replayView(events)
    render()
    if (view.status !== 'ended') {
      const streamClose = await connectEvents(id, {
        baseUrl: apiBase(),
        after: events.length ? events[events.length - 1].seq : -1,
        onEvent: (event) => {
          if (token !== attachToken) return
          if (events.length && event.seq <= events[events.length - 1].seq) return
          events.push(event)
          view = reduce(view, event)
          render()
          if (event.type === 'match.ended') {
            closeStream?.()
            closeStream = null
            if (el('wcWinner')) el('wcWinner').scrollIntoView({ behavior: 'smooth', block: 'nearest' })
          }
        },
        onError: () => {
          if (token === attachToken) el('wcStatus').textContent = t('wc.reconnecting')
        },
      })
      if (token !== attachToken) {
        streamClose?.()
        return
      }
      closeStream = streamClose
    }
  } catch (error) {
    if (token === attachToken) el('wcStatus').textContent = `Error: ${String(error.message || error)}`
  }
}

async function newRound() {
  const count = Number(el('wcModels').value) || 3
  const names = ['Model A', 'Model B', 'Model C', 'Model D'].slice(0, count)
  el('wcNew').disabled = true
  try {
    const body = {
      game: 'web-coding',
      seed: Math.floor(Math.random() * 1_000_000),
      players: names.map((id, index) => ({ id, delayMs: 1200 + index * 800 })),
    }
    const created = await api.createMatch(body)
    await attach(created.matchId)
  } catch (error) {
    el('wcStatus').textContent = `Error: ${String(error.message || error)}`
  } finally {
    el('wcNew').disabled = false
  }
}

el('wcNew').addEventListener('click', newRound)
el('wcStatus').textContent = t('wc.statusLoading')

async function boot() {
  if (matchId) return attach(matchId)
  const saved = readStored('melee.webcoding.match')
  if (saved) return attach(saved)
  try {
    const data = await api.archive({ limit: 1, game: 'web-coding' })
    if (data.items && data.items.length) return attach(data.items[0].matchId)
  } catch { /* fall through to empty */ }
  el('wcPromptTitle').textContent = t('wc.waitingPrompt')
  el('wcPromptText').textContent = t('wc.waitingHint')
  el('wcStatus').textContent = t('wc.statusWaiting')
}
boot()
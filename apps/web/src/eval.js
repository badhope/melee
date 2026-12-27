// Evaluation board + BYOK studio. All dynamic text goes through textContent / DOM APIs.
import { el, request, toast, formatTime } from './api.js'
import { bootstrapPage } from './ui.js'
import { getLang, t } from './i18n.js'
import { can, loadMe } from './role.js'

bootstrapPage({ active: 'eval', titleKey: 'eval.pageTitle' })

const TRACK_ORDER = ['cyber', 'code', 'web', 'sql', 'data', 'agent', 'math', 'office']
let meta = { tracks: [], quickTasks: 0, fullTasks: 0, trackCount: 8, tracksById: new Map() }
let models = []
let runs = []
let board = null
let boardTrack = 'all'
let selectedEntryKey = ''
let selectedModelId = ''
let pickedTracks = new Set()
let canWrite = true
let activeRun = null
let activeRunId = ''
let renderedRunSignature = ''
let pollTimer = null
let polling = false
let radarResizeBound = false
let radarThemeBound = false
let activeTab = 'board'

function trackInfo(id) {
  return meta.tracksById.get(id) || { id, name: id, nameEn: id, icon: '' }
}

function trackName(id) {
  const info = trackInfo(id)
  return getLang() === 'zh' ? info.name : info.nameEn || info.name
}

function statusLabel(status) {
  const key = `eval.status${String(status || '').charAt(0).toUpperCase()}${String(status || '').slice(1)}`
  return t(key)
}

function errorText(error) {
  const message = error instanceof Error ? error.message : String(error)
  return message.replace(/^(\d{3})\s*/, '$1 ').slice(0, 360)
}

function switchTab(tab, { keepHash = false } = {}) {
  activeTab = tab === 'studio' ? 'studio' : 'board'
  const boardTab = el('evTabBoard')
  const studioTab = el('evTabStudio')
  const boardPanel = el('evPanelBoard')
  const studioPanel = el('evPanelStudio')
  const onBoard = activeTab === 'board'
  boardTab.classList.toggle('on', onBoard)
  studioTab.classList.toggle('on', !onBoard)
  boardTab.setAttribute('aria-selected', String(onBoard))
  studioTab.setAttribute('aria-selected', String(!onBoard))
  boardTab.tabIndex = onBoard ? 0 : -1
  studioTab.tabIndex = onBoard ? -1 : 0
  boardPanel.hidden = !onBoard
  studioPanel.hidden = onBoard
  if (!keepHash) {
    const hash = onBoard ? '' : '#studio'
    try { history.replaceState(null, '', `${location.pathname}${location.search}${hash}`) } catch { /* file:// */ }
  }
  if (!onBoard) renderModels()
  if (onBoard) {
    requestAnimationFrame(() => {
      const current = (board?.entries || []).find((item) => item.modelKey === selectedEntryKey) || (board?.entries || [])[0]
      const node = el('evRadarCanvas')
      if (current && node) drawRadar(node, current)
    })
  }
}

function updateKpis() {
  el('evKpiModels').textContent = board ? String(board.totalModels ?? 0) : '—'
  el('evKpiRuns').textContent = String(runs.length)
  el('evKpiTracks').textContent = String(meta.trackCount || meta.tracks.length || 8)
  el('evKpiTasks').textContent = String(meta.fullTasks || 0)
}

// ---------- leaderboard ----------

function renderTrackChips() {
  const wrap = el('evTrackChips')
  wrap.textContent = ''
  const items = [{ id: 'all', label: t('eval.trackAll') }, ...meta.tracks.map((item) => ({
    id: item.id,
    label: getLang() === 'zh' ? item.name : item.nameEn || item.name,
  }))]
  for (const item of items) {
    const button = document.createElement('button')
    button.type = 'button'
    button.className = `evChip${boardTrack === item.id ? ' on' : ''}`
    button.textContent = item.label
    button.setAttribute('aria-pressed', String(boardTrack === item.id))
    button.addEventListener('click', () => selectBoardTrack(item.id))
    wrap.appendChild(button)
  }
}

async function selectBoardTrack(trackId) {
  boardTrack = trackId
  renderTrackChips()
  try {
    const query = trackId === 'all' ? '' : `?track=${encodeURIComponent(trackId)}`
    board = await request(`/eval/leaderboard${query}`)
    if (!board.entries.some((entry) => entry.modelKey === selectedEntryKey)) {
      selectedEntryKey = board.entries[0]?.modelKey || ''
    }
    renderBoard()
    updateKpis()
  } catch (error) {
    el('evBoardList').textContent = t('eval.boardErr', { error: errorText(error) })
    toast(t('eval.boardErr', { error: errorText(error) }), 'bad')
  }
}

function miniTrackStrip(entry) {
  const strip = document.createElement('div')
  strip.className = 'evMiniTracks'
  strip.setAttribute('aria-hidden', 'true')
  for (const id of TRACK_ORDER) {
    const bar = document.createElement('i')
    const score = Number(entry.tracks?.[id]?.score || 0)
    bar.style.setProperty('--v', `${Math.max(0, Math.min(100, score))}%`)
    bar.title = t('eval.trackScore', { name: trackName(id), score: score.toFixed(1) })
    strip.appendChild(bar)
  }
  return strip
}

function renderBoard() {
  const list = el('evBoardList')
  list.textContent = ''
  const entries = board?.entries || []
  if (!entries.length) {
    const empty = document.createElement('div')
    empty.className = 'evEmpty'
    const title = document.createElement('b')
    title.textContent = t('eval.noEntriesTitle')
    const body = document.createElement('p')
    body.textContent = t('eval.noEntriesBody')
    const cta = document.createElement('button')
    cta.type = 'button'
    cta.className = 'evBtn primary'
    cta.textContent = t('eval.goStudio')
    cta.addEventListener('click', () => switchTab('studio'))
    empty.append(title, body, cta)
    list.appendChild(empty)
    renderProfile(null)
    return
  }
  if (!entries.some((entry) => entry.modelKey === selectedEntryKey)) {
    selectedEntryKey = entries[0].modelKey
  }
  for (const entry of entries) {
    const button = document.createElement('button')
    button.type = 'button'
    button.className = `evEntry${entry.modelKey === selectedEntryKey ? ' on' : ''}`
    button.setAttribute('aria-pressed', String(entry.modelKey === selectedEntryKey))
    const rank = document.createElement('span')
    rank.className = 'evRank'
    rank.textContent = `#${entry.rank}`
    const main = document.createElement('span')
    main.className = 'evEntryMain'
    const name = document.createElement('span')
    name.className = 'evEntryName'
    name.textContent = entry.name
    const metaLine = document.createElement('span')
    metaLine.className = 'evEntryMeta'
    metaLine.textContent = `${entry.provider} · ${entry.model}`
    main.append(name, metaLine, miniTrackStrip(entry))
    const badges = document.createElement('span')
    badges.className = 'evEntryBadges'
    const tagCovered = document.createElement('span')
    tagCovered.className = 'evTag'
    tagCovered.textContent = t('eval.covered', { n: entry.tracksCovered, total: entry.trackCount })
    badges.appendChild(tagCovered)
    if (entry.runs) {
      const tagRuns = document.createElement('span')
      tagRuns.className = 'evTag'
      tagRuns.textContent = t('eval.runsCount', { n: entry.runs })
      badges.appendChild(tagRuns)
    }
    main.appendChild(badges)
    const scoreBox = document.createElement('span')
    scoreBox.className = 'evEntryScore'
    const scoreValue = document.createElement('b')
    const numericScore = Number(entry.score || 0)
    scoreValue.textContent = `${numericScore.toFixed(numericScore % 1 === 0 ? 0 : 1)}%`
    const scoreLabel = document.createElement('span')
    scoreLabel.textContent = boardTrack === 'all'
      ? t('eval.overallLabel')
      : trackName(boardTrack)
    scoreBox.append(scoreValue, scoreLabel)
    button.append(rank, main, scoreBox)
    button.addEventListener('click', () => {
      selectedEntryKey = entry.modelKey
      renderBoard()
    })
    list.appendChild(button)
  }
  const selected = entries.find((entry) => entry.modelKey === selectedEntryKey) || entries[0]
  renderProfile(selected)
}

function renderProfile(entry) {
  const box = el('evProfile')
  box.textContent = ''
  if (!entry) {
    const empty = document.createElement('div')
    empty.className = 'evProfileEmpty'
    empty.textContent = t('eval.profileEmpty')
    box.appendChild(empty)
    return
  }
  const head = document.createElement('div')
  head.className = 'evProfileHead'
  const eyebrow = document.createElement('p')
  eyebrow.className = 'evEyebrow'
  eyebrow.textContent = t('eval.capability')
  const name = document.createElement('h3')
  name.textContent = entry.name
  const sub = document.createElement('p')
  sub.textContent = `${entry.provider} · ${entry.model}`
  head.append(eyebrow, name, sub)
  box.appendChild(head)

  const radarWrap = document.createElement('div')
  radarWrap.className = 'evRadarWrap'
  const canvas = document.createElement('canvas')
  canvas.id = 'evRadarCanvas'
  canvas.setAttribute('role', 'img')
  canvas.setAttribute('aria-label', `${entry.name} · ${t('eval.radarAria')}`)
  radarWrap.appendChild(canvas)
  box.appendChild(radarWrap)

  const bars = document.createElement('div')
  bars.className = 'evProfileBars'
  for (const id of TRACK_ORDER) {
    const row = document.createElement('div')
    row.className = 'evProfileBar'
    const label = document.createElement('em')
    label.textContent = trackName(id)
    const track = document.createElement('span')
    const fill = document.createElement('i')
    const info = entry.tracks?.[id]
    const score = info ? Number(info.score || 0) : 0
    fill.style.width = `${Math.max(0, Math.min(100, score))}%`
    track.appendChild(fill)
    const value = document.createElement('b')
    value.textContent = info ? `${score.toFixed(score % 1 === 0 ? 0 : 1)}%` : '—'
    if (!info) value.title = t('eval.noTrack')
    row.append(label, track, value)
    bars.appendChild(row)
  }
  box.appendChild(bars)

  const foot = document.createElement('div')
  foot.className = 'evProfileFoot'
  const overall = document.createElement('span')
  overall.className = 'evTag'
  overall.textContent = `${Number(entry.overallScore || 0).toFixed(2)}%`
  foot.appendChild(overall)
  if (entry.bestElapsedMs !== null && entry.bestElapsedMs !== undefined) {
    const elapsed = document.createElement('span')
    elapsed.className = 'evTag'
    elapsed.textContent = t('eval.bestElapsed', { s: entry.bestElapsedMs })
    foot.appendChild(elapsed)
  }
  if (entry.bestCostUsd !== null && entry.bestCostUsd !== undefined) {
    const cost = document.createElement('span')
    cost.className = 'evTag'
    cost.textContent = t('eval.bestCost', { cost: Number(entry.bestCostUsd).toFixed(4) })
    foot.appendChild(cost)
  }
  if (entry.lastRunAt) {
    const last = document.createElement('span')
    last.className = 'evTag'
    last.textContent = t('eval.lastRun', { time: formatTime(entry.lastRunAt) })
    foot.appendChild(last)
  }
  box.appendChild(foot)

  requestAnimationFrame(() => drawRadar(canvas, entry))
  const redrawCurrentRadar = () => {
    const current = (board?.entries || []).find((item) => item.modelKey === selectedEntryKey) || (board?.entries || [])[0]
    const node = el('evRadarCanvas')
    if (current && node) drawRadar(node, current)
  }
  if (!radarResizeBound) {
    radarResizeBound = true
    let timer = null
    window.addEventListener('resize', () => {
      clearTimeout(timer)
      timer = setTimeout(redrawCurrentRadar, 120)
    })
  }
  if (!radarThemeBound) {
    radarThemeBound = true
    document.addEventListener('melee:theme', () => requestAnimationFrame(redrawCurrentRadar))
  }
}

function drawRadar(canvas, entry) {
  const rect = canvas.getBoundingClientRect()
  const size = Math.max(220, Math.round(rect.width || 300))
  const dpr = Math.min(2, window.devicePixelRatio || 1)
  canvas.width = Math.round(size * dpr)
  canvas.height = Math.round(size * dpr)
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, size, size)
  const css = getComputedStyle(document.documentElement)
  const line = css.getPropertyValue('--line').trim()
  const soft = css.getPropertyValue('--line-soft').trim()
  const ink = css.getPropertyValue('--txt').trim()
  const faint = css.getPropertyValue('--faint').trim()
  const accent = css.getPropertyValue('--a').trim()
  const accent2 = css.getPropertyValue('--b').trim()
  const cx = size / 2
  const cy = size / 2 + 2
  const radius = size / 2 - 34
  const count = TRACK_ORDER.length
  const angle = (index) => -Math.PI / 2 + (index * Math.PI * 2) / count
  const point = (index, ratio) => [cx + Math.cos(angle(index)) * radius * ratio, cy + Math.sin(angle(index)) * radius * ratio]

  for (let ring = 1; ring <= 4; ring += 1) {
    ctx.beginPath()
    for (let i = 0; i < count; i += 1) {
      const [x, y] = point(i, ring / 4)
      if (i === 0) ctx.moveTo(x, y)
      else ctx.lineTo(x, y)
    }
    ctx.closePath()
    ctx.strokeStyle = ring === 4 ? line : soft
    ctx.lineWidth = 1
    ctx.stroke()
  }
  for (let i = 0; i < count; i += 1) {
    const [x, y] = point(i, 1)
    ctx.beginPath()
    ctx.moveTo(cx, cy)
    ctx.lineTo(x, y)
    ctx.strokeStyle = soft
    ctx.lineWidth = 1
    ctx.stroke()
  }
  ctx.beginPath()
  TRACK_ORDER.forEach((id, index) => {
    const score = Math.max(0, Math.min(100, Number(entry.tracks?.[id]?.score || 0))) / 100
    const [x, y] = point(index, score)
    if (index === 0) ctx.moveTo(x, y)
    else ctx.lineTo(x, y)
  })
  ctx.closePath()
  ctx.globalAlpha = 0.2
  ctx.fillStyle = accent
  ctx.fill()
  ctx.globalAlpha = 1
  ctx.strokeStyle = accent
  ctx.lineWidth = 2
  ctx.stroke()
  TRACK_ORDER.forEach((id, index) => {
    const score = Math.max(0, Math.min(100, Number(entry.tracks?.[id]?.score || 0))) / 100
    const [x, y] = point(index, score)
    ctx.beginPath()
    ctx.arc(x, y, 3.5, 0, Math.PI * 2)
    ctx.fillStyle = index % 2 ? accent2 : accent
    ctx.fill()
    ctx.strokeStyle = '#fff'
    ctx.lineWidth = 1.5
    ctx.stroke()
  })
  ctx.font = `600 10.5px ${css.getPropertyValue('--mono').trim() || 'monospace'}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  TRACK_ORDER.forEach((id, index) => {
    const [x, y] = point(index, 1.18)
    ctx.fillStyle = entry.tracks?.[id] ? ink : faint
    ctx.fillText(t(`eval.trackShort.${id}`), x, y)
  })
}

// ---------- studio: models ----------

async function reloadModels() {
  try {
    const data = await request('/eval/models')
    models = data.models || []
  } catch (error) {
    toast(t('eval.modelsErr', { error: errorText(error) }), 'bad')
  }
  if (selectedModelId && !models.some((item) => item.modelId === selectedModelId)) selectedModelId = ''
  if (!selectedModelId && models.length) selectedModelId = models[0].modelId
  renderModels()
  updateStartState()
}

function renderModels() {
  const list = el('evModelList')
  if (!list) return
  list.textContent = ''
  if (!models.length) {
    const empty = document.createElement('p')
    empty.className = 'evCardHint'
    empty.textContent = t('eval.modelsEmpty')
    list.appendChild(empty)
    return
  }
  for (const model of models) {
    const item = document.createElement('div')
    item.className = `evModelItem${model.modelId === selectedModelId ? ' on' : ''}`
    const label = document.createElement('label')
    label.className = 'evModelRadio'
    const radio = document.createElement('input')
    radio.type = 'radio'
    radio.name = 'evModelRadio'
    radio.value = model.modelId
    radio.checked = model.modelId === selectedModelId
    radio.disabled = !canWrite
    radio.addEventListener('change', () => {
      selectedModelId = model.modelId
      for (const node of list.querySelectorAll('.evModelItem')) {
        const radioNode = node.querySelector('input[type="radio"]')
        node.classList.toggle('on', Boolean(radioNode && radioNode.value === selectedModelId))
      }
      updateStartState()
    })
    const text = document.createElement('span')
    const title = document.createElement('b')
    title.textContent = model.name
    const metaLine = document.createElement('small')
    metaLine.textContent = `${model.provider} · ${model.model} · key ${model.keyFingerprint || '—'}`
    text.append(title, metaLine)
    label.append(radio, text)
    const actions = document.createElement('div')
    actions.className = 'evModelItemActions'
    const test = document.createElement('button')
    test.type = 'button'
    test.className = 'evBtn sm ghost'
    test.textContent = t('eval.test')
    test.disabled = !canWrite
    test.addEventListener('click', () => testModel(model, test))
    const remove = document.createElement('button')
    remove.type = 'button'
    remove.className = 'evBtn sm ghost'
    remove.textContent = t('eval.remove')
    remove.disabled = !canWrite
    remove.addEventListener('click', () => removeModel(model))
    actions.append(test, remove)
    item.append(label, actions)
    list.appendChild(item)
  }
}

async function testModel(model, button = null) {
  const status = el('evModelStatus')
  status.className = 'evStatusLine'
  status.textContent = '…'
  if (button) button.disabled = true
  try {
    const data = await request(`/eval/models/${encodeURIComponent(model.modelId)}/test`, { method: 'POST', timeoutMs: 45000 })
    if (data.ok) {
      const line = t('eval.testedOk', { ms: data.elapsedMs, reply: (data.replyPreview || '').replace(/\s+/g, ' ').slice(0, 40) })
      status.className = 'evStatusLine ok'
      status.textContent = line
      toast(line)
    } else {
      const line = t('eval.testedBad', { error: data.error || '' })
      status.className = 'evStatusLine bad'
      status.textContent = line
      toast(line, 'bad')
    }
  } catch (error) {
    const line = t('eval.testedBad', { error: errorText(error) })
    status.className = 'evStatusLine bad'
    status.textContent = line
    toast(line, 'bad')
  } finally {
    if (button) button.disabled = !canWrite
  }
}

async function removeModel(model) {
  if (!window.confirm(t('eval.removeConfirm'))) return
  try {
    await request(`/eval/models/${encodeURIComponent(model.modelId)}`, { method: 'DELETE' })
    toast(t('eval.removeOk'))
    await reloadModels()
  } catch (error) {
    toast(errorText(error), 'bad')
  }
}

function bindModelForm() {
  const form = el('evModelForm')
  form.addEventListener('submit', async (event) => {
    event.preventDefault()
    if (!canWrite) return
    const status = el('evModelStatus')
    const button = el('evSaveModel')
    const payload = {
      name: el('evName').value.trim(),
      baseUrl: el('evBaseUrl').value.trim(),
      model: el('evModelId').value.trim(),
      protocol: el('evProtocol').value,
      apiKey: el('evApiKey').value,
      temperature: Number(el('evTemp').value || 0.2),
      maxTokens: Number(el('evMaxTokens').value || 4096),
    }
    const priceIn = el('evPriceIn').value.trim()
    const priceOut = el('evPriceOut').value.trim()
    if (priceIn !== '') payload.priceInputPerMTok = Number(priceIn)
    if (priceOut !== '') payload.priceOutputPerMTok = Number(priceOut)
    if (!payload.name || !payload.baseUrl || !payload.model || !payload.apiKey) {
      status.className = 'evStatusLine bad'
      status.textContent = t('eval.modelRequired')
      return
    }
    button.disabled = true
    status.className = 'evStatusLine'
    status.textContent = '…'
    try {
      const created = await request('/eval/models', { method: 'POST', body: payload })
      el('evApiKey').value = ''
      status.className = 'evStatusLine ok'
      status.textContent = t('eval.saveOk')
      toast(t('eval.saveOk'))
      selectedModelId = created.modelId
      await reloadModels()
    } catch (error) {
      const line = errorText(error)
      status.className = 'evStatusLine bad'
      status.textContent = line
      toast(line, 'bad')
    } finally {
      button.disabled = !canWrite
    }
  })
}

// ---------- studio: tracks & plan ----------

function renderPicks() {
  const wrap = el('evTrackPick')
  wrap.textContent = ''
  for (const track of meta.tracks) {
    const label = document.createElement('label')
    label.className = `evPick${pickedTracks.has(track.id) ? ' on' : ''}`
    const input = document.createElement('input')
    input.type = 'checkbox'
    input.checked = pickedTracks.has(track.id)
    input.value = track.id
    input.disabled = !canWrite
    input.addEventListener('change', () => {
      if (input.checked) pickedTracks.add(track.id)
      else pickedTracks.delete(track.id)
      label.classList.toggle('on', input.checked)
      updateStartState()
    })
    const text = document.createElement('span')
    const title = document.createElement('b')
    title.textContent = trackName(track.id)
    const small = document.createElement('small')
    const skills = (getLang() === 'zh' ? track.skills : track.skillsEn) || track.skills || []
    const skillText = skills.slice(0, 2).join(' · ')
    small.textContent = skillText ? `${t('eval.taskCount', { n: track.taskCount })} · ${skillText}` : t('eval.taskCount', { n: track.taskCount })
    text.append(title, small)
    label.append(input, text)
    wrap.appendChild(label)
  }
}

function plannedTaskCount() {
  const profile = el('evSuiteProfile')?.value || 'quick'
  let total = 0
  for (const track of meta.tracks) {
    if (!pickedTracks.has(track.id)) continue
    total += profile === 'full' ? track.taskCount : Math.min(1, track.taskCount)
  }
  return total
}

function updateStartState() {
  const profile = el('evSuiteProfile')?.value || 'quick'
  const hint = el('evPlanHint')
  if (hint) {
    hint.textContent = t('eval.plan', {
      tasks: plannedTaskCount(),
      profile: t(profile === 'full' ? 'eval.fullName' : 'eval.quickName'),
    })
  }
  const start = el('evStart')
  if (start) start.disabled = !canWrite || !selectedModelId || pickedTracks.size === 0
  const save = el('evSaveModel')
  if (save) save.disabled = !canWrite
}

function bindStudioControls() {
  el('evSuiteProfile').addEventListener('change', updateStartState)
  el('evStart').addEventListener('click', startRun)
  el('evRefreshRun').addEventListener('click', () => {
    if (activeRunId) selectRun(activeRunId)
    else toast(t('eval.runEmpty'))
  })
}

async function startRun() {
  const status = el('evStartStatus')
  if (!selectedModelId) {
    status.className = 'evStatusLine bad'
    status.textContent = t('eval.modelRequired')
    return
  }
  if (!pickedTracks.size) {
    status.className = 'evStatusLine bad'
    status.textContent = t('eval.pickRequired')
    return
  }
  const seedRaw = el('evSeed').value.trim()
  const body = {
    modelId: selectedModelId,
    tracks: meta.tracks.filter((track) => pickedTracks.has(track.id)).map((track) => track.id),
    profile: el('evSuiteProfile').value || 'quick',
    submitToLeaderboard: el('evPublish').checked,
  }
  if (seedRaw !== '') {
    const parsed = Number(seedRaw)
    if (!Number.isInteger(parsed) || parsed < 0 || parsed > 2147483647) {
      status.className = 'evStatusLine bad'
      status.textContent = t('eval.seedInvalid')
      return
    }
    body.seed = parsed
  }
  const button = el('evStart')
  button.disabled = true
  status.className = 'evStatusLine'
  status.textContent = t('eval.starting')
  try {
    const run = await request('/eval/runs', { method: 'POST', body })
    status.className = 'evStatusLine ok'
    status.textContent = t('eval.started')
    activeRunId = run.runId
    activeRun = run
    renderRun()
    renderMyRuns()
    ensurePolling()
    loadRuns()
    toast(t('eval.started'))
  } catch (error) {
    const line = t('eval.startErr', { error: errorText(error) })
    status.className = 'evStatusLine bad'
    status.textContent = line
    toast(line, 'bad')
  } finally {
    updateStartState()
  }
}

// ---------- runs ----------

async function loadRuns() {
  try {
    const data = await request('/eval/runs?limit=40')
    runs = data.runs || []
  } catch (error) {
    const line = t('eval.runsErr', { error: errorText(error) })
    el('evMyRuns').textContent = line
    toast(line, 'bad')
    return
  }
  renderMyRuns()
  updateKpis()
}

function highlightRunItems() {
  const box = el('evMyRuns')
  if (!box) return
  for (const node of box.querySelectorAll('.evRunItem')) {
    node.classList.toggle('on', node.dataset.runId === activeRunId)
  }
}

function renderMyRuns() {
  const box = el('evMyRuns')
  if (!box) return
  box.textContent = ''
  if (!runs.length) {
    const empty = document.createElement('p')
    empty.className = 'evCardHint'
    empty.textContent = t('eval.myRunsEmpty')
    box.appendChild(empty)
    return
  }
  for (const run of runs) {
    const button = document.createElement('button')
    button.type = 'button'
    button.className = `evRunItem${run.runId === activeRunId ? ' on' : ''}`
    button.dataset.runId = run.runId
    const left = document.createElement('span')
    const name = document.createElement('b')
    name.textContent = run.modelName
    const metaLine = document.createElement('small')
    const tracks = (run.tracks || []).map((id) => t(`eval.trackShort.${id}`)).join(' · ')
    const legacy = run.suiteVersion && meta.suiteVersion && run.suiteVersion !== meta.suiteVersion ? ` · ${run.suiteVersion}` : ''
    metaLine.textContent = `${tracks || t('eval.taskCount', { n: run.totalTasks })} · ${formatTime(run.createdAt)}${legacy}`
    const pill = document.createElement('span')
    pill.className = `evStatusPill ${run.status}`
    pill.textContent = statusLabel(run.status)
    left.append(name, metaLine, pill)
    const score = document.createElement('span')
    score.className = 'evRunItemScore'
    score.textContent = `${Number(run.percent || 0).toFixed(Number(run.percent || 0) % 1 === 0 ? 0 : 1)}%`
    button.append(left, score)
    button.addEventListener('click', () => selectRun(run.runId))
    box.appendChild(button)
  }
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

async function selectRun(runId) {
  const previousRunId = activeRunId
  activeRunId = runId
  highlightRunItems()
  try {
    const detail = await request(`/eval/runs/${encodeURIComponent(runId)}`)
    activeRun = detail
    renderRun(true)
    ensurePolling()
  } catch (error) {
    activeRunId = previousRunId
    highlightRunItems()
    toast(t('eval.runErr', { error: errorText(error) }), 'bad')
  }
}

function ensurePolling() {
  stopPolling()
  if (!activeRun || !['queued', 'running'].includes(activeRun.status)) return
  const watchedRunId = activeRunId
  pollTimer = setInterval(async () => {
    if (polling) return
    polling = true
    try {
      const detail = await request(`/eval/runs/${encodeURIComponent(watchedRunId)}`)
      if (watchedRunId !== activeRunId) return
      activeRun = detail
      renderRun()
      if (!['queued', 'running'].includes(detail.status)) {
        stopPolling()
        await loadRuns()
        if (detail.public) await refreshBoard()
      }
    } catch { /* next tick retries */ } finally {
      polling = false
    }
  }, 1200)
}

async function refreshBoard() {
  try {
    const query = boardTrack === 'all' ? '' : `?track=${encodeURIComponent(boardTrack)}`
    board = await request(`/eval/leaderboard${query}`)
    renderBoard()
    updateKpis()
  } catch { /* board refresh is best-effort */ }
}

function runSignature(run) {
  if (!run) return 'empty'
  const results = Array.isArray(run.results) ? run.results : []
  return JSON.stringify([
    run.runId, run.status, run.completedTasks, run.passedTasks, run.score, run.percent, run.error,
    run.public, run.elapsedMs, run.inputTokens, run.outputTokens, run.costUsd, run.suiteVersion,
    results.map((item) => [item.taskId, item.status, item.score, item.passed, item.error, item.elapsedMs, item.detail, item.updatedAt]),
  ])
}

function renderRun(force = false) {
  const summary = el('evRunSummary')
  const resultsBox = el('evRunResults')
  if (!summary || !resultsBox) return
  const signature = runSignature(activeRun)
  if (!force && signature === renderedRunSignature) return
  renderedRunSignature = signature
  const openSet = new Set([...resultsBox.querySelectorAll('details.evResult[open]')].map((node) => node.dataset.taskId))
  summary.textContent = ''
  resultsBox.textContent = ''
  if (!activeRun) {
    const empty = document.createElement('div')
    empty.className = 'evEmpty'
    empty.textContent = t('eval.runEmpty')
    summary.appendChild(empty)
    return
  }
  const run = activeRun
  const head = document.createElement('div')
  head.className = 'evRunHead'
  const left = document.createElement('div')
  const title = document.createElement('h3')
  title.textContent = run.modelName
  const metaLine = document.createElement('p')
  metaLine.textContent = `${run.provider} · ${run.model} · ${run.runId} · ${t('eval.runMeta', { tasks: run.totalTasks, seed: run.seed })}`
  left.append(title, metaLine)
  const scoreBox = document.createElement('div')
  scoreBox.className = 'evRunScore'
  const scoreValue = document.createElement('b')
  scoreValue.textContent = `${Number(run.percent || 0).toFixed(Number(run.percent || 0) % 1 === 0 ? 0 : 1)}%`
  const scoreLabel = document.createElement('span')
  scoreLabel.textContent = statusLabel(run.status)
  scoreBox.append(scoreValue, scoreLabel)
  head.append(left, scoreBox)
  summary.appendChild(head)

  const progress = document.createElement('div')
  progress.className = 'evProgress'
  progress.setAttribute('role', 'progressbar')
  progress.setAttribute('aria-valuemin', '0')
  progress.setAttribute('aria-valuemax', String(run.totalTasks || 0))
  progress.setAttribute('aria-valuenow', String(run.completedTasks || 0))
  progress.setAttribute('aria-label', t('eval.progress', { done: run.completedTasks || 0, total: run.totalTasks || 0 }))
  const fill = document.createElement('i')
  fill.style.width = `${Math.max(0, Math.min(100, Number(run.progress || 0) * 100))}%`
  progress.appendChild(fill)
  summary.appendChild(progress)

  const stats = document.createElement('div')
  stats.className = 'evRunStats'
  const pills = [
    t('eval.progress', { done: run.completedTasks || 0, total: run.totalTasks || 0 }),
    t('eval.passedCount', { passed: run.passedTasks || 0 }),
    run.public ? t('eval.publicBadge') : t('eval.privateBadge'),
  ]
  if (run.elapsedMs) pills.push(t('eval.elapsedRun', { s: Math.round(run.elapsedMs / 100) / 10 }))
  if (run.inputTokens || run.outputTokens) pills.push(t('eval.tokens', { input: run.inputTokens || 0, output: run.outputTokens || 0 }))
  if (run.costUsd !== null && run.costUsd !== undefined) pills.push(t('eval.costRun', { cost: Number(run.costUsd).toFixed(4) }))
  if (run.suiteVersion && meta.suiteVersion && run.suiteVersion !== meta.suiteVersion) {
    pills.push(t('eval.legacySuite', { suite: run.suiteVersion }))
  }
  for (const label of pills) {
    const pill = document.createElement('span')
    pill.className = 'evTag'
    pill.textContent = label
    stats.appendChild(pill)
  }
  summary.appendChild(stats)

  if (Array.isArray(run.tracksSummary) && run.tracksSummary.length) {
    const bar = document.createElement('div')
    bar.className = 'evRunTrackBar'
    for (const item of run.tracksSummary) {
      const pill = document.createElement('span')
      pill.className = 'evRunTrackPill'
      pill.textContent = `${trackName(item.track)} ${Number(item.percent || 0).toFixed(0)}% · ${item.passed}/${item.total}`
      bar.appendChild(pill)
    }
    summary.appendChild(bar)
  }

  if (run.error) {
    const errorLine = document.createElement('p')
    errorLine.className = 'evStatusLine bad'
    errorLine.textContent = `${t('eval.errorLabel')}: ${run.error}`
    summary.appendChild(errorLine)
  } else if (run.status === 'queued') {
    const wait = document.createElement('p')
    wait.className = 'evStatusLine'
    wait.textContent = t('eval.waitingWorker')
    summary.appendChild(wait)
  }

  const actions = document.createElement('div')
  actions.className = 'evRunActions'
  const suiteMatches = !meta.suiteVersion || !run.suiteVersion || run.suiteVersion === meta.suiteVersion
  if (run.status === 'completed' && !run.public && run.mine && run.owned !== false && canWrite && suiteMatches) {
    const publish = document.createElement('button')
    publish.type = 'button'
    publish.className = 'evBtn primary'
    publish.textContent = t('eval.publish')
    publish.addEventListener('click', async () => {
      publish.disabled = true
      publish.textContent = t('eval.publishing')
      try {
        const updated = await request(`/eval/runs/${encodeURIComponent(run.runId)}/publish`, { method: 'POST' })
        activeRun = updated
        toast(t('eval.published'))
        renderRun()
        renderMyRuns()
        await loadRuns()
        await refreshBoard()
      } catch (error) {
        const line = t('eval.publishErr', { error: errorText(error) })
        toast(line, 'bad')
        publish.disabled = false
        publish.textContent = t('eval.publish')
      }
    })
    actions.appendChild(publish)
  } else if (run.status === 'completed' && run.public) {
    const viewBoard = document.createElement('button')
    viewBoard.type = 'button'
    viewBoard.className = 'evBtn ghost'
    viewBoard.textContent = t('eval.tabBoard')
    viewBoard.addEventListener('click', () => switchTab('board'))
    actions.appendChild(viewBoard)
  }
  if (actions.childElementCount) summary.appendChild(actions)

  const results = Array.isArray(run.results) ? run.results : []
  let markedRunning = false
  for (const result of results) {
    let displayStatus = result.status
    if (run.status === 'failed' && result.status === 'pending') {
      displayStatus = 'skipped'
    } else if (run.status === 'running' && result.status === 'pending' && !markedRunning) {
      displayStatus = 'running'
      markedRunning = true
    }
    const details = document.createElement('details')
    details.className = 'evResult'
    details.dataset.taskId = result.taskId
    details.dataset.status = displayStatus
    details.dataset.passed = String(Boolean(result.passed))
    if (openSet.has(result.taskId)) details.open = true
    const summaryRow = document.createElement('summary')
    const dot = document.createElement('span')
    dot.className = 'evResultDot'
    dot.setAttribute('aria-hidden', 'true')
    const title = document.createElement('span')
    title.className = 'evResultTitle'
    title.textContent = result.title
    const trackTag = document.createElement('span')
    trackTag.className = 'evTag'
    trackTag.textContent = t(`eval.trackShort.${result.track}`)
    const score = document.createElement('span')
    score.className = 'evResultScore'
    if (displayStatus === 'done') {
      const pct = result.maxScore ? Math.round((Number(result.score || 0) / Number(result.maxScore)) * 100) : 0
      score.textContent = `${pct}%${result.elapsedMs ? ` · ${(result.elapsedMs / 1000).toFixed(1)}s` : ''}`
    } else {
      score.textContent = t(`eval.result${String(displayStatus).charAt(0).toUpperCase()}${String(displayStatus).slice(1)}`)
    }
    summaryRow.append(dot, title, trackTag, score)
    details.appendChild(summaryRow)

    const body = document.createElement('div')
    body.className = 'evResultBody'
    if (result.error) {
      const error = document.createElement('p')
      error.className = 'evStatusLine bad'
      error.textContent = result.error
      body.appendChild(error)
    }
    if (result.detail) {
      const detail = document.createElement('p')
      detail.className = 'evStatusLine'
      detail.textContent = result.detail
      body.appendChild(detail)
    }
    if (Array.isArray(result.checks) && result.checks.length) {
      const checks = document.createElement('div')
      checks.className = 'evChecks'
      for (const check of result.checks) {
        const pill = document.createElement('span')
        pill.className = `evCheckPill ${check.ok ? 'ok' : 'bad'}`
        pill.textContent = check.detail ? `${check.name}: ${check.detail}` : check.name
        checks.appendChild(pill)
      }
      body.appendChild(checks)
    }
    const promptHead = document.createElement('h4')
    promptHead.textContent = t('eval.prompt')
    const promptPre = document.createElement('pre')
    promptPre.className = 'evPre'
    promptPre.textContent = result.prompt || ''
    body.append(promptHead, promptPre)
    if (!['pending', 'skipped'].includes(displayStatus)) {
      const outputHead = document.createElement('h4')
      outputHead.textContent = t('eval.output')
      const outputPre = document.createElement('pre')
      outputPre.className = 'evPre'
      outputPre.textContent = result.output || (displayStatus === 'running' ? t('eval.waitingWorker') : '—')
      body.append(outputHead, outputPre)
    }
    details.appendChild(body)
    resultsBox.appendChild(details)
  }
}

// ---------- boot ----------

function applyWriteAccess() {
  for (const id of ['evSuiteProfile', 'evSeed', 'evPublish']) {
    const node = el(id)
    if (node) node.disabled = !canWrite
  }
  const form = el('evModelForm')
  if (form) {
    for (const node of form.querySelectorAll('input, select, textarea')) node.disabled = !canWrite
  }
  updateStartState()
}

function onTabKey(event) {
  if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return
  event.preventDefault()
  let next = activeTab === 'board' ? 'studio' : 'board'
  if (event.key === 'Home') next = 'board'
  if (event.key === 'End') next = 'studio'
  switchTab(next)
  el(next === 'studio' ? 'evTabStudio' : 'evTabBoard').focus()
}

function showInitError(message) {
  const boardList = el('evBoardList')
  if (boardList) {
    boardList.textContent = ''
    const box = document.createElement('div')
    box.className = 'evEmpty'
    const text = document.createElement('p')
    text.textContent = message
    const retry = document.createElement('button')
    retry.type = 'button'
    retry.className = 'evBtn primary'
    retry.textContent = t('common.retry')
    retry.addEventListener('click', () => location.reload())
    box.append(text, retry)
    boardList.appendChild(box)
  }
  for (const id of ['evMyRuns', 'evRunSummary']) {
    const node = el(id)
    if (node) node.textContent = message
  }
  toast(message, 'bad')
}

async function boot() {
  bindModelForm()
  bindStudioControls()
  el('evTabBoard').addEventListener('click', () => switchTab('board'))
  el('evTabStudio').addEventListener('click', () => switchTab('studio'))
  el('evTabBoard').addEventListener('keydown', onTabKey)
  el('evTabStudio').addEventListener('keydown', onTabKey)
  el('evBoardRefresh').addEventListener('click', () => selectBoardTrack(boardTrack))
  const initialStudio = location.hash === '#studio'
  switchTab(initialStudio ? 'studio' : 'board', { keepHash: true })

  const me = await loadMe()
  canWrite = can(me, 'write_eval')
  if (!canWrite) {
    el('evRoleHint').textContent = t('eval.roleHint', { role: me?.role || 'viewer' })
  } else if (me && me.role && me.role !== 'admin') {
    el('evRoleHint').textContent = t('eval.roleWriterHint', { role: me.role })
  }
  applyWriteAccess()

  try {
    const [tracksRes, modelsRes, runsRes, boardRes] = await Promise.all([
      request('/eval/tracks'),
      request('/eval/models'),
      request('/eval/runs?limit=40'),
      request(`/eval/leaderboard${boardTrack === 'all' ? '' : `?track=${encodeURIComponent(boardTrack)}`}`),
    ])
    meta = {
      ...tracksRes,
      tracksById: new Map((tracksRes.tracks || []).map((item) => [item.id, item])),
    }
    pickedTracks = new Set((meta.tracks || []).map((item) => item.id))
    models = modelsRes.models || []
    runs = runsRes.runs || []
    board = boardRes
    if (!selectedModelId && models.length) selectedModelId = models[0].modelId
    if (runs.length && !activeRunId) {
      activeRunId = runs[0].runId
      activeRun = runs[0]
    }
    renderTrackChips()
    renderBoard()
    renderPicks()
    renderModels()
    renderMyRuns()
    renderRun(true)
    updateKpis()
    updateStartState()
    // 即使最新评测已经完成，也拉取详情以展示逐题结果；运行中则同时启动轮询。
    if (activeRunId) await selectRun(activeRunId)
  } catch (error) {
    showInitError(t('eval.initErr', { error: errorText(error) }))
  }
}

boot()

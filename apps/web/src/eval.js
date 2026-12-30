// Evaluation board + BYOK studio. All dynamic text goes through textContent / DOM APIs.
import { el, request, toast, formatTime } from './api.js'
import { bootstrapPage } from './ui.js'
import { getLang, t } from './i18n.js'
import { can, loadMe } from './role.js'

bootstrapPage({ active: 'eval', titleKey: 'eval.pageTitle' })

const TRACK_ORDER = ['cyber', 'code', 'web', 'sql', 'data', 'agent', 'incident', 'math', 'office']
let meta = { tracks: [], quickTasks: 0, fullTasks: 0, trackCount: 9, tracksById: new Map() }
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
const BOARD_SORTS = ['overall', 'mean', 'coverage', 'cost', 'latency', 'name']
const COMPARE_COLORS = ['--a', '--b', '--game-3']
const TABS = {
  board: ['evTabBoard', 'evPanelBoard'],
  studio: ['evTabStudio', 'evPanelStudio'],
  consult: ['evTabConsult', 'evPanelConsult'],
  tasks: ['evTabTracks', 'evPanelTracks'],
}
let boardSort = 'overall'
let boardSearch = ''
let compareKeys = new Set()
let compareResizeBound = false
let taskCatalog = []
let tasksTrack = ''
let tasksLoading = false
let consultTasks = []
let consultations = []
let activeConsultationId = ''
let activeConsult = null
let consultPollTimer = null
let consultPolling = false
let consultLoaded = false
let consultPicked = new Set()
let consultPickedTouched = false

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
  activeTab = TABS[tab] ? tab : 'board'
  for (const [name, [tabId, panelId]] of Object.entries(TABS)) {
    const active = name === activeTab
    const tabNode = el(tabId)
    const panelNode = el(panelId)
    if (tabNode) {
      tabNode.classList.toggle('on', active)
      tabNode.setAttribute('aria-selected', String(active))
      tabNode.tabIndex = active ? 0 : -1
    }
    if (panelNode) panelNode.hidden = !active
  }
  if (!keepHash) {
    const hash = activeTab === 'board' ? '' : `#${activeTab}`
    try { history.replaceState(null, '', `${location.pathname}${location.search}${hash}`) } catch { /* file:// */ }
  }
  if (activeTab !== 'consult') clearConsultPoll()
  if (activeTab === 'studio') renderModels()
  if (activeTab === 'consult') ensureConsultData()
  if (activeTab === 'tasks') {
    renderTaskGuides()
    ensureTaskCatalog()
  }
  if (activeTab === 'board') {
    requestAnimationFrame(() => {
      const current = (board?.entries || []).find((item) => item.modelKey === selectedEntryKey) || (board?.entries || [])[0]
      const node = el('evRadarCanvas')
      if (current && node) drawRadar(node, current)
      const cmp = el('evCompareRadar')
      const entries = selectedCompareEntries()
      if (cmp && entries.length >= 2) drawCompareRadar(cmp, entries)
    })
  }
}

function updateKpis() {
  el('evKpiModels').textContent = board ? String(board.totalModels ?? 0) : '—'
  el('evKpiRuns').textContent = String(runs.length)
  el('evKpiTracks').textContent = String(meta.trackCount || meta.tracks.length || 9)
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

function boardQuery() {
  const params = new URLSearchParams()
  if (boardTrack && boardTrack !== 'all') params.set('track', boardTrack)
  if (boardSort && boardSort !== 'overall') params.set('sort', boardSort)
  const qs = params.toString()
  return qs ? `?${qs}` : ''
}

function syncBoardUrl() {
  try {
    const url = new URL(location.href)
    if (boardTrack && boardTrack !== 'all') url.searchParams.set('track', boardTrack)
    else url.searchParams.delete('track')
    if (boardSort && boardSort !== 'overall') url.searchParams.set('sort', boardSort)
    else url.searchParams.delete('sort')
    if (selectedEntryKey) url.searchParams.set('model', selectedEntryKey)
    else url.searchParams.delete('model')
    history.replaceState(null, '', `${url.pathname}${url.search}${url.hash}`)
  } catch { /* file:// */ }
}

async function copyText(text) {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch { /* fall through to legacy path */ }
  try {
    const area = document.createElement('textarea')
    area.value = text
    area.setAttribute('readonly', '')
    area.style.position = 'fixed'
    area.style.opacity = '0'
    document.body.appendChild(area)
    area.select()
    const ok = document.execCommand('copy')
    area.remove()
    return ok
  } catch {
    return false
  }
}

async function shareBoard() {
  syncBoardUrl()
  const ok = await copyText(location.href)
  toast(t(ok ? 'eval.shareCopied' : 'eval.shareFailed'), ok ? undefined : 'bad')
}

async function loadBoard() {
  try {
    board = await request(`/eval/leaderboard${boardQuery()}`)
    const keys = new Set((board.entries || []).map((entry) => entry.modelKey))
    for (const key of [...compareKeys]) if (!keys.has(key)) compareKeys.delete(key)
    if (!board.entries.some((entry) => entry.modelKey === selectedEntryKey)) {
      selectedEntryKey = board.entries[0]?.modelKey || ''
    }
    renderTrackChips()
    renderBoard()
    updateKpis()
    updateCompareTray()
    renderCompare()
    syncBoardUrl()
  } catch (error) {
    const line = t('eval.boardErr', { error: errorText(error) })
    el('evBoardList').textContent = line
    toast(line, 'bad')
  }
}

async function selectBoardTrack(trackId) {
  boardTrack = trackId
  await loadBoard()
}

function fmtNum(value) {
  const numeric = Number(value)
  return Number.isFinite(numeric) ? numeric.toFixed(numeric % 1 === 0 ? 0 : 1) : '—'
}

function trackStatTitle(name, info) {
  if (!info) return t('eval.noTrack')
  if (Number(info.attempts || 1) < 2) {
    return `${name}: ${fmtNum(info.score)}% · ${t('eval.oneAttempt')}`
  }
  return t('eval.trackStatTitle', {
    name,
    best: fmtNum(info.score),
    mean: fmtNum(info.meanScore),
    sd: fmtNum(info.stddev),
    low: fmtNum(info.ci95Low),
    high: fmtNum(info.ci95High),
    pass: fmtNum(info.passRate),
    n: info.attempts,
  })
}

function miniTrackStrip(entry) {
  const strip = document.createElement('div')
  strip.className = 'evMiniTracks'
  strip.setAttribute('aria-hidden', 'true')
  for (const id of TRACK_ORDER) {
    const bar = document.createElement('i')
    const info = entry.tracks?.[id]
    const score = Number(info?.score || 0)
    bar.style.setProperty('--v', `${Math.max(0, Math.min(100, score))}%`)
    bar.title = trackStatTitle(trackName(id), info)
    if (Number(info?.attempts || 1) > 1) bar.classList.add('repeated')
    strip.appendChild(bar)
  }
  return strip
}

function emptyState(titleText, bodyText, ctaText, onClick) {
  const empty = document.createElement('div')
  empty.className = 'evEmpty'
  const title = document.createElement('b')
  title.textContent = titleText
  const body = document.createElement('p')
  body.textContent = bodyText
  empty.append(title, body)
  if (ctaText && onClick) {
    const cta = document.createElement('button')
    cta.type = 'button'
    cta.className = 'evBtn primary'
    cta.textContent = ctaText
    cta.addEventListener('click', onClick)
    empty.appendChild(cta)
  }
  return empty
}

function selectEntry(modelKey) {
  selectedEntryKey = modelKey
  const list = el('evBoardList')
  for (const row of list?.querySelectorAll('.evEntry') || []) {
    const on = row.dataset.modelKey === modelKey
    row.classList.toggle('on', on)
    row.querySelector('.evEntrySelect')?.setAttribute('aria-pressed', String(on))
  }
  const entry = (board?.entries || []).find((item) => item.modelKey === modelKey) || null
  renderProfile(entry)
  syncBoardUrl()
}

function toggleCompare(modelKey) {
  if (compareKeys.has(modelKey)) {
    compareKeys.delete(modelKey)
  } else {
    if (compareKeys.size >= 3) {
      toast(t('eval.compareLimit'))
      return
    }
    compareKeys.add(modelKey)
  }
  const selected = compareKeys.has(modelKey)
  for (const row of el('evBoardList')?.querySelectorAll('.evEntry') || []) {
    if (row.dataset.modelKey !== modelKey) continue
    row.classList.toggle('compare-on', selected)
    const btn = row.querySelector('.evCompareBtn')
    if (btn) {
      btn.setAttribute('aria-pressed', String(selected))
      btn.textContent = t(selected ? 'eval.compareAdded' : 'eval.compareAdd')
    }
  }
  updateCompareTray()
  renderCompare()
}

function clearCompare() {
  if (!compareKeys.size) return
  compareKeys.clear()
  for (const row of el('evBoardList')?.querySelectorAll('.evEntry') || []) {
    row.classList.remove('compare-on')
    const btn = row.querySelector('.evCompareBtn')
    if (btn) {
      btn.setAttribute('aria-pressed', 'false')
      btn.textContent = t('eval.compareAdd')
    }
  }
  updateCompareTray()
  renderCompare()
}

function updateCompareTray() {
  const tray = el('evCompareTray')
  if (!tray) return
  const n = compareKeys.size
  if (!n) {
    tray.textContent = t('eval.compareNeedTwo')
  } else if (n < 2) {
    tray.textContent = t('eval.compareTray', { n, left: 2 - n })
  } else {
    tray.textContent = t('eval.compareTrayTwo', { n })
  }
}

function selectedCompareEntries() {
  const entries = board?.entries || []
  return entries.filter((entry) => compareKeys.has(entry.modelKey)).slice(0, 3)
}

function fmtPct(value) {
  const numeric = Number(value || 0)
  return `${numeric.toFixed(numeric % 1 === 0 ? 0 : 1)}%`
}

function renderCompare() {
  const section = el('evCompare')
  if (!section) return
  const entries = selectedCompareEntries()
  if (entries.length < 2) {
    section.hidden = true
    return
  }
  section.hidden = false
  const legend = el('evCompareLegend')
  if (legend) {
    legend.textContent = ''
    for (const [index, entry] of entries.entries()) {
      const item = document.createElement('span')
      item.className = 'evCompareLegendItem'
      const dot = document.createElement('i')
      dot.style.background = `var(${COMPARE_COLORS[index % COMPARE_COLORS.length]})`
      const name = document.createElement('b')
      name.textContent = entry.name
      const score = document.createElement('em')
      score.textContent = `${fmtPct(entry.overallScore)} · ${t('eval.covered', { n: entry.tracksCovered, total: entry.trackCount })}`
      item.append(dot, name, score)
      legend.appendChild(item)
    }
  }
  const wrap = el('evCompareTable')
  if (wrap) {
    wrap.textContent = ''
    const swipe = document.createElement('p')
    swipe.className = 'evCompareSwipe'
    swipe.textContent = t('eval.compareSwipe')
    wrap.appendChild(swipe)
    const table = document.createElement('table')
    table.className = 'evCompareTable'
    const thead = document.createElement('thead')
    const headRow = document.createElement('tr')
    const metricHead = document.createElement('th')
    metricHead.scope = 'col'
    metricHead.className = 'evCompareMetricCol'
    metricHead.textContent = t('eval.compareMetric')
    headRow.appendChild(metricHead)
    for (const entry of entries) {
      const th = document.createElement('th')
      th.scope = 'col'
      const strong = document.createElement('b')
      strong.textContent = entry.name
      const small = document.createElement('small')
      small.textContent = entry.model
      th.append(strong, small)
      headRow.appendChild(th)
    }
    thead.appendChild(headRow)
    table.appendChild(thead)

    const wins = entries.map((entry) => TRACK_ORDER.filter((trackId) => {
      const score = Number(entry.tracks?.[trackId]?.score || 0)
      if (!entry.tracks?.[trackId]) return false
      const best = Math.max(...entries.map((item) => (item.tracks?.[trackId] ? Number(item.tracks[trackId].score || 0) : -1)))
      return score >= best
    }).length)

    const tbody = document.createElement('tbody')
    const addRow = (label, cells, { bestIndex = -1 } = {}) => {
      const tr = document.createElement('tr')
      const th = document.createElement('th')
      th.scope = 'row'
      th.textContent = label
      tr.appendChild(th)
      cells.forEach((cell, index) => {
        const td = document.createElement('td')
        if (index === bestIndex) td.className = 'best'
        td.textContent = cell.text
        if (cell.title) td.title = cell.title
        tr.appendChild(td)
      })
      tbody.appendChild(tr)
    }
    const maxIndex = (values) => {
      const valid = values.filter((v) => v !== null && v !== undefined)
      if (!valid.length) return -1
      const max = Math.max(...valid)
      return values.findIndex((v) => v === max)
    }
    const minIndex = (values) => {
      const valid = values.filter((v) => v !== null && v !== undefined)
      if (!valid.length) return -1
      const min = Math.min(...valid)
      return values.findIndex((v) => v === min)
    }
    const overall = entries.map((entry) => Number(entry.overallScore || 0))
    const meanOverall = entries.map((entry) => Number(entry.meanOverallScore ?? entry.overallScore ?? 0))
    const volatility = entries.map((entry) => (entry.avgTrackStddev === null || entry.avgTrackStddev === undefined ? null : Number(entry.avgTrackStddev)))
    const repeated = entries.map((entry) => Number(entry.repeatedTracks || 0))
    const coverage = entries.map((entry) => Number(entry.tracksCovered || 0))
    const costs = entries.map((entry) => (entry.bestCostUsd === null || entry.bestCostUsd === undefined ? null : Number(entry.bestCostUsd)))
    const latencies = entries.map((entry) => (entry.bestElapsedMs === null || entry.bestElapsedMs === undefined ? null : Number(entry.bestElapsedMs)))
    addRow(t('eval.compareOverall'), overall.map((value, index) => ({ text: fmtPct(value), title: t('eval.compareDelta', { gap: fmtPct(Math.max(...overall) - value) }) })), { bestIndex: maxIndex(overall) })
    addRow(t('eval.compareMeanOverall'), meanOverall.map((value, index) => ({ text: fmtPct(value), title: t('eval.compareDelta', { gap: fmtPct(Math.max(...meanOverall) - value) }) })), { bestIndex: maxIndex(meanOverall) })
    addRow(t('eval.compareCoverage'), coverage.map((value, index) => ({ text: `${value}/${entries[index].trackCount || 9}` })), { bestIndex: maxIndex(coverage) })
    addRow(t('eval.compareRepeated'), repeated.map((value, index) => ({ text: `${value}/${entries[index].trackCount || 9}` })), { bestIndex: maxIndex(repeated) })
    addRow(t('eval.compareVolatility'), volatility.map((value, index) => ({ text: value === null ? '—' : `σ ${value.toFixed(2)}`, title: value === null ? t('eval.noRepeat') : t('eval.compareVolatilityTitle', { n: entries[index].totalAttempts || entries[index].runs || 0, sd: value.toFixed(2) }) })), { bestIndex: minIndex(volatility) })
    addRow(t('eval.compareCost'), costs.map((value) => ({ text: value === null ? '—' : `$${value.toFixed(4)}` })), { bestIndex: minIndex(costs) })
    addRow(t('eval.compareLatency'), latencies.map((value) => ({ text: value === null ? '—' : `${value} ms` })), { bestIndex: minIndex(latencies) })
    addRow(t('eval.compareWins'), wins.map((value) => ({ text: `${value}/${TRACK_ORDER.length}` })), { bestIndex: maxIndex(wins) })
    for (const trackId of TRACK_ORDER) {
      const scores = entries.map((entry) => (entry.tracks?.[trackId] ? Number(entry.tracks[trackId].score || 0) : null))
      const best = maxIndex(scores)
      const bestScore = best >= 0 ? scores[best] : 0
      addRow(trackName(trackId), scores.map((value) => ({
        text: value === null ? '—' : fmtPct(value),
        title: value === null ? t('eval.compareUnmeasured') : (value < bestScore ? t('eval.compareDelta', { gap: fmtPct(bestScore - value) }) : ''),
      })), { bestIndex: best })
    }
    table.appendChild(tbody)
    wrap.appendChild(table)
  }
  const canvas = el('evCompareRadar')
  if (canvas) {
    canvas.setAttribute('aria-label', t('eval.compareRadarAria'))
    requestAnimationFrame(() => drawCompareRadar(canvas, entries))
  }
  if (!compareResizeBound) {
    compareResizeBound = true
    let timer = null
    const redrawCompare = () => {
      const node = el('evCompareRadar')
      const current = selectedCompareEntries()
      if (node && current.length >= 2) drawCompareRadar(node, current)
    }
    window.addEventListener('resize', () => {
      clearTimeout(timer)
      timer = setTimeout(redrawCompare, 120)
    })
    document.addEventListener('melee:theme', () => requestAnimationFrame(redrawCompare))
  }
}

function drawCompareRadar(canvas, entries) {
  const rect = canvas.getBoundingClientRect()
  const size = Math.max(220, Math.round(rect.width || 320))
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
  entries.forEach((entry, entryIndex) => {
    const color = css.getPropertyValue(COMPARE_COLORS[entryIndex % COMPARE_COLORS.length]).trim() || ink
    ctx.beginPath()
    TRACK_ORDER.forEach((id, index) => {
      const score = Math.max(0, Math.min(100, Number(entry.tracks?.[id]?.score || 0))) / 100
      const [x, y] = point(index, score)
      if (index === 0) ctx.moveTo(x, y)
      else ctx.lineTo(x, y)
    })
    ctx.closePath()
    ctx.globalAlpha = 0.12
    ctx.fillStyle = color
    ctx.fill()
    ctx.globalAlpha = 1
    ctx.strokeStyle = color
    ctx.lineWidth = 2.2
    ctx.stroke()
    TRACK_ORDER.forEach((id, index) => {
      const score = Math.max(0, Math.min(100, Number(entry.tracks?.[id]?.score || 0))) / 100
      const [x, y] = point(index, score)
      ctx.beginPath()
      ctx.arc(x, y, 3.2, 0, Math.PI * 2)
      ctx.fillStyle = color
      ctx.fill()
      ctx.strokeStyle = css.getPropertyValue('--panel').trim() || ink
      ctx.lineWidth = 1.5
      ctx.stroke()
    })
  })
  ctx.font = `600 10.5px ${css.getPropertyValue('--mono').trim() || 'monospace'}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  TRACK_ORDER.forEach((id, index) => {
    const [x, y] = point(index, 1.18)
    ctx.fillStyle = entries.some((entry) => entry.tracks?.[id]) ? ink : faint
    ctx.fillText(t(`eval.trackShort.${id}`), x, y)
  })
}

function renderBoard() {
  const list = el('evBoardList')
  list.textContent = ''
  const allEntries = board?.entries || []
  if (!allEntries.length) {
    list.appendChild(emptyState(t('eval.noEntriesTitle'), t('eval.noEntriesBody'), t('eval.goStudio'), () => switchTab('studio')))
    renderProfile(null)
    renderCompare()
    return
  }
  if (!allEntries.some((entry) => entry.modelKey === selectedEntryKey)) {
    selectedEntryKey = allEntries[0].modelKey
  }
  const query = boardSearch.trim().toLowerCase()
  let entries = query
    ? allEntries.filter((entry) => `${entry.name} ${entry.provider} ${entry.model}`.toLowerCase().includes(query))
    : allEntries
  if (query && entries.length && !entries.some((entry) => entry.modelKey === selectedEntryKey)) {
    selectedEntryKey = entries[0].modelKey
  }
  if (query && !entries.length) {
    list.appendChild(emptyState(t('eval.noMatchTitle'), t('eval.noMatchBody'), t('eval.clearSearch'), () => {
      boardSearch = ''
      const input = el('evBoardSearch')
      if (input) input.value = ''
      renderBoard()
      input?.focus()
    }))
    renderProfile(allEntries.find((entry) => entry.modelKey === selectedEntryKey) || allEntries[0])
    renderCompare()
    return
  }
  for (const entry of entries) {
    const row = document.createElement('div')
    row.className = `evEntry${entry.modelKey === selectedEntryKey ? ' on' : ''}${compareKeys.has(entry.modelKey) ? ' compare-on' : ''}`
    row.dataset.modelKey = entry.modelKey
    const button = document.createElement('button')
    button.type = 'button'
    button.className = 'evEntrySelect'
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
    if (entry.repeatedTracks > 0) {
      const tagRepeat = document.createElement('span')
      tagRepeat.className = 'evTag'
      tagRepeat.textContent = t('eval.repeatBadge', { n: entry.repeatedTracks })
      badges.appendChild(tagRepeat)
    }
    main.appendChild(badges)
    const scoreBox = document.createElement('span')
    scoreBox.className = 'evEntryScore'
    const scoreValue = document.createElement('b')
    scoreValue.textContent = fmtPct(entry.score)
    const scoreLabel = document.createElement('span')
    scoreLabel.textContent = boardTrack === 'all' ? t('eval.overallLabel') : trackName(boardTrack)
    scoreBox.append(scoreValue, scoreLabel)
    const contextTrack = boardTrack === 'all' ? null : entry.tracks?.[boardTrack]
    const hasContextRepeats = boardTrack === 'all'
      ? Number(entry.repeatedTracks || 0) > 0
      : Number(contextTrack?.attempts || 1) > 1
    if (hasContextRepeats && entry.meanScore !== null && entry.meanScore !== undefined) {
      const meanLine = document.createElement('span')
      meanLine.className = 'evEntryMean'
      meanLine.textContent = t('eval.meanShort', { score: fmtPct(entry.meanScore) })
      meanLine.title = t('eval.repeatBadge', { n: entry.repeatedTracks })
      scoreBox.appendChild(meanLine)
    }
    button.append(rank, main, scoreBox)
    button.addEventListener('click', () => selectEntry(entry.modelKey))
    const compare = document.createElement('button')
    compare.type = 'button'
    compare.className = 'evCompareBtn'
    compare.dataset.key = entry.modelKey
    compare.setAttribute('aria-pressed', String(compareKeys.has(entry.modelKey)))
    compare.textContent = t(compareKeys.has(entry.modelKey) ? 'eval.compareAdded' : 'eval.compareAdd')
    compare.addEventListener('click', (event) => {
      event.stopPropagation()
      toggleCompare(entry.modelKey)
    })
    row.append(button, compare)
    list.appendChild(row)
  }
  const selected = allEntries.find((entry) => entry.modelKey === selectedEntryKey) || allEntries[0]
  renderProfile(selected)
  renderCompare()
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
    track.className = 'evBarTrack'
    const fill = document.createElement('i')
    fill.className = 'evBarFill'
    const info = entry.tracks?.[id]
    const score = info ? Number(info.score || 0) : 0
    fill.style.width = `${Math.max(0, Math.min(100, score))}%`
    track.appendChild(fill)
    if (info && Number(info.attempts || 1) > 1) {
      track.title = trackStatTitle(trackName(id), info)
      track.setAttribute('aria-label', track.title)
      const low = Math.max(0, Math.min(100, Number(info.ci95Low ?? info.meanScore ?? score)))
      const high = Math.max(0, Math.min(100, Number(info.ci95High ?? info.meanScore ?? score)))
      const band = document.createElement('i')
      band.className = 'evCiBand'
      band.style.left = `${low}%`
      band.style.width = `${Math.max(0, high - low)}%`
      track.appendChild(band)
      const mark = document.createElement('i')
      mark.className = 'evMeanMark'
      mark.style.left = `${Math.max(0, Math.min(100, Number(info.meanScore || 0)))}%`
      track.appendChild(mark)
    }
    const value = document.createElement('b')
    value.textContent = info ? `${score.toFixed(score % 1 === 0 ? 0 : 1)}%` : '—'
    if (!info) value.title = t('eval.noTrack')
    else value.title = trackStatTitle(trackName(id), info)
    row.append(label, track, value)
    bars.appendChild(row)
  }
  box.appendChild(bars)
  if (entry.repeatedTracks > 0) {
    const statNote = document.createElement('p')
    statNote.className = 'evStatNote'
    statNote.textContent = t('eval.stabilityNote', {
      tracks: entry.repeatedTracks,
      sd: entry.avgTrackStddev === null || entry.avgTrackStddev === undefined ? '—' : fmtNum(entry.avgTrackStddev),
      attempts: entry.totalAttempts || entry.runs || 0,
    })
    box.appendChild(statNote)
  }

  const foot = document.createElement('div')
  foot.className = 'evProfileFoot'
  const overall = document.createElement('span')
  overall.className = 'evTag'
  overall.textContent = `${Number(entry.overallScore || 0).toFixed(2)}%`
  if (entry.repeatedTracks > 0) overall.title = t('eval.meanOverallTitle', { score: Number(entry.meanOverallScore || 0).toFixed(2) })
  foot.appendChild(overall)
  if (entry.repeatedTracks > 0 && entry.meanOverallScore !== null && entry.meanOverallScore !== undefined) {
    const meanTag = document.createElement('span')
    meanTag.className = 'evTag'
    meanTag.textContent = t('eval.meanTag', { score: `${Number(entry.meanOverallScore).toFixed(2)}%` })
    foot.appendChild(meanTag)
  }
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
    const redrawCompares = () => {
      const node = el('evCompareRadar')
      const current = selectedCompareEntries()
      if (node && current.length >= 2) drawCompareRadar(node, current)
    }
    window.addEventListener('resize', () => {
      clearTimeout(timer)
      timer = setTimeout(() => {
        redrawCurrentRadar()
        redrawCompares()
      }, 120)
    })
  }
  if (!radarThemeBound) {
    radarThemeBound = true
    document.addEventListener('melee:theme', () => requestAnimationFrame(() => {
      redrawCurrentRadar()
      const node = el('evCompareRadar')
      const current = selectedCompareEntries()
      if (node && current.length >= 2) drawCompareRadar(node, current)
    }))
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
    const tasks = plannedTaskCount()
    const profileName = t(profile === 'full' ? 'eval.fullName' : 'eval.quickName')
    const repeats = selectedRepeats()
    hint.textContent = repeats > 1
      ? t('eval.planRepeat', { tasks, n: repeats, profile: profileName })
      : t('eval.plan', { tasks, profile: profileName })
  }
  const start = el('evStart')
  if (start) start.disabled = !canWrite || !selectedModelId || pickedTracks.size === 0
  const save = el('evSaveModel')
  if (save) save.disabled = !canWrite
}

function bindStudioControls() {
  el('evSuiteProfile').addEventListener('change', updateStartState)
  el('evRepeat')?.addEventListener('change', updateStartState)
  el('evStart').addEventListener('click', startRun)
  el('evRefreshRun').addEventListener('click', () => {
    if (activeRunId) selectRun(activeRunId)
    else toast(t('eval.runEmpty'))
  })
}

function selectedRepeats() {
  const raw = Number(el('evRepeat')?.value || 1)
  return Number.isInteger(raw) && raw >= 1 && raw <= 3 ? raw : 1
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
  const repeats = selectedRepeats()
  const seedRaw = el('evSeed').value.trim()
  const body = {
    modelId: selectedModelId,
    tracks: meta.tracks.filter((track) => pickedTracks.has(track.id)).map((track) => track.id),
    profile: el('evSuiteProfile').value || 'quick',
    submitToLeaderboard: el('evPublish').checked,
  }
  let baseSeed = null
  if (seedRaw !== '') {
    const parsed = Number(seedRaw)
    if (!Number.isInteger(parsed) || parsed < 0 || parsed > 2147483647) {
      status.className = 'evStatusLine bad'
      status.textContent = t('eval.seedInvalid')
      return
    }
    if (repeats > 1 && parsed > 2147483647 - (repeats - 1)) {
      status.className = 'evStatusLine bad'
      status.textContent = t('eval.seedRepeatOverflow', { n: repeats, max: 2147483647 - (repeats - 1) })
      return
    }
    baseSeed = parsed
  } else if (repeats > 1) {
    baseSeed = Math.floor(Math.random() * (2147483647 - repeats + 1))
  }
  const button = el('evStart')
  button.disabled = true
  status.className = 'evStatusLine'
  status.textContent = t('eval.starting')
  try {
    let lastRun = null
    for (let index = 0; index < repeats; index += 1) {
      const runBody = { ...body }
      if (baseSeed !== null) runBody.seed = baseSeed + index
      const run = await request('/eval/runs', { method: 'POST', body: runBody })
      lastRun = run
    }
    status.className = 'evStatusLine ok'
    const message = repeats > 1 ? t('eval.startedMany', { n: repeats }) : t('eval.started')
    status.textContent = message
    if (lastRun) {
      activeRunId = lastRun.runId
      activeRun = lastRun
      renderRun()
      renderMyRuns()
      ensurePolling()
    }
    await loadRuns()
    toast(message)
  } catch (error) {
    const line = t('eval.startErr', { error: errorText(error) })
    status.className = 'evStatusLine bad'
    status.textContent = line
    toast(line, 'bad')
    await loadRuns()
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
    const manifestShort = run.manifestHash ? ` · ${String(run.manifestHash).slice(0, 8)}` : ''
    metaLine.textContent = `${tracks || t('eval.taskCount', { n: run.totalTasks })} · ${formatTime(run.createdAt)}${manifestShort}`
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
    // Keep the user's current sort; polling used to reset the board to the
    // default overall ordering after a run finished.
    board = await request(`/eval/leaderboard${boardQuery()}`)
    renderBoard()
    updateKpis()
  } catch { /* board refresh is best-effort */ }
}

async function downloadEvalLog(run) {
  try {
    const log = await request(`/eval/runs/${encodeURIComponent(run.runId)}/log`)
    const blob = new Blob([JSON.stringify(log, null, 2)], { type: 'application/json' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = `melee-eval-${run.runId}.evallog.json`
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
    toast(t('eval.logDownloaded'))
  } catch (error) {
    toast(t('eval.logErr', { error: errorText(error) }), 'bad')
  }
}

function runSignature(run) {
  if (!run) return 'empty'
  const results = Array.isArray(run.results) ? run.results : []
  return JSON.stringify([
    run.runId, run.status, run.completedTasks, run.passedTasks, run.score, run.percent, run.error,
    run.public, run.elapsedMs, run.inputTokens, run.outputTokens, run.costUsd, run.suiteVersion,
    run.manifestId, run.manifestHash, run.verifierVersion, run.solverVersion,
    results.map((item) => [item.taskId, item.status, item.score, item.passed, item.error, item.elapsedMs, item.detail, item.verifierVersion, item.updatedAt]),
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
  if (run.manifestId || run.manifestHash) {
    pills.push(t('eval.manifestBadge', {
      id: run.manifestId || '—',
      hash: String(run.manifestHash || '').slice(0, 8) || '—',
    }))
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
  const manifestMatches = !meta.manifestHash || run.manifestHash === meta.manifestHash
  if (run.status === 'completed' && !run.public && run.mine && run.owned !== false && canWrite && manifestMatches) {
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
  const logBtn = document.createElement('button')
  logBtn.type = 'button'
  logBtn.className = 'evBtn ghost'
  logBtn.textContent = t('eval.downloadLog')
  logBtn.addEventListener('click', () => downloadEvalLog(run))
  actions.appendChild(logBtn)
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

// ---------- track guide & task catalogue ----------

function renderTaskGuides() {
  const box = el('evTrackGuides')
  if (!box) return
  const tracks = meta.tracks || []
  if (!tasksTrack && tracks.length) tasksTrack = tracks[0].id
  box.textContent = ''
  box.setAttribute('aria-label', t('eval.trackGuideAria'))
  for (const track of tracks) {
    const active = track.id === tasksTrack
    const button = document.createElement('button')
    button.type = 'button'
    button.className = `evTrackGuide${active ? ' on' : ''}`
    button.dataset.track = track.id
    button.setAttribute('aria-pressed', String(active))
    const top = document.createElement('span')
    top.className = 'evTrackGuideTop'
    const title = document.createElement('b')
    title.textContent = trackName(track.id)
    const count = document.createElement('em')
    count.textContent = t('eval.taskCountChip', { n: track.taskCount || 0 })
    top.append(title, count)
    const desc = document.createElement('span')
    desc.className = 'evTrackGuideDesc'
    desc.textContent = (getLang() === 'zh' ? track.description : track.descriptionEn || track.description) || ''
    const skills = document.createElement('span')
    skills.className = 'evTrackGuideSkills'
    const list = (getLang() === 'zh' ? track.skills : track.skillsEn) || track.skills || []
    skills.textContent = list.slice(0, 3).join(' · ')
    button.append(top, desc, skills)
    button.addEventListener('click', () => {
      tasksTrack = track.id
      for (const node of box.querySelectorAll('.evTrackGuide')) {
        const on = node.dataset.track === tasksTrack
        node.classList.toggle('on', on)
        node.setAttribute('aria-pressed', String(on))
      }
      renderTaskList()
    })
    box.appendChild(button)
  }
  const badge = el('evTasksCount')
  if (badge) {
    badge.textContent = taskCatalog.length
      ? t('eval.tasksCount', { n: taskCatalog.length })
      : (meta.fullTasks ? t('eval.taskCountChip', { n: meta.fullTasks }) : '')
  }
}

async function ensureTaskCatalog() {
  if (taskCatalog.length) {
    renderTaskList()
    return
  }
  if (tasksLoading) return
  tasksLoading = true
  const box = el('evTaskList')
  if (box) box.textContent = t('eval.tasksLoading')
  try {
    const data = await request('/eval/tasks')
    taskCatalog = data.tasks || []
    renderTaskGuides()
    renderTaskList()
  } catch (error) {
    if (box) box.textContent = t('eval.loadTasksErr', { error: errorText(error) })
  } finally {
    tasksLoading = false
  }
}

function renderTaskList() {
  const box = el('evTaskList')
  if (!box) return
  box.textContent = ''
  if (!taskCatalog.length) {
    box.textContent = tasksLoading ? t('eval.tasksLoading') : t('eval.taskCountChip', { n: meta.fullTasks || 0 })
    return
  }
  if (!tasksTrack && meta.tracks.length) tasksTrack = meta.tracks[0].id
  const tasks = taskCatalog.filter((task) => task.track === tasksTrack)
  if (!tasks.length) {
    box.textContent = t('eval.noEntriesBody')
    return
  }
  for (const taskItem of tasks) {
    const card = document.createElement('details')
    card.className = 'evTaskCard'
    const summary = document.createElement('summary')
    const titleWrap = document.createElement('span')
    titleWrap.className = 'evTaskTitleWrap'
    const title = document.createElement('b')
    title.textContent = taskItem.title
    const metaLine = document.createElement('small')
    metaLine.textContent = taskItem.category || taskItem.id
    titleWrap.append(title, metaLine)
    const tags = document.createElement('span')
    tags.className = 'evTaskTags'
    const modeTag = document.createElement('span')
    modeTag.className = 'evTag'
    modeTag.textContent = taskItem.mode === 'interactive'
      ? t('eval.taskInteractive', { n: taskItem.maxTurns || 8 })
      : t('eval.taskSingle')
    const formatTag = document.createElement('span')
    formatTag.className = 'evTag'
    formatTag.textContent = taskItem.answerFormat || ''
    const pointsTag = document.createElement('span')
    pointsTag.className = 'evTag'
    pointsTag.textContent = t('eval.taskPoints', { n: taskItem.points ?? 1 })
    tags.append(modeTag, formatTag, pointsTag)
    summary.append(titleWrap, tags)
    card.appendChild(summary)
    const body = document.createElement('div')
    body.className = 'evTaskBody'
    const prompt = document.createElement('pre')
    prompt.className = 'evTaskPrompt'
    prompt.textContent = taskItem.prompt || ''
    const promptLabel = document.createElement('p')
    promptLabel.className = 'evTaskPromptLabel'
    promptLabel.textContent = t('eval.taskPrompt')
    body.append(promptLabel, prompt)
    card.appendChild(body)
    box.appendChild(card)
  }
}

// ---------- multi-model incident consultation ----------

function consultStatusLabel(status) {
  const map = { queued: 'eval.consultQueued', running: 'eval.consultRunning', completed: 'eval.consultCompleted', failed: 'eval.consultFailed' }
  return t(map[status] || 'eval.consultQueued')
}

function clearConsultPoll() {
  if (consultPollTimer) clearTimeout(consultPollTimer)
  consultPollTimer = null
}

function scheduleConsultPoll() {
  clearConsultPoll()
  if (activeTab !== 'consult' || !activeConsult) return
  if (!['queued', 'running'].includes(activeConsult.status)) return
  consultPollTimer = setTimeout(() => refreshConsultActive(), 2000)
}

function updateConsultStartState() {
  const button = el('evConsultStart')
  if (!button) return
  const boxes = document.querySelectorAll('#evConsultModels input[type="checkbox"]:not(:disabled)')
  button.disabled = !canWrite || boxes.length < 2 || !el('evConsultTask')?.value
  const hint = el('evConsultModelsHint')
  if (hint) hint.textContent = models.length < 2 ? t('eval.consultNeedModels') : t('eval.consultModelsHint')
}

function renderConsultSetup() {
  const taskSelect = el('evConsultTask')
  if (taskSelect) {
    const current = taskSelect.value
    taskSelect.textContent = ''
    for (const task of consultTasks) {
      const option = document.createElement('option')
      option.value = task.id
      option.textContent = `${task.title} · ${task.id}`
      taskSelect.appendChild(option)
    }
    if (current && consultTasks.some((task) => task.id === current)) taskSelect.value = current
    else if (consultTasks[0]) taskSelect.value = consultTasks[0].id
    taskSelect.disabled = !canWrite
  }
  const wrap = el('evConsultModels')
  if (wrap) {
    wrap.textContent = ''
    models.forEach((model, index) => {
      const label = document.createElement('label')
      label.className = 'evCheck evConsultModel'
      const input = document.createElement('input')
      input.type = 'checkbox'
      input.value = model.modelId
      input.checked = consultPickedTouched ? consultPicked.has(model.modelId) : index < 2
      if (input.checked) consultPicked.add(model.modelId)
      input.disabled = !canWrite
      input.addEventListener('change', () => {
        consultPickedTouched = true
        if (input.checked) consultPicked.add(model.modelId)
        else consultPicked.delete(model.modelId)
        updateConsultStartState()
      })
      const span = document.createElement('span')
      const name = document.createElement('b')
      name.textContent = model.name
      const meta = document.createElement('small')
      meta.textContent = `${model.provider || 'custom'} · ${model.model}`
      span.append(name, meta)
      label.append(input, span)
      wrap.appendChild(label)
    })
  }
  const seedInput = el('evConsultSeed')
  if (seedInput) seedInput.disabled = !canWrite
  updateConsultStartState()
}

function renderConsultHistory() {
  const box = el('evConsultHistory')
  if (!box) return
  box.textContent = ''
  if (!consultations.length) {
    const empty = document.createElement('p')
    empty.className = 'evProfileEmpty'
    empty.textContent = t('eval.consultHistoryEmpty')
    box.appendChild(empty)
    return
  }
  for (const item of consultations) {
    const button = document.createElement('button')
    button.type = 'button'
    button.className = `evConsultHistItem${item.consultationId === activeConsultationId ? ' on' : ''}`
    const left = document.createElement('span')
    const title = document.createElement('b')
    title.textContent = item.taskTitle || item.taskId
    const meta = document.createElement('small')
    const when = String(item.createdAt || '').replace('T', ' ').replace('Z', '')
    meta.textContent = `${when} · ${t('eval.consultModelsCount', { n: item.totalModels || item.models.length })} · ${t('eval.consultProgress', { done: item.completedModels || 0, total: item.totalModels || item.models.length })}`
    left.append(title, meta)
    const badge = document.createElement('span')
    badge.className = 'evTag'
    badge.textContent = consultStatusLabel(item.status)
    button.append(left, badge)
    button.setAttribute('aria-pressed', String(item.consultationId === activeConsultationId))
    button.addEventListener('click', () => {
      activeConsultationId = item.consultationId
      renderConsultHistory()
      refreshConsultActive()
    })
    box.appendChild(button)
  }
}

function renderConsultDetail() {
  const live = el('evConsultLive')
  const progress = el('evConsultProgress')
  if (progress) progress.textContent = activeConsult
    ? t('eval.consultProgress', { done: activeConsult.completedModels || 0, total: activeConsult.totalModels || activeConsult.columns?.length || 0 })
    : ''
  if (!live) return
  live.textContent = ''
  if (!activeConsult) {
    const empty = document.createElement('p')
    empty.className = 'evProfileEmpty'
    empty.textContent = t('eval.consultEmpty')
    live.appendChild(empty)
    return
  }
  const meta = document.createElement('div')
  meta.className = 'evConsultMeta'
  const taskTitle = document.createElement('strong')
  taskTitle.textContent = activeConsult.task?.title || activeConsult.taskTitle || activeConsult.taskId
  const metaText = document.createElement('span')
  metaText.className = 'evTag'
  metaText.textContent = t('eval.consultTaskMeta', { n: activeConsult.task?.maxTurns || 12, seed: activeConsult.seed })
  const statusTag = document.createElement('span')
  statusTag.className = 'evTag'
  statusTag.textContent = consultStatusLabel(activeConsult.status)
  meta.append(taskTitle, metaText, statusTag)
  live.appendChild(meta)
  const grid = document.createElement('div')
  grid.className = 'evConsultGrid'
  for (const column of activeConsult.columns || []) {
    const card = document.createElement('article')
    card.className = 'evConsultCol'
    const head = document.createElement('div')
    head.className = 'evConsultColHead'
    const who = document.createElement('span')
    const name = document.createElement('b')
    name.textContent = column.modelName || column.modelId
    const sub = document.createElement('small')
    sub.textContent = `${column.provider || 'custom'} · ${column.model || ''}`
    who.append(name, sub)
    const state = document.createElement('span')
    state.className = 'evTag'
    state.textContent = consultStatusLabel(column.status)
    head.append(who, state)
    card.appendChild(head)
    const score = document.createElement('div')
    score.className = 'evConsultScore'
    const pct = document.createElement('b')
    pct.textContent = `${Math.round(Number(column.percent || 0))}%`
    const verdict = document.createElement('span')
    verdict.className = `evTag ${column.status === 'completed' ? (column.passed ? 'ok' : 'bad') : ''}`
    verdict.textContent = column.status === 'completed'
      ? (column.passed ? t('eval.consultPass') : t('eval.consultFail'))
      : consultStatusLabel(column.status)
    score.append(pct, verdict)
    card.appendChild(score)
    if (column.error) {
      const err = document.createElement('p')
      err.className = 'evInlineError'
      err.textContent = t('eval.consultError', { msg: String(column.error).slice(0, 240) })
      card.appendChild(err)
    }
    const result = column.result
    if (result && Array.isArray(result.checks) && result.checks.length) {
      const checksWrap = document.createElement('div')
      const label = document.createElement('small')
      label.textContent = t('eval.consultChecks')
      checksWrap.className = 'evConsultChecks'
      for (const check of result.checks) {
        const chip = document.createElement('span')
        chip.className = `evConsultCheck ${check.ok ? 'ok' : 'bad'}`
        chip.textContent = `${check.ok ? '✓' : '✗'} ${check.name}`
        chip.title = check.detail || ''
        checksWrap.appendChild(chip)
      }
      card.append(label, checksWrap)
    }
    const pre = document.createElement('pre')
    pre.className = 'evConsultTrace'
    pre.textContent = (result && result.output) ? result.output : t('eval.consultNoTranscript')
    card.appendChild(pre)
    grid.appendChild(card)
  }
  live.appendChild(grid)
}

async function refreshConsultHistory() {
  const data = await request('/eval/consultations?limit=20')
  consultations = data.consultations || []
  renderConsultHistory()
}

async function refreshConsultActive() {
  if (!activeConsultationId) {
    activeConsult = null
    renderConsultDetail()
    return
  }
  if (consultPolling) return
  consultPolling = true
  const requestedId = activeConsultationId
  try {
    const detail = await request(`/eval/consultations/${encodeURIComponent(requestedId)}`)
    if (requestedId !== activeConsultationId) return
    activeConsult = detail
    renderConsultDetail()
    renderConsultHistory()
    const finished = !['queued', 'running'].includes(detail.status)
    if (finished) await refreshConsultHistory()
  } catch (error) {
    const live = el('evConsultLive')
    if (live) {
      live.textContent = ''
      const message = document.createElement('p')
      message.className = 'evProfileEmpty'
      message.textContent = errorText(error)
      live.appendChild(message)
    }
  } finally {
    consultPolling = false
    scheduleConsultPoll()
  }
}

async function ensureConsultData() {
  if (!consultLoaded) {
    consultLoaded = true
    try {
      const tasksRes = await request('/eval/tasks?track=incident')
      consultTasks = tasksRes.tasks || []
      await refreshConsultHistory()
      if (!activeConsultationId && consultations.length) activeConsultationId = consultations[0].consultationId
    } catch (error) {
      consultLoaded = false
      el('evConsultLive').textContent = errorText(error)
      return
    }
  } else {
    try { await refreshConsultHistory() } catch (error) { toast(errorText(error), 'bad') }
  }
  renderConsultSetup()
  renderConsultHistory()
  if (activeConsultationId) await refreshConsultActive()
  else renderConsultDetail()
}

async function startConsultation() {
  const picked = [...document.querySelectorAll('#evConsultModels input[type="checkbox"]:checked')].map((node) => node.value)
  if (picked.length < 2) {
    toast(t('eval.consultNeedPick'), 'bad')
    return
  }
  const taskId = el('evConsultTask')?.value || ''
  const seedRaw = String(el('evConsultSeed')?.value || '').trim()
  const body = { taskId, modelIds: picked }
  if (seedRaw !== '') {
    const seed = Number(seedRaw)
    if (!Number.isInteger(seed) || seed < 0 || seed > 2147483647) {
      toast(t('eval.seedInvalid'), 'bad')
      return
    }
    body.seed = seed
  }
  const button = el('evConsultStart')
  const status = el('evConsultStatus')
  if (button) { button.disabled = true; button.textContent = t('eval.consultStarting') }
  if (status) status.textContent = ''
  try {
    const detail = await request('/eval/consultations', { method: 'POST', body })
    activeConsultationId = detail.consultationId
    activeConsult = detail
    if (status) status.textContent = t('eval.consultStarted')
    renderConsultDetail()
    await refreshConsultHistory()
    toast(t('eval.consultStarted'), 'good')
    scheduleConsultPoll()
  } catch (error) {
    if (status) status.textContent = errorText(error)
    toast(errorText(error), 'bad')
  } finally {
    if (button) button.textContent = t('eval.consultStart')
    updateConsultStartState()
  }
}

// ---------- boot ----------

function applyWriteAccess() {
  for (const id of ['evSuiteProfile', 'evSeed', 'evRepeat', 'evPublish']) {
    const node = el(id)
    if (node) node.disabled = !canWrite
  }
  const form = el('evModelForm')
  if (form) {
    for (const node of form.querySelectorAll('input, select, textarea')) node.disabled = !canWrite
  }
  updateStartState()
  updateConsultStartState()
}

function onTabKey(event) {
  if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return
  event.preventDefault()
  const order = ['board', 'studio', 'consult', 'tasks']
  const currentIndex = Math.max(0, order.indexOf(activeTab))
  let next = order[(currentIndex + (event.key === 'ArrowLeft' ? -1 : 1) + order.length) % order.length]
  if (event.key === 'Home') next = order[0]
  if (event.key === 'End') next = order[order.length - 1]
  switchTab(next)
  el(TABS[next][0])?.focus()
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
  for (const [name, [tabId]] of Object.entries(TABS)) {
    el(tabId)?.addEventListener('click', () => switchTab(name))
    el(tabId)?.addEventListener('keydown', onTabKey)
  }
  el('evBoardRefresh')?.addEventListener('click', () => loadBoard())
  el('evConsultStart')?.addEventListener('click', startConsultation)
  el('evConsultTask')?.addEventListener('change', updateConsultStartState)
  el('evBoardShare')?.addEventListener('click', shareBoard)
  el('evCompareClose')?.addEventListener('click', clearCompare)
  el('evBoardSort')?.addEventListener('change', async (event) => {
    boardSort = BOARD_SORTS.includes(event.target.value) ? event.target.value : 'overall'
    await loadBoard()
  })
  el('evBoardSearch')?.addEventListener('input', (event) => {
    boardSearch = String(event.target.value || '')
    renderBoard()
  })
  const urlParams = new URLSearchParams(location.search)
  boardTrack = urlParams.get('track') || 'all'
  boardSort = BOARD_SORTS.includes(urlParams.get('sort') || '') ? urlParams.get('sort') : 'overall'
  selectedEntryKey = urlParams.get('model') || ''
  if (el('evBoardSort')) el('evBoardSort').value = boardSort
  const initialTab = location.hash === '#studio' ? 'studio' : location.hash === '#consult' ? 'consult' : location.hash === '#tasks' ? 'tasks' : 'board'
  switchTab(initialTab, { keepHash: true })

  const me = await loadMe()
  canWrite = can(me, 'write_eval')
  if (!canWrite) {
    el('evRoleHint').textContent = me?.auth === 'account' && !me.authenticated
      ? t('auth.loginToUse')
      : t('eval.roleHint', { role: me?.role || 'viewer' })
  } else if (me && me.role && me.role !== 'admin') {
    el('evRoleHint').textContent = t('eval.roleWriterHint', { role: me.role })
  }
  applyWriteAccess()

  try {
    const [tracksRes, modelsRes, runsRes] = await Promise.all([
      request('/eval/tracks'),
      request('/eval/models'),
      request('/eval/runs?limit=40'),
    ])
    meta = {
      ...tracksRes,
      tracksById: new Map((tracksRes.tracks || []).map((item) => [item.id, item])),
    }
    if (boardTrack !== 'all' && !meta.tracksById.has(boardTrack)) boardTrack = 'all'
    if (el('evManifestTag')) {
      el('evManifestTag').textContent = meta.manifestId
        ? t('eval.manifestBadge', { id: meta.manifestId, hash: String(meta.manifestHash || '').slice(0, 8) })
        : ''
    }
    renderTaskGuides()
    if (activeTab === 'tasks') ensureTaskCatalog()
    const boardRes = await request(`/eval/leaderboard${boardQuery()}`)
    board = boardRes
    if (!board.entries.some((entry) => entry.modelKey === selectedEntryKey)) {
      selectedEntryKey = board.entries[0]?.modelKey || ''
    }
    pickedTracks = new Set((meta.tracks || []).map((item) => item.id))
    models = modelsRes.models || []
    runs = runsRes.runs || []
    if (!selectedModelId && models.length) selectedModelId = models[0].modelId
    if (runs.length && !activeRunId) {
      activeRunId = runs[0].runId
      activeRun = runs[0]
    }
    renderTrackChips()
    renderBoard()
    updateCompareTray()
    renderPicks()
    renderModels()
    if (activeTab === 'consult') { renderConsultSetup(); scheduleConsultPoll() }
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

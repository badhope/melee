// Multi-model incident consultation controller, split out of eval.js.
// All dynamic text goes through textContent / DOM APIs only.
import { el, request, toast } from './api.js'
import { t } from './i18n.js'

export function createConsultController({ errorText, getActiveTab, getModels, getCanWrite }) {
  let consultTasks = []
  let consultations = []
  let activeConsultationId = ''
  let activeConsult = null
  let consultPollTimer = null
  let consultPolling = false
  let consultLoaded = false
  let consultPicked = new Set()
  let consultPickedTouched = false
  let lastDetailSignature = ''
  let lastHistorySignature = ''

  function detailSignature(detail) {
    if (!detail) return 'empty'
    const columns = (detail.columns || []).map((column) => {
      const result = column.result || {}
      const output = String(result.output || '')
      const checks = Array.isArray(result.checks) ? result.checks.length : 0
      return `${column.runId || column.modelId}:${column.status}:${column.passed ? 1 : 0}:${column.percent}:${result.output ? output.length : 0}:${checks}`
    }).join(',')
    return `${detail.consultationId}:${detail.status}:${detail.completedModels || 0}:${detail.totalModels || 0}:${columns}`
  }

  function historySignature(items) {
    return `${activeConsultationId}|` + (items || []).map((item) =>
      `${item.consultationId}:${item.status}:${item.completedModels || 0}:${item.taskTitle || item.taskId}`
    ).join('|')
  }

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
    if (getActiveTab() !== 'consult' || !activeConsult) return
    if (!['queued', 'running'].includes(activeConsult.status)) return
    consultPollTimer = setTimeout(() => refreshConsultActive(), 2000)
  }

  function updateConsultStartState() {
    const button = el('evConsultStart')
    if (!button) return
    const boxes = document.querySelectorAll('#evConsultModels input[type="checkbox"]:not(:disabled)')
    button.disabled = !getCanWrite() || boxes.length < 2 || !el('evConsultTask')?.value
    const hint = el('evConsultModelsHint')
    if (hint) hint.textContent = getModels().length < 2 ? t('eval.consultNeedModels') : t('eval.consultModelsHint')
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
      taskSelect.disabled = !getCanWrite()
    }
    const wrap = el('evConsultModels')
    if (wrap) {
      wrap.textContent = ''
      getModels().forEach((model, index) => {
        const label = document.createElement('label')
        label.className = 'evCheck evConsultModel'
        const input = document.createElement('input')
        input.type = 'checkbox'
        input.value = model.modelId
        input.checked = consultPickedTouched ? consultPicked.has(model.modelId) : index < 2
        if (input.checked) consultPicked.add(model.modelId)
        input.disabled = !getCanWrite()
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
    if (seedInput) seedInput.disabled = !getCanWrite()
    updateConsultStartState()
  }

  function renderConsultHistory(force = false) {
    const box = el('evConsultHistory')
    if (!box) return
    const signature = historySignature(consultations)
    if (!force && signature === lastHistorySignature) return
    lastHistorySignature = signature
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

  function renderConsultDetail(force = false) {
    const live = el('evConsultLive')
    const progress = el('evConsultProgress')
    const signature = detailSignature(activeConsult)
    if (!force && signature === lastDetailSignature) return
    lastDetailSignature = signature
    const done = activeConsult ? (activeConsult.completedModels || 0) : 0
    const total = activeConsult ? (activeConsult.totalModels || activeConsult.columns?.length || 0) : 0
    if (progress) progress.textContent = activeConsult ? t('eval.consultProgress', { done, total }) : ''
    const statusLine = el('evConsultStatus')
    if (statusLine) {
      if (!activeConsult) statusLine.textContent = ''
      else if (['completed', 'failed'].includes(activeConsult.status)) {
        statusLine.textContent = t('eval.consultFinished', { done, total })
      } else statusLine.textContent = t('eval.consultInProgress', { done, total })
    }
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
    const stageLink = document.createElement('a')
    stageLink.className = 'evConsult3d'
    stageLink.href = `consult3d.html?consultation=${encodeURIComponent(activeConsult.consultationId)}`
    stageLink.textContent = t('eval.consult3d')
    stageLink.setAttribute('aria-label', t('eval.consult3dAria'))
    meta.append(taskTitle, metaText, statusTag, stageLink)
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

  function bind() {
    el('evConsultStart')?.addEventListener('click', startConsultation)
    el('evConsultTask')?.addEventListener('change', updateConsultStartState)
  }

  return {
    bind,
    clearPoll: clearConsultPoll,
    schedulePoll: scheduleConsultPoll,
    updateStartState: updateConsultStartState,
    renderSetup: renderConsultSetup,
    ensureData: ensureConsultData,
  }
}

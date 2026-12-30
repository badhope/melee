// 战报页：一句话结论 + 可对账的数字 + 转折点 + 选手数据 + 高光视频。
import { html } from '../vendor/lit-html.js'
import { paint as litRender } from './paint.js'
import { api, clipTicket, clipUrl, el, gameMeta, shareUrl, toast, winnerLabel } from './api.js'
import { getLang, t } from './i18n.js'
import { bootstrapPage, shareLink, showError } from './ui.js'

bootstrapPage({ active: 'recap', titleKey: 'recap.title' })

const params = new URLSearchParams(location.search)
const matchId = params.get('match') || ''

function highlightLabel(kind) {
  const key = `recap.kind.${kind}`
  const label = t(key)
  return label === key ? kind.replaceAll('_', ' ').toUpperCase() : label
}

async function load() {
  if (!matchId) {
    el('winner').textContent = t('recap.missing')
    el('oneLine').textContent = t('recap.usage')
    return
  }
  el('matchTag').textContent = matchId
  el('btnWatch').href = `watch.html?match=${encodeURIComponent(matchId)}`
  el('btnSharePage').href = shareUrl(matchId)
  try {
    const data = await api.recap(matchId)
    const meta = gameMeta(data.game)
    el('gameTag').textContent = meta.label
    el('kick').textContent = t('recap.ended', { game: meta.label })
    const winner = winnerLabel(data.winner)
    el('winner').textContent = winner ? t('recap.win', { winner }) : t('recap.noWinner')
    el('oneLine').textContent = data.oneLine

    const isQuiz = data.game === 'twenty-questions'
    const stats = isQuiz
      ? [
          [t('recap.turns'), data.turns],
          [t('recap.asks'), data.asks],
          [t('recap.guesses'), data.guesses],
          [t('recap.fouls'), data.rejected],
        ]
      : [
          [t('recap.moves'), data.moves],
          [t('recap.fouls'), data.rejected],
          [t('recap.highlights'), data.highlights.length],
          [t('recap.players'), Object.keys(data.perPlayer || {}).length],
        ]
    litRender(
      html`${stats.map(([label, value]) => html`<div class="stat"><b>${value}</b><span>${label}</span></div>`)}`,
      el('stats'),
    )

    // 逐手耗时：只在真的量到数据时出现。脚本选手没有耗时，
    // 显示一排 0 比不显示更误导。
    const timing = data.timing || {}
    const timingBox = el('timing')
    if (timing.elapsedMsTotal > 0) {
      const slow = timing.slowestTurn
      litRender(
        html`<span><b>${(timing.elapsedMsTotal / 1000).toFixed(1)}s</b>${t('recap.thinkingTotal')}</span>
          <span><b>${Math.round(timing.elapsedMsMax)}ms</b>${t('recap.slowestTurn')}</span>
          ${timing.tokensTotal > 0 ? html`<span><b>${timing.tokensTotal}</b>${t('recap.tokens')}</span>` : html``}
          ${slow
            ? html`<span class="slow">${t('recap.slowest', {
                player: slow.player || '—',
                action: slow.action?.kind || '',
                value: slow.action?.value || '',
                seq: slow.seq,
              })}</span>`
            : html``}`,
        timingBox,
      )
      timingBox.hidden = false
    } else {
      timingBox.hidden = true
    }

    litRender(
      data.highlights.length
        ? html`${data.highlights.map(
            (h) => html`<div class="hlc ${h.weight >= 80 ? 'hot' : ''}">
              <span class="w">${h.weight}</span>
              <div class="k">${
                h.move
                  ? t('recap.boardLine', { label: highlightLabel(h.kind), move: h.move })
                  : t('recap.highlightLine', { label: highlightLabel(h.kind), seq: h.seq })
              }</div>
              <div class="t">${h.title}</div>
              <div class="d">${h.detail}</div>
            </div>`,
          )}`
        : html`<div class="muted">${t('recap.noHighlights')}</div>`,
      el('highlights'),
    )

    renderRoleStats(data.roleStats)

    const perPlayer = data.perPlayer || {}
    litRender(
      Object.keys(perPlayer).length
        ? html`${Object.entries(perPlayer).map(
            ([player, row]) => html`<div class="pcard">
              <div class="n" style="margin-bottom:8px">${player}</div>
              ${Object.entries(row).map(
                ([key, value]) => html`<div class="row"><span>${labelOf(key)}</span><b>${value}</b></div>`,
              )}
            </div>`,
          )}`
        : html`<div class="muted">${t('recap.noPlayerData')}</div>`,
      el('players'),
    )

    const box = el('verify')
    box.hidden = false
    if (data.problems && data.problems.length) {
      box.className = 'verify bad'
      box.textContent = t('recap.verifyBad', { problems: data.problems.join('; ') })
    } else {
      box.className = 'verify'
      box.textContent = t('recap.verifyOk')
    }
    showError('')
  } catch (error) {
    showError(t('recap.loadFailed', { error: String(error.message || error) }))
    el('winner').textContent = t('watch.conn.failed')
  }
}

// 键由后端按赛制决定：二十问有 asks/guesses，代号与棋类只有 moves。
// 这里只做翻译，不补不存在的行——否则代号局会显示"提问 0 / 报答案 10"。
const PER_PLAYER_KEYS = {
  asks: 'recap.asks',
  guesses: 'recap.guesses',
  rejected: 'recap.fouls',
  thoughts: 'recap.thoughts',
  moves: 'recap.moves',
}

function localizedPair(pair, fallback = '') {
  if (!pair) return fallback
  const lang = getLang()
  return pair[lang] || pair.en || pair.zh || fallback
}

function renderRoleStats(stats) {
  const section = el('roleSection')
  const box = el('roleStats')
  if (!section || !box) return
  if (!stats || !stats.supported || !Array.isArray(stats.players) || !stats.players.length) {
    section.hidden = true
    box.textContent = ''
    return
  }
  section.hidden = false
  const rows = [...stats.players].sort((a, b) => (b.roleScore - a.roleScore) || String(a.player).localeCompare(String(b.player)))
  litRender(
    html`${rows.map((row) => html`<article class="role-card ${row.mvp ? 'mvp' : ''}">
      <div class="role-top">
        <div><b>${row.player}</b><span class="role-badge">${localizedPair(row.roleLabel, row.role)}</span>${row.mvp ? html`<span class="role-mvp">${t('recap.mvp')}</span>` : html``}</div>
        <div class="role-score"><b>${row.roleScore}</b><span>${t('recap.roleScore')}</span></div>
      </div>
      <div class="role-team">${localizedPair(row.teamLabel, row.team)} · ${row.won ? t('recap.wonTeam') : t('recap.lostTeam')} · ${row.aliveAtEnd ? t('recap.survived') : t('recap.eliminated')}</div>
      <div class="role-bar" role="img" aria-label="${t('recap.roleScore')} ${row.roleScore}"><i style="width:${Math.max(0, Math.min(100, Number(row.roleScore) || 0))}%"></i></div>
      <div class="role-metrics">
        <span>${t('recap.actionScore')} <b>${row.actionScore}</b></span>
        <span>${t('recap.creditShare')} <b>${Math.round((Number(row.creditShare) || 0) * 100)}%</b></span>
        <span>${t('recap.roundsSurvived')} <b>${row.roundsSurvived}</b></span>
      </div>
      ${(row.keyActions || []).length
        ? html`<div class="role-keys">${row.keyActions.slice(0, 3).map((action) => html`<span>${localizedPair(action.label, action.type)}</span>`)}</div>`
        : html``}
    </article>`)}`,
    box,
  )
}

function labelOf(key) {
  const dictKey = PER_PLAYER_KEYS[key]
  return dictKey ? t(dictKey) : key
}

async function renderClips() {
  if (!matchId) return
  const button = el('render')
  button.disabled = true
  button.textContent = t('recap.rendering')
  litRender(html`<div class="muted">${t('recap.rendering')}</div>`, el('clips'))
  try {
    const template = el('template')?.value || 'broadcast'
    const result = await api.renderClips(matchId, { limit: 3, perEventMs: 900, template })
    const ticket = await clipTicket(matchId)
    litRender(
      result.clips.length
        ? html`${result.clips.map(
            (clip) => html`<div class="clip">
              <video controls preload="none" src="${clipUrl(matchId, clip.file, ticket)}"></video>
              <div class="m">${clip.title} · ${(clip.durationMs / 1000).toFixed(1)}s · ${clip.template || template}</div>
            </div>`,
          )}`
        : html`<div class="muted">${t('recap.clipsEmpty')}</div>`,
      el('clips'),
    )
  } catch (error) {
    litRender(html`<div class="notice warn">${String(error.message || error)}</div>`, el('clips'))
  } finally {
    button.disabled = false
    button.textContent = t('recap.render')
  }
}

async function renderStoryboard() {
  if (!matchId) return
  const button = el('renderStoryboard')
  if (!button) return
  const box = el('storyboardResult')
  button.disabled = true
  button.textContent = t('recap.storyboardRendering')
  litRender(html`<div class="muted">${t('recap.storyboardRendering')}</div>`, box)
  try {
    const [result, ticket] = await Promise.all([
      api.renderStoryboard(matchId, { limit: 3, perEventMs: 900, template: 'vertical' }),
      clipTicket(matchId),
    ])
    const videoSrc = clipUrl(matchId, result.file, ticket)
    const jsonSrc = clipUrl(matchId, result.storyboard, ticket)
    litRender(
      html`<div class="clip">
        <video controls preload="none" src="${videoSrc}"></video>
        <div class="m">${t('recap.storyboardResult', {
          width: result.width,
          height: result.height,
          seconds: (result.durationMs / 1000).toFixed(1),
          clips: result.clipCount,
        })} · <a href="${jsonSrc}" target="_blank" rel="noopener">${t('recap.storyboardDownload')}</a></div>
      </div>`,
      box,
    )
  } catch (error) {
    litRender(html`<div class="notice warn">${String(error.message || error)}</div>`, box)
  } finally {
    button.disabled = false
    button.textContent = t('recap.renderStoryboard')
  }
}

async function loadClipPreview() {
  // 渲染前先告诉用户"会得到什么"：拿剪辑清单（不渲染）画成卡片。
  // 旧实现这里只有一句"点渲染"，用户不知道有几段、多长。
  if (!matchId) return
  const box = el('clips')
  try {
    const manifest = await api.clips(matchId)
    if (!manifest.clipCount) {
      litRender(html`<div class="muted">${t('recap.clipsEmpty')}</div>`, box)
      el('render').disabled = true
      return
    }
    litRender(
      html`${manifest.clips.map(
        (clip) => html`<div class="clip-preview">
          <div class="cp-k">${highlightLabel(clip.kind)}</div>
          <div class="cp-t">${clip.title}</div>
          <div class="cp-d">${clip.detail}</div>
          <div class="cp-m">seq ${clip.startSeq}–${clip.endSeq} · ${t('recap.clipMeta', {
            count: clip.eventCount,
            seconds: (clip.durationMs / 1000).toFixed(1),
          })}</div>
        </div>`,
      )}`,
      box,
    )
    el('renderHint').textContent = t('recap.clipPending', {
      count: manifest.clipCount,
      seconds: (manifest.totalMs / 1000).toFixed(1),
    })
  } catch (error) {
    litRender(html`<div class="muted">${t('recap.clipManifestFailed', { error: String(error.message || error) })}</div>`, box)
  }
}

el('render').onclick = renderClips
el('renderStoryboard').onclick = renderStoryboard
loadClipPreview()
el('btnShare').onclick = () => shareLink(matchId)

load()

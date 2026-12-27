// 观战页渲染层：只把视图状态画成 DOM，不持有播放/连接状态。
// 拆出来的原因：main.js 原先把"怎么画"和"怎么播"混在 673 行里，
// 改一个棋盘样式要穿过 SSE 重连与键盘处理。
import { html, svg } from '../../vendor/lit-html.js'
import { paint as litRender } from '../paint.js'
import { el, gameMeta, teamLabel } from '../api.js'
import { t } from '../i18n.js'
import { buildArenaScene } from '../arena3d-scenes.js'
import { latestThoughtOf, currentCue } from '../view.js'
import { elapsedAt, formatClock, marksOf, materializePoints, ratioAt } from './timeline.js'

// 多队配色：预置 8 色板，超出自动编号；未翻开的格子仍是深色。
const DYNAMIC_TEAM_COLORS = [
  'var(--team-1)', 'var(--team-2)', 'var(--team-3)', 'var(--team-4)',
  'var(--team-5)', 'var(--team-6)', 'var(--team-7)', 'var(--team-8)',
]

function teamColor(team) {
  const m = /^team(\d+)$/.exec(String(team || ''))
  if (m) return DYNAMIC_TEAM_COLORS[(Number(m[1]) - 1) % DYNAMIC_TEAM_COLORS.length]
  return null
}

const CELL_COLORS = {
  red: 'var(--cell-red)', blue: 'var(--cell-blue)', neutral: 'var(--cell-neutral)', assassin: 'var(--cell-assassin)',
}

// 棋盘/历史统一画进 #zoomContent：捏合缩放只改这个容器的 zoom，
// 外层的 #historyList 仍保留滚动与位置，不重绘整棵树。
function historyTarget() {
  return el('zoomContent') || el('historyList')
}

function playerCard(player, index, shown) {
  const history = (shown.history || []).filter((item) => item.by === player)
  const thought = latestThoughtOf(shown, player)
  const active = shown.activePlayer === player && shown.status !== 'ended'
  const isQuiz = shown.gameKind === 'twenty-questions'
  const tone = index % 2 === 0 ? 'var(--tone-a)' : 'var(--tone-b)'

  const rows = history.slice(-8).map((item) => {
    if (item.kind === 'ask') {
      return html`<div class="qrow"><span class="idx"></span>
        <span class="q">${item.value}</span>
        <span class="ans ${item.answer === 'yes' ? 'y' : 'n'}">${item.answer === 'yes' ? t('watch.answer.yes') : t('watch.answer.no')}</span></div>`
    }
    if (item.kind === 'hint') {
      return html`<div class="qrow"><span class="idx" style="color:var(--b)">${t('watch.answer.hint')}</span>
        <span class="q">${item.value}</span></div>`
    }
    if (item.kind === 'pick') {
      const cls = { red: 'y', blue: 'n', neutral: 'n', assassin: 'n' }[item.color] || 'n'
      return html`<div class="qrow"><span class="idx"></span>
        <span class="q">${item.value}</span>
        <span class="ans ${cls}">${teamLabel(item.color)}</span></div>`
    }
    return html`<div class="qrow"><span class="idx" style="color:var(--ghost)">${t('watch.answer.step')}</span>
      <span class="q">${item.value}</span></div>`
  })

  return html`<div class="card ${active ? 'active' : ''}" style="--tone:${tone}">
    <div class="phead">
      <div class="avatar">${player.slice(0, 1)}</div>
      <div class="pwho"><div class="pname" title=${player}>${player}</div><div class="pmodel">${t('watch.player')}</div></div>
      <div class="status ${active ? 'think' : ''}">${shown.status === 'ended' ? t('watch.playerDone') : active ? t('watch.playerThinking') : t('watch.playerWaiting')}</div>
    </div>
    <div class="big"><div class="n">${history.length}</div><div class="l">${isQuiz ? t('watch.playerAsked') : t('watch.playerMoves')}</div></div>
    <div class="label">${t('watch.playerThought')}</div>
    <div class="thought">${thought || t('watch.playerNoThought')}</div>
    <div class="label">${t('watch.playerLedger')}</div>
    <div class="ledger">${rows.length ? rows : html`<div class="empty">${t('watch.playerNoLedger')}</div>`}</div>
  </div>`
}

export function renderSides(shown) {
  if (!shown.players || !shown.players.length) {
    litRender(
      html`<div class="card" style="--tone:var(--tone-a);align-items:center;justify-content:center;text-align:center">
        <div class="pname" style="font-size:15px;color:var(--dim)">${t('watch.idle.title')}</div>
        <div class="muted" style="margin-top:8px;line-height:1.7" .innerHTML=${t('watch.idle.body')}></div>
        <a class="btn" href="index.html" style="margin-top:14px">${t('watch.idle.cta')}</a>
      </div>`,
      el('sideLeft'),
    )
    litRender(html``, el('sideRight'))
    return
  }
  const players = shown.players
  const half = Math.ceil(players.length / 2)
  litRender(html`${players.slice(0, half).map((p, i) => playerCard(p, i, shown))}`, el('sideLeft'))
  litRender(html`${players.slice(half).map((p, i) => playerCard(p, i + half, shown))}`, el('sideRight'))
  dispatchWatch3d(shown)
}

let lastWatch3dKey = ''
function dispatchWatch3d(shown) {
  const players = (shown.players || []).map((p) => String(p))
  const activePlayer = shown.activePlayer
  const activeIndex = Math.max(0, players.indexOf(activePlayer))
  const key = JSON.stringify([players, activeIndex, shown.status, shown.gameKind])
  if (key === lastWatch3dKey) return
  lastWatch3dKey = key
  window.dispatchEvent(new CustomEvent('melee:watch-state', {
    detail: { players, activeIndex, status: shown.status, game: shown.gameKind },
  }))
}

export function renderArena(shown) {
  const isQuiz = shown.gameKind === 'twenty-questions'
  el('gameLabel').innerHTML = `<span class="tl-kick">TRANSMISSION</span><span class="tl-game">${gameMeta(shown.gameKind).label}</span>`
  renderProvenance(shown)

  litRender(
    isQuiz
      ? html`<span .innerHTML=${t('watch.turn', { n: `<b id="qnum">${shown.turnIndex}</b>`, max: `<b id="maxq">${shown.maxQuestions}</b>` })}></span>`
      : html`<span .innerHTML=${t('watch.step', { n: `<b id="qnum">${shown.turnIndex ?? 0}</b>` })}></span>`,
    el('turnPill'),
  )
  litRender(
    isQuiz
      ? html`<span .innerHTML=${t('watch.candidates', { n: `<b id="remain">${shown.remaining ?? '—'}</b>` })}></span>`
      : html``,
    el('remainPill'),
  )
  el('remainPill').style.display = isQuiz ? '' : 'none'
  const title = el('panelTitle')
  const meta = el('panelMeta')

  if (isQuiz) {
    title.textContent = t('watch.history.title')
    litRender(
      html`<span .innerHTML=${t('watch.candidatesLeft', { n: `<b id="remainHead">${shown.remaining ?? '—'}</b>` })}></span>`,
      meta,
    )
    return renderHistory(shown)
  }
  title.textContent = t('watch.board.position')
  meta.textContent = gameMeta(shown.gameKind).label
  if (shown.gameKind === 'codenames') return renderCodenames(shown)
  if (shown.gameKind === 'nim') return renderPiles(shown)
  if (shown.gameKind === 'chopsticks') return renderHands(shown)
  if (shown.gameKind === 'kuhn-poker') return renderKuhn(shown)
  if (shown.gameKind === 'game-of-pure-strategy') return renderGops(shown)
  if (shown.gameKind === 'texas-holdem') return renderPoker(shown)
  if (shown.gameKind === 'liars-dice') return renderLiars(shown)
  if (shown.gameKind === 'secret-mafia') return renderMafia(shown)
  if (shown.gameKind === 'colonel-blotto') return renderBlotto(shown)
  if (shown.gameKind === 'battleship') return renderBattleship(shown)
  if (shown.gameKind === 'santorini') return renderSantorini(shown)
  if (shown.gameKind === 'quantum-tictactoe') return renderQuantum(shown)
  if (shown.gameKind === 'iterated-prisoners-dilemma') return renderPrisoners(shown)
  if (shown.gameKind === 'dots-and-boxes') return renderDots(shown)
  if (shown.gameKind === 'nine-mens-morris') return renderMorris(shown)
  if (shown.gameKind === 'tak') return renderTak(shown)
  if (shown.gameKind === 'coup') return renderCoup(shown)
  if (shown.gameKind === 'web-coding') return renderWebCoding(shown)
  return renderBoard(shown)
}

function renderProvenance(shown) {
  const node = el('provenance')
  if (!node) return
  if (!shown.imported) {
    node.textContent = ''
    node.title = ''
    node.hidden = true
    return
  }
  const source = shown.sourceLabel || (shown.source === 'kaggle-game-arena'
    ? 'Kaggle Game Arena'
    : shown.source === 'textarena' ? 'TextArena' : (shown.source || 'External'))
  const episode = shown.episodeId ? `#${shown.episodeId}` : ''
  const license = shown.sourceLicense ? ` · ${shown.sourceLicense}` : ''
  node.hidden = false
  node.textContent = t('watch.provenance', { source, episode, license })
  node.title = [source, shown.episodeId, shown.sourceLicense, shown.sourceUrl].filter(Boolean).join(' · ')
}


function renderPiles(shown) {
  const piles = shown.gameState && shown.gameState.piles
  if (!Array.isArray(piles)) return litRender(html`<div class="empty">${t('watch.board.waiting')}</div>`, historyTarget())
  const max = Math.max(1, ...piles.map((n) => Number(n) || 0))
  litRender(
    html`<div class="piles">${piles.map(
      (count, index) => html`<div class="pile"><span class="pno">${t('watch.nim.pile', { n: index })}</span>
        <span class="pbar"><i style="width:${(Number(count) / max) * 100}%"></i></span>
        <span class="pnum">${count}</span></div>`,
    )}</div>`,
    historyTarget(),
  )
}

// 手指棋 / 库恩扑克 / 纯策略博弈没有二维棋盘：以前它们统一落到
// “等待棋盘状态…”，终局了还像卡住。这里按各自 gameState 画出真正
// 需要看的信息：手指、底池与明牌、奖牌与双方出价。
const GOPS_FACES = { 1: 'A', 11: 'J', 12: 'Q', 13: 'K' }

function tableWaiting() {
  return litRender(html`<div class="empty">${t('watch.board.waiting')}</div>`, historyTarget())
}

function seatName(shown, seat) {
  const names = Array.isArray(shown.seats) ? shown.seats : []
  const name = names[Number(seat)]
  return name ? String(name) : `#${Number(seat) + 1}`
}

function seatEntries(shown, object) {
  if (!object || typeof object !== 'object') return []
  return Object.keys(object)
    .sort((a, b) => Number(a) - Number(b))
    .map((seat) => [Number(seat), object[seat]])
}

function seatUnion(shown, ...objects) {
  const seats = new Set()
  for (const object of objects) {
    for (const [seat] of seatEntries(shown, object)) seats.add(seat)
  }
  return [...seats].sort((a, b) => a - b)
}

function winnerClass(shown, seat) {
  const name = seatName(shown, seat)
  return shown.status === 'ended' && Boolean(shown.winner) && (shown.winner === name || shown.winner === seat) ? 'win' : ''
}

function renderHands(shown) {
  const hands = shown.gameState && shown.gameState.hands
  const rows = seatEntries(shown, hands)
  if (!rows.length) return tableWaiting()
  litRender(
    html`<div class="tableBoard">
      <div class="tableRows">${rows.map(([seat, pair]) => {
        const values = Array.isArray(pair) ? pair : []
        return html`<div class="tableRow ${winnerClass(shown, seat)}">
          <span class="tableWho">${seatName(shown, seat)}</span>
          <span class="handFigs">${[0, 1].map((i) => {
            const value = Number(values[i] || 0)
            const dead = value <= 0
            return html`<span class="handFig ${dead ? 'dead' : ''}">
              <b>${value}</b><small>${dead ? t('watch.chopsticks.dead') : t('watch.chopsticks.hand', { n: i + 1 })}</small>
            </span>`
          })}</span>
        </div>`
      })}</div>
    </div>`,
    historyTarget(),
  )
}

function renderKuhn(shown) {
  const gs = shown.gameState || {}
  const chips = gs.player_chips && typeof gs.player_chips === 'object' ? gs.player_chips : {}
  const seats = seatUnion(shown, chips)
  if (!seats.length) return tableWaiting()
  // 上游 Kuhn 在终局判定后还会把下一轮的底注和牌发出来，terminal
  // gameState 里的 player_cards 并不一定是摊牌那两张；不展示牌面，
  // 只展示底池与筹码，免得出现「J 赢 K」这种自相矛盾的画面。
  const round = Math.max(1, Number(gs.current_round || 1) - (shown.status === 'ended' ? 1 : 0))
  litRender(
    html`<div class="tableBoard">
      <div class="tableMeta">
        <span class="chip">${t('watch.kuhn.round', { n: round })}</span>
        <span class="chip">${t('watch.kuhn.pot', { n: gs.pot ?? '—' })}</span>
      </div>
      <div class="tableRows">${seats.map((seat) => html`<div class="tableRow ${winnerClass(shown, seat)}">
        <span class="tableWho">${seatName(shown, seat)}</span>
        <span class="tableScore">${t('watch.kuhn.chips', { n: chips[seat] ?? '—' })}</span>
      </div>`)}</div>
    </div>`,
    historyTarget(),
  )
}

function gopsFace(value) {
  const n = Number(value)
  if (!Number.isFinite(n)) return '—'
  return GOPS_FACES[n] ?? String(n)
}

function renderGops(shown) {
  const gs = shown.gameState || {}
  const scores = gs.player_scores && typeof gs.player_scores === 'object' ? gs.player_scores : {}
  const hands = gs.player_hands && typeof gs.player_hands === 'object' ? gs.player_hands : null
  const bids = gs.pending_bids && typeof gs.pending_bids === 'object' ? gs.pending_bids : null
  const seats = seatUnion(shown, scores, hands || {}, bids || {})
  if (!seats.length) return tableWaiting()
  const prize = gs.current_prize != null ? gopsFace(gs.current_prize) : '—'
  const worth = gs.current_prize != null ? Number(gs.current_prize) + Number(gs.carry_pot || 0) : '—'
  const round = Math.min(13, Math.max(1, Number(gs.round || 1)))
  litRender(
    html`<div class="tableBoard">
      <div class="tableMeta">
        <span class="chip">${t('watch.gops.round', { n: round })}</span>
        <span class="chip">${t('watch.gops.prize', { card: prize, value: worth })}</span>
        <span class="chip">${t('watch.gops.carry', { n: gs.carry_pot ?? 0 })}</span>
      </div>
      <div class="tableRows">${seats.map((seat) => {
        const hasHand = hands && Object.hasOwn(hands, seat)
        const hand = hasHand && Array.isArray(hands[seat]) ? hands[seat] : []
        const hasBid = bids && Object.hasOwn(bids, seat)
        return html`<div class="tableRow ${winnerClass(shown, seat)}">
          <span class="tableWho">${seatName(shown, seat)}</span>
          <span class="tableCards">${hasHand
            ? (hand.length
              ? hand.map((value) => html`<span class="cardChip">${gopsFace(value)}</span>`)
              : html`<span class="tableScore">—</span>`)
            : html`<span class="cardChip hidden" title="${t('watch.gops.hidden')}">?</span>`}</span>
          <span class="tableScore">${t('watch.gops.score', { n: scores[seat] ?? '—' })}</span>
          ${hasBid ? html`<span class="chip">${t('watch.gops.bid', { card: gopsFace(bids[seat]) })}</span>` : ''}
        </div>`
      })}</div>
    </div>`,
    historyTarget(),
  )
}

function renderCodenames(shown) {
  const board = shown.gameState && shown.gameState.board
  if (!Array.isArray(board)) return litRender(html`<div class="empty">${t('watch.board.waiting')}</div>`, historyTarget())
  const COLOR = CELL_COLORS
  const teams = shown.teamRemaining || {}
  const turn = teamLabel(shown.turn || '')
  const phase = shown.phase === 'hint' ? t('watch.codenames.hintPhase') : t('watch.codenames.guessPhase')
  const hint = shown.hint
  litRender(
    html`<div class="cnHead">
        <span class="cnTurn ${shown.turn === 'blue' ? 'blue' : 'red'}">${turn} · ${phase}</span>
        <span class="cnHint">${hint ? t('watch.codenames.clue', { word: hint.word, count: hint.count }) : t('watch.codenames.noHint')}</span>
        <span class="cnLeft">${t('watch.codenames.remaining', { red: teams.red ?? '—', blue: teams.blue ?? '—' })}</span>
      </div>
      <div class="cnGrid">${board.map((cell) => {
        const bg = cell.revealed && cell.color ? COLOR[cell.color] || teamColor(cell.color) || 'var(--cell-hidden)' : 'var(--cell-hidden)'
        const style = cell.revealed ? `background:${bg};border-color:${bg};color:var(--cell-ink)` : ''
        return html`<div class="cnCell" style="${style}">${cell.word}</div>`
      })}</div>`,
    historyTarget(),
  )
}

function renderPoker(shown) {
  const model = buildArenaScene(shown, t)
  if (!model) return tableWaiting()
  litRender(
    html`<div class="tableBoard">
      <div class="tableMeta">
        <span class="chip">${model.roundLabel}</span>
        <span class="chip">${model.stageLabel}</span>
        <span class="chip">${model.potLabel}</span>
        <span class="chip">${model.currentBetLabel}</span>
      </div>
      <div class="pokerCards">${model.community.map((card) => (card
        ? html`<span class="cardChip big">${card.label}</span>`
        : html`<span class="cardChip hidden">·</span>`))}</div>
      <div class="tableRows">${model.seats.map((seat) => html`<div class="tableRow ${seat.winner ? 'win' : ''}">
        <span class="tableWho">${seat.name}</span>
        <span class="tableScore">${seat.chipsLabel}</span>
        ${seat.betLabel ? html`<span class="chip">${seat.betLabel}</span>` : ''}
        ${seat.statusLabel ? html`<span class="chip">${seat.statusLabel}</span>` : ''}
        ${seat.isButton ? html`<span class="chip">D</span>` : ''}
      </div>`)}</div>
    </div>`,
    historyTarget(),
  )
}

function renderLiars(shown) {
  const model = buildArenaScene(shown, t)
  if (!model) return tableWaiting()
  litRender(
    html`<div class="tableBoard">
      <div class="tableMeta"><span class="chip">${model.bidLabel}</span><span class="chip">${model.totalLabel}</span></div>
      <div class="tableRows">${model.seats.map((seat) => html`<div class="tableRow ${seat.winner ? 'win' : ''}">
        <span class="tableWho">${seat.name}</span>
        <span class="tableScore">${seat.diceLabel}</span>
        ${seat.eliminated ? html`<span class="chip">${t('watch.liars.eliminated')}</span>` : ''}
      </div>`)}</div>
    </div>`,
    historyTarget(),
  )
}

function renderMafia(shown) {
  const model = buildArenaScene(shown, t)
  if (!model) return tableWaiting()
  litRender(
    html`<div class="tableBoard">
      <div class="tableMeta">
        <span class="chip">${model.dayLabel}</span>
        <span class="chip">${model.phaseLabel}</span>
        <span class="chip">${model.aliveLabel}</span>
        ${model.endLabel ? html`<span class="chip winName">${model.endLabel}</span>` : ''}
      </div>
      <div class="tableRows">${model.seats.map((seat) => html`<div class="tableRow ${seat.winner ? 'win' : ''}">
        <span class="tableWho">${seat.name}</span>
        <span class="tableScore">${seat.roleLabel}</span>
        ${seat.eliminated ? html`<span class="chip">${t('watch.mafia.out')}</span>` : ''}
      </div>`)}</div>
    </div>`,
    historyTarget(),
  )
}

function renderBlotto(shown) {
  const model = buildArenaScene(shown, t)
  if (!model) return tableWaiting()
  litRender(
    html`<div class="tableBoard">
      <div class="tableMeta"><span class="chip">${model.roundLabel}</span><span class="chip">${model.subline}</span></div>
      <div class="tableRows">${model.seats.map((seat) => html`<div class="tableRow ${seat.winner ? 'win' : ''}">
        <span class="tableWho">${seat.name}</span>
        <span class="tableScore">${seat.scoreLabel}</span>
      </div>`)}</div>
    </div>`,
    historyTarget(),
  )
}

function renderBattleship(shown) {
  const model = buildArenaScene(shown, t)
  if (!model) return tableWaiting()
  litRender(
    html`<div class="tableBoard bsBoard">
      <div class="tableMeta"><span class="chip">${model.subline}</span></div>
      <div class="bsGrids">${model.grids.map((grid) => html`<div class="bsFleet">
        <div class="bsHead"><b class="${grid.winner ? 'winName' : ''}">${grid.name}</b><span>${grid.afloatLabel}</span></div>
        <div class="bsGrid" style="grid-template-columns:repeat(${model.size},12px)">${grid.cells.flatMap((row) => row.map((kind) => html`<span class="bsCell ${kind}"></span>`))}</div>
      </div>`)}</div>
    </div>`,
    historyTarget(),
  )
}

function renderSantorini(shown) {
  const model = buildArenaScene(shown, t)
  if (!model) return tableWaiting()
  litRender(
    html`<div class="tableBoard">
      <div class="tableMeta"><span class="chip">${model.subline}</span>${model.seats.map((seat) => html`<span class="chip ${seat.winner ? 'winName' : ''}">${seat.name} · ${seat.workersLabel}</span>`)}</div>
      <div class="sgGrid">${model.cells.map((cell) => html`<div class="sgCell h${cell.height}">
        ${cell.worker != null ? html`<span class="sgWorker team-${cell.worker}">${cell.workerNum ?? 1}</span>` : ''}
        <span class="sgH">${cell.height >= 4 ? '▲' : (cell.height || '')}</span>
      </div>`)}</div>
    </div>`,
    historyTarget(),
  )
}

function renderQuantum(shown) {
  const model = buildArenaScene(shown, t)
  if (!model) return tableWaiting()
  litRender(
    html`<div class="tableBoard">
      <div class="tableMeta"><span class="chip">${model.headline}</span><span class="chip">${model.subline}</span></div>
      <div class="qGrid">${model.cells.map((cell) => html`<div class="qCell ${cell.classic ? 'classic' : ''}">
        ${cell.classic ? html`<b class="qClassic ${cell.classic === 'X' ? 'x' : 'o'}">${cell.classic}</b>` : ''}
        <div class="qMarks">${cell.marks.map((mark) => html`<span class="qMark ${mark.startsWith('X') ? 'x' : 'o'}">${mark}</span>`)}</div>
      </div>`)}</div>
      <div class="tableMeta">${model.seats.map((seat) => html`<span class="chip ${seat.winner ? 'winName' : ''}">${seat.legend}</span>`)}</div>
    </div>`,
    historyTarget(),
  )
}

function renderPrisoners(shown) {
  const model = buildArenaScene(shown, t)
  if (!model) return tableWaiting()
  litRender(
    html`<div class="tableBoard">
      <div class="tableMeta"><span class="chip">${model.headline}</span><span class="chip">${model.subline}</span></div>
      <div class="tableRows">${model.seats.map((seat) => html`<div class="tableRow ${seat.winner ? 'win' : ''}">
        <span class="tableWho">${seat.name}</span>
        <span class="tableScore">${seat.scoreLabel}</span>
        ${seat.deltaLabel ? html`<span class="chip">${seat.deltaLabel}</span>` : ''}
        <span class="chip">${seat.choiceCaption}</span>
        <span class="choice ${seat.choice || 'pending'}">${seat.choiceLabel}</span>
      </div>`)}</div>
      <div class="tableMeta">${model.payoffs.map((payoff) => html`<span class="chip">${payoff.label} · ${payoff.value}</span>`)}</div>
    </div>`,
    historyTarget(),
  )
}

const SEAT_TONE = (tone) => (Number(tone) === 1 ? 'var(--tone-b)' : 'var(--tone-a)')
const toneFor = (model, seat) => SEAT_TONE(model.seats?.[seat]?.tone ?? seat)

function renderDots(shown) {
  const model = buildArenaScene(shown, t)
  if (!model) return tableWaiting()
  const n = model.size
  const pad = 10
  const step = 80 / n
  const dot = (i) => pad + i * step
  const boxAt = (r, c) => ({ x: pad + c * step, y: pad + r * step })
  const edges = []
  for (let r = 0; r <= n; r += 1) {
    for (let c = 0; c < n; c += 1) {
      const owner = model.h[r]?.[c]
      const last = model.lastEdge && model.lastEdge.dir === 'H' && model.lastEdge.r === r && model.lastEdge.c === c
      edges.push({ key: `h-${r}-${c}`, owner, last, x1: dot(c), y1: dot(r), x2: dot(c + 1), y2: dot(r) })
    }
  }
  for (let r = 0; r < n; r += 1) {
    for (let c = 0; c <= n; c += 1) {
      const owner = model.v[r]?.[c]
      const last = model.lastEdge && model.lastEdge.dir === 'V' && model.lastEdge.r === r && model.lastEdge.c === c
      edges.push({ key: `v-${r}-${c}`, owner, last, x1: dot(c), y1: dot(r), x2: dot(c), y2: dot(r + 1) })
    }
  }
  litRender(
    html`<div class="tableBoard dotsBoard">
      <div class="tableMeta">
        <span class="chip">${model.headline}</span>
        <span class="chip">${model.subline}</span>
        ${model.seats.map((seat) => html`<span class="chip ${seat.winner ? 'winName' : ''}"><i class="swatch" style="background:${toneFor(model, seat.seat)}"></i>${seat.name} · ${seat.scoreLabel}</span>`)}
      </div>
      <svg class="dotsSvg" viewBox="0 0 100 100" role="img" aria-label=${model.headline}>
        ${model.boxes.flatMap((row, r) => row.map((owner, c) => {
          if (owner == null) return svg``
          const point = boxAt(r, c)
          return svg`<rect x=${point.x + 1.5} y=${point.y + 1.5} width=${step - 3} height=${step - 3} rx="1.6"
            fill=${toneFor(model, owner)} opacity="0.24" stroke=${toneFor(model, owner)} stroke-opacity="0.55" stroke-width="0.6"></rect>`
        }))}
        ${edges.map((edge) => svg`<line class="dotsEdge ${edge.owner == null ? 'open' : 'claimed'} ${edge.last ? 'last' : ''}"
          x1=${edge.x1} y1=${edge.y1} x2=${edge.x2} y2=${edge.y2}
          style=${edge.owner == null ? '' : `stroke:${edge.last ? 'var(--a)' : toneFor(model, edge.owner)}`}></line>`)}
        ${Array.from({ length: n + 1 }, (_, r) => Array.from({ length: n + 1 }, (_, c) => svg`<circle class="dotsDot" cx=${dot(c)} cy=${dot(r)} r="1.35"></circle>`)).flat()}
      </svg>
    </div>`,
    historyTarget(),
  )
}

function renderMorris(shown) {
  const model = buildArenaScene(shown, t)
  if (!model) return tableWaiting()
  const coord = (row, col) => ({ x: 10 + col * (80 / 6), y: 10 + row * (80 / 6) })
  const points = new Map(model.points.map((point) => [point.id, { ...point, ...coord(point.row, point.col) }]))
  const lastPoint = model.lastMove ? model.lastMove.point : ''
  litRender(
    html`<div class="tableBoard morrisBoard">
      <div class="tableMeta">
        <span class="chip">${model.headline}</span>
        <span class="chip">${model.subline}</span>
        ${model.seats.map((seat) => html`<span class="chip ${seat.winner ? 'winName' : ''}"><i class="swatch" style="background:${toneFor(model, seat.seat)}"></i>${seat.name} · ${seat.onboardLabel} · ${seat.stockLabel}${seat.flying ? ' · ' + t('watch.morris.flying') : ''}</span>`)}
      </div>
      <svg class="morrisSvg" viewBox="0 0 100 100" role="img" aria-label=${model.headline}>
        ${model.edges.map(([a, b]) => {
          const pa = points.get(a)
          const pb = points.get(b)
          if (!pa || !pb) return svg``
          return svg`<line class="morrisEdge" x1=${pa.x} y1=${pa.y} x2=${pb.x} y2=${pb.y}></line>`
        })}
        ${model.points.map((point) => {
          const pointPos = points.get(point.id)
          const owner = model.marks[point.id]
          if (owner == null) return svg`<circle class="morrisPoint" cx=${pointPos.x} cy=${pointPos.y} r="1.9"></circle>`
          const last = point.id === lastPoint
          return svg`<g class="morrisPiece ${last ? 'last' : ''}">
            <circle cx=${pointPos.x} cy=${pointPos.y} r="3.7" fill=${toneFor(model, owner)} stroke=${last ? 'var(--a)' : 'var(--panel)'} stroke-width=${last ? 1.1 : 0.5}></circle>
            <text x=${pointPos.x} y=${pointPos.y + 1.45} text-anchor="middle">${(model.seats[owner]?.name || (owner === 0 ? 'A' : 'B')).slice(0, 1)}</text>
          </g>`
        })}
      </svg>
    </div>`,
    historyTarget(),
  )
}

function renderTak(shown) {
  const model = buildArenaScene(shown, t)
  if (!model) return tableWaiting()
  const roadCells = new Set((model.winningRoad || []).map(([r, c]) => `${r},${c}`))
  const lastDest = new Set((model.lastMove?.to || []).map(([r, c]) => `${r},${c}`))
  const lastFrom = model.lastMove?.from ? `${model.lastMove.from[0]},${model.lastMove.from[1]}` : ''
  const pieceTone = (owner) => (model.seats?.[owner]?.tone === 1 ? 'tone1' : 'tone0')
  litRender(
    html`<div class="tableBoard takBoard">
      <div class="tableMeta">
        <span class="chip">${model.headline}</span>
        <span class="chip">${model.subline}</span>
        ${model.subline !== model.rule ? html`<span class="chip">${model.rule}</span>` : html``}
        ${model.seats.map((seat) => html`<span class="chip ${seat.winner ? 'winName' : ''}"><i class="swatch" style="background:${toneFor(model, seat.seat)}"></i>${seat.name} · ${seat.stonesLabel} · ${seat.capsLabel}</span>`)}
      </div>
      <div class="takGrid" style="grid-template-columns:repeat(${model.size},1fr)">
        ${model.board.flatMap((row, r) => row.map((stack, c) => {
          const key = `${r},${c}`
          const classes = ['takCell']
          if (roadCells.has(key)) classes.push('road')
          if (lastDest.has(key)) classes.push('last')
          if (lastFrom === key) classes.push('from')
          return html`<div class=${classes.join(' ')}>
            <span class="takCoord">${r},${c}</span>
            <div class="takStack">${stack.map((piece) => {
              const kind = piece[0]
              const owner = Number(piece[piece.length - 1]) || 0
              return html`<span class="takPiece ${pieceTone(owner)} ${kind === 'W' ? 'wall' : kind === 'C' ? 'cap' : 'flat'}" title=${piece}>${kind}</span>`
            })}</div>
          </div>`
        }))}
      </div>
    </div>`,
    historyTarget(),
  )
}

function renderCoup(shown) {
  const model = buildArenaScene(shown, t)
  if (!model) return tableWaiting()
  litRender(
    html`<div class="tableBoard coupBoard">
      <div class="tableMeta">
        <span class="chip">${model.headline}</span>
        <span class="chip">${model.subline}</span>
        <span class="chip">${t('watch.coup.deck', { n: model.deckCount })}</span>
      </div>
      <div class="coupTable">
        ${model.seats.map((seat) => html`<div class="coupSeat ${seat.winner ? 'win' : ''} ${seat.alive ? '' : 'out'} ${seat.active ? 'turn' : ''} ${seat.responder ? 'respond' : ''}">
          <div class="coupWho"><b>${seat.name}</b><span class="coupCoins">${seat.coinsLabel}</span></div>
          <div class="coupCards">${seat.cards.map((card) => html`<span class="coupCard ${card.revealed ? `revealed r-${card.role}` : 'hidden'}">${card.label}</span>`)}</div>
          <div class="coupMeta">${seat.hiddenLabel}</div>
        </div>`)}
      </div>
    </div>`,
    historyTarget(),
  )
}

function previewUrlFor(player) {
  const params = new URLSearchParams(location.search)
  const match = params.get('match') || el('matchId')?.textContent || ''
  const tok = params.get('token') || ''
  return `/matches/${encodeURIComponent(match)}/preview/${encodeURIComponent(player)}${tok ? `?token=${encodeURIComponent(tok)}` : ''}`
}

function renderWebCoding(shown) {
  const prompt = shown.prompt
  const submissions = Array.isArray(shown.submissions) ? shown.submissions : []
  if (!prompt && !submissions.length) return tableWaiting()
  const players = (shown.players && shown.players.length ? shown.players : (prompt?.order || []))
  const byPlayer = new Map(submissions.map((item) => [item.player, item]))
  const cards = players.map((player) => {
    const item = byPlayer.get(player)
    const scores = item?.scores || {}
    const active = shown.activePlayer === player
    const winner = shown.winner === player
    return html`<article class="wcPanel ${item ? 'submitted' : 'coding'} ${active ? 'active' : ''} ${winner ? 'win' : ''}">
      <header class="wcHead">
        <div><b>${player}</b><span class="wcTitle">${item?.title || t('wc.coding')}</span></div>
        ${item ? html`<span class="wcTotal">${item.total}<small>/40</small></span>` : html`<span class="wcSpinner" aria-hidden="true"></span>`}
      </header>
      ${item ? html`<div class="wcScores">
          ${[['design', t('wc.design')], ['interaction', t('wc.interaction')], ['accessibility', t('wc.accessibility')], ['brief', t('wc.briefFit')]].map(([key, label]) => html`<span class="wcScore"><em>${label}</em><i style="width:${Math.max(0, Math.min(10, Number(scores[key]) || 0)) * 10}%"></i><b>${scores[key] ?? '—'}</b></span>`)}
        </div>
        <div class="wcPreview"><iframe sandbox="allow-scripts" loading="lazy" title="${item.title || player}" src="${previewUrlFor(player)}"></iframe></div>
        <footer class="wcFoot"><span>${t('wc.grade', { grade: item.grade || '—' })}</span><span>${Math.round((item.bytes || 0) / 1024 * 10) / 10} KB</span></footer>`
      : html`<div class="wcPlaceholder"><span>${t('wc.coding')}</span><i></i></div>`}
    </article>`
  })
  litRender(
    html`<div class="webCodingBoard">
      <div class="wcPrompt">
        <span class="wcKicker">${t('wc.brief')}</span>
        <h2>${prompt?.title || 'Web Coding Arena'}</h2>
        <p>${prompt?.brief || ''}</p>
        <div class="wcReq">${(prompt?.requirements || []).map((req) => html`<span>${req}</span>`)}</div>
      </div>
      ${shown.winner ? html`<div class="wcWinner" role="status">${t('wc.winner', { player: shown.winner })}</div>` : null}
      <div class="wcGrid cols-${Math.max(2, players.length)}">${cards}</div>
    </div>`,
    historyTarget(),
  )
}

function renderBoard(shown) {
  const board = shown.gameState && shown.gameState.board
  if (!Array.isArray(board)) {
    // 外部对局可能没有二维棋盘，只有一段文字局面（如 FEN/文字棋谱）。
    // 不把这类导入场次判成"等待中"，否则导入了却看起来像没开始。
    const text = shown.gameState && (shown.gameState.text || shown.gameState.fen)
    if (text) {
      return litRender(
        html`<pre class="externalState" style="white-space:pre-wrap;line-height:1.5;font-size:13px;padding:12px;color:var(--text-2)">${text}</pre>`,
        historyTarget(),
      )
    }
    return litRender(html`<div class="empty">${t('watch.board.waiting')}</div>`, historyTarget())
  }
  const columns = Math.max(1, board[0].length)
  const rows = board.length
  const square = (row, col) => `${String.fromCharCode(97 + col)}${rows - row}`
  const last = shown.gameState && shown.gameState.lastMove
  const marked = new Set()
  if (last && columns === 8 && rows === 8) {
    for (const key of ['from', 'to']) {
      const value = String(last[key] || '')
      if (!/^[a-h][1-8]$/.test(value)) continue
      marked.add(`${8 - Number(value[1])}:${value.charCodeAt(0) - 97}`)
    }
  }
  const cellSize = columns === 8 && rows === 8 ? '39px' : `${Math.max(16, Math.min(44, Math.floor(Math.min(520 / columns, 330 / rows))))}px`
  // 棋盘用字母区分阵营（X/O、B/W、b/r）；只换字母不换颜色，观众要
  // 逐格读字才能分清谁是谁。给两侧各一套主题色，和左右选手卡的色调对齐。
  const pieceClass = (cell) => {
    const glyph = String(cell || '').trim()
    if (/^[XxBb]$/.test(glyph)) return 'piece-a'
    if (/^[OoWwRr]$/.test(glyph)) return 'piece-b'
    return ''
  }
  const grid = html`<div class="board">${board.map(
    (row, rowIndex) => html`<div class="brow">${row.map(
      (cell, colIndex) => html`<span class="cell ${pieceClass(cell)} ${marked.has(`${rowIndex}:${colIndex}`) ? 'last' : ''}"
        style="width:${cellSize};height:${cellSize}"
        title="${square(rowIndex, colIndex)}"
        aria-label="${square(rowIndex, colIndex)} ${cell || 'empty'}">${cell || '·'}</span>`,
    )}</div>`,
  )}</div>`
  if (columns !== 8 || rows !== 8) {
    return litRender(grid, historyTarget())
  }
  litRender(
    html`<div class="boardWrap">
      <div class="ranks">${[8,7,6,5,4,3,2,1].map((rank) => html`<span>${rank}</span>`)}</div>
      ${grid}
      <div class="files">${'abcdefgh'.split('').map((file) => html`<span>${file}</span>`)}</div>
      ${last ? html`<div class="lastMove">${t('watch.board.lastMove', {
        from: last.from || '—', to: last.to || '—',
      })}</div>` : null}
    </div>`,
    historyTarget(),
  )
}

function renderHistory(shown) {
  const recent = shown.history.slice(-6)
  litRender(
    recent.length
      ? html`${recent.map(
          (item) => html`<div class="hrow"><b class="a">${item.by}</b>
            <span>${item.value}</span><i class="${item.answer === 'yes' ? 'y' : 'n'}">${item.answer === 'yes' ? t('watch.answer.yes') : t('watch.answer.no')}</i></div>`,
        )}`
      : html`<div class="empty">${t('watch.history.waiting')}</div>`,
    historyTarget(),
  )
}

export function renderTimeline(events, mode, cursor, timeline = null) {
  const fill = el('tlFill')
  const total = Math.max(events.length, 1)
  // 没有比赛时显示 0 / 0，而不是用"至少 1"骗出一个可拖的时间轴。
  const position = events.length === 0 ? 0 : mode === 'live' ? total : cursor
  el('scrub').max = String(total)
  el('scrub').value = String(position)
  el('tlCount').textContent = `${position} / ${events.length}`
  el('replayBadge').style.display = mode === 'replay' ? 'inline-flex' : 'none'
  el('scrub').disabled = events.length === 0

  if (!timeline || materializePoints(timeline).length === 0) {
    fill.style.width = `${(position / total) * 100}%`
    return
  }
  // 进度条按真实时间画：一局二十问里提问与思考片段数量差一个数量级，
  // 按序号画会让拖动条前 90% 原地打转、最后 10% 跳完整局。
  const ratio = mode === 'live' ? 1 : ratioAt(timeline, position)
  fill.style.width = `${ratio * 100}%`

  const clock = el('tlClock')
  if (clock) {
    const elapsed = mode === 'live' ? timeline.durationMs : elapsedAt(timeline, ratio)
    clock.textContent = `${formatClock(elapsed)} / ${formatClock(timeline.durationMs)}`
  }
  renderMarks(timeline, events)
}

let markKey = ''
function renderMarks(timeline, events) {
  const box = el('tlMarks')
  if (!box) return
  const marks = marksOf(timeline, events)  // 事件流没变就不重建 DOM：SSE 每来一条都会 render，白重建会让焦点丢失。
  const key = `${events.length}:${marks.length}:${marks.length ? marks[marks.length - 1].seq : -1}`
  if (key === markKey) return
  markKey = key
  box.replaceChildren(
    ...marks.map((mark) => {
      const dot = document.createElement('button')
      dot.type = 'button'
      dot.className = 'mark'
      dot.style.left = `${mark.t * 100}%`
      dot.title = mark.type === 'match.ended' ? t('watch.mark.end') : t('watch.mark.cue')
      dot.setAttribute('aria-label', dot.title)
      // index 是 1-based 游标语义，和 player.seek 一致。
      dot.addEventListener('click', () => seekTo(mark.index))
      return dot
    }),
  )
}

// 由 main.js 注入：render.js 不持有播放状态，跳转必须回到 player。
let seekHandler = null
export function onSeek(handler) {
  seekHandler = handler
}
export function resetTimelineCache() {
  // 切台时必须清掉：上一场的 key 会和新场撞上，橙点就停在旧位置。
  markKey = ''
}
function seekTo(cursor) {
  if (typeof seekHandler === 'function') seekHandler(cursor)
}

export function renderStatus(shown) {
  el('viewStatus').textContent =
    shown.status === 'ended'
      ? t('watch.status.ended')
      : shown.status === 'live'
        ? t('watch.status.live')
        : t('watch.status.waiting')
  el('rejected').textContent = shown.rejected
  el('cues').textContent = shown.cues.length
  const last = shown.lastAction
  const rawActionValue = last && typeof last.value === 'string' ? last.value : ''
  const actionValue = rawActionValue.length > 64
    ? (rawActionValue.trim().startsWith('<') ? `web page · ${rawActionValue.length} chars` : `${rawActionValue.slice(0, 61)}…`)
    : rawActionValue
  el('lastAction').textContent = last
    ? `${last.player} ${last.kind === 'ask' ? t('watch.action.ask') : last.kind === 'guess' ? t('watch.action.guess') : last.kind} ${actionValue}`
    : '—'
}

export { currentCue }

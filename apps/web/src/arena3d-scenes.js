// 把同一份观战视图（view）翻译成 3D 赛场要摆的模型。
// 纯函数、不碰 DOM 与 Three.js，这样 Node 里就能直接测每个赛制该出什么。
// 棋盘类（alquerque/checkers/othello/…）仍走 arena3d.js 的既有网格渲染。

const GOPS_FACES = { 1: 'A', 11: 'J', 12: 'Q', 13: 'K' }

export function gopsFace(value) {
  const n = Number(value)
  if (!Number.isFinite(n)) return '—'
  return GOPS_FACES[n] ?? String(n)
}

function seatKeys(object) {
  if (!object || typeof object !== 'object') return []
  return Object.keys(object)
    .filter((key) => Number.isFinite(Number(key)))
    .sort((a, b) => Number(a) - Number(b))
}

function unionKeys(...objects) {
  const keys = new Set()
  for (const object of objects) for (const key of seatKeys(object)) keys.add(key)
  return [...keys].sort((a, b) => Number(a) - Number(b))
}

function seatName(view, seat) {
  const names = Array.isArray(view.seats) ? view.seats : []
  const name = names[Number(seat)]
  return name ? String(name) : `#${Number(seat) + 1}`
}

function won(view, name) {
  return view.status === 'ended' && Boolean(view.winner) && (view.winner === name || view.winner === String(Number(name)))
}

function buildCodenames(view, t) {
  const board = view.gameState && view.gameState.board
  if (!Array.isArray(board) || !board.length) return null
  const cols = Math.round(Math.sqrt(board.length))
  const cells = board.map((cell) => {
    const revealed = Boolean(cell && cell.revealed)
    return {
      word: String((cell && cell.word) ?? ''),
      revealed,
      color: revealed ? String((cell && cell.color) || 'neutral') : 'hidden',
    }
  })
  const teams = view.teamRemaining || {}
  const hint = view.hint
  return {
    kind: 'codenames',
    cols,
    rows: Math.ceil(cells.length / cols),
    cells,
    items: cells.length,
    headline: hint
      ? t('watch.codenames.clue', { word: hint.word, count: hint.count })
      : t('watch.codenames.noHint'),
    subline: t('watch.codenames.remaining', { red: teams.red ?? '—', blue: teams.blue ?? '—' }),
  }
}

function buildChopsticks(view, t) {
  const hands = view.gameState && view.gameState.hands
  const seats = seatKeys(hands)
  if (!seats.length) return null
  return {
    kind: 'chopsticks',
    items: seats.length * 2,
    seats: seats.map((seat) => {
      const pair = Array.isArray(hands[seat]) ? hands[seat] : []
      const name = seatName(view, seat)
      return {
        seat: Number(seat),
        name,
        winner: won(view, name),
        hands: [0, 1].map((index) => {
          const value = Number(pair[index] || 0)
          const dead = value <= 0
          return {
            value,
            dead,
            label: dead ? t('watch.chopsticks.dead') : t('watch.chopsticks.hand', { n: index + 1 }),
          }
        }),
      }
    }),
  }
}

function buildNim(view, t) {
  const piles = view.gameState && view.gameState.piles
  if (!Array.isArray(piles) || !piles.length) return null
  const counts = piles.map((n) => Math.max(0, Number(n) || 0))
  const total = counts.reduce((sum, n) => sum + n, 0)
  return {
    kind: 'nim',
    piles: counts,
    total,
    totalLabel: t('watch.nim.total', { n: total }),
    labels: counts.map((_, index) => t('watch.nim.pile', { n: index + 1 })),
    items: counts.length,
  }
}

function buildKuhn(view, t) {
  const gs = view.gameState || {}
  const chips = gs.player_chips
  const seats = seatKeys(chips)
  if (!seats.length) return null
  // 与 2D 相同：上游在终局判定后还会为下一轮发底注与牌，
  // 因此终局轮次减 1，牌面一律不展示（只画牌背）。
  const round = Math.max(1, Number(gs.current_round || 1) - (view.status === 'ended' ? 1 : 0))
  const dealt = seatKeys(gs.player_cards).length > 0
  return {
    kind: 'kuhn',
    round,
    roundLabel: t('watch.kuhn.round', { n: round }),
    pot: Math.max(0, Number(gs.pot) || 0),
    potLabel: t('watch.kuhn.pot', { n: gs.pot ?? '—' }),
    cardsDealt: dealt,
    items: seats.length,
    seats: seats.map((seat) => {
      const name = seatName(view, seat)
      return {
        seat: Number(seat),
        name,
        winner: won(view, name),
        chipsValue: Number(chips[seat] ?? 0),
        chipsLabel: t('watch.kuhn.chips', { n: chips[seat] ?? '—' }),
      }
    }),
  }
}

function buildGops(view, t) {
  const gs = view.gameState || {}
  const scores = gs.player_scores && typeof gs.player_scores === 'object' ? gs.player_scores : {}
  const hands = gs.player_hands && typeof gs.player_hands === 'object' ? gs.player_hands : null
  const bids = gs.pending_bids && typeof gs.pending_bids === 'object' ? gs.pending_bids : null
  const seats = unionKeys(scores, hands || {}, bids || {})
  if (!seats.length) return null
  const round = Math.min(13, Math.max(1, Number(gs.round || 1)))
  const prizeRaw = gs.current_prize
  const prizeCard = prizeRaw != null ? gopsFace(prizeRaw) : '—'
  const worth = prizeRaw != null ? Number(prizeRaw) + Number(gs.carry_pot || 0) : '—'
  return {
    kind: 'gops',
    round,
    roundLabel: t('watch.gops.round', { n: round }),
    prizeCard,
    prizeLabel: t('watch.gops.prize', { card: prizeCard, value: worth }),
    carry: Math.max(0, Number(gs.carry_pot) || 0),
    carryLabel: t('watch.gops.carry', { n: gs.carry_pot ?? 0 }),
    items: seats.length,
    seats: seats.map((seat) => {
      const name = seatName(view, seat)
      const hasHand = Boolean(hands) && Object.hasOwn(hands, seat)
      const hand = hasHand && Array.isArray(hands[seat]) ? hands[seat] : []
      const hasBid = Boolean(bids) && Object.hasOwn(bids, seat)
      return {
        seat: Number(seat),
        name,
        winner: won(view, name),
        scoreLabel: t('watch.gops.score', { n: scores[seat] ?? '—' }),
        handLabel: hasHand
          ? t('watch.gops.handCount', { n: hand.length })
          : t('watch.gops.hidden'),
        handHidden: !hasHand,
        bid: hasBid ? gopsFace(bids[seat]) : null,
        bidLabel: hasBid ? t('watch.gops.bid', { card: gopsFace(bids[seat]) }) : '',
      }
    }),
  }
}

function buildQuiz(view, t) {
  if (view.seq < 0) return null
  const history = Array.isArray(view.history) ? view.history : []
  const recent = history.slice(-6).map((item) => {
    const yes = item && item.answer === 'yes'
    return {
      by: String((item && item.by) ?? ''),
      value: String((item && item.value) ?? ''),
      answer: yes ? 'yes' : 'no',
      answerLabel: yes ? t('watch.answer.yes') : t('watch.answer.no'),
    }
  })
  const turn = Number(view.turnIndex ?? 0)
  const max = Number(view.maxQuestions ?? 20)
  const footer = view.status === 'ended' && view.winner
    ? `${view.winner}${view.endReason ? ` · ${view.endReason}` : ''}`
    : ''
  return {
    kind: 'quiz',
    recent,
    items: recent.length,
    headline: t('watch.history.title'),
    waiting: t('watch.history.waiting'),
    subline: t('watch.candidatesLeft', { n: view.remaining ?? '—' }),
    turnLabel: t('watch.turn', { n: turn, max }),
    footer,
  }
}

/** @returns 专用 3D 场景模型；网格棋盘或未知状态返回 null，由调用方走原路径。 */
export function buildArenaScene(view, t) {
  if (!view || typeof view !== 'object') return null
  switch (view.gameKind) {
    case 'codenames':
      return buildCodenames(view, t)
    case 'chopsticks':
      return buildChopsticks(view, t)
    case 'nim':
      return buildNim(view, t)
    case 'kuhn-poker':
      return buildKuhn(view, t)
    case 'game-of-pure-strategy':
      return buildGops(view, t)
    case 'twenty-questions':
      return buildQuiz(view, t)
    default:
      return null
  }
}
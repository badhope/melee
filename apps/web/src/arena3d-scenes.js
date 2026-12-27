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

function buildPoker(view, t) {
  const gs = view.gameState || {}
  const chips = gs.player_chips && typeof gs.player_chips === 'object' ? gs.player_chips : null
  if (!chips) return null
  const seats = unionKeys(chips, gs.player_bets || {})
  if (!seats.length) return null
  const folded = new Set((gs.folded_players || []).map(Number))
  const allIn = new Set((gs.all_in_players || []).map(Number))
  const round = Math.max(1, Number(gs.round) || 1)
  const betting = Math.min(3, Math.max(0, Number(gs.betting_round) || 0))
  const stageKey = ['preflop', 'flop', 'turn', 'river'][betting] || 'preflop'
  const communityRaw = Array.isArray(gs.visible_community_cards) ? gs.visible_community_cards : []
  const community = Array.from({ length: 5 }, (_, index) => {
    const card = communityRaw[index]
    if (!card || typeof card !== 'object') return null
    const rank = String(card.rank ?? '')
    const suit = String(card.suit ?? '')
    return { rank, suit, label: `${rank}${suit}` }
  })
  const pot = Math.max(0, Math.round(Number(gs.pot) || 0))
  return {
    kind: 'poker',
    round,
    roundLabel: t('watch.poker.round', { n: round }),
    stageKey,
    stageLabel: t(`watch.poker.stage.${stageKey}`),
    pot,
    potLabel: t('watch.poker.pot', { n: pot }),
    currentBetLabel: t('watch.poker.currentBet', { n: Math.round(Number(gs.current_bet) || 0) }),
    community,
    communityLabel: t('watch.poker.community'),
    items: seats.length,
    seats: seats.map((seat) => {
      const name = seatName(view, seat)
      const chipsValue = Math.round(Number(chips[seat] ?? 0))
      const betValue = Math.round(Number((gs.player_bets || {})[seat] ?? 0))
      const isFolded = folded.has(Number(seat))
      const isAllIn = allIn.has(Number(seat))
      return {
        seat: Number(seat),
        name,
        winner: won(view, name),
        chipsValue,
        chipsLabel: t('watch.poker.stack', { n: chipsValue }),
        betValue,
        betLabel: betValue > 0 ? t('watch.poker.bet', { n: betValue }) : '',
        folded: isFolded,
        allIn: isAllIn,
        statusLabel: isFolded ? t('watch.poker.folded') : isAllIn ? t('watch.poker.allIn') : '',
        isButton: Number(gs.button) === Number(seat),
      }
    }),
  }
}

function buildLiars(view, t) {
  const gs = view.gameState || {}
  const remaining = gs.remaining_dice && typeof gs.remaining_dice === 'object' ? gs.remaining_dice : null
  if (!remaining) return null
  const seats = seatKeys(remaining)
  if (!seats.length) return null
  const total = seats.reduce((sum, seat) => sum + Math.max(0, Number(remaining[seat]) || 0), 0)
  const bid = gs.current_bid && typeof gs.current_bid === 'object' ? gs.current_bid : {}
  const quantity = Number(bid.quantity) || 0
  const face = Number(bid.face_value) || 0
  const hasBid = quantity > 0 && face > 0
  const bidLabel = hasBid ? t('watch.liars.bid', { q: quantity, f: face }) : t('watch.liars.noBid')
  return {
    kind: 'liars',
    bidLabel,
    hasBid,
    total,
    totalLabel: t('watch.liars.total', { n: total }),
    items: seats.length,
    seats: seats.map((seat) => {
      const name = seatName(view, seat)
      const diceLeft = Math.max(0, Number(remaining[seat]) || 0)
      return {
        seat: Number(seat),
        name,
        winner: won(view, name),
        diceLeft,
        eliminated: diceLeft <= 0,
        diceLabel: t('watch.liars.dice', { n: diceLeft }),
      }
    }),
  }
}

function buildMafia(view, t) {
  const gs = view.gameState || {}
  const names = Array.isArray(view.seats) && view.seats.length
    ? view.seats
    : Array.isArray(view.players) ? view.players : []
  if (!names.length) return null
  const aliveRaw = Array.isArray(gs.alive_players) ? gs.alive_players : []
  const aliveSet = new Set(aliveRaw.map(Number))
  const aliveCount = aliveSet.size || names.length
  const rolesRaw = gs.player_roles && typeof gs.player_roles === 'object' ? gs.player_roles : {}
  const phaseRaw = String(gs.phase || view.phase || '').toUpperCase()
  const phaseKey = {
    NIGHT_MAFIA: 'nightMafia',
    NIGHT_DOCTOR: 'nightDoctor',
    NIGHT_DETECTIVE: 'nightDetective',
    DAY_DISCUSSION: 'dayDiscussion',
    DAY_VOTING: 'dayVoting',
  }[phaseRaw] || 'unknown'
  const winnerTeam = view.status === 'ended' && (view.winner === 'mafia' || view.winner === 'village')
    ? view.winner
    : ''
  const day = Math.max(1, Number(gs.day_number) || 1)
  const phaseLabel = t(`watch.mafia.phase.${phaseKey}`)
  const aliveLabel = t('watch.mafia.alive', { n: aliveCount })
  return {
    kind: 'mafia',
    phase: phaseRaw,
    phaseKey,
    phaseLabel,
    headline: phaseLabel,
    day,
    dayLabel: t('watch.mafia.day', { n: day }),
    aliveCount,
    aliveLabel,
    subline: aliveLabel,
    winnerTeam,
    endLabel: winnerTeam ? t('watch.mafia.winner', { team: t(`team.${winnerTeam}`) }) : '',
    items: names.length,
    seats: names.map((_, seat) => {
      const name = String(names[seat] ?? seatName(view, seat))
      const role = String(rolesRaw[seat] ?? rolesRaw[String(seat)] ?? '')
      const team = role === 'Mafia' ? 'mafia' : role ? 'village' : ''
      const alive = aliveSet.size ? aliveSet.has(seat) : true
      const roleKey = role ? role.toLowerCase() : 'unknown'
      return {
        seat,
        name,
        alive,
        eliminated: !alive,
        role,
        roleLabel: role ? t(`watch.mafia.role.${roleKey}`) : t('watch.mafia.unknown'),
        team,
        winner: winnerTeam ? team === winnerTeam : won(view, name),
      }
    }),
  }
}

function buildBlotto(view, t) {
  const gs = view.gameState || {}
  const scores = gs.scores && typeof gs.scores === 'object' ? gs.scores : null
  if (!scores) return null
  const seats = seatKeys(scores)
  if (!seats.length) return null
  // 上游在结算完一轮后先把 current_round 加 1 再检查提前获胜；
  // 终局时 current_round 是"下一轮"，展示时减回去并封顶 9。
  const rawRound = Number(gs.current_round) || 1
  const round = Math.min(9, Math.max(1, rawRound - (view.status === 'ended' ? 1 : 0)))
  const roundLabel = t('watch.blotto.round', { n: round, max: 9 })
  return {
    kind: 'blotto',
    round,
    roundLabel,
    headline: roundLabel,
    subline: t('watch.blotto.sub'),
    fields: ['A', 'B', 'C'].map((name) => ({ name })),
    items: seats.length,
    seats: seats.map((seat) => {
      const name = seatName(view, seat)
      const score = Math.max(0, Number(scores[seat]) || 0)
      return {
        seat: Number(seat),
        name,
        winner: won(view, name),
        score,
        scoreLabel: t('watch.blotto.score', { n: score }),
      }
    }),
  }
}

function buildBattleship(view, t) {
  const gs = view.gameState || {}
  const size = Math.max(2, Number(gs.size) || 10)
  const waters = Array.isArray(gs.waters) ? gs.waters : []
  if (waters.length < 2) return null
  const boards = Array.isArray(gs.boards) && gs.boards.length >= 2 ? gs.boards : null
  const afloat = Array.isArray(gs.afloat) ? gs.afloat : []
  const nameOf = (seat) => {
    const names = Array.isArray(view.seats) && view.seats.length
      ? view.seats
      : Array.isArray(view.players) ? view.players : []
    return names[seat] ? String(names[seat]) : seatName(view, seat)
  }
  const kindAt = (seat, r, c) => {
    const row = waters[seat] && waters[seat][r]
    const mark = Array.isArray(row) ? row[c] : '~'
    if (mark === 'X') return 'hit'
    if (mark === 'O') return 'miss'
    if (boards) {
      const boardRow = boards[seat] && boards[seat][r]
      const cell = Array.isArray(boardRow) ? boardRow[c] : '~'
      if (typeof cell === 'string' && cell && !['~', 'X', 'O'].includes(cell)) return 'ship'
    }
    return 'unknown'
  }
  return {
    kind: 'battleship',
    size,
    revealed: Boolean(boards),
    headline: t('watch.battleship.sub'),
    subline: boards ? t('watch.battleship.revealed') : t('watch.battleship.hidden'),
    items: size * size * 2,
    grids: [0, 1].map((seat) => {
      const name = nameOf(seat)
      const cells = Array.from({ length: size }, (_, r) => (
        Array.from({ length: size }, (_, c) => kindAt(seat, r, c))
      ))
      const count = Math.max(0, Number(afloat[seat]) || 0)
      return {
        seat,
        name,
        winner: won(view, name),
        afloat: count,
        afloatLabel: t('watch.battleship.afloat', { n: count }),
        cells,
      }
    }),
  }
}

function buildSantorini(view, t) {
  const gs = view.gameState || {}
  const raw = Array.isArray(gs.cells) ? gs.cells : []
  if (raw.length !== 25) return null
  const cells = raw.map((cell) => ({
    row: Number(cell.row) || 0,
    col: Number(cell.col) || 0,
    height: Math.max(0, Math.min(4, Number(cell.height) || 0)),
    worker: cell.worker == null ? null : Number(cell.worker),
    workerNum: cell.workerNum == null ? null : Number(cell.workerNum),
  }))
  const names = Array.isArray(view.seats) && view.seats.length
    ? view.seats
    : Array.isArray(view.players) ? view.players : []
  const countWorkers = (seat) => cells.filter((cell) => cell.worker === seat).length
  return {
    kind: 'santorini',
    headline: t('watch.santorini.sub'),
    subline: t('watch.santorini.rule'),
    items: 25,
    cells,
    seats: [0, 1].map((seat) => {
      const name = names[seat] ? String(names[seat]) : seatName(view, seat)
      return {
        seat,
        name,
        winner: won(view, name),
        workers: countWorkers(seat),
        workersLabel: t('watch.santorini.workers', { n: countWorkers(seat) }),
      }
    }),
  }
}

function buildQuantum(view, t) {
  const gs = view.gameState || {}
  const raw = Array.isArray(gs.cells) ? gs.cells : []
  if (raw.length !== 9) return null
  const cells = raw.map((cell) => ({
    classic: String(cell.classic || '').toUpperCase() === 'X' || String(cell.classic || '').toUpperCase() === 'O'
      ? String(cell.classic).toUpperCase()
      : '',
    marks: Array.isArray(cell.marks) ? cell.marks.map((mark) => String(mark)) : [],
  }))
  const moveCount = Math.max(0, Number(gs.moveCount) || 0)
  return {
    kind: 'quantum',
    cells,
    moveCount,
    headline: t('watch.quantum.moves', { n: moveCount }),
    subline: t('watch.quantum.sub'),
    items: 9,
    seats: [0, 1].map((seat) => {
      const name = seatName(view, seat)
      const symbol = seat === 0 ? 'O' : 'X'
      return {
        seat,
        symbol,
        name,
        winner: won(view, name),
        legend: t('watch.quantum.player', { symbol, name }),
      }
    }),
  }
}

function buildPrisoners(view, t) {
  const gs = view.gameState || {}
  const scores = gs.scores && typeof gs.scores === 'object' ? gs.scores : null
  if (!scores) return null
  const seats = seatKeys(scores)
  if (seats.length < 2) return null
  const numRounds = Math.max(1, Number(gs.num_rounds) || 10)
  const round = Math.min(numRounds, Math.max(1, Number(gs.round) || 1))
  const phaseKey = String(gs.phase || view.phase || '').toLowerCase() === 'conversation' ? 'talk' : 'decide'
  const lastRaw = gs.lastRound && typeof gs.lastRound === 'object' ? gs.lastRound : null
  const lastDecisions = lastRaw && lastRaw.decisions && typeof lastRaw.decisions === 'object'
    ? lastRaw.decisions
    : {}
  const lastDelta = lastRaw && Array.isArray(lastRaw.delta) ? lastRaw.delta : []
  const choiceOf = (seat) => {
    const rawChoice = lastDecisions[seat] ?? lastDecisions[String(seat)] ?? ''
    const choice = String(rawChoice || '').toLowerCase()
    return choice === 'cooperate' || choice === 'defect' ? choice : ''
  }
  const phaseLabel = t(`watch.prisoners.phase.${phaseKey}`)
  const ended = view.status === 'ended'
  const subline = ended ? t('watch.prisoners.final') : phaseLabel
  return {
    kind: 'prisoners',
    round,
    roundLabel: t('watch.prisoners.round', { n: round, max: numRounds }),
    headline: t('watch.prisoners.round', { n: round, max: numRounds }),
    subline,
    phaseKey: ended ? 'final' : phaseKey,
    phaseLabel: subline,
    items: seats.length,
    payoffs: [
      { key: 'cc', label: t('watch.prisoners.bothCooperate'), value: '3 · 3' },
      { key: 'dd', label: t('watch.prisoners.bothDefect'), value: '1 · 1' },
      { key: 'dc', label: t('watch.prisoners.temptation'), value: '5 · 0' },
    ],
    seats: seats.map((seat) => {
      const name = seatName(view, seat)
      const choice = choiceOf(seat)
      const rawDelta = Number(lastDelta[seat] ?? 0)
      return {
        seat: Number(seat),
        name,
        winner: won(view, name),
        score: Math.max(0, Number(scores[seat]) || 0),
        scoreLabel: t('watch.prisoners.score', { n: scores[seat] ?? 0 }),
        delta: Number.isFinite(rawDelta) ? rawDelta : 0,
        deltaLabel: Number.isFinite(rawDelta) && rawDelta > 0 ? `+${rawDelta}` : '',
        choice,
        pending: !choice,
        choiceLabel: choice ? t(`watch.prisoners.choice.${choice}`) : t('watch.prisoners.pending'),
        choiceCaption: lastRaw && lastRaw.round
          ? t('watch.prisoners.lastRound', { n: lastRaw.round })
          : t('watch.prisoners.noRound'),
      }
    }),
  }
}

function buildDots(view, t) {
  const gs = view.gameState || {}
  const size = Number(gs.size)
  if (!Number.isInteger(size) || size < 2) return null
  const h = Array.isArray(gs.h) ? gs.h : []
  const v = Array.isArray(gs.v) ? gs.v : []
  if (h.length !== size + 1 || v.length !== size) return null
  if (!h.every((row) => Array.isArray(row) && row.length === size)) return null
  if (!v.every((row) => Array.isArray(row) && row.length === size + 1)) return null
  const boxes = Array.isArray(gs.boxes) && gs.boxes.length === size
    ? gs.boxes
    : Array.from({ length: size }, () => Array(size).fill(null))
  const scores = Array.isArray(gs.scores) ? gs.scores : [0, 0]
  let movesLeft = 0
  for (const row of h) for (const cell of row) if (cell == null) movesLeft += 1
  for (const row of v) for (const cell of row) if (cell == null) movesLeft += 1
  const totalEdges = 2 * size * (size + 1)
  return {
    kind: 'dots',
    size,
    h: h.map((row) => row.map((cell) => (cell == null ? null : Number(cell)))),
    v: v.map((row) => row.map((cell) => (cell == null ? null : Number(cell)))),
    boxes: boxes.map((row) => row.map((cell) => (cell == null ? null : Number(cell)))),
    scores: [Number(scores[0]) || 0, Number(scores[1]) || 0],
    movesLeft: Number.isFinite(Number(gs.movesLeft)) ? Number(gs.movesLeft) : movesLeft,
    totalEdges,
    lastEdge: gs.lastEdge ? {
      dir: String(gs.lastEdge.dir || '').toUpperCase(),
      r: Number(gs.lastEdge.r) || 0,
      c: Number(gs.lastEdge.c) || 0,
      seat: Number(gs.lastEdge.seat) || 0,
    } : null,
    headline: t('watch.dots.sub'),
    subline: view.status === 'ended'
      ? t('watch.dots.finished', { a: scores[0] ?? 0, b: scores[1] ?? 0 })
      : t('watch.dots.left', { n: movesLeft }),
    items: size * size + totalEdges,
    seats: [0, 1].map((seat) => {
      const name = seatName(view, seat)
      const score = Number(scores[seat]) || 0
      const playerIndex = Array.isArray(view.players) ? view.players.indexOf(name) : -1
      return {
        seat,
        name,
        tone: (playerIndex >= 0 ? playerIndex : seat) % 2,
        score,
        winner: won(view, name),
        scoreLabel: t('watch.dots.boxes', { n: score }),
      }
    }),
  }
}

function buildMorris(view, t) {
  const gs = view.gameState || {}
  const rawPoints = Array.isArray(gs.points) ? gs.points : []
  if (rawPoints.length !== 24) return null
  const board = gs.board && typeof gs.board === 'object' ? gs.board : {}
  const points = rawPoints.map((point) => ({
    id: String(point.id),
    row: Number(point.row) || 0,
    col: Number(point.col) || 0,
  }))
  const edges = Array.isArray(gs.edges)
    ? gs.edges.filter((edge) => Array.isArray(edge) && edge.length === 2).map((edge) => [String(edge[0]), String(edge[1])])
    : []
  const marks = {}
  for (const point of points) {
    const value = board[point.id]
    marks[point.id] = value == null ? null : Number(value)
  }
  const stock = Array.isArray(gs.stock) ? gs.stock.map((n) => Number(n) || 0) : [0, 0]
  const onBoard = Array.isArray(gs.onBoard) ? gs.onBoard.map((n) => Number(n) || 0) : [0, 0]
  const flying = Array.isArray(gs.flying) ? gs.flying.map(Boolean) : [false, false]
  const phase = String(gs.phase || 'placing')
  const pendingCapture = Boolean(gs.pendingCapture)
  const lastMove = gs.lastMove && typeof gs.lastMove === 'object'
    ? {
      seat: Number(gs.lastMove.seat) || 0,
      action: String(gs.lastMove.action || ''),
      point: String(gs.lastMove.point || gs.lastMove.to || ''),
      from: gs.lastMove.from == null ? null : String(gs.lastMove.from),
      captured: gs.lastMove.captured == null ? null : String(gs.lastMove.captured),
    }
    : null
  const names = Array.isArray(view.seats) && view.seats.length ? view.seats : (Array.isArray(view.players) ? view.players : [])
  const subline = view.status === 'ended'
    ? t('watch.morris.finished')
    : pendingCapture
      ? t('watch.morris.capture')
      : t(`watch.morris.phase.${phase}`)
  return {
    kind: 'morris',
    points,
    edges,
    marks,
    phase,
    pendingCapture,
    flying,
    stock,
    onBoard,
    lastMove,
    headline: t('watch.morris.sub'),
    subline,
    items: 24,
    seats: [0, 1].map((seat) => {
      const name = names[seat] ? String(names[seat]) : seatName(view, seat)
      const playerIndex = Array.isArray(view.players) ? view.players.indexOf(name) : -1
      return {
        seat,
        name,
        tone: (playerIndex >= 0 ? playerIndex : seat) % 2,
        winner: won(view, name),
        stock: stock[seat] ?? 0,
        onBoard: onBoard[seat] ?? 0,
        flying: Boolean(flying[seat]),
        stockLabel: t('watch.morris.stock', { n: stock[seat] ?? 0 }),
        onboardLabel: t('watch.morris.onboard', { n: onBoard[seat] ?? 0 }),
      }
    }),
  }
}

function buildTak(view, t) {
  const gs = view.gameState || {}
  const size = Number(gs.size) || 4
  const rawBoard = Array.isArray(gs.board) ? gs.board : []
  if (rawBoard.length !== size || !rawBoard.every((row) => Array.isArray(row) && row.length === size)) return null
  const board = rawBoard.map((row) => row.map((cell) => (Array.isArray(cell) ? cell.map((piece) => String(piece)) : [])))
  const reservesRaw = Array.isArray(gs.reserves) ? gs.reserves : []
  const reserves = [0, 1].map((seat) => {
    const item = reservesRaw[seat] && typeof reservesRaw[seat] === 'object' ? reservesRaw[seat] : {}
    return { stones: Number(item.stones) || 0, capstones: Number(item.capstones) || 0 }
  })
  const lastMove = gs.lastMove && typeof gs.lastMove === 'object'
    ? {
      seat: Number(gs.lastMove.seat) || 0,
      kind: String(gs.lastMove.kind || 'place'),
      piece: String(gs.lastMove.piece || 'F'),
      from: Array.isArray(gs.lastMove.from) ? gs.lastMove.from.map(Number) : null,
      to: Array.isArray(gs.lastMove.to) ? gs.lastMove.to.map((cell) => (Array.isArray(cell) ? cell.map(Number) : null)).filter(Boolean) : [],
    }
    : null
  const winningRoad = Array.isArray(gs.winningRoad)
    ? gs.winningRoad.filter((cell) => Array.isArray(cell) && cell.length === 2).map((cell) => [Number(cell[0]), Number(cell[1])])
    : []
  const names = Array.isArray(view.seats) && view.seats.length ? view.seats : (Array.isArray(view.players) ? view.players : [])
  return {
    kind: 'tak',
    size,
    board,
    reserves,
    lastMove,
    winningRoad,
    moveCount: Math.max(0, Number(gs.moveCount) || 0),
    headline: t('watch.tak.sub'),
    rule: t('watch.tak.rule'),
    subline: view.status === 'ended' && winningRoad.length
      ? t('watch.tak.road')
      : t('watch.tak.rule'),
    items: size * size,
    seats: [0, 1].map((seat) => {
      const name = names[seat] ? String(names[seat]) : seatName(view, seat)
      const playerIndex = Array.isArray(view.players) ? view.players.indexOf(name) : -1
      return {
        seat,
        name,
        tone: (playerIndex >= 0 ? playerIndex : seat) % 2,
        winner: won(view, name),
        stones: reserves[seat]?.stones ?? 0,
        capstones: reserves[seat]?.capstones ?? 0,
        stonesLabel: t('watch.tak.stones', { n: reserves[seat]?.stones ?? 0 }),
        capsLabel: t('watch.tak.caps', { n: reserves[seat]?.capstones ?? 0 }),
      }
    }),
  }
}

function buildCoup(view, t) {
  const gs = view.gameState || {}
  const count = Math.max(3, Number(gs.playerCount) || (Array.isArray(gs.coins) ? gs.coins.length : 0))
  if (!Array.isArray(gs.coins) || gs.coins.length < 2) return null
  const names = Array.isArray(view.seats) && view.seats.length
    ? view.seats
    : (Array.isArray(view.players) ? view.players : [])
  const nameOf = (seat) => (seat == null ? '—' : String(names[seat] ?? seatName(view, seat)))
  const roleLabel = (role) => t(`watch.coup.role.${role || 'hidden'}`)
  const actionText = (action) => {
    if (!action || !action.kind) return ''
    const key = `watch.coup.action.${action.kind}`
    if (['coup', 'assassinate', 'steal'].includes(action.kind)) {
      return t(key, { target: nameOf(action.target) })
    }
    return t(key)
  }
  const phase = String(gs.phase || 'action')
  const pending = gs.pending || null
  const lastAction = gs.lastAction || null
  const aliveRaw = Array.isArray(gs.alive) ? gs.alive : []
  const handsRaw = Array.isArray(gs.hands) ? gs.hands : []
  const seats = Array.from({ length: count }, (_, seat) => {
    const rawHand = Array.isArray(handsRaw[seat]) ? handsRaw[seat] : []
    const cards = [0, 1].map((index) => {
      const card = rawHand[index] || {}
      const role = card.role ? String(card.role) : ''
      // 公开状态只在牌已翻开或终局摊牌时给出 role；此时即使 revealed=false 也要展示真实身份。
      const revealed = Boolean(card.revealed) || Boolean(role)
      return {
        revealed,
        role: revealed ? role : '',
        label: revealed ? roleLabel(role) : t('watch.coup.role.hidden'),
      }
    })
    const name = nameOf(seat)
    const alive = aliveRaw[seat] !== false
    const coins = Number(gs.coins[seat]) || 0
    const hiddenCount = cards.filter((card) => !card.revealed).length
    return {
      seat,
      name,
      coins,
      coinsLabel: t('watch.coup.coins', { n: coins }),
      alive,
      winner: won(view, name),
      cards,
      hiddenCount,
      hiddenLabel: alive ? t('watch.coup.hand', { n: hiddenCount }) : t('watch.coup.eliminated'),
      active: phase !== 'over' && Number(gs.turnSeat) === seat,
      responder: Boolean(pending && Number(pending.responderSeat) === seat),
    }
  })

  let headline = t('watch.coup.sub')
  let subline = t('watch.coup.sub')
  if (phase === 'over' || view.status === 'ended') {
    headline = t('watch.coup.phase.over')
    subline = view.winner ? `${view.winner}` : String(view.endReason || '')
  } else if (pending && pending.kind === 'challenge') {
    const claim = t('watch.coup.claim', { seat: nameOf(pending.claimSeat), role: roleLabel(pending.claimRole) })
    headline = pending.responderSeat == null
      ? claim
      : t('watch.coup.challenge', { responder: nameOf(pending.responderSeat), claim: roleLabel(pending.claimRole) })
    subline = claim
  } else if (pending && pending.kind === 'block') {
    const act = actionText({ kind: pending.actionKind, target: pending.targetSeat })
    headline = pending.responderSeat == null
      ? act
      : t('watch.coup.phase.block', { responder: nameOf(pending.responderSeat), action: act })
    subline = `${nameOf(pending.actorSeat)} · ${act}`
  } else if (pending && pending.kind === 'lose') {
    headline = t('watch.coup.phase.lose', { name: nameOf(pending.loserSeat) })
    subline = lastAction ? `${nameOf(lastAction.seat)} · ${actionText(lastAction)}` : t('watch.coup.sub')
  } else if (pending && pending.kind === 'exchange') {
    headline = t('watch.coup.phase.exchange', { name: nameOf(pending.actorSeat) })
    subline = t('watch.coup.action.exchange')
  } else {
    headline = t('watch.coup.phase.action', { name: nameOf(gs.turnSeat) })
    subline = lastAction ? `${nameOf(lastAction.seat)} · ${actionText(lastAction)}` : t('watch.coup.sub')
  }
  return {
    kind: 'coup',
    phase,
    pending,
    headline,
    subline,
    deckCount: Math.max(0, Number(gs.deckCount) || 0),
    items: count * 2,
    seats,
  }
}

function buildWebCoding(view, t) {
  const prompt = view.prompt
  const submissions = Array.isArray(view.submissions) ? view.submissions : []
  const players = (view.players && view.players.length ? view.players : (prompt?.order || []))
  if (!prompt && !submissions.length && !players.length) return null
  const byPlayer = new Map(submissions.map((item) => [item.player, item]))
  const seats = players.map((name, index) => {
    const item = byPlayer.get(name)
    return {
      name,
      index,
      active: view.activePlayer === name || (view.status !== 'ended' && !item && players.findIndex((p) => !byPlayer.has(p)) === index),
      submitted: Boolean(item),
      winner: view.winner === name,
      title: item?.title || '',
      total: item?.total ?? 0,
      grade: item?.grade || '',
      bytes: item?.bytes || 0,
      scores: item?.scores || {},
    }
  })
  const done = seats.filter((seat) => seat.submitted).length
  return {
    kind: 'webcoding',
    promptTitle: prompt?.title || 'Web Coding Arena',
    promptBrief: prompt?.brief || '',
    requirements: prompt?.requirements || [],
    headline: view.winner ? t('wc.winner', { player: view.winner }) : (prompt?.title || 'Web Coding Arena'),
    subline: `${done}/${seats.length} · ${t('wc.brief')}`,
    submitted: done,
    total: seats.length,
    items: seats.length,
    seats,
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
    case 'texas-holdem':
      return buildPoker(view, t)
    case 'liars-dice':
      return buildLiars(view, t)
    case 'secret-mafia':
      return buildMafia(view, t)
    case 'colonel-blotto':
      return buildBlotto(view, t)
    case 'battleship':
      return buildBattleship(view, t)
    case 'santorini':
      return buildSantorini(view, t)
    case 'quantum-tictactoe':
      return buildQuantum(view, t)
    case 'iterated-prisoners-dilemma':
      return buildPrisoners(view, t)
    case 'dots-and-boxes':
      return buildDots(view, t)
    case 'nine-mens-morris':
      return buildMorris(view, t)
    case 'tak':
      return buildTak(view, t)
    case 'coup':
      return buildCoup(view, t)
    case 'web-coding':
      return buildWebCoding(view, t)
    default:
      return null
  }
}
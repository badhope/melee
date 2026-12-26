import test from 'node:test'
import assert from 'node:assert/strict'
import { buildArenaScene, gopsFace } from '../src/arena3d-scenes.js'

// 测试只关心变量是否传对，不加载真实 i18n 词条。
const t = (key, vars = {}) => key + Object.entries(vars).map(([name, value]) => ` ${name}:${value}`).join('')

test('codenames builds a 2-D card grid from gameState.board with hidden colours masked', () => {
  const board = [
    { word: '太阳', revealed: true, color: 'red' },
    { word: '月亮', revealed: false, color: null },
    { word: '冰川', revealed: true, color: 'blue' },
    { word: '石碑', revealed: true, color: 'neutral' },
  ]
  const model = buildArenaScene({
    gameKind: 'codenames',
    status: 'ended',
    seq: 10,
    gameState: { board },
    teamRemaining: { red: 0, blue: 3 },
    hint: { word: '太阳相关', count: 1 },
  }, t)
  assert.equal(model.kind, 'codenames')
  assert.equal(model.cols, 2)
  assert.equal(model.rows, 2)
  assert.equal(model.items, 4)
  assert.deepEqual(model.cells[0], { word: '太阳', revealed: true, color: 'red' })
  assert.deepEqual(model.cells[1], { word: '月亮', revealed: false, color: 'hidden' })
  assert.deepEqual(model.cells[2], { word: '冰川', revealed: true, color: 'blue' })
  assert.match(model.headline, /^watch\.codenames\.clue .*word:太阳相关.*count:1/)
  assert.match(model.subline, /red:0/)
  assert.match(model.subline, /blue:3/)
})

test('chopsticks exposes both hands per seat, marks dead hands and the winner by name', () => {
  const model = buildArenaScene({
    gameKind: 'chopsticks',
    status: 'ended',
    gameState: { hands: { 0: [0, 2], 1: [0, 0] } },
    seats: ['眼疾', '手快'],
    winner: '眼疾',
  }, t)
  assert.equal(model.kind, 'chopsticks')
  assert.equal(model.items, 4)
  assert.equal(model.seats[0].name, '眼疾')
  assert.equal(model.seats[0].winner, true)
  assert.deepEqual(model.seats[0].hands.map((hand) => [hand.value, hand.dead]), [[0, true], [2, false]])
  assert.equal(model.seats[0].hands[0].label, 'watch.chopsticks.dead')
  assert.match(model.seats[0].hands[1].label, /^watch\.chopsticks\.hand n:2/)
  assert.equal(model.seats[1].name, '手快')
  assert.equal(model.seats[1].winner, false)
  assert.deepEqual(model.seats[1].hands.map((hand) => hand.dead), [true, true])
})

test('nim keeps every pile count, labels piles from 1 and sums the total', () => {
  const model = buildArenaScene({ gameKind: 'nim', gameState: { piles: [0, 0, 0] } }, t)
  assert.equal(model.kind, 'nim')
  assert.deepEqual(model.piles, [0, 0, 0])
  assert.equal(model.total, 0)
  assert.equal(model.items, 3)
  assert.match(model.labels[0], /n:1/)
  assert.match(model.labels[2], /n:3/)

  const live = buildArenaScene({ gameKind: 'nim', gameState: { piles: [3, 4, 5] } }, t)
  assert.equal(live.total, 12)
})

test('kuhn poker corrects the terminal redeal round and never exposes hole-card faces', () => {
  const model = buildArenaScene({
    gameKind: 'kuhn-poker',
    status: 'ended',
    seats: ['新手', '老千'],
    winner: '新手',
    gameState: {
      current_round: 4,
      pot: 2,
      player_chips: { 0: 0, 1: -2 },
      player_cards: { 0: 0, 1: 2 },
    },
  }, t)
  assert.equal(model.kind, 'kuhn')
  assert.equal(model.round, 3)
  assert.match(model.roundLabel, /n:3/)
  assert.equal(model.pot, 2)
  assert.equal(model.cardsDealt, true)
  assert.equal(model.seats[0].name, '新手')
  assert.equal(model.seats[0].winner, true)
  assert.equal(model.seats[1].chipsValue, -2)
  assert.equal('cards' in model.seats[0], false)
  assert.equal(JSON.stringify(model).includes('player_cards'), false)
})

test('GOPS clamps the terminal round, shows the live prize value and both bids', () => {
  const view = {
    gameKind: 'game-of-pure-strategy',
    status: 'ended',
    seats: ['压价', '抬价'],
    winner: null,
    gameState: {
      round: 14,
      current_prize: 7,
      carry_pot: 91,
      player_scores: { 0: 0, 1: 0 },
      player_hands: { 0: [], 1: [] },
      pending_bids: { 0: 12, 1: 12 },
    },
  }
  const model = buildArenaScene(view, t)
  assert.equal(model.kind, 'gops')
  assert.equal(model.round, 13)
  assert.match(model.roundLabel, /n:13/)
  assert.equal(model.prizeCard, '7')
  assert.match(model.prizeLabel, /value:98/)
  assert.equal(model.carry, 91)
  assert.equal(model.seats[0].bid, 'Q')
  assert.equal(model.seats[1].bid, 'Q')
  assert.match(model.seats[0].handLabel, /n:0/)
  assert.equal(model.seats[0].winner, false)

  const hidden = buildArenaScene({ ...view, gameState: { ...view.gameState, player_hands: {}, pending_bids: {} } }, t)
  assert.equal(hidden.seats[0].handHidden, true)
  assert.equal(hidden.seats[0].handLabel, 'watch.gops.hidden')
  assert.equal(hidden.seats[0].bid, null)
  assert.equal(hidden.seats[0].bidLabel, '')
})

test('twenty questions renders recent public Q&A rows and a winner footer', () => {
  const history = [
    { by: '灰隼', kind: 'ask', value: '建筑', answer: 'yes' },
    { by: '砚台', kind: 'ask', value: '城市', answer: 'no' },
  ]
  const model = buildArenaScene({
    gameKind: 'twenty-questions',
    status: 'ended',
    seq: 50,
    history,
    turnIndex: 5,
    maxQuestions: 20,
    remaining: 1,
    winner: '砚台',
    endReason: '猜中',
  }, t)
  assert.equal(model.kind, 'quiz')
  assert.equal(model.items, 2)
  assert.equal(model.recent[0].answer, 'yes')
  assert.equal(model.recent[0].answerLabel, 'watch.answer.yes')
  assert.equal(model.recent[1].answer, 'no')
  assert.equal(model.recent[1].answerLabel, 'watch.answer.no')
  assert.match(model.subline, /n:1/)
  assert.match(model.footer, /砚台/)
  assert.match(model.footer, /猜中/)
  assert.equal(buildArenaScene({ gameKind: 'twenty-questions', seq: -1, history: [] }, t), null)
})

test('unknown games and grid boards stay on the existing board path', () => {
  assert.equal(buildArenaScene({ gameKind: 'checkers', gameState: { board: [['r', '·'], ['·', 'b']] } }, t), null)
  assert.equal(buildArenaScene({ gameKind: 'codenames', gameState: { board: null } }, t), null)
  assert.equal(gopsFace(1), 'A')
  assert.equal(gopsFace(13), 'K')
  assert.equal(gopsFace(7), '7')
})
test('poker renders community cards and seats without exposing hole cards', () => {
  const model = buildArenaScene({
    gameKind: 'texas-holdem',
    seats: ['甲', '乙'],
    status: 'ended',
    winner: '甲',
    gameState: {
      round: 2,
      betting_round: 1,
      pot: 120,
      current_bet: 40,
      button: 1,
      player_chips: { 0: 880, 1: 1120 },
      player_bets: { 0: 40, 1: 0 },
      folded_players: [1],
      all_in_players: [],
      visible_community_cards: [{ rank: 'A', suit: '♠' }, { rank: '10', suit: '♥' }],
    },
  }, t)
  assert.equal(model.kind, 'poker')
  assert.equal(model.round, 2)
  assert.equal(model.stageKey, 'flop')
  assert.match(model.roundLabel, /n:2/)
  assert.match(model.potLabel, /n:120/)
  assert.equal(model.community.filter(Boolean).length, 2)
  assert.equal(model.community[0].label, 'A♠')
  assert.equal(model.seats[0].winner, true)
  assert.equal(model.seats[1].folded, true)
  assert.equal(model.seats[1].isButton, true)
  assert.equal('player_hands' in model, false)
})

test('liars dice shows current bid, remaining dice and the winner', () => {
  const model = buildArenaScene({
    gameKind: 'liars-dice',
    seats: ['骰王', '吹牛'],
    status: 'ended',
    winner: '骰王',
    gameState: {
      current_bid: { quantity: 3, face_value: 4 },
      remaining_dice: { 0: 2, 1: 0 },
    },
  }, t)
  assert.equal(model.kind, 'liars')
  assert.match(model.bidLabel, /q:3.*f:4/)
  assert.equal(model.total, 2)
  assert.equal(model.seats[0].winner, true)
  assert.equal(model.seats[0].diceLeft, 2)
  assert.equal(model.seats[1].eliminated, true)
  assert.equal(model.seats[1].diceLeft, 0)
})

test('mafia hides unrevealed roles and highlights the winning team on reveal', () => {
  const live = buildArenaScene({
    gameKind: 'secret-mafia',
    seats: ['A', 'B', 'C', 'D', 'E', 'F'],
    status: 'live',
    phase: 'DAY_DISCUSSION',
    gameState: { alive_players: [0, 1, 2, 3, 4], day_number: 2 },
  }, t)
  assert.equal(live.kind, 'mafia')
  assert.equal(live.phaseKey, 'dayDiscussion')
  assert.equal(live.aliveCount, 5)
  assert.equal(live.seats[0].role, '')
  assert.equal(live.seats[0].roleLabel, 'watch.mafia.unknown')
  assert.equal(live.seats[5].eliminated, true)

  const ended = buildArenaScene({
    gameKind: 'secret-mafia',
    seats: ['A', 'B', 'C', 'D', 'E', 'F'],
    status: 'ended',
    winner: 'mafia',
    gameState: {
      alive_players: [0, 2, 4],
      day_number: 3,
      player_roles: { 0: 'Mafia', 1: 'Villager', 2: 'Mafia', 3: 'Doctor', 4: 'Villager', 5: 'Detective' },
    },
  }, t)
  assert.equal(ended.winnerTeam, 'mafia')
  assert.match(ended.endLabel, /^watch\.mafia\.winner team:team\.mafia/)
  assert.equal(ended.seats[0].winner, true)
  assert.equal(ended.seats[2].winner, true)
  assert.equal(ended.seats[4].winner, false)
  assert.equal(ended.seats[0].roleLabel, 'watch.mafia.role.mafia')
  assert.equal(ended.seats[4].roleLabel, 'watch.mafia.role.villager')
})

test('colonel blotto shows round and scores without leaking allocations', () => {
  const model = buildArenaScene({
    gameKind: 'colonel-blotto',
    seats: ['帅', '将'],
    status: 'ended',
    winner: '帅',
    gameState: { current_round: 10, scores: { 0: 5, 1: 4 } },
  }, t)
  assert.equal(model.kind, 'blotto')
  assert.match(model.roundLabel, /n:9.*max:9/)
  assert.deepEqual(model.fields.map((field) => field.name), ['A', 'B', 'C'])
  assert.equal(model.seats[0].winner, true)
  assert.equal(model.seats[0].score, 5)
  assert.equal(model.seats[1].score, 4)
})

test('battleship maps public shell hits without revealing hidden fleets until the end', () => {
  const live = buildArenaScene({
    gameKind: 'battleship',
    status: 'live',
    seats: ['舰长', '舵手'],
    gameState: {
      size: 10,
      waters: [
        [['~', 'O', '~'], ['~', '~', '~']],
        [['~', '~', '~'], ['~', 'X', '~']],
      ],
      afloat: [5, 4],
      sunk: [[], ['Destroyer']],
    },
  }, t)
  assert.equal(live.kind, 'battleship')
  assert.equal(live.revealed, false)
  assert.equal(live.items, 200)
  assert.equal(live.grids[0].name, '舰长')
  assert.equal(live.grids[0].cells[0][1], 'miss')
  assert.equal(live.grids[1].cells[1][1], 'hit')
  assert.match(live.grids[1].afloatLabel, /^watch\.battleship\.afloat n:4/)
  assert.equal(JSON.stringify(live).includes('boards'), false)

  const ended = buildArenaScene({
    gameKind: 'battleship',
    status: 'ended',
    seats: ['舰长', '舵手'],
    winner: '舰长',
    gameState: {
      size: 4,
      waters: [
        [['~', 'X', '~', '~'], ['~', '~', '~', '~'], ['~', '~', '~', '~'], ['~', '~', '~', '~']],
        [['~', '~', '~', '~'], ['~', '~', '~', '~'], ['~', '~', '~', '~'], ['~', '~', '~', '~']],
      ],
      afloat: [5, 0],
      sunk: [[], ['Aircraft Carrier']],
      boards: [
        [['~', 'X', '~', '~'], ['~', '~', '~', '~'], ['~', '~', '~', '~'], ['~', '~', '~', '~']],
        [['A', '~', '~', '~'], ['~', '~', '~', '~'], ['~', '~', '~', '~'], ['~', '~', '~', '~']],
      ],
    },
  }, t)
  assert.equal(ended.revealed, true)
  assert.equal(ended.grids[0].cells[0][1], 'hit')
  assert.equal(ended.grids[1].cells[0][0], 'ship')
  assert.equal(ended.grids[0].winner, true)
  assert.equal(ended.grids[1].afloat, 0)
})

test('santorini builds a 5x5 height map and counts workers per seat', () => {
  const cells = Array.from({ length: 25 }, (_, index) => ({
    row: Math.floor(index / 5),
    col: index % 5,
    height: index === 12 ? 3 : index === 0 ? 4 : 1,
    worker: index === 6 ? 0 : index === 18 ? 1 : null,
    workerNum: index === 6 || index === 18 ? 1 : null,
  }))
  const model = buildArenaScene({
    gameKind: 'santorini',
    seats: ['蓝工', '白工'],
    status: 'ended',
    winner: '蓝工',
    gameState: { cells },
  }, t)
  assert.equal(model.kind, 'santorini')
  assert.equal(model.items, 25)
  assert.equal(model.cells[12].height, 3)
  assert.equal(model.cells[0].height, 4)
  assert.equal(model.seats[0].workers, 1)
  assert.equal(model.seats[0].winner, true)
  assert.match(model.seats[1].workersLabel, /n:1/)
  assert.equal(model.seats[1].winner, false)
})

test('quantum tic-tac-toe exposes classical marks and entangled labels', () => {
  const cells = Array.from({ length: 9 }, (_, index) => ({
    classic: index === 4 ? 'X' : '',
    marks: index === 0 || index === 2 ? ['O1'] : index === 1 ? ['X2', 'O3'] : [],
  }))
  const model = buildArenaScene({
    gameKind: 'quantum-tictactoe',
    seats: ['甲', '乙'],
    status: 'live',
    gameState: { cells, moveCount: 3 },
  }, t)
  assert.equal(model.kind, 'quantum')
  assert.equal(model.items, 9)
  assert.equal(model.cells[4].classic, 'X')
  assert.deepEqual(model.cells[0].marks, ['O1'])
  assert.deepEqual(model.cells[1].marks, ['X2', 'O3'])
  assert.equal(model.moveCount, 3)
  assert.match(model.headline, /n:3/)
  assert.equal(model.seats[0].symbol, 'O')
  assert.equal(model.seats[1].symbol, 'X')
  assert.match(model.seats[1].legend, /symbol:X.*name:乙/)
})

test('prisoners dilemma hides pending choices and reveals the settled round', () => {
  const pending = buildArenaScene({
    gameKind: 'iterated-prisoners-dilemma',
    seats: ['甲', '乙'],
    status: 'live',
    gameState: {
      round: 1, num_rounds: 10, phase: 'decision', scores: { 0: 0, 1: 0 },
    },
  }, t)
  assert.equal(pending.kind, 'prisoners')
  assert.equal(pending.phaseKey, 'decide')
  assert.equal(pending.round, 1)
  assert.equal(pending.seats[0].pending, true)
  assert.equal(pending.seats[0].choice, '')
  assert.equal(pending.seats[0].choiceLabel, 'watch.prisoners.pending')
  assert.equal(pending.payoffs.length, 3)

  const settled = buildArenaScene({
    gameKind: 'iterated-prisoners-dilemma',
    seats: ['甲', '乙'],
    status: 'ended',
    winner: '乙',
    gameState: {
      round: 11,
      num_rounds: 10,
      phase: 'decision',
      scores: { 0: 12, 1: 30 },
      lastRound: {
        round: 10,
        decisions: { 0: 'defect', 1: 'cooperate' },
        delta: [5, 0],
      },
    },
  }, t)
  assert.equal(settled.round, 10)
  assert.match(settled.headline, /n:10.*max:10/)
  assert.equal(settled.seats[0].choice, 'defect')
  assert.equal(settled.seats[0].choiceLabel, 'watch.prisoners.choice.defect')
  assert.equal(settled.seats[0].deltaLabel, '+5')
  assert.equal(settled.seats[1].choice, 'cooperate')
  assert.equal(settled.seats[1].winner, true)
})


test('dots and boxes exposes edges, boxes, scores and last edge for both views', () => {
  const h = [
    [0, null],
    [null, 1],
    [null, null],
  ]
  const v = [
    [0, 1, null],
    [null, null, null],
  ]
  const model = buildArenaScene({
    gameKind: 'dots-and-boxes',
    status: 'live',
    seats: ['合围', '点线'],
    gameState: {
      size: 2,
      h,
      v,
      boxes: [[0, null], [null, null]],
      scores: [1, 0],
      lastEdge: { dir: 'H', r: 0, c: 0, seat: 0 },
      movesLeft: 7,
    },
  }, t)
  assert.equal(model.kind, 'dots')
  assert.equal(model.size, 2)
  assert.equal(model.items, 16)
  assert.deepEqual(model.scores, [1, 0])
  assert.equal(model.seats[0].name, '合围')
  assert.equal(model.seats[0].score, 1)
  assert.equal(model.seats[1].score, 0)
  assert.equal(model.boxes[0][0], 0)
  assert.equal(model.boxes[0][1], null)
  assert.equal(model.lastEdge.dir, 'H')
  assert.match(model.subline, /^watch\.dots\.left n:8/)
  assert.match(model.seats[0].scoreLabel, /^watch\.dots\.boxes n:1/)

  const ended = buildArenaScene({
    gameKind: 'dots-and-boxes', status: 'ended', winner: '合围', seats: ['合围', '点线'],
    gameState: { size: 2, h, v, boxes: [[0, 1], [1, 1]], scores: [1, 3], lastEdge: null, movesLeft: 0 },
  }, t)
  assert.equal(ended.seats[0].winner, true)
  assert.equal(ended.seats[1].winner, false)
  assert.match(ended.subline, /^watch\.dots\.finished a:1 b:3/)
})

test('nine mens morris maps points, edges, stock, flying and last move', () => {
  const points = []
  for (let row = 0; row < 7; row += 1) {
    for (let col = 0; col < 7; col += 1) {
      if ((row === 0 || row === 6) && [0, 3, 6].includes(col)) points.push({ id: `p${row}${col}`, row, col })
      if ((row === 1 || row === 5) && [1, 3, 5].includes(col)) points.push({ id: `p${row}${col}`, row, col })
      if ((row === 2 || row === 4) && [2, 3, 4].includes(col)) points.push({ id: `p${row}${col}`, row, col })
      if (row === 3 && col !== 3) points.push({ id: `p${row}${col}`, row, col })
    }
  }
  const board = Object.fromEntries(points.map((point) => [point.id, null]))
  board.p00 = 0
  board.p03 = 0
  board.p06 = 0
  board.p11 = 1
  const model = buildArenaScene({
    gameKind: 'nine-mens-morris',
    status: 'live',
    seats: ['三连', '飞子'],
    gameState: {
      points,
      board,
      edges: [['p00', 'p03'], ['p03', 'p06']],
      mills: [['p00', 'p03', 'p06']],
      phase: 'capturing',
      pendingCapture: true,
      stock: [9, 9],
      onBoard: [3, 1],
      flying: [false, false],
      lastMove: { seat: 0, action: 'place', point: 'p06', from: null, captured: null, mill: true },
    },
  }, t)
  assert.equal(model.kind, 'morris')
  assert.equal(model.points.length, 24)
  assert.equal(model.edges.length, 2)
  assert.equal(model.marks.p00, 0)
  assert.equal(model.marks.p11, 1)
  assert.equal(model.marks.p22, null)
  assert.equal(model.pendingCapture, true)
  assert.equal(model.lastMove.point, 'p06')
  assert.match(model.subline, /^watch\.morris\.capture/)
  assert.match(model.seats[0].stockLabel, /^watch\.morris\.stock n:9/)
  assert.match(model.seats[0].onboardLabel, /^watch\.morris\.onboard n:3/)
  assert.equal(model.seats[0].flying, false)
})

test('tak keeps stack order, reserves and winning road for 2D and 3D', () => {
  const board = Array.from({ length: 4 }, () => Array.from({ length: 4 }, () => []))
  board[0][1] = ['F0']
  board[1][1] = ['F1', 'F0', 'C0']
  board[2][1] = ['F0']
  const model = buildArenaScene({
    gameKind: 'tak',
    status: 'ended',
    seats: ['铺路', '叠石'],
    winner: '铺路',
    gameState: {
      size: 4,
      board,
      reserves: [{ stones: 12, capstones: 0 }, { stones: 14, capstones: 1 }],
      lastMove: { seat: 0, kind: 'place', piece: 'F', from: null, to: [[2, 1]], counts: [] },
      winningRoad: [[0, 1], [1, 1], [2, 1], [3, 1]],
      moveCount: 12,
    },
  }, t)
  assert.equal(model.kind, 'tak')
  assert.equal(model.size, 4)
  assert.equal(model.items, 16)
  assert.deepEqual(model.board[1][1], ['F1', 'F0', 'C0'])
  assert.deepEqual(model.reserves[0], { stones: 12, capstones: 0 })
  assert.deepEqual(model.reserves[1], { stones: 14, capstones: 1 })
  assert.equal(model.winningRoad.length, 4)
  assert.equal(model.seats[0].winner, true)
  assert.equal(model.seats[0].stones, 12)
  assert.match(model.seats[0].stonesLabel, /^watch\.tak\.stones n:12/)
  assert.match(model.seats[0].capsLabel, /^watch\.tak\.caps n:0/)
  assert.match(model.subline, /^watch\.tak\.road/)
})

test('coup builds a 3-6 seat table with hidden hands, coins, pending claim and final reveal', () => {
  const hands = [
    [{ role: null, revealed: false }, { role: null, revealed: false }],
    [{ role: 'duke', revealed: true }, { role: null, revealed: false }],
    [{ role: null, revealed: false }, { role: null, revealed: false }],
    [{ role: null, revealed: false }, { role: null, revealed: false }],
  ]
  const live = buildArenaScene({
    gameKind: 'coup',
    status: 'live',
    seats: ['甲', '乙', '丙', '丁'],
    gameState: {
      playerCount: 4,
      coins: [2, 5, 0, 7],
      hands,
      alive: [true, true, false, true],
      deckCount: 7,
      phase: 'challenge',
      turnSeat: 3,
      pending: {
        kind: 'challenge',
        claimSeat: 3,
        claimRole: 'duke',
        responderSeat: 0,
        actorSeat: 3,
        actionKind: 'tax',
        targetSeat: null,
        blockerSeat: null,
      },
      lastAction: { seat: 3, kind: 'tax', target: null },
    },
  }, t)
  assert.equal(live.kind, 'coup')
  assert.equal(live.items, 8)
  assert.equal(live.deckCount, 7)
  assert.equal(live.seats.length, 4)
  assert.equal(live.seats[0].responder, true)
  assert.equal(live.seats[3].active, true)
  assert.equal(live.seats[2].alive, false)
  assert.equal(live.seats[0].cards[0].label, 'watch.coup.role.hidden')
  assert.equal(live.seats[1].cards[0].label, 'watch.coup.role.duke')
  assert.equal(live.seats[1].cards[0].revealed, true)
  assert.equal(live.seats[1].cards[1].label, 'watch.coup.role.hidden')
  assert.equal(live.seats[2].hiddenLabel, 'watch.coup.eliminated')
  assert.equal(live.seats[0].coinsLabel, 'watch.coup.coins n:2')
  assert.match(live.headline, /^watch\.coup\.challenge .*responder:甲.*claim:watch\.coup\.role\.duke/)
  assert.match(live.subline, /^watch\.coup\.claim .*seat:丁.*role:watch\.coup\.role\.duke/)

  const ended = buildArenaScene({
    gameKind: 'coup',
    status: 'ended',
    seats: ['甲', '乙', '丙'],
    winner: '甲',
    gameState: {
      playerCount: 3,
      coins: [4, 0, 0],
      hands: [
        [{ role: 'duke', revealed: false }, { role: 'contessa', revealed: false }],
        [{ role: 'assassin', revealed: true }, { role: 'captain', revealed: true }],
        [{ role: 'ambassador', revealed: true }, { role: 'duke', revealed: true }],
      ],
      alive: [true, false, false],
      deckCount: 5,
      phase: 'over',
      turnSeat: 0,
      pending: null,
      lastAction: { seat: 0, kind: 'coup', target: 2 },
    },
  }, t)
  assert.equal(ended.headline, 'watch.coup.phase.over')
  assert.equal(ended.seats[0].winner, true)
  assert.equal(ended.seats[0].cards[0].label, 'watch.coup.role.duke')
  assert.equal(ended.seats[0].cards[0].revealed, true)
  assert.equal(ended.seats[1].winner, false)
})

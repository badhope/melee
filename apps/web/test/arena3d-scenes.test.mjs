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
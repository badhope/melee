import test from 'node:test'
import assert from 'node:assert/strict'
import { createView, latestThoughtOf, reduce } from '../src/view.js'

const event = (seq, type, payload = {}, player = null) => ({ seq, type, payload, player, at: '2026-11-24T00:00:00Z' })

test('thought deltas accumulate into one readable thought within a turn', () => {
  let view = createView()
  view = reduce(view, event(0, 'match.created', { players: ['Atlas', 'Nova'], game: 'chess' }))
  view = reduce(view, event(1, 'turn.started', {}, 'Atlas'))
  view = reduce(view, event(2, 'thought.delta', { text: '我先看' }, 'Atlas'))
  view = reduce(view, event(3, 'thought.delta', { text: '中心的兵。' }, 'Atlas'))

  assert.equal(latestThoughtOf(view, 'Atlas'), '我先看中心的兵。')
  assert.deepEqual(view.thoughts.Atlas, ['我先看', '中心的兵。'])
})

test('a new turn resets the speaker thought but keeps the other player last turn', () => {
  let view = createView()
  view = reduce(view, event(0, 'match.created', { players: ['Atlas', 'Nova'], game: 'chess' }))
  view = reduce(view, event(1, 'turn.started', {}, 'Atlas'))
  view = reduce(view, event(2, 'thought.delta', { text: 'Atlas plan' }, 'Atlas'))
  view = reduce(view, event(3, 'turn.started', {}, 'Nova'))
  view = reduce(view, event(4, 'thought.delta', { text: 'Nova plan' }, 'Nova'))

  assert.equal(latestThoughtOf(view, 'Atlas'), 'Atlas plan')
  assert.equal(latestThoughtOf(view, 'Nova'), 'Nova plan')

  view = reduce(view, event(5, 'turn.started', {}, 'Nova'))
  assert.equal(latestThoughtOf(view, 'Nova'), '')
})

test('seat order survives state.changed and the terminal snapshot', () => {
  let view = createView()
  view = reduce(view, event(0, 'match.created', { players: ['老千', '新手'], game: 'kuhn-poker' }))
  view = reduce(view, event(1, 'state.changed', { publicState: { turnIndex: 1, seats: ['新手', '老千'], gameState: { pot: 2 } } }))
  assert.deepEqual(view.seats, ['新手', '老千'])

  // match.ended 的 finalState 是终局摊牌快照，座位表必须跟着覆盖，
  // 否则重放跳到终局后手牌又会挂回错误的名字。
  view = reduce(view, event(2, 'match.ended', {
    winner: '新手',
    reason: '新手 won',
    finalState: { seats: ['老千', '新手'], gameState: { player_cards: { 0: 'Q', 1: 'K' } } },
  }))
  assert.deepEqual(view.seats, ['老千', '新手'])
  assert.deepEqual(view.gameState.player_cards, { 0: 'Q', 1: 'K' })
})

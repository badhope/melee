import test from 'node:test'
import assert from 'node:assert/strict'
import { cueSnapshot, specialCues, rotateStagePoint } from '../src/arena3d-cues.js'

test('cue snapshots normalize special-scene state and ignore unknown kinds', () => {
  const coup = cueSnapshot({
    status: 'live',
    gameState: { alive: [true, false], hands: [[{ revealed: true }, { revealed: false }], [{ revealed: true }, { revealed: true }]] },
  }, 'coup')
  assert.deepEqual(coup, { status: 'live', alive: [true, false], revealed: [1, 2] })
  assert.equal(cueSnapshot({ status: 'live', gameState: {} }, 'coup'), null)

  const mafia = cueSnapshot({ status: 'live', gameState: { phase: 'night', alive_players: ['3', 0, 1] } }, 'mafia')
  assert.deepEqual(mafia.alive, [0, 1, 3])
  assert.equal(cueSnapshot({ status: 'live', gameState: { phase: 'day' } }, 'mafia'), null)

  const liars = cueSnapshot({ status: 'live', gameState: { remaining_dice: { 2: 3, 0: 5, 1: 4 } } }, 'liars')
  assert.deepEqual(liars.dice, [5, 4, 3])

  const codenames = cueSnapshot({
    status: 'live',
    gameState: { board: [{ revealed: false }, { revealed: true, color: 'red' }, { revealed: true }, { revealed: true, color: 'dark' }] },
  }, 'codenames')
  assert.deepEqual(codenames, { status: 'live', cols: 2, cells: ['', 'red', 'neutral', 'dark'] })

  assert.equal(cueSnapshot({ status: 'live', gameState: {} }, 'webcoding'), null)
})

test('coup elimination yields a red seat burst and revealed cards yield a gold cue', () => {
  const prev = { status: 'live', alive: [true, true, true], revealed: [0, 0, 0] }
  const next = { status: 'live', alive: [true, false, true], revealed: [0, 2, 0] }
  const cues = specialCues(prev, next, 'coup')
  assert.equal(cues.length, 1, 'eliminated seat should not double-fire a reveal cue')
  assert.equal(cues[0].reason, 'eliminated')
  assert.deepEqual(cues[0].target, { seat: 1 })
  assert.equal(cues[0].colorToken, '--a3-red')
  assert.ok(cues[0].impact > 0.5)

  const reveal = specialCues(
    { status: 'live', alive: [true, true], revealed: [0, 0] },
    { status: 'live', alive: [true, true], revealed: [1, 0] },
    'coup',
  )
  assert.equal(reveal.length, 1)
  assert.equal(reveal[0].reason, 'reveal')
  assert.equal(reveal[0].colorToken, '--a3-gold')
})

test('mafia removals map to seat cues and night kills use cyan', () => {
  const prev = { status: 'live', phase: 'night', alive: [0, 1, 2, 3] }
  const night = specialCues(prev, { status: 'live', phase: 'night', alive: [1, 2, 3] }, 'mafia')
  assert.equal(night.length, 1)
  assert.deepEqual(night[0].target, { seat: 0 })
  assert.equal(night[0].colorToken, '--a3-cyan')

  const day = specialCues({ status: 'live', phase: 'day', alive: [0, 1, 2] }, { status: 'live', phase: 'day', alive: [0, 2] }, 'mafia')
  assert.equal(day.length, 1)
  assert.equal(day[0].colorToken, '--a3-red')
})

test('battleship detects new hits by grid diff and a bigger gold burst when a ship sinks', () => {
  const base = Array.from({ length: 5 }, () => Array(5).fill('~'))
  const hit = base.map((row) => [...row])
  hit[2][3] = 'X'
  const prev = {
    status: 'live', size: 5,
    waters: [base.map((r) => r.join('')), base.map((r) => r.join(''))],
    sunk: [0, 0],
  }
  const next = {
    status: 'live', size: 5,
    waters: [hit.map((r) => r.join('')), base.map((r) => r.join(''))],
    sunk: [0, 0],
  }
  const cues = specialCues(prev, next, 'battleship')
  assert.equal(cues.length, 1)
  assert.equal(cues[0].reason, 'hit')
  assert.equal(cues[0].colorToken, '--a3-red')
  assert.equal(cues[0].target.local.length, 2)
  assert.ok(cues[0].target.local[0] < 0, 'first grid sits at negative X')

  const sunk = specialCues(
    { ...prev, sunk: [0, 0] },
    { ...next, sunk: [1, 0] },
    'battleship',
  )
  const sinking = sunk.find((cue) => cue.reason === 'sunk')
  assert.ok(sinking)
  assert.equal(sinking.colorToken, '--a3-gold')
  assert.ok(sinking.impact > 0.8)
})

test('liars dice losing a die fires a gold cue and codenames reveals map to team colours', () => {
  const dice = specialCues(
    { status: 'live', dice: [5, 5, 5] },
    { status: 'live', dice: [4, 5, 5] },
    'liars',
  )
  assert.equal(dice.length, 1)
  assert.deepEqual(dice[0].target, { seat: 0 })
  assert.equal(dice[0].colorToken, '--a3-gold')

  const spy = specialCues(
    { status: 'live', cols: 2, cells: ['', '', '', ''] },
    { status: 'live', cols: 2, cells: ['', 'blue', '', 'dark'] },
    'codenames',
  )
  assert.equal(spy.length, 2)
  assert.equal(spy[0].colorToken, '--a3-cyan')
  assert.equal(spy[1].reason, 'assassin')
  assert.equal(spy[1].colorToken, '--a3-red')
  assert.ok(spy[1].impact > spy[0].impact)
})

test('cues never fire on initial snapshot, ended matches, or more than four at once', () => {
  const live = { status: 'live', alive: [0, 1, 2, 3, 4, 5, 6] }
  assert.deepEqual(specialCues(null, live, 'mafia'), [])
  assert.deepEqual(specialCues(live, { ...live, alive: [] }, 'mafia').length, 4)
  assert.deepEqual(specialCues({ ...live, status: 'ended' }, { ...live, alive: [] }, 'mafia'), [])
})

test('rotateStagePoint matches the stage root CAMERA_YAW rotation', () => {
  const p = rotateStagePoint(1, 0, Math.PI / 2)
  assert.ok(Math.abs(p.x) < 1e-9)
  assert.ok(Math.abs(p.z + 1) < 1e-9)
})
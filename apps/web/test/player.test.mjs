import test from 'node:test'
import assert from 'node:assert/strict'
import { createPlayer } from '../src/watch/player.js'

test('embed play/pause controls are idempotent and do not toggle backwards', () => {
  const events = Array.from({ length: 10 }, (_, i) => ({ seq: i + 1, type: 'state.changed' }))
  let renders = 0
  const player = createPlayer({ getEvents: () => events, render: () => { renders += 1 } })
  player.attach(events.length)
  assert.equal(player.state.mode, 'live')
  assert.equal(player.state.playing, true)
  assert.equal(player.pausePlayback(), false)
  assert.equal(player.state.mode, 'replay')
  assert.equal(player.state.cursor, 10)
  assert.equal(player.state.playing, false)
  // A second pause must stay paused (the old toggle bug resumed playback).
  assert.equal(player.pausePlayback(), false)
  assert.equal(player.state.playing, false)
  assert.equal(player.play(), true)
  assert.equal(player.state.playing, true)
  assert.equal(player.play(), true)
  player.seek(4)
  assert.equal(player.state.cursor, 4)
  assert.equal(player.state.playing, false)
  player.play()
  assert.equal(player.state.playing, true)
  assert.ok(renders >= 5)
})

test('UI pause button still toggles between paused and playing', () => {
  const player = createPlayer({ getEvents: () => [{ seq: 1 }], render: () => {} })
  player.attach(1)
  assert.equal(player.pause(), false)
  assert.equal(player.pause(), true)
})

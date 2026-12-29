import test from 'node:test'
import assert from 'node:assert/strict'
import {
  EASINGS,
  STAGE_SEQUENCES,
  applyEasing,
  getStageSequence,
  sampleSequence,
  sampleTrack,
  sampleTracksSum,
  sequenceCues,
} from '../src/arena3d-sequence.js'

test('sampleTrack clamps endpoints and interpolates scalars and arrays with easing', () => {
  const keys = [{ t: 0, value: 0 }, { t: 1, value: 10, ease: 'easeOutCubic' }]
  assert.equal(sampleTrack(keys, -1), 0)
  assert.equal(sampleTrack(keys, 0), 0)
  assert.ok(sampleTrack(keys, 0.5) > 5, 'easeOutCubic should be ahead of linear')
  assert.equal(sampleTrack(keys, 1), 10)
  assert.equal(sampleTrack(keys, 5), 10)

  const vector = [{ t: 0, value: [0, 1] }, { t: 1, value: [2, 5] }]
  assert.deepEqual(sampleTrack(vector, 0.5), [1, 3])
  assert.equal(sampleTrack([], 0.5), 0)
  assert.equal(applyEasing('missing', 0.5), 0.5)
  assert.equal(EASINGS.easeOutBack(1), 1)
})

test('stage presets all return to zero at the end and peak inside their windows', () => {
  const intro = getStageSequence('intro')
  assert.equal(intro.id, 'intro')
  assert.ok(sampleSequence(intro, 0).fovOffset > 3)
  assert.equal(sampleSequence(intro, intro.duration + 2).fovOffset, 0)
  assert.equal(sampleSequence(intro, intro.duration).exposure, 0)

  const winner = STAGE_SEQUENCES.winner
  const peak = sampleSequence(winner, 0.5)
  assert.ok(peak.exposure > 0.1)
  assert.ok(peak.light > 0.3)
  assert.ok(peak.vfx > 0.3)
  assert.ok(sampleSequence(winner, 1.2).fovOffset < -1)
  const end = sampleSequence(winner, winner.duration + 0.1)
  assert.equal(end.exposure, 0)
  assert.equal(end.light, 0)
  assert.equal(end.vfx, 0)
  assert.equal(end.fovOffset, 0)

  const capture = getStageSequence('capture')
  assert.ok(sampleSequence(capture, 0).light > 0.2)
  assert.equal(sampleSequence(capture, capture.duration).light, 0)
  assert.equal(getStageSequence('nope'), null)
})

test('sequenceCues returns cues crossed in (from, to] including t=0 from a negative start', () => {
  const winner = STAGE_SEQUENCES.winner
  assert.equal(sequenceCues(winner, -1, 0).length, 0)
  const first = sequenceCues(winner, -0.001, 0.1)
  assert.equal(first.length, 1)
  assert.equal(first[0].type, 'burst')
  assert.equal(first[0].payload.colorToken, '--a3-gold')
  assert.equal(sequenceCues(winner, 0.1, 0.2).length, 0)
  assert.equal(sequenceCues(winner, 0.1, 10).length, 0)
  assert.equal(sequenceCues(null, 0, 1).length, 0)
})

test('sampleTracksSum adds overlapping sequences per track including vector tracks', () => {
  const sum = sampleTracksSum([
    { values: { light: 0.3, vfx: -0.2, fovOffset: 1 } },
    { values: { light: 0.2, exposure: 0.1, fovOffset: -2 } },
    { values: { offset: [1, 2] } },
    { values: { offset: [0.5, -1] } },
  ])
  assert.ok(Math.abs(sum.light - 0.5) < 1e-9)
  assert.ok(Math.abs(sum.vfx + 0.2) < 1e-9)
  assert.ok(Math.abs(sum.fovOffset + 1) < 1e-9)
  assert.ok(Math.abs(sum.offset[0] - 1.5) < 1e-9)
  assert.ok(Math.abs(sum.offset[1] - 1) < 1e-9)
  assert.deepEqual(sampleTracksSum([]), {})
})
import test from 'node:test'
import assert from 'node:assert/strict'
import {
  createSpring, stepSpring, springSettled, createBounce, stepBounce, createShockwave, stepShockwave,
} from '../src/arena3d-physics.js'

test('spring converges to its target and can overshoot slightly for a lively settle', () => {
  const spring = createSpring({ value: 0, target: 1, stiffness: 180, damping: 14 })
  let peak = 0
  for (let i = 0; i < 180; i += 1) {
    peak = Math.max(peak, stepSpring(spring, 1, 1 / 60))
  }
  assert.ok(peak > 1, `expected a subtle overshoot, got peak ${peak}`)
  assert.ok(Math.abs(spring.value - 1) < 0.02)
  assert.equal(springSettled(spring, 0.005, 0.05), true)
})

test('spring step clamps huge dt so hidden-tab resume stays stable', () => {
  const spring = createSpring({ value: 0, target: 1, stiffness: 200, damping: 12 })
  stepSpring(spring, 1, 8)
  assert.ok(Number.isFinite(spring.value) && Math.abs(spring.value) < 2)
})

test('bounce drops, rebounds with restitution, and eventually rests on the floor', () => {
  const body = createBounce({ y: 0.85, vy: 0, floor: 0, gravity: -12, restitution: 0.35 })
  let impacts = 0
  let peakAfterImpact = 0
  for (let i = 0; i < 240; i += 1) {
    const res = stepBounce(body, 1 / 60)
    if (res.impact) impacts += 1
    if (impacts >= 1) peakAfterImpact = Math.max(peakAfterImpact, body.y)
  }
  assert.ok(impacts >= 1)
  assert.ok(peakAfterImpact > 0.05 && peakAfterImpact < 0.6)
  assert.equal(body.y, 0)
  assert.equal(body.resting, true)
})

test('shockwave expands and fades to zero before deactivating', () => {
  const wave = createShockwave({ duration: 0.5, maxScale: 2.4, alpha: 0.5 })
  const first = stepShockwave(wave, 1 / 60)
  assert.ok(first.scale > 0 && first.scale < 2.4 && first.opacity > 0)
  let last = first
  for (let i = 0; i < 60; i += 1) last = stepShockwave(wave, 1 / 60)
  assert.equal(wave.active, false)
  assert.equal(last.done, true)
  assert.equal(last.opacity, 0)
})

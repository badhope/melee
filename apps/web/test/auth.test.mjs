import test from 'node:test'
import assert from 'node:assert/strict'
import { safeNext } from '../src/auth.js'

test('safeNext keeps same-origin paths and rejects open redirects', () => {
  assert.equal(safeNext('/watch.html?match=m1&event=2'), '/watch.html?match=m1&event=2')
  assert.equal(safeNext('/index.html?lang=zh#top'), '/index.html?lang=zh#top')
  assert.equal(safeNext(''), 'index.html')
  assert.equal(safeNext('https://evil.example/watch'), 'index.html')
  assert.equal(safeNext('//evil.example/watch'), 'index.html')
  assert.equal(safeNext('/\\evil.example/watch'), 'index.html')
  assert.equal(safeNext('/login.html?next=/watch.html'), 'index.html')
  assert.equal(safeNext('/login.html'), 'index.html')
  assert.equal(safeNext('javascript:alert(1)'), 'index.html')
})

test('safeNext rejects control characters', () => {
  assert.equal(safeNext('/watch.html\nx'), 'index.html')
  assert.equal(safeNext('/watch.html\u0000x'), 'index.html')
})

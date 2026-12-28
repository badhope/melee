import test from 'node:test'
import assert from 'node:assert/strict'
import { readStored, writeStored } from '../src/storage.js'

test('storage helpers read and write through localStorage', () => {
  const data = new Map()
  globalThis.localStorage = {
    getItem: (key) => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => data.set(key, String(value)),
  }
  assert.equal(writeStored('k', 42), true)
  assert.equal(readStored('k'), '42')
  assert.equal(readStored('missing'), null)
})

test('storage helpers degrade when localStorage throws or is absent', () => {
  globalThis.localStorage = { getItem() { throw new Error('SecurityError') }, setItem() { throw new Error('SecurityError') } }
  assert.equal(readStored('k'), null)
  assert.equal(writeStored('k', 'v'), false)
  delete globalThis.localStorage
  assert.equal(readStored('k'), null)
  assert.equal(writeStored('k', 'v'), false)
})

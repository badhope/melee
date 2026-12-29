import test from 'node:test'
import assert from 'node:assert/strict'
import { pageUrl } from '../src/api.js'

test('pageUrl carries api/token/lang and applies new query params', () => {
  const previous = globalThis.location
  const search = '?match=old&api=https%3A%2F%2Fapi.example&lang=zh&token=t1'
  globalThis.location = { href: `https://melee.example/watch.html${search}`, search }
  try {
    assert.equal(
      pageUrl('arena3d.html', { match: 'm2' }),
      'arena3d.html?api=https%3A%2F%2Fapi.example&token=t1&lang=zh&match=m2',
    )
  } finally {
    if (previous === undefined) delete globalThis.location
    else globalThis.location = previous
  }
})

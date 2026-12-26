import test from 'node:test'
import assert from 'node:assert/strict'
import {
  QUALITY_MODES,
  detectAutoQuality,
  normalizeQualityMode,
  qualityEnvFromBrowser,
  qualitySettings,
  resolveQuality,
} from '../src/arena3d-quality.js'

test('quality modes normalize unknown values to auto', () => {
  assert.deepEqual(QUALITY_MODES, ['auto', 'low', 'medium', 'high'])
  assert.equal(normalizeQualityMode('HIGH'), 'high')
  assert.equal(normalizeQualityMode('ultra'), 'auto')
  assert.equal(normalizeQualityMode(undefined), 'auto')
})

test('auto quality backs off for constrained devices and chooses high on capable desktops', () => {
  assert.equal(detectAutoQuality({ webgl2: false }), 'low')
  assert.equal(detectAutoQuality({ saveData: true }), 'low')
  assert.equal(detectAutoQuality({ memory: 2 }), 'low')
  assert.equal(detectAutoQuality({ cores: 2 }), 'low')
  assert.equal(detectAutoQuality({ coarse: true }), 'medium')
  assert.equal(detectAutoQuality({ cores: 3 }), 'medium')
  assert.equal(detectAutoQuality({ memory: 4, cores: 4 }), 'high')
  assert.equal(detectAutoQuality({}), 'high')
  assert.equal(resolveQuality('auto', { coarse: true }), 'medium')
  assert.equal(resolveQuality('low', {}), 'low')
})

test('high quality supersamples resolution while low quality caps pixel ratio and disables shadows', () => {
  const high1 = qualitySettings('high', 1)
  assert.equal(high1.pixelRatio, 2)
  assert.equal(high1.shadows, true)
  assert.equal(high1.shadowMapSize, 2048)
  assert.equal(high1.shadowFilter, 'soft')
  assert.equal(high1.textureScale, 2)

  const high2 = qualitySettings('high', 2)
  assert.equal(high2.pixelRatio, 2.5)
  assert.equal(qualitySettings('high', 3).pixelRatio, 3)

  const low1 = qualitySettings('low', 1)
  assert.equal(low1.pixelRatio, 1)
  assert.equal(low1.shadows, false)
  assert.equal(low1.textureScale, 1)
  assert.equal(qualitySettings('low', 2).pixelRatio, 1.25)

  const med1 = qualitySettings('medium', 1)
  assert.equal(med1.pixelRatio, 1)
  assert.equal(med1.shadows, true)
  assert.equal(qualitySettings('medium', 2).pixelRatio, 2)
  assert.equal(qualitySettings('medium', 3).pixelRatio, 2)
})

test('browser env maps coarse pointer, save-data and memory into auto inputs', () => {
  const env = qualityEnvFromBrowser(
    { deviceMemory: 4, hardwareConcurrency: 8, connection: { saveData: true } },
    () => ({ matches: true }),
    true,
  )
  assert.deepEqual(env, { coarse: true, saveData: true, memory: 4, cores: 8, webgl2: true })
  assert.equal(resolveQuality('auto', env), 'low')
})

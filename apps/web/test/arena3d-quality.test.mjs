import test from 'node:test'
import assert from 'node:assert/strict'
import {
  QUALITY_LEVELS,
  QUALITY_MODES,
  classifyGpu,
  detectAutoQuality,
  dynamicResolutionStep,
  normalizeQualityMode,
  qualityEnvFromBrowser,
  qualitySettings,
  resolveQuality,
  smoothFrameMs,
} from '../src/arena3d-quality.js'

test('quality modes include ultra and normalize unknown values to auto', () => {
  assert.deepEqual(QUALITY_MODES, ['auto', 'low', 'medium', 'high', 'ultra'])
  assert.deepEqual(QUALITY_LEVELS, ['low', 'medium', 'high', 'ultra'])
  assert.equal(normalizeQualityMode('HIGH'), 'high')
  assert.equal(normalizeQualityMode('ultra'), 'ultra')
  assert.equal(normalizeQualityMode('max'), 'auto')
  assert.equal(normalizeQualityMode(undefined), 'auto')
})

test('GPU classification separates software, integrated, discrete and Apple silicon', () => {
  assert.equal(classifyGpu('ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero)))'), 'software')
  assert.equal(classifyGpu('llvmpipe (LLVM 17.0.6, 256 bits)'), 'software')
  assert.equal(classifyGpu('ANGLE (Intel, Intel(R) UHD Graphics 620 Direct3D11)'), 'integrated')
  assert.equal(classifyGpu('ANGLE (NVIDIA, NVIDIA GeForce RTX 4070 Direct3D11)'), 'discrete')
  assert.equal(classifyGpu('ANGLE (Apple, ANGLE Metal Renderer: Apple M3 Pro)'), 'apple')
  assert.equal(classifyGpu(''), 'unknown')
})

test('auto quality backs off for software/constrained devices and picks ultra on capable GPUs', () => {
  assert.equal(detectAutoQuality({ webgl2: false }), 'low')
  assert.equal(detectAutoQuality({ saveData: true }), 'low')
  assert.equal(detectAutoQuality({ memory: 2 }), 'low')
  assert.equal(detectAutoQuality({ cores: 2 }), 'low')
  assert.equal(detectAutoQuality({ gpuRenderer: 'SwiftShader Device' }), 'low')
  assert.equal(detectAutoQuality({ maxTextureSize: 2048 }), 'low')
  assert.equal(detectAutoQuality({ coarse: true }), 'medium')
  assert.equal(detectAutoQuality({ cores: 3 }), 'medium')
  assert.equal(detectAutoQuality({ memory: 4, cores: 8 }), 'medium')
  assert.equal(detectAutoQuality({ gpuRenderer: 'Intel UHD Graphics 620', memory: 16, cores: 16 }), 'medium')
  assert.equal(detectAutoQuality({ gpuRenderer: 'NVIDIA GeForce RTX 4070', memory: 16, cores: 16, maxTextureSize: 16384 }), 'ultra')
  assert.equal(detectAutoQuality({ gpuRenderer: 'Apple M3 Pro', memory: 8, cores: 10, maxTextureSize: 16384 }), 'ultra')
  assert.equal(detectAutoQuality({ gpuRenderer: 'unknown gpu', memory: 8, cores: 8 }), 'high')
  assert.equal(detectAutoQuality({}), 'high')
  assert.equal(resolveQuality('auto', { coarse: true }), 'medium')
  assert.equal(resolveQuality('ultra', {}), 'ultra')
  assert.equal(resolveQuality('low', { gpuRenderer: 'RTX 4090' }), 'low')
})

test('five tiers scale resolution, shadows, MSAA, bloom, anisotropy and skyline from floor to ceiling', () => {
  const low1 = qualitySettings('low', 1)
  assert.equal(low1.pixelRatio, 1)
  assert.equal(low1.shadows, false)
  assert.equal(low1.composer, false)
  assert.equal(low1.bloom, false)
  assert.equal(low1.msaa, 0)
  assert.equal(low1.skyline, false)
  assert.equal(low1.anisotropy, 1)
  assert.equal(qualitySettings('low', 2).pixelRatio, 1)

  const med1 = qualitySettings('medium', 1)
  assert.equal(med1.pixelRatio, 1)
  assert.equal(med1.shadows, true)
  assert.equal(med1.shadowMapSize, 1024)
  assert.equal(med1.bloom, true)
  assert.equal(med1.skyline, true)
  assert.equal(qualitySettings('medium', 2).pixelRatio, 1.5)

  const high1 = qualitySettings('high', 1)
  assert.equal(high1.pixelRatio, 2)
  assert.equal(high1.shadows, true)
  assert.equal(high1.shadowMapSize, 2048)
  assert.equal(high1.msaa, 2)
  assert.equal(high1.bloomStrength, 0.24)
  assert.equal(high1.textureScale, 2)
  assert.equal(qualitySettings('high', 2).pixelRatio, 2.5)
  assert.equal(qualitySettings('high', 3).pixelRatio, 3)

  const ultra1 = qualitySettings('ultra', 1)
  assert.equal(ultra1.pixelRatio, 2.5)
  assert.equal(ultra1.shadowMapSize, 4096)
  assert.equal(ultra1.msaa, 4)
  assert.equal(ultra1.anisotropy, 16)
  assert.equal(ultra1.stars > high1.stars, true)
  assert.equal(ultra1.bloomStrength > high1.bloomStrength, true)
  assert.equal(low1.vignette, 0)
  assert.equal(low1.grain, 0)
  assert.equal(high1.vignette > 0, true)
  assert.equal(high1.grain > 0, true)
  assert.equal(ultra1.grain > high1.grain, true)
  assert.equal(ultra1.chroma > 0, true)
  assert.equal(qualitySettings('ultra', 2).pixelRatio, 3)
  assert.equal(qualitySettings('ultra', 3).pixelRatio, 4)
  assert.equal(qualitySettings('ultra', 2, { maxAnisotropy: 8 }).anisotropy, 8)
})

test('browser env maps touch, save-data, memory, cores and GL caps into auto inputs', () => {
  const env = qualityEnvFromBrowser(
    { deviceMemory: 4, hardwareConcurrency: 8, connection: { saveData: true }, gpu: {} },
    () => ({ matches: true }),
    true,
    { renderer: 'NVIDIA GeForce RTX 4070', vendor: 'Google Inc.', maxTextureSize: 16384, maxAnisotropy: 16, maxSamples: 4 },
  )
  assert.equal(env.coarse, true)
  assert.equal(env.saveData, true)
  assert.equal(env.memory, 4)
  assert.equal(env.cores, 8)
  assert.equal(env.webgl2, true)
  assert.equal(env.gpuClass, 'discrete')
  assert.equal(env.maxTextureSize, 16384)
  assert.equal(env.maxAnisotropy, 16)
  assert.equal(env.webgpu, true)
  assert.equal(resolveQuality('auto', env), 'low')

  const sw = qualityEnvFromBrowser({}, null, true, { renderer: 'SwiftShader Device (Subzero)' })
  assert.equal(sw.gpuClass, 'software')
  assert.equal(resolveQuality('auto', sw), 'low')
})

test('dynamic resolution steps down under load, recovers with headroom and clamps bounds', () => {
  assert.ok(Math.abs(smoothFrameMs(16.7, 33.4, 0.5) - 25.05) < 1e-9)
  assert.equal(dynamicResolutionStep(2, 25, { min: 1, max: 2 }), 1.8)
  assert.equal(dynamicResolutionStep(2, 19, { min: 1, max: 2 }), 1.95)
  assert.equal(dynamicResolutionStep(1.5, 16.7, { min: 1, max: 2 }), 1.5)
  assert.equal(dynamicResolutionStep(1.5, 13, { min: 1, max: 2 }), 1.53)
  assert.equal(dynamicResolutionStep(1.5, 10, { min: 1, max: 2 }), 1.56)
  assert.equal(dynamicResolutionStep(1, 30, { min: 1, max: 2 }), 1)
  assert.equal(dynamicResolutionStep(2, 8, { min: 1, max: 2 }), 2)
})

"""3D 赛场五档画质与性能策略：low 兜底、ultra 拉满、GPU 判定与 auto 动态分辨率。

纯函数行为由 `apps/web/test/arena3d-quality.test.mjs` 覆盖；这里锁住页面侧
真的把 GPU 探测、MSAA 后期、各向异性、ultra 档与动态分辨率接到渲染管线里。
"""

from __future__ import annotations

from pathlib import Path

WEB = Path(__file__).resolve().parents[3] / "apps" / "web"
SRC = WEB / "src"


def test_quality_module_exposes_five_tiers_gpu_detection_and_adaptive_step():
    src = (SRC / "arena3d-quality.js").read_text(encoding="utf-8")
    for needle in (
        "export const QUALITY_MODES = ['auto', 'low', 'medium', 'high', 'ultra']",
        "export const QUALITY_LEVELS = ['low', 'medium', 'high', 'ultra']",
        "export function classifyGpu",
        "export function detectAutoQuality",
        "export function qualitySettings",
        "export function smoothFrameMs",
        "export function dynamicResolutionStep",
        "swiftshader|llvmpipe|softpipe|software",
        "gpuClass === 'software'",
        "gpuClass === 'discrete'",
        "shadowMapSize: 4096",
        "msaa: 4",
        "anisotropy: Math.min(16, maxAniso)",
        "pixelRatio: Math.min(4, Math.max(2.5, ratio * 1.5))",
        "shadows: false",
        "composer: false",
    ):
        assert needle in src, needle


def test_arena3d_wires_gpu_probe_msaa_bloom_anisotropy_and_adaptive_resolution():
    js = (SRC / "arena3d.js").read_text(encoding="utf-8")
    for needle in (
        "const debug = gl.getExtension('WEBGL_debug_renderer_info')",
        "gl.getParameter(gl.MAX_TEXTURE_SIZE)",
        "WEBKIT_EXT_texture_filter_anisotropic",
        "qualityEnvFromBrowser(navigator, window.matchMedia ? window.matchMedia.bind(window) : null, hasWebgl2(), probeWebglCaps())",
        "new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: wantMsaa })",
        "bloomPass.strength = qualityProfile.bloomStrength",
        "bloomPass.radius = qualityProfile.bloomRadius",
        "bloomPass.threshold = qualityProfile.bloomThreshold",
        "renderer.toneMappingExposure = qualityProfile.exposure || 1.04",
        "setArenaTextureAnisotropy(qualityProfile.anisotropy)",
        "if (qualityMode === 'auto') adaptResolution(rawDt)",
        "adaptiveRatio = next",
        "stageHost.dataset.gpuClass = env.gpuClass || 'unknown'",
        "stageHost.dataset.msaa = String(qualityProfile.msaa || 0)",
        "gpuClass: gpuEnv.gpuClass",
        "fps: Number((1000 / Math.max(1, frameMsAvg)).toFixed(1))",
    ):
        assert needle in js, needle
    # low 必须保持直出且不启用后期，ultra 必须走 composer。
    assert "if (composer && qualityProfile.composer !== false && qualityLevel !== 'low') composer.render()" in js
    assert "else renderer.render(scene, camera)" in js


def test_textures_and_arena_shell_support_ultra_anisotropy_and_dust():
    textures = (SRC / "arena3d-textures.js").read_text(encoding="utf-8")
    assert "export const ARENA_TEXTURE_RANK = { low: 0, medium: 1, high: 2, ultra: 2 }" in textures
    assert "export function setArenaTextureAnisotropy" in textures
    shell = (SRC / "arena3d-arena.js").read_text(encoding="utf-8")
    assert "quality === 'ultra' ? 420" in shell


def test_quality_selector_has_ultra_labels_in_both_languages():
    i18n = (SRC / "i18n.js").read_text(encoding="utf-8")
    assert "'arena3d.quality.ultra': 'Quality: Ultra'" in i18n
    assert "'arena3d.quality.ultra': '画质：极致'" in i18n

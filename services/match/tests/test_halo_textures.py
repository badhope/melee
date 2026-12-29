"""环穹擂台高清贴图包契约：四类材质资产、法线/粗糙度/静态 AO 与画质分档。

真实渲染由 Chromium 实测覆盖；这里锁住素材是否齐全、尺寸/体积是否在预算内、
贴图包与 3D 材质是否真的接上，以及低画质是否保持程序化零采样回退。
"""

from __future__ import annotations

import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[3] / "apps" / "web"
SRC = WEB / "src"
ARENA_ASSETS = WEB / "assets" / "arena"

EXPECTED = {
    "brass-color.jpg": (1024, 1024),
    "brass-normal.jpg": (512, 512),
    "brass-roughness.jpg": (512, 512),
    "floor-color.jpg": (1536, 1536),
    "floor-normal.jpg": (1024, 1024),
    "floor-roughness.jpg": (1024, 1024),
    "floor-ao.jpg": (1024, 1024),
    "glass-etch.jpg": (512, 512),
    "glass-normal.jpg": (512, 512),
    "glass-roughness.jpg": (512, 512),
    "panel-etch.jpg": (512, 768),
    "panel-normal.jpg": (512, 768),
    "sky-panorama.jpg": (2048, 1024),
    "felt-color.jpg": (1024, 1024),
    "felt-normal.jpg": (1024, 1024),
    "felt-roughness.jpg": (1024, 1024),
    "wood-color.jpg": (1024, 1024),
    "wood-normal.jpg": (1024, 1024),
    "wood-roughness.jpg": (1024, 1024),
    "marble-color.jpg": (1024, 1024),
    "marble-normal.jpg": (1024, 1024),
    "marble-roughness.jpg": (1024, 1024),
}


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_halo_texture_pack_assets_exist_with_expected_dimensions_and_budget():
    from PIL import Image

    disk = sorted(p.name for p in ARENA_ASSETS.glob("*.jpg"))
    assert disk == sorted(EXPECTED)
    total = 0
    for name, size in EXPECTED.items():
        path = ARENA_ASSETS / name
        with Image.open(path) as im:
            assert im.size == size, f"{name} 尺寸为 {im.size}，期望 {size}"
            assert im.mode in {"RGB", "L"}
        assert path.stat().st_size < 600_000, f"{name} 单张超过 600KB，影响加载"
        total += path.stat().st_size
    assert total < 3_200_000, f"贴图包总计 {total} 字节，超出 3.2MB 预算"


def test_halo_texture_module_declares_manifest_tiers_and_pbr_application():
    src = read(SRC / "arena3d-textures.js")
    assert "export const ARENA_TEXTURE_FILES" in src
    assert "export const ARENA_TEXTURE_RANK" in src
    assert "export async function loadArenaTexturePack" in src
    assert "export function pickArenaTexture" in src
    assert "export function currentArenaTexture" in src
    assert "export function applyArenaMaps" in src
    assert "export function setArenaTexturePack" in src
    assert "export function setArenaTextureLevel" in src
    assert "export function setArenaTextureAnisotropy" in src
    assert "export function arenaTextureStatus" in src
    # 四类材质 + 法线 / 粗糙度 / 静态 AO。
    for key in (
        "brassColor", "brassNormal", "brassRough",
        "floorColor", "floorNormal", "floorRough", "floorAo",
        "glassEtch", "glassNormal", "glassRough",
        "panelEtch", "panelNormal",
        "skyPanorama", "feltColor", "feltNormal", "feltRough",
        "woodColor", "woodNormal", "woodRough",
        "marbleColor", "marbleNormal", "marbleRough",
    ):
        assert f"{key}:" in src, f"manifest 缺少 {key}"
    for file_name in EXPECTED:
        assert file_name in src, f"manifest 未引用 {file_name}"
    # low 档不应用任何贴图，medium 起才启用；高画质用全部 22 张。
    assert "tier: 1" in src and "tier: 2" in src
    assert "tier: 0" not in src
    assert "SRGBColorSpace" in src and "NoColorSpace" in src
    assert "texture.channel = 0" in src
    assert "shared: true" in src
    assert "texture.repeat.set(24, 1)" in src
    assert "material.normalMap = normal" in src
    assert "material.roughnessMap = rough" in src
    assert "material.aoMap = ao" in src
    assert "https://" not in src and "http://" not in src
    # 主题门禁之外再兜底一次：新模块不写死颜色字面量。
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", src)
    assert not re.search(r"rgba?\(", src)


def test_halo_textures_are_wired_into_shell_pods_and_arena_lifecycle():
    shell = read(SRC / "arena3d-arena.js")
    assert "from './arena3d-textures.js'" in shell
    assert "applyArenaMaps, pickArenaTexture" in shell
    assert "export function createHaloArena({ css, quality = 'high', textures = undefined })" in shell
    for needle in (
        "color: 'brassColor', normal: 'brassNormal', roughness: 'brassRough'",
        "color: 'floorColor', normal: 'floorNormal', roughness: 'floorRough', ao: 'floorAo'",
        "normal: 'glassNormal', roughness: 'glassRough'",
        "railEtch",
        "pickArenaTexture(textures === undefined ? undefined : textures, quality, 'glassEtch')",
    ):
        assert needle in shell, f"arena3d-arena 缺少 {needle}"

    models = read(SRC / "arena3d-models.js")
    assert "applyArenaMaps, currentArenaTexture" in models
    assert "currentArenaTexture('panelEtch')" in models
    assert "monolithTexture" in models and "ctx.scale(scale, scale)" in models
    assert "applyArenaMaps(slabMat, { normal: 'panelNormal'" in models
    assert "color: 'floorColor', normal: 'floorNormal', roughness: 'floorRough'" in models
    assert "color: 'brassColor', normal: 'brassNormal', roughness: 'brassRough'" in models
    assert "ctx.globalCompositeOperation = 'lighter'" in models
    assert "ctx.globalCompositeOperation = 'multiply'" in models
    # 图案合进动态 Canvas 后，选手舱不再额外挂透明平面。
    pod = models.split("export function createArenaPod", 1)[1]
    assert "PlaneGeometry(1.72, 2.2)" not in pod

    js = read(SRC / "arena3d.js")
    assert "loadArenaTexturePack, setArenaTexturePack, setArenaTextureLevel, setArenaTextureAnisotropy, arenaTextureStatus, applyArenaMaps" in js
    assert "const texturesDisabled = ['0', 'off', 'false'].includes(String(params.get('textures') || '').toLowerCase())" in js
    assert "arenaTexturePack = await Promise.race([" in js
    assert "mountArenaShell()" in js
    assert "setArenaTexturePack(arenaTexturePack, qualityLevel)" in js
    assert "setArenaTextureLevel(qualityLevel)" in js
    assert "get textures()" in js and "arenaTextureStatus()" in js
    # low 档只加载/使用程序化回退，切档重建外壳时保留共享贴图。
    assert "arenaShell.dispose?.()" in js


def test_halo_texture_assets_are_served_same_origin(client):
    response = client.get("/assets/arena/floor-color.jpg")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/jpeg")
    assert len(response.content) > 100_000
    # 贴图走同源静态文件，CSP 的 img-src 'self' 已覆盖，不需要放开外域。
    csp = client.get("/arena3d.html").headers["content-security-policy"]
    assert "img-src 'self' data:" in csp


def test_arena_sky_backdrop_pbr_tables_and_physics_are_wired():
    """v2.3 / v2.7：全景天空只做 PMREM 环境反射（背景留给 CSS 演播室），毛毡/木纹桌面贴图与物理仍保留。"""
    textures = read(SRC / "arena3d-textures.js")
    for needle in (
        "panoramic: true", "tile: true",
        "EquirectangularReflectionMapping", "generateMipmaps = false",
        "texture.repeat.set(2, 2)", "texture.anisotropy = 8",
    ):
        assert needle in textures, needle
    models = read(SRC / "arena3d-models.js")
    for needle in (
        "color: 'woodColor', normal: 'woodNormal', roughness: 'woodRough'",
        "color: 'feltColor', normal: 'feltNormal', roughness: 'feltRough'",
        "normal: 'feltNormal', roughness: 'feltRough'",
    ):
        assert needle in models, needle
    arena = read(SRC / "arena3d.js")
    for needle in (
        "new THREE.PMREMGenerator(renderer)",
        "scene.background = null",
        "scene.environment = arenaEnvTexture",
        "new EffectComposer(renderer, target)",
        "new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: wantMsaa })",
        "new UnrealBloomPass(",
        "new OutputPass()",
        "scene.backgroundRotation",
        "stepArenaPhysics",
        "createBounce", "createShockwave", "createSpring",
        "from './arena3d-physics.js'",
    ):
        assert needle in arena, needle
    physics = read(SRC / "arena3d-physics.js")
    for fn in ("createSpring", "stepSpring", "springSettled", "createBounce", "stepBounce", "createShockwave", "stepShockwave"):
        assert f"export function {fn}" in physics, fn
    mini = read(SRC / "mini-stage.js")
    for needle in ("felt-color.jpg", "wood-color.jpg", "sky-panorama.jpg", "PMREMGenerator", "EquirectangularReflectionMapping"):
        assert needle in mini, needle

"""Melee Studio 远景微缩城市：复用自有开源项目中的 Kenney CC0 GLB + 官方 GLTFLoader。

真实渲染由 Chromium 截图覆盖；这里锁住模型与许可证齐全、GLTFLoader vendor 完整、
舞台与首页迷你舞台真的接上，并且低画质/加载失败不会阻塞主场景。
"""

from __future__ import annotations

import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[3] / "apps" / "web"
SRC = WEB / "src"
MODELS = WEB / "assets" / "arena" / "models"
CITY = MODELS / "kenney-city-kit"
TREES = MODELS / "kenney-nature-kit"

CITY_FILES = (
    "building-d.glb",
    "building-k.glb",
    "building-skyscraper-a.glb",
    "building-skyscraper-b.glb",
    "building-skyscraper-c.glb",
    "building-skyscraper-d.glb",
    "building-skyscraper-e.glb",
)
TREE_FILES = ("tree-default.glb", "tree-pine-a.glb")


def test_kenney_cc0_models_and_licenses_are_checked_in():
    for name in CITY_FILES:
        path = CITY / name
        assert path.is_file(), f"缺少城市模型 {name}"
        assert path.read_bytes()[:4] == b"glTF", f"{name} 不是合法 GLB"
        assert path.stat().st_size > 50_000, f"{name} 体积异常（疑似空文件）"
    for name in TREE_FILES:
        path = TREES / name
        assert path.is_file(), f"缺少树木模型 {name}"
        assert path.read_bytes()[:4] == b"glTF", f"{name} 不是合法 GLB"
    colormap = CITY / "Textures" / "colormap.png"
    assert colormap.is_file() and colormap.stat().st_size > 2_000, "缺失 Kenney 共享贴图 Textures/colormap.png"
    city_license = (CITY / "License.txt").read_text(encoding="utf-8")
    tree_license = (TREES / "License.txt").read_text(encoding="utf-8")
    assert "Kenney" in city_license and "Creative Commons Zero" in city_license and "CC0" in city_license
    assert "Kenney" in tree_license and "CC0" in tree_license


def test_gltf_loader_is_vendored_with_its_local_dependencies():
    addons = WEB / "vendor" / "three" / "addons"
    loader = addons / "loaders" / "GLTFLoader.js"
    assert loader.is_file()
    source = loader.read_text(encoding="utf-8")
    assert "class GLTFLoader" in source and "GLTFLoader: Couldn" in source and "load texture" in source
    assert "from '../utils/BufferGeometryUtils.js'" in source
    assert "from '../utils/SkeletonUtils.js'" in source
    assert (addons / "utils" / "BufferGeometryUtils.js").is_file()
    assert (addons / "utils" / "SkeletonUtils.js").is_file()
    assert (WEB / "vendor" / "three" / "LICENSE").is_file()
    license_text = (WEB / "vendor" / "three" / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in license_text and "three.js authors" in license_text


def test_skyline_module_loads_official_gltf_and_tints_models_with_tokens():
    source = (SRC / "arena3d-skyline.js").read_text(encoding="utf-8")
    for needle in (
        "import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'",
        "export function createStudioSkyline",
        "quality === 'low'",
        "compact",
        "building-skyscraper-d.glb",
        "building-skyscraper-e.glb",
        "tree-pine-a.glb",
        "new GLTFLoader()",
        "emissiveMap",
        "--a3-skyline-facade",
        "kenney-city-kit/",
        "kenney-nature-kit/",
    ):
        assert needle in source, needle
    # JS 不写死颜色：天际线颜色全部来自 theme.css 的 --a3-skyline-* 令牌。
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", source), "arena3d-skyline.js 出现了硬编码颜色"


def test_stage_and_mini_stage_use_skyline_and_dispose_it():
    arena = (SRC / "arena3d-arena.js").read_text(encoding="utf-8")
    assert "import { createStudioSkyline } from './arena3d-skyline.js'" in arena
    assert "const skyline = createStudioSkyline({ css, quality })" in arena
    assert "group.add(skyline.group)" in arena
    assert "skyline.dispose()" in arena

    mini = (SRC / "mini-stage.js").read_text(encoding="utf-8")
    assert "import { createStudioSkyline } from './arena3d-skyline.js'" in mini
    assert "compact: true" in mini
    assert "skyline.ready.then" in mini, "reduced-motion 下异步模型载入后必须补一帧 renderOnce"
    assert "skyline.dispose()" in mini

    for page in ("index.html", "watch.html"):
        html = (WEB / page).read_text(encoding="utf-8")
        assert 'type="importmap"' in html, f"{page} 缺少 importmap，GLTFLoader 无法解析 three"
        assert 'three/addons/' in html


def test_skyline_tokens_live_in_global_theme():
    theme = (SRC / "theme.css").read_text(encoding="utf-8")
    for token in ("--a3-skyline-facade:", "--a3-skyline-a:", "--a3-skyline-tree:", "--a3-skyline-trunk:"):
        assert token in theme, token

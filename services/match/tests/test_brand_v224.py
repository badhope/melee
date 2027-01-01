"""v2.24.0 品牌门面守卫：十语言 README、重拍画廊、动态演示与旧素材清理。

这些断言把"发版门面"变成可执行契约：README 引用的每一张图都必须真实存在，
十份 README 必须能互相切换，GIF 必须是多帧动图，旧截图/旧脚本/旧品牌图不得回流。
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]

LANGS = [
    "README.md",
    "README.zh-CN.md",
    "README.zh-TW.md",
    "README.ja.md",
    "README.ko.md",
    "README.es.md",
    "README.fr.md",
    "README.de.md",
    "README.pt-BR.md",
    "README.ru.md",
]

SHOTS = [
    "01-home.png",
    "02-watch.png",
    "03-arena3d-chess.jpg",
    "04-arena3d-poker.jpg",
    "05-consult3d.jpg",
    "06-eval-board.png",
    "07-webcoding.png",
    "08-recap.png",
    "09-season.png",
    "10-director.png",
    "11-mobile-home.png",
    "12-mobile-watch.png",
]

LIVE = "https://melee.83.229.127.54.nip.io"


def _readme_links(text: str) -> list[str]:
    links = re.findall(r"\]\(([^)\s]+)\)", text)
    links += re.findall(r'(?:src|href)="([^"]+)"', text)
    return links


def test_ten_readmes_are_linked_from_each_other():
    for name in LANGS:
        path = ROOT / name
        assert path.is_file(), f"缺少 {name}"
        text = path.read_text(encoding="utf-8")
        for other in LANGS:
            assert other in text, f"{name} 缺少语言切换链接 {other}"
        assert LIVE in text, f"{name} 没有在线演示入口"
        assert "docs/assets/readme-hero-en.png" in text or "docs/assets/readme-hero-zh.png" in text
        assert "docs/video/demo-en.gif" in text or "docs/video/demo-zh.gif" in text


def test_readme_local_links_resolve_and_avoid_legacy_assets():
    legacy = ("docs/assets/readme-hero.png", "docs/assets/social-card.png", "docs/screenshots/en/19-", "docs/screenshots/en/20-")
    for name in LANGS:
        text = (ROOT / name).read_text(encoding="utf-8")
        for bad in legacy:
            assert bad not in text, f"{name} 仍引用旧素材 {bad}"
        for link in _readme_links(text):
            if link.startswith(("http://", "https://", "#", "mailto:", "data:")):
                continue
            target = link.split("#", 1)[0].split("?", 1)[0]
            if not target:
                continue
            assert (ROOT / target).exists(), f"{name} 的本地链接不存在：{link}"


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_gallery_has_twelve_real_shots(lang):
    from PIL import Image

    out = ROOT / "docs" / "screenshots" / lang
    assert sorted(p.name for p in out.iterdir() if p.is_file()) == sorted(SHOTS)
    for name in SHOTS:
        path = out / name
        size = path.stat().st_size
        assert size > 15_000, f"{path} 太小，疑似空白截图"
        assert size < 1_500_000, f"{path} 过大，不适合公开仓库"
        raw = path.read_bytes()[:8]
        if name.endswith(".jpg"):
            assert raw[:2] == b"\xff\xd8", f"{path} 不是 JPEG"
        else:
            assert raw == b"\x89PNG\r\n\x1a\n", f"{path} 不是 PNG"
        with Image.open(path) as img:
            w, h = img.size
        if "mobile" in name:
            assert 300 <= w <= 500, f"{path} 不是移动端视口（宽 {w}）"
        else:
            assert w >= 1200, f"{path} 不是高分辨率桌面截图（宽 {w}）"


def test_brand_assets_and_motion_are_present_and_valid():
    from PIL import Image

    assets = ROOT / "docs" / "assets"
    expected_sizes = {
        "readme-hero-en.png": (1600, 720),
        "readme-hero-zh.png": (1600, 720),
        "social-card-en.png": (1280, 640),
        "social-card-zh.png": (1280, 640),
    }
    for name, size in expected_sizes.items():
        path = assets / name
        assert path.is_file(), f"缺少品牌图 {name}"
        with Image.open(path) as img:
            assert img.size == size, f"{name} 尺寸 {img.size} != {size}"
    assert (assets / "architecture.svg").is_file()

    video = ROOT / "docs" / "video"
    for lang in ("en", "zh"):
        gif = video / f"demo-{lang}.gif"
        mp4 = video / f"demo-{lang}.mp4"
        assert gif.is_file() and mp4.is_file(), f"缺少 demo-{lang} 动图或视频"
        assert 300_000 < gif.stat().st_size < 12_000_000, "GIF 体积异常"
        assert mp4.stat().st_size > 80_000, "MP4 体积异常"
        with Image.open(gif) as img:
            frames = getattr(img, "n_frames", 1)
            assert frames >= 30, f"{gif.name} 只有 {frames} 帧，不像动图"
            assert img.size[0] >= 640


def test_legacy_assets_scripts_and_references_are_gone():
    assert not (ROOT / "scripts" / "capture_screenshots.py").exists()
    assert not (ROOT / "scripts" / "make_social_card.py").exists()
    assert not (ROOT / "docs" / "assets" / "readme-hero.png").exists()
    assert not (ROOT / "docs" / "assets" / "social-card.png").exists()
    # 旧命名（20 张一套）的截图不得残留
    for lang in ("en", "zh"):
        for old in ("19-arena3d.png", "20-coach-3d.png", "10-arena3d.png"):
            assert not (ROOT / "docs" / "screenshots" / lang / old).exists()

    active_docs = [ROOT / "docs" / "README.md", ROOT / "docs" / "zh-CN" / "README.md", ROOT / "docs" / "BRAND.md", ROOT / "docs" / "zh-CN" / "BRAND.md", ROOT / "docs" / "screenshots" / "README.md"]
    for doc in active_docs:
        text = doc.read_text(encoding="utf-8")
        assert "assets/readme-hero.png" not in text, f"{doc} 仍引用旧头图"
        assert "assets/social-card.png" not in text, f"{doc} 仍引用旧社交卡"
    shots_doc = (ROOT / "docs" / "screenshots" / "README.md").read_text(encoding="utf-8")
    for name in SHOTS:
        assert name in shots_doc
    brand = (ROOT / "docs" / "BRAND.md").read_text(encoding="utf-8")
    for name in LANGS[1:]:
        assert name in brand
    for doc in active_docs[:2]:
        text = doc.read_text(encoding="utf-8")
        # 两个文档索引都链到另外 8 种语言的根 README；中英文入口互相链到各自的文档首页
        for name in LANGS[2:]:
            assert name in text, f"{doc} 的文档索引缺少 {name}"
    assert "zh-CN/README.md" in active_docs[0].read_text(encoding="utf-8")
    assert "../README.md" in active_docs[1].read_text(encoding="utf-8")


def test_version_2_24_0_is_consistent_across_docs():
    from services.match.version import APP_VERSION

    assert APP_VERSION == "2.24.0"
    for rel in ("CHANGELOG.md", "docs/zh-CN/CHANGELOG.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert text.split("## [", 1)[1].startswith("2.24.0]"), f"{rel} 顶部不是 2.24.0"
        assert "2.24.0" in text and "demo-en.gif" in text
    for rel in ("docs/ROADMAP.md", "docs/zh-CN/ROADMAP.md"):
        assert "### 2.24.0 — " in (ROOT / rel).read_text(encoding="utf-8")
    for rel in ("docs/STATUS.md", "docs/zh-CN/STATUS.md"):
        assert "2.24.0" in (ROOT / rel).read_text(encoding="utf-8")
    assert (ROOT / "docs" / "archive" / "plans" / "2027-01-01-v2.24-brand-launch-plan.md").is_file()

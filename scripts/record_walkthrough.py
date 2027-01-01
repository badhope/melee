#!/usr/bin/env python
"""录制 README 动态演示图（GIF + MP4，真实浏览器，真实数据）。

约 24 秒短片：首页 → 国际象棋观战回放 → 3D 赛场环绕 → 3D 联合会诊演播 →
评测榜 → Web Coding Arena。Playwright 以 1280×720 录 WebM，ffmpeg 转成
H.264 mp4 与调色板优化 GIF；不剪辑、不加假字幕，画面都是服务真实返回。

前置同 capture_gallery.py：真实服务、演示数据、评测/会诊数据与会话 Cookie。

    MELEE_COOKIE="melee_session=..." python scripts/record_walkthrough.py \\
      --api http://127.0.0.1:8123 --lang en --consultation con_xxx
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from _harness import api_get as get  # noqa: E402
from _harness import api_post as post  # noqa: E402
from _harness import wait_finished  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

OUT = ROOT / "docs" / "video"
CHROMIUM = "/usr/local/bin/chromium"


def _ensure_ffmpeg_path() -> None:
    """Playwright 自带录屏需要它自己版本的 ffmpeg；本机预装目录可能落后。

    在多个 browsers 目录里挑 ffmpeg 版本号最高的一个作为 PLAYWRIGHT_BROWSERS_PATH，
    避免只因为预装目录的 ffmpeg 版本旧而录不了屏（Chromium 仍走显式可执行路径）。
    """
    roots = [path for path in (os.environ.get("PLAYWRIGHT_BROWSERS_PATH", ""), str(Path.home() / ".cache" / "ms-playwright"), "/opt/vm/preinstall/ms-playwright") if path]
    best: tuple[int, str] | None = None
    for root in roots:
        for candidate in Path(root).glob("ffmpeg-*"):
            if (candidate / "ffmpeg-linux").is_file():
                try:
                    version = int(candidate.name.split("-", 1)[1])
                except ValueError:
                    continue
                if best is None or version > best[0]:
                    best = (version, root)
    if best is not None:
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = best[1]


def _launch(p):
    args = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
    if Path(CHROMIUM).exists():
        return p.chromium.launch(executable_path=CHROMIUM, args=args)
    return p.chromium.launch(args=args)


def _inject_cookie(context, api: str) -> None:
    raw = os.environ.get("MELEE_COOKIE", "").strip()
    for part in raw.split(";"):
        if "=" not in part:
            continue
        name, value = part.strip().split("=", 1)
        context.add_cookies([{"name": name, "value": value, "url": api}])


def _pick(api: str, game: str) -> str:
    items = get(api, "/archive?limit=100")["items"]
    for item in items:
        if item["game"] == game and item["status"] == "ended":
            return item["matchId"]
    raise RuntimeError(f"缺少已结束的 {game} 对局；先运行 seed_demo.py")


def _ensure_webcoding(api: str, lang: str) -> str:
    created = post(
        api,
        "/matches",
        {
            "game": "web-coding",
            "seed": 2027,
            "players": [{"id": n, "delayMs": 70} for n in ("Claude Opus 5", "GPT-6 Astra", "Gemini 3.5 Flash")],
        },
        lang=lang,
    )
    wait_finished(api, created["matchId"], timeout=90)
    return created["matchId"]


def _ensure_live(api: str, lang: str) -> str:
    for item in get(api, "/archive?limit=10&status=live")["items"]:
        return item["matchId"]
    name_a, name_b = ("Atlas", "Nova") if lang == "en" else ("灰隼", "砚台")
    created = post(
        api,
        "/matches",
        {
            "game": "twenty-questions",
            "seed": 2027,
            "maxQuestions": 21,
            "players": [{"id": name_a, "delayMs": 9000}, {"id": name_b, "delayMs": 9000}],
        },
        lang=lang,
    )
    return created["matchId"]


def main() -> int:
    parser = argparse.ArgumentParser(description="录制 README 动态演示图")
    parser.add_argument("--api", default="http://127.0.0.1:8123")
    parser.add_argument("--lang", choices=["en", "zh"], default="en")
    parser.add_argument("--consultation", required=True)
    parser.add_argument("--out-dir", default=str(OUT))
    args = parser.parse_args()
    api = args.api.rstrip("/")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    chess = _pick(api, "chess")
    webcoding = _ensure_webcoding(api, args.lang)
    _ensure_live(api, args.lang)

    def url(path: str) -> str:
        joiner = "&" if "?" in path else "?"
        return f"{api}/{path}{joiner}lang={args.lang}"

    video_dir = Path(tempfile.mkdtemp(prefix="melee-demo-"))
    gif_path = out_dir / f"demo-{args.lang}.gif"
    mp4_path = out_dir / f"demo-{args.lang}.mp4"
    marks: list[tuple[float, float]] = []
    try:
        _ensure_ffmpeg_path()
        with sync_playwright() as p:
            browser = _launch(p)
            context = browser.new_context(
                viewport={"width": 1280, "height": 720},
                record_video_dir=str(video_dir),
                record_video_size={"width": 1280, "height": 720},
            )
            _inject_cookie(context, api)
            t0 = time.monotonic()
            page = context.new_page()
            page.set_default_timeout(60000)

            def now() -> float:
                return time.monotonic() - t0

            # 01 首页：等迷你舞台与 KPI 真正就绪，再滚动露出直播卡与赛事库
            page.goto(url(""), wait_until="networkidle")
            page.wait_for_function(
                """() => { const b = document.querySelector('#kpis .kpi b');
                return b && b.textContent.trim() !== '—' && document.querySelector('[data-stage3d="ready"]'); }""",
                timeout=60000,
            )
            page.wait_for_timeout(700)
            started = now()
            page.evaluate("window.scrollTo({ top: 380, behavior: 'smooth' })")
            page.wait_for_timeout(2200)
            marks.append((started, now()))

            # 02 观战：拖动回放进度，棋盘随事件流变化
            page.goto(url(f"watch.html?match={chess}"), wait_until="networkidle")
            page.wait_for_selector("#scrub")
            page.wait_for_timeout(700)
            started = now()
            page.evaluate(
                """() => { const s = document.getElementById('scrub');
                s.value = String(Math.floor(Number(s.max) * 0.35));
                s.dispatchEvent(new Event('input')); }"""
            )
            page.wait_for_timeout(750)
            page.evaluate(
                """() => { const s = document.getElementById('scrub');
                s.value = String(Math.floor(Number(s.max) * 0.8));
                s.dispatchEvent(new Event('input')); }"""
            )
            page.wait_for_timeout(1250)
            marks.append((started, now()))

            # 03 3D 赛场：等加载层消失再录制自动环绕（加载等待不进成片）
            page.goto(url(f"arena3d.html?match={chess}&quality=high"), wait_until="domcontentloaded")
            page.wait_for_function(
                "() => { const l = document.getElementById('a3Loading'); return l && l.hidden && window.__arena3dDebug && window.__arena3dDebug.viewState.events > 0; }",
                timeout=120000,
            )
            page.wait_for_timeout(1400)
            started = now()
            page.click("#a3Auto")
            page.wait_for_timeout(3400)
            marks.append((started, now()))

            # 04 3D 联合会诊演播：等讲台与首帧绘制完成，再自动环绕
            page.goto(url(f"consult3d.html?consultation={args.consultation}&quality=high"), wait_until="domcontentloaded")
            page.wait_for_function(
                "() => { const d = window.__consult3dDebug; return d && d.pods >= 2 && d.status === 'completed' && d.drawCalls > 0; }",
                timeout=120000,
            )
            page.wait_for_timeout(1200)
            started = now()
            page.click("#c3Auto")
            page.wait_for_timeout(3000)
            marks.append((started, now()))

            # 05 评测榜
            page.goto(url("eval.html"), wait_until="networkidle")
            page.wait_for_function(
                "() => { const b = document.getElementById('evKpiModels'); return b && b.textContent.trim() !== '—' && document.querySelectorAll('#evBoardList > *').length >= 2; }"
            )
            page.wait_for_timeout(900)
            started = now()
            page.wait_for_timeout(2000)
            marks.append((started, now()))

            # 06 Web Coding Arena：先看三栏并排，再点开作品预览
            page.goto(url(f"webcoding.html?match={webcoding}"), wait_until="networkidle")
            page.wait_for_function("() => document.querySelectorAll('#wcGrid > *').length >= 2")
            page.wait_for_timeout(900)
            started = now()
            page.wait_for_timeout(900)
            inspect = page.locator(".wcInspect").first
            if inspect.count() and inspect.is_visible():
                inspect.click()
                page.wait_for_timeout(2100)
            marks.append((started, now()))

            context.close()
            browser.close()

        duration_end = now()
        webm = sorted(video_dir.glob("*.webm"), key=lambda path: path.stat().st_mtime)[-1]
        ffmpeg = shutil.which("ffmpeg")
        ffprobe = shutil.which("ffprobe")
        if not ffmpeg:
            print("没有 ffmpeg，无法转码", file=sys.stderr)
            return 1

        raw_duration = duration_end
        if ffprobe:
            probe = subprocess.run(
                [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(webm)],
                capture_output=True, text=True, check=True,
            )
            raw_duration = float(probe.stdout.strip() or duration_end)
        # Playwright 的 WebM 从首帧开始计时；按实际视频时长与墙钟时长的比例校正标记
        scale = raw_duration / duration_end if duration_end > 0 and 0.5 < raw_duration / duration_end < 2 else 1.0
        clips = []
        for start, end in marks:
            a = max(0.0, start * scale)
            b = min(raw_duration - 0.04, end * scale)
            if b - a > 0.3:
                clips.append((a, b))
        if not clips:
            print("没有可用的录制片段", file=sys.stderr)
            return 1

        parts = []
        for index, (a, b) in enumerate(clips):
            parts.append(f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS[v{index}]")
        concat = "".join(f"[v{index}]" for index in range(len(clips))) + f"concat=n={len(clips)}:v=1:a=0[vout]"
        subprocess.run(
            [
                ffmpeg, "-y", "-loglevel", "error", "-i", str(webm),
                "-filter_complex", ";".join(parts) + ";" + concat, "-map", "[vout]",
                "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", "-an", str(mp4_path),
            ],
            check=True,
        )
        filters = (
            "fps=10,scale=900:-1:flags=lanczos,split[a][b];"
            "[a]palettegen=max_colors=128:stats_mode=diff[p];"
            "[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle"
        )
        subprocess.run(
            [ffmpeg, "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", filters, "-loop", "0", str(gif_path)],
            check=True,
        )
    finally:
        shutil.rmtree(video_dir, ignore_errors=True)

    print(f"GIF 写入 {gif_path}")
    print(f"MP4 写入 {mp4_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

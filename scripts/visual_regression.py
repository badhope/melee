#!/usr/bin/env python3
"""Visual regression for stable pages in en/zh x light/dark.

Usage:
  python scripts/visual_regression.py --update   # regenerate committed baseline
  python scripts/visual_regression.py            # compare against baseline
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from _harness import launch_browser, start_server, stop_process, wait_health  # noqa: E402

BASELINE_DIR = ROOT / "docs" / "visual-baseline"
SHOTS = [
    ("home-en-light", "index.html", "en", "light"),
    ("home-zh-light", "index.html", "zh", "light"),
    ("home-en-dark", "index.html", "en", "dark"),
    ("watch-en-dark", "watch.html?match={match}", "en", "dark"),
]
DIFF_THRESHOLD = 0.012


def _post(base: str, path: str, body: dict):
    req = urllib.request.Request(
        base + path, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def _get(base: str, path: str):
    with urllib.request.urlopen(base + path, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def diff_ratio(path_a: Path, path_b: Path) -> float:
    a = Image.open(path_a).convert("RGB")
    b = Image.open(path_b).convert("RGB")
    if a.size != b.size:
        return 1.0
    diff = ImageChops.difference(a, b).convert("L")
    # Ignore tiny anti-aliasing noise, measure pixels changed by more than 12/255.
    mask = diff.point(lambda value: 255 if value > 12 else 0)
    changed = sum(1 for value in mask.getdata() if value)
    return changed / float(a.width * a.height)


def capture(base: str, out_dir: Path, match_id: str) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    with launch_browser_ctx() as (browser, page):
        for name, template, lang, theme in SHOTS:
            path = template.format(match=match_id)
            sep = "&" if "?" in path else "?"
            page.goto(f"{base}/{path}{sep}lang={lang}&theme={theme}", wait_until="networkidle")
            # 首页 KPI 由 /stats 异步填充；等占位符消失再截，避免服务器稍慢时把
            # “—” 截进基线，导致同一份代码两次截图被判成视觉回归。
            try:
                page.wait_for_function(
                    "() => { const k = document.querySelector('#kpis .kpi b'); return !k || k.textContent.trim() !== '—'; }",
                    timeout=15000,
                )
            except Exception:  # noqa: BLE001 - 非首页或数据服务失败时仍按原节奏截图
                pass
            page.wait_for_timeout(700)
            target = out_dir / f"{name}.png"
            page.screenshot(path=str(target), clip={"x": 0, "y": 0, "width": 1440, "height": 900})
            paths.append(target)
    return paths


class launch_browser_ctx:
    def __enter__(self):
        self._pw = None
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        browser = launch_browser(self._pw)
        # 3D 首页舞台有自动旋转/落桌动画；按系统“减弱动效”静态帧截图，
        # 对比的是版式与真实材质，而不是两次采样恰好停在第几帧。
        page = browser.new_page(viewport={"width": 1440, "height": 900}, color_scheme="light", reduced_motion="reduce")
        self._browser = browser
        return browser, page

    def __exit__(self, *exc):
        try:
            self._browser.close()
        finally:
            self._pw.stop()
        return False


def compare(current_dir: Path, baseline_dir: Path) -> list[str]:
    problems: list[str] = []
    for name, *_ in SHOTS:
        baseline = baseline_dir / f"{name}.png"
        current = current_dir / f"{name}.png"
        if not baseline.is_file():
            problems.append(f"missing baseline {name}.png")
            continue
        if not current.is_file():
            problems.append(f"missing capture {name}.png")
            continue
        ratio = diff_ratio(baseline, current)
        if ratio > DIFF_THRESHOLD:
            problems.append(f"{name}: {ratio * 100:.2f}% pixels changed (threshold {DIFF_THRESHOLD * 100:.2f}%)")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--update", action="store_true")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    import socket
    import tempfile

    if args.port:
        port = args.port
    else:
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
    base = f"http://127.0.0.1:{port}"
    db = Path(tempfile.gettempdir()) / f"melee-visual-{port}.db"
    proc = start_server(port, str(db), extra_env={"MELEE_SCHEDULE": "off"})
    try:
        wait_health(base, timeout=30)
        match_id = _post(base, "/matches", {"game": "tic-tac-toe", "seed": 5, "players": [{"id": "A"}, {"id": "B"}]})["matchId"]
        deadline = time.time() + 30
        while time.time() < deadline:
            _get(base, f"/matches/{match_id}/events")
            time.sleep(0.4)
            if _get(base, f"/matches/{match_id}/state").get("finished"):
                break
        current_dir = Path(args.out) if args.out else (BASELINE_DIR if args.update else Path(tempfile.gettempdir()) / f"melee-visual-current-{port}")
        capture(base, current_dir, match_id)
        if args.update:
            # A clean update must be deterministic: capture twice and require zero diff.
            again = Path(tempfile.gettempdir()) / f"melee-visual-again-{port}"
            capture(base, again, match_id)
            problems = compare(again, current_dir)
            for problem in problems:
                print("FAIL", problem, file=sys.stderr)
            print(f"visual baseline updated ({len(SHOTS)} shots) in {current_dir}")
            return 1 if problems else 0
        if not BASELINE_DIR.is_dir():
            print("FAIL visual baseline directory is missing; run with --update", file=sys.stderr)
            return 1
        problems = compare(current_dir, BASELINE_DIR)
        for problem in problems:
            print("FAIL", problem, file=sys.stderr)
        if not problems:
            print(f"visual regression ok ({len(SHOTS)} shots, zero unexpected diff)")
        return 1 if problems else 0
    finally:
        stop_process(proc)


if __name__ == "__main__":
    raise SystemExit(main())
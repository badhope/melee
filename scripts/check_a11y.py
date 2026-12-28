#!/usr/bin/env python3
"""Keyboard, screen-reader landmark and reduced-motion gate (Chromium)."""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from _harness import launch_browser, start_server, stop_process, wait_health  # noqa: E402

PAGES = ["index.html", "watch.html", "season.html", "recap.html", "director.html", "admin.html", "venues.html", "webcoding.html", "eval.html", "login.html"]


def _get(base: str, path: str):
    with urllib.request.urlopen(base + path, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def _post(base: str, path: str, body: dict):
    req = urllib.request.Request(
        base + path, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def audit_page(page, url: str, name: str) -> list[str]:
    problems: list[str] = []
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_timeout(500)
    if page.locator("h1").count() < 1:
        problems.append(f"{name}: missing h1")
    if page.locator("main, [role=main]").count() < 1:
        problems.append(f"{name}: missing main landmark")
    if page.locator("a.skip-link").count() < 1:
        problems.append(f"{name}: missing skip link")
    lang = page.evaluate("document.documentElement.lang")
    if not lang:
        problems.append(f"{name}: missing html lang")
    # Keyboard: first Tab must land on the skip link with a visible focus outline.
    page.keyboard.press("Tab")
    focused = page.evaluate("() => ({tag: document.activeElement?.tagName, cls: document.activeElement?.className || ''})")
    if not focused.get("cls") or "skip-link" not in str(focused.get("cls")):
        problems.append(f"{name}: first Tab does not focus the skip link ({focused})")
    outline = page.evaluate("() => getComputedStyle(document.activeElement).outlineStyle")
    if outline == "none":
        problems.append(f"{name}: focused skip link has no visible outline")
    # Buttons/links must have accessible text or aria-label.
    unnamed = page.evaluate("""() => [...document.querySelectorAll('button, a[href]')]
        .filter(el => el.offsetParent !== null && !el.hidden)
        .filter(el => !(el.innerText || '').trim() && !el.getAttribute('aria-label') && !el.getAttribute('title'))
        .slice(0, 3).map(el => el.id || el.className || el.tagName)""")
    if unnamed:
        problems.append(f"{name}: unnamed interactive controls {unnamed}")
    # Live regions exist on live/status pages.
    if name in {"watch.html", "director.html", "index.html"} and page.locator("[aria-live], [role=log], [role=status]").count() < 1:
        problems.append(f"{name}: no aria-live/status region")
    # Reduced motion must be respected via CSS media query in theme/watch CSS.
    reduced = page.evaluate("""() => [...document.styleSheets].some(sheet => {
        try { return [...sheet.cssRules].some(rule => rule.conditionText && rule.conditionText.includes('prefers-reduced-motion') && rule.cssRules && rule.cssRules.length) }
        catch { return false }
    })""")
    if not reduced:
        problems.append(f"{name}: no prefers-reduced-motion rule found")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    temp_proc = None
    base = args.api
    if not base:
        import socket
        import tempfile
        port = args.port or (lambda s: (s.bind(("127.0.0.1", 0)), s.getsockname()[1], s.close())[1])(socket.socket())
        db = Path(tempfile.gettempdir()) / f"melee-a11y-{port}.db"
        temp_proc = start_server(port, str(db))
        wait_health(f"http://127.0.0.1:{port}", timeout=30)
        base = f"http://127.0.0.1:{port}"
    problems: list[str] = []
    try:
        match_id = _post(base, "/matches", {"game": "tic-tac-toe", "seed": 3, "players": [{"id": "A"}, {"id": "B"}]})["matchId"]
        deadline = time.time() + 30
        while time.time() < deadline:
            _get(base, f"/matches/{match_id}/events")
            time.sleep(0.4)
            if _get(base, f"/matches/{match_id}/state").get("finished"):
                break
        with sync_playwright() as pw:
            browser = launch_browser(pw)
            page = browser.new_page(viewport={"width": 1280, "height": 860})
            page.emulate_media(reduced_motion="reduce")
            for name in PAGES:
                path = ROOT / "apps" / "web" / name
                if not path.exists():
                    continue
                url = base + "/" + name + (("?match=" + match_id) if name in {"watch.html", "recap.html"} else "")
                problems.extend(audit_page(page, url, name))
            browser.close()
    finally:
        if temp_proc is not None:
            stop_process(temp_proc)
    print(f"a11y RESULT {len(problems)} problems across {len(PAGES)} pages")
    for item in problems:
        print("  FAIL", item)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
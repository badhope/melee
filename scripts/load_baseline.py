#!/usr/bin/env python3
"""Reproducible load baseline: 8 concurrent matches + 32 SSE viewers.

Default duration is 300 seconds (5 minutes) per the 1.25 exit criteria; pass
--duration 20 for a quick local smoke run recorded separately.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import statistics
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from _harness import start_server, stop_process, wait_health  # noqa: E402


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


def run(port: int, duration: float, matches: int, viewers: int, out: Path) -> dict:
    db = Path(tempfile.gettempdir()) / f"melee-load-{port}.db"
    env = {"MELEE_QUOTA_MATCHES": "1000", "MELEE_SCHEDULE": "off", "MELEE_RATELIMIT": "off"}
    proc = start_server(port, str(db), extra_env=env)
    base = f"http://127.0.0.1:{port}"
    latencies: list[float] = []
    errors: list[str] = []
    lock = threading.Lock()
    stop = threading.Event()
    try:
        wait_health(base, timeout=30)
        created: list[str] = []
        for _ in range(matches):
            try:
                body = {
                    "game": "tic-tac-toe", "seed": int(time.time() * 1000) % 100000,
                    "players": [{"id": "A"}, {"id": "B", "delayMs": 80}],
                }
                created.append(_post(base, "/matches", body)["matchId"])
            except Exception as exc:  # noqa: BLE001
                with lock:
                    errors.append(f"create: {exc}")

        def viewer(match_id: str) -> None:
            url = base + f"/matches/{match_id}/stream?lang=en"
            while not stop.is_set():
                try:
                    request = urllib.request.Request(url, headers={"Accept": "text/event-stream"})
                    start = time.perf_counter()
                    with urllib.request.urlopen(request, timeout=15) as response:
                        response.readline()
                        elapsed = time.perf_counter() - start
                        with lock:
                            latencies.append(elapsed)
                except Exception as exc:  # noqa: BLE001
                    with lock:
                        errors.append(f"sse: {type(exc).__name__}")
                    time.sleep(0.5)

        threads = [
            threading.Thread(target=viewer, args=(created[i % len(created)],), daemon=True)
            for i in range(viewers)
        ] if created else []
        for thread in threads:
            thread.start()
        started = time.time()
        polls: list[float] = []
        cpu_samples: list[float] = []
        try:
            import resource
            cpu_prev = resource.getrusage(resource.RUSAGE_CHILDREN)
            wall_prev = time.monotonic()
        except Exception:  # noqa: BLE001
            cpu_prev = None
            wall_prev = started
        while time.time() - started < duration:
            t0 = time.perf_counter()
            try:
                _get(base, "/health")
                polls.append(time.perf_counter() - t0)
            except Exception as exc:  # noqa: BLE001
                with lock:
                    errors.append(f"health: {type(exc).__name__}")
            now_wall = time.monotonic()
            if cpu_prev is not None and now_wall - wall_prev >= 5:
                cpu_now = resource.getrusage(resource.RUSAGE_CHILDREN)
                cpu_delta = (cpu_now.ru_utime + cpu_now.ru_stime) - (cpu_prev.ru_utime + cpu_prev.ru_stime)
                cpu_samples.append(max(0.0, cpu_delta / max(0.001, now_wall - wall_prev) * 100 / max(1, os.cpu_count() or 1)))
                cpu_prev, wall_prev = cpu_now, now_wall
            time.sleep(0.5)
        stop.set()
        for thread in threads:
            thread.join(timeout=3)
        rss_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        report = {
            "schema": "melee.load-baseline.v1",
            "recordedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "durationSec": duration,
            "matches": matches,
            "viewers": viewers,
            "createdMatches": len(created),
            "sseSamples": len(latencies),
            "sseFirstByteMs": {
                "p50": round(statistics.median(latencies) * 1000, 1) if latencies else None,
                "p95": round(sorted(latencies)[max(0, int(len(latencies) * 0.95) - 1)] * 1000, 1) if latencies else None,
            },
            "healthMs": {
                "p50": round(statistics.median(polls) * 1000, 1) if polls else None,
                "p95": round(sorted(polls)[max(0, int(len(polls) * 0.95) - 1)] * 1000, 1) if polls else None,
            },
            "errors": len(errors),
            "errorSamples": errors[:5],
            "processRssKb": rss_kb,
            "cpuUtilizationPercent": round(statistics.mean(cpu_samples), 1) if cpu_samples else None,
            "hardware": {"platform": sys.platform, "cpuCount": os.cpu_count()},
            "thresholds": {"sseP95Ms": 2000, "healthP95Ms": 500, "errors": 0},
        }
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return report
    finally:
        stop_process(proc)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--duration", type=float, default=300.0)
    parser.add_argument("--matches", type=int, default=8)
    parser.add_argument("--viewers", type=int, default=32)
    parser.add_argument("--out", default=str(ROOT / "docs" / "benchmarks" / "load-1.25.json"))
    args = parser.parse_args()
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    report = run(port, args.duration, args.matches, args.viewers, Path(args.out))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["errors"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
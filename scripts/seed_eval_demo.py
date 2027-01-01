#!/usr/bin/env python
"""为截图/录屏生成真实的评测榜与联合会诊演示数据。

做法：在本地起若干假 OpenAI 兼容 HTTP 服务（只替代外部大模型供应商），
评测引擎、验证器、榜单、联合会诊与 3D 演播读取的真实数据库全部走正式 API。

前置：
    MELEE_AUTH=account MELEE_ALLOW_PRIVATE_ENDPOINTS=1 MELEE_SECRET_KEY=... \
      python scripts/serve.py --port 8123
    # 先注册并登录，把会话 Cookie 放进环境变量（脚本不会落盘凭据）：
    #   MELEE_COOKIE="melee_session=..." python scripts/seed_eval_demo.py --api http://127.0.0.1:8123

输出最后一行是 consultationId，可传给 capture_gallery.py / record_walkthrough.py。
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from _harness import api_get, api_post  # noqa: E402

from services.match.tests.test_evaluation import FakeModelServer, _answers_for  # noqa: E402

EVAL_SUITE = [
    ("GPT-6.3 Astra", "gpt-6.3-astra", "strong"),
    ("Claude Opus 5", "claude-opus-5", "moderate"),
    ("Qwen 3.5 Max", "qwen-3.5-max", "strong"),
    ("Gemini 3.5 Flash", "gemini-3.5-flash", "empty"),
]


def _start(servers: list, answers: dict, api_key: str = "sk-media-demo-0000000000") -> FakeModelServer:
    server = FakeModelServer(answers, api_key=api_key)
    server.__enter__()
    servers.append(server)
    return server


def _wait(get, path: str, done: set[str], timeout: float) -> dict:
    deadline = time.time() + timeout
    last: dict = {}
    while time.time() < deadline:
        last = get(path)
        if last.get("status") in done:
            return last
        if last.get("status") == "failed" and "failed" not in done:
            raise RuntimeError(f"{path} failed: {last.get('status')}")
        time.sleep(0.5)
    raise TimeoutError(f"timeout waiting {path}: {last.get('status')}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default="http://127.0.0.1:8123")
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args()
    api = args.api.rstrip("/")

    base = _answers_for(2027, None)
    strong = dict(base)
    moderate = {key: value for index, (key, value) in enumerate(base.items()) if index % 3 != 1}
    servers: list[FakeModelServer] = []
    try:
        models: dict[str, str] = {}
        for name, model, profile in EVAL_SUITE:
            answers = strong if profile == "strong" else moderate if profile == "moderate" else {}
            server = _start(servers, answers)
            created = api_post(
                api,
                "/eval/models",
                {"name": name, "baseUrl": server.url, "model": model, "apiKey": server.api_key, "protocol": "openai"},
            )
            models[name] = created["modelId"]
            print(f"model {name}: {created['modelId']}")

        pending: dict[str, str] = {}
        for index, (name, _model, _profile) in enumerate(EVAL_SUITE):
            run = api_post(
                api,
                "/eval/runs",
                {"modelId": models[name], "profile": "quick", "seed": 3000 + index, "submitToLeaderboard": True},
            )
            pending[name] = run["runId"]
        while pending:
            for name, run_id in list(pending.items()):
                detail = api_get(api, f"/eval/runs/{run_id}")
                if detail.get("status") in {"completed", "failed"}:
                    print(f"run {name}: {detail['status']} ({run_id})")
                    if detail["status"] == "failed":
                        raise RuntimeError(f"eval run {name} failed: {detail.get('error')}")
                    pending.pop(name)
            if pending:
                time.sleep(0.6)

        good_key = "sk-media-consult-good-0000"
        weak_key = "sk-media-consult-weak-0000"
        consultation_answers = _answers_for(7, ["incident-payments-timeout"])
        good = _start(servers, consultation_answers, api_key=good_key)
        weak = _start(servers, consultation_answers, api_key=weak_key)
        weak.scripts = {key: ["I cannot solve this incident."] for key in weak.scripts}
        good_model = api_post(
            api,
            "/eval/models",
            {"name": "Qwen-SRE", "baseUrl": good.url, "model": "qwen-sre-max", "apiKey": good_key, "protocol": "openai"},
        )
        weak_model = api_post(
            api,
            "/eval/models",
            {"name": "Weak-SRE", "baseUrl": weak.url, "model": "weak-sre-mini", "apiKey": weak_key, "protocol": "openai"},
        )
        consultation = api_post(
            api,
            "/eval/consultations",
            {
                "taskId": "incident-payments-timeout",
                "modelIds": [good_model["modelId"], weak_model["modelId"]],
                "seed": 7,
            },
        )
        consult_id = consultation["consultationId"]
        detail = _wait(api_get_wrapper(api), f"/eval/consultations/{consult_id}", {"completed"}, args.timeout)
        print(f"consultation: {consult_id} {detail.get('status')}")
        print(consult_id)
        return 0
    finally:
        for server in servers:
            try:
                server.__exit__(None, None, None)
            except Exception:  # noqa: BLE001 - 清理阶段不掩盖主异常
                pass


def api_get_wrapper(api: str):
    return lambda path: api_get(api, path)


if __name__ == "__main__":
    raise SystemExit(main())

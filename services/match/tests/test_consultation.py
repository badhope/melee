"""Multi-model same-incident consultation API/UI contract tests."""

from __future__ import annotations

import json
import time
from typing import Any

from services.match.evaluation import consultation_store, store
from services.match.secrets import generate_key
from services.match.settings import reset_settings
from services.match.tests.support import make_client
from services.match.tests.test_evaluation import FakeModelServer, _answers_for
from services.match.worker import stop_inline_worker


def _register(client, server: FakeModelServer, name: str, key: str, model: str) -> dict[str, Any]:
    response = client.post("/eval/models", json={
        "name": name, "baseUrl": server.url, "model": model, "apiKey": key, "protocol": "openai",
    })
    assert response.status_code == 201, response.text
    return response.json()


def _wait_consultation(client, consultation_id: str, timeout: float = 30.0) -> dict[str, Any]:
    deadline = time.time() + timeout
    detail: dict[str, Any] = {}
    while time.time() < deadline:
        detail = client.get(f"/eval/consultations/{consultation_id}").json()
        if detail.get("status") in {"completed", "failed"}:
            return detail
        time.sleep(0.05)
    raise AssertionError(f"consultation did not finish: {detail}")


def test_consultation_validation_and_crud_edges(tmp_path, monkeypatch):
    monkeypatch.setenv("MELEE_SECRET_KEY", generate_key())
    monkeypatch.setenv("MELEE_ALLOW_PRIVATE_ENDPOINTS", "1")
    monkeypatch.setenv("MELEE_QUOTA_MATCHES", "100")
    monkeypatch.setenv("MELEE_RATELIMIT", "off")
    reset_settings()
    client = make_client(tmp_path, monkeypatch, worker=False)
    secret = "sk-consult-validation-123456"
    try:
        with FakeModelServer({}, api_key=secret) as server:
            model = _register(client, server, "Only Model", secret, "m1")
            mid = model["modelId"]
            # pydantic: fewer than 2 modelIds
            assert client.post("/eval/consultations", json={"taskId": "incident-payments-timeout", "modelIds": [mid]}).status_code == 422
            # dedupe leaves only one
            dup = client.post("/eval/consultations", json={"taskId": "incident-payments-timeout", "modelIds": [mid, mid]})
            assert dup.status_code == 400 and "2 个不同" in dup.json()["detail"]
            # non-incident task
            bad_task = client.post("/eval/consultations", json={"taskId": "math-absorbing-markov", "modelIds": [mid, "other"]})
            assert bad_task.status_code == 400 and "生产事故会诊" in bad_task.json()["detail"]
            # unknown task
            assert client.post("/eval/consultations", json={"taskId": "nope", "modelIds": [mid, "other"]}).status_code == 400
            # unknown / unowned model
            assert client.post("/eval/consultations", json={"taskId": "incident-payments-timeout", "modelIds": [mid, "missing"]}).status_code == 404
            # seed validation
            assert client.post("/eval/consultations", json={"taskId": "incident-payments-timeout", "modelIds": [mid, "x"], "seed": -1}).status_code == 422
            # empty list
            assert client.get("/eval/consultations").json() == {"count": 0, "consultations": []}
            assert client.get("/eval/consultations/con_missing").status_code == 404
            # API returns no secrets
            assert secret not in client.get("/eval/models").text
    finally:
        stop_inline_worker()


def test_consultation_two_models_run_side_by_side(tmp_path, monkeypatch):
    monkeypatch.setenv("MELEE_SECRET_KEY", generate_key())
    monkeypatch.setenv("MELEE_ALLOW_PRIVATE_ENDPOINTS", "1")
    monkeypatch.setenv("MELEE_QUOTA_MATCHES", "100")
    monkeypatch.setenv("MELEE_RATELIMIT", "off")
    reset_settings()
    client = make_client(tmp_path, monkeypatch, worker=True)
    task_id = "incident-payments-timeout"
    seed = 7
    answers = _answers_for(seed, [task_id])
    key_a = "sk-consult-good-123456"
    key_b = "sk-consult-weak-123456"
    try:
        with FakeModelServer(answers, api_key=key_a) as good_server, FakeModelServer(answers, api_key=key_b) as weak_server:
            good = _register(client, good_server, "好模型", key_a, "good-sre")
            weak = _register(client, weak_server, "弱模型", key_b, "weak-sre")
            # Weak server answers with a fixed non-JSON string: interactive turns stay invalid and hit max turns.
            weak_server.scripts = {key: ["I cannot solve this incident."] for key in weak_server.scripts}
            response = client.post("/eval/consultations", json={
                "taskId": task_id, "modelIds": [good["modelId"], weak["modelId"]], "seed": seed,
            })
            assert response.status_code == 201, response.text
            created = response.json()
            assert created["consultationId"].startswith("con_")
            assert created["taskId"] == task_id and created["seed"] == seed
            assert created["totalModels"] == 2 and created["completedModels"] == 0
            assert created["task"]["maxTurns"] == 12 and "env_spec" not in json.dumps(created)
            assert "rootCause" not in json.dumps(created["task"])
            assert len(created["runIds"]) == 2
            assert "result" in created["columns"][0]
            # Before completion list shows the consultation and no secret leaks.
            listing = client.get("/eval/consultations")
            assert listing.status_code == 200 and listing.json()["count"] == 1
            listed = listing.json()["consultations"][0]
            assert listed["consultationId"] == created["consultationId"]
            assert listed["totalModels"] == 2 and len(listed["columns"]) == 2
            assert key_a not in listing.text and key_b not in listing.text
            for column in listed["columns"]:
                assert "output" not in (column.get("result") or {})
            detail = _wait_consultation(client, created["consultationId"])
            assert detail["status"] == "completed", detail
            assert detail["completedModels"] == 2 and detail["totalModels"] == 2
            assert detail["mine"] is True and detail["owned"] is True
            columns = {item["modelName"]: item for item in detail["columns"]}
            assert set(columns) == {"好模型", "弱模型"}
            good_col, weak_col = columns["好模型"], columns["弱模型"]
            assert good_col["passed"] is True and good_col["percent"] == 100.0 and good_col["score"] == 1.0
            assert good_col["result"]["output"].count("[turn") >= 7
            check_names = {c["name"] for c in good_col["result"]["checks"]}
            assert check_names == {"root_cause", "evidence", "mitigation_applied", "mitigation_field", "rollback", "change_safety"}
            assert weak_col["passed"] is False and weak_col["percent"] == 0.0
            assert weak_col["status"] == "completed" and weak_col["result"]["passed"] is False
            assert key_a not in json.dumps(detail) and key_b not in json.dumps(detail)
            # Completed history uses the lightweight run summary (no transcript output).
            listed_done = client.get("/eval/consultations").json()["consultations"][0]
            sum_good = next(col for col in listed_done["columns"] if col["modelName"] == "好模型")
            assert sum_good["status"] == "completed" and sum_good["result"]["passed"] is True
            assert "output" not in sum_good["result"] and "checks" not in sum_good["result"]
            # Private consultation: underlying runs stayed off the public board.
            assert client.get("/eval/leaderboard").json()["entries"] == []
            # Detail endpoint 404s for an unknown id; history stayed private in the list.
            assert client.get("/eval/consultations/con_unknown").status_code == 404
            # A public consultation publishes its underlying runs.
            weak_server.scripts = {key: list(answers[key]) for key in answers}
            weak_server.counters.clear()
            public_resp = client.post("/eval/consultations", json={
                "taskId": task_id, "modelIds": [good["modelId"], weak["modelId"]], "seed": seed,
                "submitToLeaderboard": True,
            })
            assert public_resp.status_code == 201
            good_server.counters.clear()
            public_detail = _wait_consultation(client, public_resp.json()["consultationId"])
            assert public_detail["status"] == "completed"
            assert all(item["passed"] for item in public_detail["columns"])
            board = client.get("/eval/leaderboard").json()
            assert board["entries"] and board["entries"][0]["tracks"]["incident"]["score"] == 100.0
            # The public consultation still doesn't leak secrets.
            assert key_a not in json.dumps(public_detail) and key_b not in json.dumps(public_detail)
            # Missing-run tolerance in the store layer.
            raw_rows = store.list_runs(
                __import__("services.match.api", fromlist=["DB_PATH"]).DB_PATH, owner=None, limit=1,
            )
            assert raw_rows
    finally:
        stop_inline_worker()


def test_consultation_store_missing_run_and_ownership_filters(tmp_path):
    db_path = tmp_path / "consult.db"
    task = {"taskId": "incident-payments-timeout", "title": "支付 5xx", "maxTurns": 12}
    models = [
        {"modelId": "m1", "name": "Model 1", "provider": "local", "model": "m1"},
        {"modelId": "m2", "name": "Model 2", "provider": "local", "model": "m2"},
    ]
    row = consultation_store.create_consultation(db_path, owner="alice", task=task, models=models, run_ids=["run_missing", ""], seed=3)
    assert row["consultationId"].startswith("con_")
    detail = consultation_store.get_consultation(db_path, row["consultationId"])
    assert detail is not None and detail["status"] == "queued" and detail["totalModels"] == 2
    assert all(column["status"] == "missing" and column["result"] is None for column in detail["columns"])
    assert consultation_store.get_consultation(db_path, "con_missing") is None
    assert len(consultation_store.list_consultations(db_path, owner="alice")) == 1
    assert consultation_store.list_consultations(db_path, owner="bob") == []
    assert len(consultation_store.list_consultations(db_path, owner=None)) == 1
    summary = consultation_store.list_consultations(db_path, owner="alice")[0]
    assert summary["status"] == "queued" and summary["completedModels"] == 0


def test_consultation_status_rules_and_batch_summary(tmp_path):
    assert consultation_store._consultation_status([]) == "queued"
    assert consultation_store._consultation_status([{"status": "completed"}]) == "completed"
    assert consultation_store._consultation_status([{"status": "failed"}, {"status": "failed"}]) == "failed"
    assert consultation_store._consultation_status([{"status": "completed"}, {"status": "failed"}]) == "completed"
    assert consultation_store._consultation_status([{"status": "running"}, {"status": "completed"}]) == "running"
    assert consultation_store._consultation_status([{"status": "completed"}, {"status": ""}]) == "queued"
    db_path = tmp_path / "batch.db"
    assert store.get_run_summaries(db_path, []) == {}
    assert store.get_run_summaries(db_path, ["run_missing"]) == {}


def test_consultation_frontend_contract():
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    html = (root / "apps/web/eval.html").read_text(encoding="utf-8")
    js = (root / "apps/web/src/eval.js").read_text(encoding="utf-8")
    consult_js = (root / "apps/web/src/eval-consult.js").read_text(encoding="utf-8")
    combined_js = js + consult_js
    css = (root / "apps/web/eval.css").read_text(encoding="utf-8")
    i18n = (root / "apps/web/src/i18n.js").read_text(encoding="utf-8")
    for marker in (
        'id="evTabConsult"', 'id="evPanelConsult"', 'id="evConsultTask"', 'id="evConsultModels"',
        'id="evConsultSeed"', 'id="evConsultStart"', 'id="evConsultLive"', 'id="evConsultHistory"',
        'id="evConsultProgress"', 'id="evConsultStatus"',
    ):
        assert marker in html, marker
    assert "consult: ['evTabConsult', 'evPanelConsult']" in js
    assert "createConsultController" in js and "eval-consult.js" in js
    for marker in (
        "startConsultation", "refreshConsultActive", "ensureConsultData", "renderConsultDetail",
        "renderConsultSetup", "renderConsultHistory", "/eval/consultations", "consultPollTimer",
        "scheduleConsultPoll", "clearConsultPoll", "detailSignature", "historySignature",
        "eval.consultInProgress", "eval.consultFinished",
    ):
        assert marker in (consult_js + js + i18n), marker
    assert "innerHTML" not in combined_js
    assert ".evConsultGrid" in css and ".evConsultTrace" in css and "evConsultHistItem" in css
    for key in (
        "eval.tabConsult", "eval.consultTitle", "eval.consultNote", "eval.consultStepTask",
        "eval.consultStepModels", "eval.consultStart", "eval.consultHistory", "eval.consultQueued",
        "eval.consultRunning", "eval.consultCompleted", "eval.consultFailed", "eval.consultChecks",
        "eval.consultNeedPick", "eval.consultStarted", "eval.consultProgress", "eval.consultPass",
    ):
        assert i18n.count(f"'{key}'") == 2, key

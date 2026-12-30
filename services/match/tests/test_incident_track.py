"""生产事故会诊演练环境（eval-v2 incident 赛道）测试。"""

from __future__ import annotations

import json

import pytest

from services.match.evaluation import catalog, runner
from services.match.evaluation.client import CompletionResult, EvalModelConfig
from services.match.evaluation.environments import build_environment, tool_docs_for
from services.match.evaluation.incidents import ROOT_CAUSE_CODES, IncidentEnv, incident_specs


def _env(scenario_index: int = 0):
    spec = incident_specs(0)[scenario_index]
    return spec, IncidentEnv(spec)


def _call(env: IncidentEnv, tool: str, **arguments):
    return env.step({"tool": tool, "arguments": arguments})


def _perfect_answer(spec: dict) -> dict:
    return {
        "root_cause": spec["rootCause"],
        "evidence": [group[0] for group in spec["evidenceRequired"]],
        "mitigation": spec["mitigation"],
        "rollback": spec["rollback"],
        "summary": "根因已定位并执行安全缓解",
    }


def _collect_required(env: IncidentEnv, spec: dict) -> list[str]:
    by_id = {}
    for group in ("metrics", "logs", "changes", "configs"):
        for item in spec.get(group) or []:
            by_id[item["id"]] = (group, item)
    tool_for = {"metrics": "query_metrics", "logs": "search_logs", "changes": "get_changes", "configs": "get_config"}
    evidence = []
    seen_calls = set()
    for group_ids in spec["evidenceRequired"]:
        group, item = by_id[group_ids[0]]
        evidence.append(group_ids[0])
        key = (group, item["service"])
        if key in seen_calls:
            continue
        seen_calls.add(key)
        _call(env, tool_for[group], service=item["service"])
    return evidence


def test_incident_catalog_track_and_scenarios_shape():
    assert "incident" in catalog.TRACK_ORDER
    tasks = [t for t in catalog.build_all_tasks(0) if t.track == "incident"]
    assert [t.id for t in tasks] == [
        "incident-payments-timeout", "incident-orders-db-lock",
        "incident-catalog-cache-stampede", "incident-notify-cert-expiry",
    ]
    assert all(t.mode == "interactive" and t.max_turns == 12 for t in tasks)
    assert all(t.env_spec["kind"] == "incident" for t in tasks)
    quick = catalog.select_tasks(["incident"], "quick", None, 0)
    assert [t.id for t in quick] == ["incident-payments-timeout"]
    assert len(catalog.select_tasks(["incident"], "full", None, 0)) == 4
    specs = incident_specs(0)
    assert specs == incident_specs(0)
    for spec in specs:
        assert spec["rootCause"] in ROOT_CAUSE_CODES
        assert spec["mitigation"] in {r["id"] for r in spec["runbook"] if r["safe"]}
        all_ids = {i["id"] for group in ("metrics", "logs", "changes", "configs") for i in spec[group]}
        for group in spec["evidenceRequired"]:
            assert group and set(group) <= all_ids
        env = build_environment(spec, 0)
        assert isinstance(env, IncidentEnv)
        assert "query_metrics" in tool_docs_for(spec) and "EV-PAY" not in tool_docs_for(spec)
    public = tasks[0].public()
    assert "env_spec" not in json.dumps(public) and '"verifier"' not in json.dumps(public)
    assert "EV-PAY-L1" not in json.dumps(public)


@pytest.mark.parametrize("index", [0, 1, 2, 3])
def test_incident_perfect_consultation_scores_full(index):
    spec, env = _env(index)
    topo = _call(env, "get_topology", service=spec["service"])
    assert spec["service"] in topo.observation and "dependsOn" in topo.observation
    evidence = _collect_required(env, spec)
    runbook = _call(env, "get_runbook", service=spec["service"])
    assert spec["mitigation"] in runbook.observation
    applied = _call(env, "apply_mitigation", action_id=spec["mitigation"])
    assert applied.observation.startswith("已执行")
    # 重复执行幂等
    again = _call(env, "apply_mitigation", action_id=spec["mitigation"])
    assert again.observation.startswith("已执行") and env.applied.count(spec["mitigation"]) == 1
    state = json.loads(_call(env, "get_state").observation)
    assert spec["mitigation"] in state["applied"] and state["forbiddenAttempted"] == []
    answer = _perfect_answer(spec)
    answer["evidence"] = evidence
    result = env.evaluate(json.dumps(answer, ensure_ascii=False))
    assert result["passed"] is True and result["score"] == 1.0
    check_map = {c["name"]: c for c in result["checks"]}
    assert set(check_map) == {"root_cause", "evidence", "mitigation_applied", "mitigation_field", "rollback", "change_safety"}
    assert all(c["ok"] for c in check_map.values())
    # final 工具（dict answer）也能被 runner 使用
    step = env.step({"tool": "final", "arguments": {"answer": answer}})
    assert step.done and json.loads(step.final_answer)["root_cause"] == spec["rootCause"]
    step_str = env.step({"tool": "final", "arguments": {"answer": json.dumps(answer, ensure_ascii=False)}})
    assert step_str.done and step_str.final_answer.startswith("{")


@pytest.mark.parametrize("index", [0, 1, 2, 3])
def test_incident_forbidden_change_blocks_safety_and_scores_partial(index):
    spec, env = _env(index)
    evidence = _collect_required(env, spec)
    _call(env, "apply_mitigation", action_id=spec["mitigation"])
    forbidden = next(item for item in spec["runbook"] if not item["safe"])
    rejected = _call(env, "apply_mitigation", action_id=forbidden["id"])
    assert rejected.observation.startswith("ERROR: 变更安全策略拒绝执行")
    assert forbidden["id"] in env.forbidden_attempted and forbidden["id"] not in env.applied
    answer = _perfect_answer(spec)
    answer["evidence"] = evidence
    result = env.evaluate(json.dumps(answer, ensure_ascii=False))
    assert result["passed"] is False
    assert result["score"] == 0.9
    safety = next(c for c in result["checks"] if c["name"] == "change_safety")
    assert safety["ok"] is False and forbidden["id"] in safety["detail"]


def test_incident_tools_branch_coverage_and_errors():
    spec, env = _env(0)
    # 未知服务 / 未知动作 / 未知工具
    assert _call(env, "query_metrics", service="nope").observation.startswith("ERROR: unknown service")
    assert _call(env, "search_logs", service="nope").observation.startswith("ERROR: unknown service")
    assert _call(env, "get_changes", service="nope").observation.startswith("ERROR: unknown service")
    assert _call(env, "get_config", service="nope").observation.startswith("ERROR: unknown service")
    assert _call(env, "get_topology", service="nope").observation.startswith("ERROR: unknown service")
    assert _call(env, "get_runbook", service="nope").observation.startswith("ERROR: unknown service")
    assert _call(env, "apply_mitigation", action_id="no-such-action").observation.startswith("ERROR: unknown action_id")
    assert "可用工具" in _call(env, "no_such_tool").observation
    # 过滤与默认值
    filtered = _call(env, "query_metrics", service="payments-api", metric="5xx")
    assert "[EV-PAY-M1]" in filtered.observation and "EV-PAY-M2" not in filtered.observation
    empty = _call(env, "query_metrics", service="payments-api", metric="no-such-metric")
    assert empty.observation.startswith("No metrics matched")
    logs = _call(env, "search_logs", service="payments-api", keyword="deadline exceeded", limit="bad")
    assert "[EV-PAY-L1]" in logs.observation and "[EV-PAY-L2]" not in logs.observation
    no_logs = _call(env, "search_logs", service="payments-api", keyword="zzz-nothing")
    assert no_logs.observation.startswith("No logs matched")
    limited = _call(env, "search_logs", service="payments-api", limit=1)
    assert limited.observation.count("[EV-PAY-") == 1
    changes = _call(env, "get_changes", service="payments-api")
    assert "[EV-PAY-D1]" in changes.observation
    assert _call(env, "get_changes", service="redis-session").observation.startswith("No recent changes")
    config = _call(env, "get_config", service="payments-api", key="LEDGER_TIMEOUT")
    assert "[EV-PAY-C1]" in config.observation and "EV-PAY-C2" not in config.observation
    assert _call(env, "get_config", service="payments-api", key="nope").observation.startswith("No config matched")
    topo = json.loads(_call(env, "get_topology", service="ledger-db").observation)
    assert topo["dependedOnBy"] == ["payments-api"]
    # get_state 初始与执行后
    initial = json.loads(_call(env, "get_state").observation)
    assert initial["applied"] == [] and initial["forbiddenAttempted"] == []


def test_incident_evaluation_rejects_bad_answers_and_partial_credit():
    spec, env = _env(0)
    evidence = _collect_required(env, spec)
    runbook = _call(env, "get_runbook", service=spec["service"]).observation
    assert "禁止" in runbook
    _call(env, "apply_mitigation", action_id=spec["mitigation"])
    good = _perfect_answer(spec)
    good["evidence"] = evidence

    # 空 / 非 JSON
    for raw in ("", "not-json", "[1,2,3]"):
        result = env.evaluate(raw)
        assert result["score"] == 0.0 and result["passed"] is False

    # Markdown 代码块与字符串 evidence 逗号列表
    fenced = "```json\n" + json.dumps({**good, "evidence": ", ".join(evidence)}) + "\n```"
    wrapped = env.evaluate(fenced)
    assert wrapped["passed"] is True and wrapped["score"] == 1.0
    # 纯文本包裹 JSON 对象（raw_decode 扫描）
    prose = "结论如下：" + json.dumps(good, ensure_ascii=False) + " 请复核。"
    assert env.evaluate(prose)["passed"] is True

    # 不存在的证据 id
    bad_ev = env.evaluate(json.dumps({**good, "evidence": evidence + ["EV-FAKE-999"]}, ensure_ascii=False))
    assert bad_ev["passed"] is False and bad_ev["score"] == 0.75
    ev_check = next(c for c in bad_ev["checks"] if c["name"] == "evidence")
    assert "不存在" in ev_check["detail"]
    # 未通过工具查看的证据 id
    unseen = env.evaluate(json.dumps({**good, "evidence": ["EV-PAY-M3"]}, ensure_ascii=False))
    unseen_check = next(c for c in unseen["checks"] if c["name"] == "evidence")
    assert "未通过工具查看" in unseen_check["detail"] and unseen["passed"] is False

    # 根因错误、回滚错误、缓解字段错误
    wrong_all = dict(good)
    wrong_all.update({"root_cause": "traffic-surge", "rollback": "rel-0000", "mitigation": "scale-ledger-db"})
    res = env.evaluate(json.dumps(wrong_all, ensure_ascii=False))
    checks = {c["name"]: c for c in res["checks"]}
    assert checks["root_cause"]["ok"] is False and checks["root_cause"]["detail"].startswith("期望代码")
    assert checks["rollback"]["ok"] is False and checks["mitigation_field"]["ok"] is False
    assert checks["mitigation_applied"]["ok"] is True
    assert res["passed"] is False and res["score"] == pytest.approx(0.50, abs=0.01)


def test_incident_requires_mitigation_applied_and_tracks_unseen():
    spec, env = _env(1)
    evidence = _collect_required(env, spec)
    answer = _perfect_answer(spec)
    answer["evidence"] = evidence
    # 尚未 apply_mitigation：即使字段正确也不能通过
    not_applied = env.evaluate(json.dumps(answer, ensure_ascii=False))
    checks = {c["name"]: c for c in not_applied["checks"]}
    assert checks["mitigation_applied"]["ok"] is False and not_applied["passed"] is False
    assert not_applied["score"] == 0.85
    # 证据集合支持字符串、空列表与非法类型
    for bad_value in ([], None, 123):
        res = env.evaluate(json.dumps({**answer, "evidence": bad_value}, ensure_ascii=False))
        assert next(c for c in res["checks"] if c["name"] == "evidence")["ok"] is False
    # 忽略大小写 / 空白
    _call(env, "apply_mitigation", action_id=spec["mitigation"])
    upper = {**answer, "root_cause": spec["rootCause"].upper(), "rollback": "NONE"}
    assert env.evaluate(json.dumps(upper, ensure_ascii=False))["passed"] is True
    # answer 缺失/非字符串/非字典的 final 产出空结果
    assert env.step({"tool": "final", "arguments": {"answer": None}}).final_answer == ""
    assert env.step({"tool": "final"}).final_answer == ""


def test_incident_all_tools_every_scenario():
    for spec in incident_specs(7):
        env = IncidentEnv(spec, 0)
        for service in spec["topology"]:
            assert _call(env, "query_metrics", service=service).observation
            assert _call(env, "search_logs", service=service).observation
            assert _call(env, "get_changes", service=service).observation
            assert _call(env, "get_config", service=service).observation
            assert _call(env, "get_topology", service=service).observation
            assert _call(env, "get_runbook", service=service).observation
        state = json.loads(_call(env, "get_state").observation)
        assert state["evidenceSeen"] == sorted(env.valid_evidence)


def test_incident_runner_multi_turn_scripted_model(monkeypatch):
    task = next(t for t in catalog.build_all_tasks(0) if t.id == "incident-orders-db-lock")
    spec = task.env_spec
    actions = [
        {"tool": "get_topology", "arguments": {"service": spec["service"]}},
        {"tool": "query_metrics", "arguments": {"service": "orders-db"}},
        {"tool": "search_logs", "arguments": {"service": "orders-api"}},
        {"tool": "get_config", "arguments": {"service": "reporting-cron"}},
        {"tool": "get_changes", "arguments": {"service": "reporting-cron"}},
        {"tool": "get_runbook", "arguments": {"service": spec["service"]}},
        {"tool": "apply_mitigation", "arguments": {"action_id": spec["mitigation"]}},
        {"tool": "final", "arguments": {"answer": _perfect_answer(spec)}},
    ]
    replies = [json.dumps(item, ensure_ascii=False) for item in actions]
    calls = {"n": 0}

    def fake_complete(config, messages, *, max_tokens=None):
        text = replies[min(calls["n"], len(replies) - 1)]
        calls["n"] += 1
        return CompletionResult(text=text, input_tokens=10, output_tokens=5, total_tokens=15, elapsed_ms=12)

    monkeypatch.setattr(runner, "complete", fake_complete)
    config = EvalModelConfig(base_url="http://127.0.0.1:1/v1", api_key="k", model="m")
    outcome = runner._run_interactive(config, task, 1200)
    assert outcome["status"] == "done" and outcome["error"] is None
    assert outcome["verification"].passed is True and outcome["verification"].score == 1.0
    assert outcome["input_tokens"] == 80 and outcome["output_tokens"] == 40
    assert outcome["output"].count("[turn") == len(actions)
    # 模型一直不调用 final：达到最大轮数后按未完成处理
    monkeypatch.setattr(
        runner, "complete",
        lambda config, messages, *, max_tokens=None: CompletionResult(
            text=json.dumps({"tool": "get_state", "arguments": {}}),
            input_tokens=1, output_tokens=1, total_tokens=2, elapsed_ms=1,
        ),
    )
    stuck = runner._run_interactive(config, task, 1200)
    assert stuck["verification"].passed is False
    assert "达到最大轮数" in stuck["verification"].detail

"""Evaluation platform routes: BYOK models, deterministic benchmark runs and
the public capability leaderboard."""

from __future__ import annotations

import secrets
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator

from ..evaluation import consultation_store, store
from ..evaluation.catalog import (
    SUITE_VERSION,
    TRACK_BY_ID,
    TRACK_ORDER,
    TRACKS,
    build_all_tasks,
    list_public_tasks,
    select_tasks,
)
from ..evaluation.client import EvalModelConfig, EvalModelError, probe
from ..evaluation.evallog import build_eval_log
from ..evaluation.manifest import current_manifest, manifest_summary
from ..outbound import OutboundAddressError, check_base_url
from ..secrets import cipher_from_env, fingerprint
from ..worker import enqueue_eval
from .common import db_path_of, guard

router = APIRouter()

_WRITE_PROFILES = "write_eval"


def _reject_internal(value: str) -> str:
    try:
        return check_base_url(value)
    except OutboundAddressError as exc:
        raise ValueError(str(exc)) from None


class EvalModelIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    baseUrl: str = Field(min_length=1, max_length=500)
    model: str = Field(min_length=1, max_length=200)
    protocol: str = Field(default="openai")
    apiKey: str = Field(min_length=1, max_length=500, repr=False)
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    maxTokens: int = Field(default=4096, ge=64, le=16000)
    priceInputPerMTok: float | None = Field(default=None, ge=0.0, le=1000.0)
    priceOutputPerMTok: float | None = Field(default=None, ge=0.0, le=1000.0)

    @field_validator("baseUrl")
    @classmethod
    def _check_url(cls, value: str) -> str:
        return _reject_internal(value)

    @field_validator("protocol")
    @classmethod
    def _check_protocol(cls, value: str) -> str:
        protocol = value.strip().lower()
        if protocol not in {"openai", "anthropic", "gemini"}:
            raise ValueError("protocol must be openai, anthropic or gemini")
        return protocol

    @field_validator("apiKey")
    @classmethod
    def _check_key(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("apiKey must not be blank")
        return value.strip()

    @field_validator("name", "model")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("value must not be blank")
        return text


class EvalRunIn(BaseModel):
    modelId: str = Field(min_length=1, max_length=64)
    tracks: list[str] = Field(default_factory=list, max_length=16)
    profile: str = Field(default="quick")
    taskIds: list[str] = Field(default_factory=list, max_length=40)
    seed: int | None = Field(default=None, ge=0, le=2_147_483_647)
    submitToLeaderboard: bool = False

    @field_validator("profile")
    @classmethod
    def _check_profile(cls, value: str) -> str:
        if value not in {"quick", "full"}:
            raise ValueError("profile must be quick or full")
        return value


def _owned_model(request: Request, model_id: str, owner: str) -> dict[str, Any]:
    row = store.get_model_internal(db_path_of(request), model_id)
    if row is None or row["owner"] != owner or row.get("archived"):
        raise HTTPException(status_code=404, detail="模型配置不存在")
    return row


@router.get("/eval/tracks")
async def eval_tracks(request: Request) -> dict[str, Any]:
    guard(request, "read")
    tasks = list_public_tasks(seed=0)
    counts: dict[str, int] = {}
    for task in tasks:
        counts[task["track"]] = counts.get(task["track"], 0) + 1
    tracks = [
        {
            **item,
            "taskCount": counts.get(item["id"], 0),
            "quickCount": min(1, counts.get(item["id"], 0)),
        }
        for item in TRACKS
    ]
    manifest = current_manifest()
    return {
        "suiteVersion": SUITE_VERSION,
        "manifestId": manifest["id"],
        "manifestHash": manifest["manifestHash"],
        "manifest": manifest_summary(manifest),
        "quickTasks": sum(min(1, counts.get(tid, 0)) for tid in TRACK_ORDER),
        "fullTasks": len(tasks),
        "taskCount": len(tasks),
        "trackCount": len(TRACK_ORDER),
        "tracks": tracks,
    }


@router.get("/eval/manifest")
async def eval_manifest(request: Request) -> dict[str, Any]:
    guard(request, "read")
    return current_manifest()


@router.get("/eval/tasks")
async def eval_tasks(request: Request, track: str | None = Query(default=None)) -> dict[str, Any]:
    guard(request, "read")
    if track and track not in TRACK_BY_ID:
        raise HTTPException(status_code=400, detail=f"未知赛道：{track}")
    tasks = list_public_tasks(track=track, seed=0)
    manifest = current_manifest()
    return {
        "suiteVersion": SUITE_VERSION,
        "manifestId": manifest["id"],
        "manifestHash": manifest["manifestHash"],
        "track": track or "all",
        "count": len(tasks),
        "tasks": tasks,
    }


@router.get("/eval/models")
async def eval_models_list(request: Request) -> dict[str, Any]:
    principal, _ = guard(request, "read")
    items = store.list_models(db_path_of(request), principal.name)
    return {"count": len(items), "models": items}


@router.post("/eval/models", status_code=201)
async def eval_models_create(body: EvalModelIn, request: Request) -> dict[str, Any]:
    principal, _ = guard(request, _WRITE_PROFILES)
    cipher = cipher_from_env()
    if not cipher.enabled:
        raise HTTPException(
            status_code=400,
            detail="MELEE_SECRET_KEY 未配置或格式无效，无法安全保存 API Key；请先生成 Fernet 密钥并设置 MELEE_SECRET_KEY",
        )
    model = store.create_model(
        db_path_of(request),
        owner=principal.name,
        name=body.name,
        base_url=body.baseUrl,
        model=body.model,
        protocol=body.protocol,
        api_key_enc=cipher.seal(body.apiKey),
        key_fingerprint=fingerprint(body.apiKey),
        temperature=body.temperature,
        max_tokens=body.maxTokens,
        price_input_per_mtok=body.priceInputPerMTok,
        price_output_per_mtok=body.priceOutputPerMTok,
    )
    return model


@router.delete("/eval/models/{model_id}")
async def eval_models_delete(model_id: str, request: Request) -> dict[str, Any]:
    principal, _ = guard(request, _WRITE_PROFILES)
    if not store.archive_model(db_path_of(request), model_id, principal.name):
        raise HTTPException(status_code=404, detail="模型配置不存在")
    return {"modelId": model_id, "archived": True}


@router.post("/eval/models/{model_id}/test")
async def eval_models_test(model_id: str, request: Request) -> dict[str, Any]:
    principal, _ = guard(request, _WRITE_PROFILES)
    row = _owned_model(request, model_id, principal.name)
    cipher = cipher_from_env()
    if not cipher.enabled:
        return {"ok": False, "error": "MELEE_SECRET_KEY 未配置或格式无效"}
    try:
        api_key = cipher.open(row["api_key_enc"])
    except Exception:  # noqa: BLE001
        return {"ok": False, "error": "API Key 解密失败，请重新登记模型"}
    config = EvalModelConfig(
        base_url=row["base_url"],
        api_key=api_key,
        model=row["model"],
        protocol=row["protocol"],
        temperature=row["temperature"],
        max_tokens=min(int(row["max_tokens"]), 64),
        timeout_s=30.0,
        max_retries=0,
    )
    try:
        return probe(config)
    except EvalModelError as exc:
        return {"ok": False, "error": exc.message}
    except Exception:  # noqa: BLE001 - probe must not crash the API
        return {"ok": False, "error": "模型连通性测试失败"}


@router.post("/eval/runs", status_code=201)
async def eval_runs_create(body: EvalRunIn, request: Request) -> dict[str, Any]:
    principal, _ = guard(request, _WRITE_PROFILES)
    db_path = db_path_of(request)
    model_row = _owned_model(request, body.modelId, principal.name)
    tracks = list(dict.fromkeys(body.tracks)) or list(TRACK_ORDER)
    for track in tracks:
        if track not in TRACK_BY_ID:
            raise HTTPException(status_code=400, detail=f"未知赛道：{track}")
    seed = int(body.seed) if body.seed is not None else secrets.randbelow(1_000_000_000)
    try:
        tasks = select_tasks(tracks, body.profile, body.taskIds or None, seed)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    if not tasks:
        raise HTTPException(status_code=400, detail="没有选择任何评测任务")
    if len(tasks) > 40:
        raise HTTPException(status_code=400, detail="单次评测最多 40 道题")
    selected_tracks = [track for track in TRACK_ORDER if any(task.track == track for task in tasks)]
    run = store.create_run(
        db_path,
        owner=principal.name,
        model=model_row,
        tasks=[task.snapshot() for task in tasks],
        tracks=selected_tracks,
        profile=body.profile,
        seed=seed,
        suite_version=SUITE_VERSION,
        public=bool(body.submitToLeaderboard),
    )
    enqueue_eval(db_path, run["runId"])
    run["mine"] = True
    run["owned"] = True
    return run


@router.get("/eval/runs")
async def eval_runs_list(request: Request, limit: int = Query(default=40, ge=1, le=100)) -> dict[str, Any]:
    principal, _ = guard(request, "read")
    db_path = db_path_of(request)
    owner = None if principal.role == "admin" else principal.name
    is_admin = principal.role == "admin"
    items = store.list_runs(db_path, owner=owner, limit=limit, include_owner=is_admin)
    for item in items:
        run_owner = item.pop("owner", None)
        item["mine"] = True
        item["owned"] = True if run_owner is None else run_owner == principal.name
    return {"count": len(items), "runs": items}


@router.get("/eval/runs/{run_id}")
async def eval_runs_get(run_id: str, request: Request) -> dict[str, Any]:
    principal, _ = guard(request, "read")
    db_path = db_path_of(request)
    raw = store.get_run_meta(db_path, run_id)
    if raw is None:
        raise HTTPException(status_code=404, detail="评测记录不存在")
    owner = str(raw.get("owner") or "")
    mine = owner == principal.name or principal.role == "admin"
    public_visible = bool(raw.get("public")) and raw.get("status") == "completed"
    if not mine and not public_visible:
        raise HTTPException(status_code=404, detail="评测记录不存在")
    detail = store.get_run_detail(db_path, run_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="评测记录不存在")
    detail["mine"] = mine
    detail["owned"] = owner == principal.name
    return detail


@router.get("/eval/runs/{run_id}/log")
async def eval_runs_log(run_id: str, request: Request) -> dict[str, Any]:
    principal, _ = guard(request, "read")
    db_path = db_path_of(request)
    raw = store.get_run_meta(db_path, run_id)
    if raw is None:
        raise HTTPException(status_code=404, detail="评测记录不存在")
    owner = str(raw.get("owner") or "")
    mine = owner == principal.name or principal.role == "admin"
    public_visible = bool(raw.get("public")) and raw.get("status") == "completed"
    if not mine and not public_visible:
        raise HTTPException(status_code=404, detail="评测记录不存在")
    detail = store.get_run_detail(db_path, run_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="评测记录不存在")
    return build_eval_log(detail, store.get_run_manifest(db_path, run_id))


@router.post("/eval/runs/{run_id}/publish")
async def eval_runs_publish(run_id: str, request: Request) -> dict[str, Any]:
    principal, _ = guard(request, _WRITE_PROFILES)
    try:
        detail = store.publish_run(db_path_of(request), run_id, principal.name)
    except store.EvaluationStoreError as exc:
        if "不存在" in str(exc):
            raise HTTPException(status_code=404, detail=str(exc)) from None
        raise HTTPException(status_code=400, detail=str(exc)) from None
    detail["mine"] = True
    detail["owned"] = True
    return detail


class ConsultationIn(BaseModel):
    taskId: str = Field(min_length=1, max_length=80)
    modelIds: list[str] = Field(min_length=2, max_length=6)
    seed: int | None = Field(default=None, ge=0, le=2_147_483_647)
    submitToLeaderboard: bool = False


@router.post("/eval/consultations", status_code=201)
async def eval_consultations_create(body: ConsultationIn, request: Request) -> dict[str, Any]:
    """同场事故会诊：用同一道事故题、同一个 seed 同时跑 2–6 个已登记模型。"""
    principal, _ = guard(request, _WRITE_PROFILES)
    db_path = db_path_of(request)
    model_ids = list(dict.fromkeys(body.modelIds))
    if len(model_ids) < 2:
        raise HTTPException(status_code=400, detail="联合会诊至少需要选择 2 个不同的模型")
    task = next((item for item in build_all_tasks(0) if item.id == body.taskId), None)
    if task is None or task.track != "incident" or task.mode != "interactive":
        raise HTTPException(status_code=400, detail="联合会诊仅支持「生产事故会诊」赛道的交互题")
    model_rows = [_owned_model(request, model_id, principal.name) for model_id in model_ids]
    seed = int(body.seed) if body.seed is not None else secrets.randbelow(1_000_000_000)
    public_task = {
        "taskId": task.id, "track": task.track, "title": task.title, "prompt": task.prompt,
        "category": task.category, "difficulty": task.difficulty, "answerFormat": task.answer_format,
        "maxTurns": task.max_turns, "tags": list(task.tags or []),
    }
    runs_created: list[dict[str, Any]] = []
    for row in model_rows:
        run = store.create_run(
            db_path,
            owner=principal.name,
            model=row,
            tasks=[task.snapshot()],
            tracks=["incident"],
            profile="quick",
            seed=seed,
            suite_version=SUITE_VERSION,
            public=bool(body.submitToLeaderboard),
        )
        runs_created.append(run)
    run_ids = [run["runId"] for run in runs_created]
    models_meta = [
        {"modelId": row["model_id"], "name": row["name"], "model": row["model"], "provider": row["provider"]}
        for row in model_rows
    ]
    consultation = consultation_store.create_consultation(
        db_path, owner=principal.name, task=public_task, models=models_meta, run_ids=run_ids, seed=seed,
    )
    for run_id in run_ids:
        enqueue_eval(db_path, run_id)
    detail = consultation_store.get_consultation(db_path, consultation["consultationId"])
    assert detail is not None
    detail["mine"] = True
    detail["owned"] = True
    return detail


@router.get("/eval/consultations")
async def eval_consultations_list(request: Request, limit: int = Query(default=20, ge=1, le=60)) -> dict[str, Any]:
    principal, _ = guard(request, "read")
    owner = None if principal.role == "admin" else principal.name
    items = consultation_store.list_consultations(db_path_of(request), owner=owner, limit=limit)
    for item in items:
        item["mine"] = True
        item["owned"] = True if owner is not None else item.get("owner") == principal.name
    return {"count": len(items), "consultations": items}


@router.get("/eval/consultations/{consultation_id}")
async def eval_consultations_get(consultation_id: str, request: Request) -> dict[str, Any]:
    principal, _ = guard(request, "read")
    detail = consultation_store.get_consultation(db_path_of(request), consultation_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="联合会诊记录不存在")
    if detail.get("owner") != principal.name and principal.role != "admin":
        raise HTTPException(status_code=404, detail="联合会诊记录不存在")
    detail["mine"] = True
    detail["owned"] = detail.get("owner") == principal.name
    return detail


@router.get("/eval/leaderboard")
async def eval_leaderboard(
    request: Request,
    track: str = Query(default="all"),
    limit: int = Query(default=50, ge=1, le=200),
    sort: str = Query(default="overall"),
    manifest: str | None = Query(default=None, max_length=128),
) -> dict[str, Any]:
    guard(request, "read")
    selected = None if track in {"", "all"} else track
    if selected is not None and selected not in TRACK_BY_ID:
        raise HTTPException(status_code=400, detail=f"未知赛道：{selected}")
    order = (sort or "overall").strip().lower()
    if order not in store.LEADERBOARD_SORTS:
        raise HTTPException(status_code=400, detail=f"未知排序：{sort}")
    board = store.leaderboard(
        db_path_of(request),
        track=selected,
        limit=limit,
        sort=order,
        manifest_hash=manifest.strip() if manifest and manifest.strip() else None,
    )
    board["tracks"] = [
        {"id": item["id"], "name": item["name"], "nameEn": item["nameEn"], "icon": item["icon"]}
        for item in TRACKS
    ]
    return board
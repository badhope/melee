"""Platform services: lineups, stage packs, venue overview, match insights,
redacted diagnostics, auditable reports and Web Coding previews."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from ..diagnostics import build_diagnostic, diagnostic_zip
from ..eventlog import has_match, read_match
from ..insights import build_insights
from ..lineups import (
    LineupError,
    delete_lineup,
    get_lineup,
    lineup_versions,
    list_lineups,
    match_lineup,
    save_lineup,
)
from ..reports import build_report, report_html, verify_report
from ..stages import StageValidationError, get_stage, list_stages, save_stage
from ..venues import VenueError, add_table, save_venue
from ..venues import overview as venues_overview
from .common import auth_config, db_path_of, events_of, guard, request_lang, safe_match_id

router = APIRouter()


# ---------- versioned lineups ----------


class LineupIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    game: str = Field(min_length=1, max_length=40)
    specs: list[dict[str, Any]] = Field(min_length=2, max_length=16)


@router.get("/lineups")
async def lineups_list(request: Request) -> dict[str, Any]:
    guard(request, "read")
    items = list_lineups(db_path_of(request))
    return {"count": len(items), "lineups": items}


@router.post("/lineups", status_code=201)
async def lineups_create(body: LineupIn, request: Request) -> dict[str, Any]:
    guard(request, "write_lineup")
    try:
        return save_lineup(db_path_of(request), body.name, body.game, body.specs)
    except LineupError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


@router.get("/lineups/{lineup_id}")
async def lineups_get(lineup_id: str, request: Request, version: int | None = Query(default=None, ge=1)) -> dict[str, Any]:
    guard(request, "read")
    try:
        item = get_lineup(db_path_of(request), lineup_id, version)
        item["versions"] = lineup_versions(db_path_of(request), lineup_id)
        return item
    except LineupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None


@router.delete("/lineups/{lineup_id}")
async def lineups_delete(lineup_id: str, request: Request) -> dict[str, Any]:
    guard(request, "write_lineup")
    if not delete_lineup(db_path_of(request), lineup_id):
        raise HTTPException(status_code=404, detail="lineup not found")
    return {"lineupId": lineup_id, "deleted": True}


@router.get("/matches/{match_id}/lineup")
async def match_lineup_get(match_id: str, request: Request) -> dict[str, Any]:
    guard(request, "read")
    safe_match_id(match_id)
    if not has_match(db_path_of(request), match_id):
        raise HTTPException(status_code=404, detail="比赛不存在")
    snapshot = match_lineup(db_path_of(request), match_id)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="这场比赛没有关联阵容")
    return snapshot


# ---------- stage packs ----------


@router.get("/stages")
async def stages_list(request: Request) -> dict[str, Any]:
    guard(request, "read")
    items = list_stages(db_path_of(request))
    return {"count": len(items), "stages": items}


@router.post("/stages", status_code=201)
async def stages_create(request: Request, body: dict[str, Any]) -> dict[str, Any]:
    guard(request, "write_stage")
    try:
        return save_stage(db_path_of(request), body)
    except StageValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.get("/stages/{stage_id}")
async def stages_get(stage_id: str, request: Request) -> dict[str, Any]:
    guard(request, "read")
    return get_stage(db_path_of(request), stage_id)


# ---------- venues ----------


class VenueIn(BaseModel):
    venueId: str = Field(min_length=1, max_length=48)
    name: str = Field(min_length=1, max_length=80)
    stageId: str = Field(default="default", max_length=48)


class VenueTableIn(BaseModel):
    tableId: str = Field(min_length=1, max_length=48)
    matchId: str = Field(min_length=1, max_length=64)


@router.post("/venues", status_code=201)
async def venues_create(body: VenueIn, request: Request) -> dict[str, Any]:
    guard(request, "write_venue")
    try:
        return save_venue(db_path_of(request), body.venueId, body.name, body.stageId)
    except VenueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


@router.post("/venues/{venue_id}/tables", status_code=201)
async def venues_add_table(venue_id: str, body: VenueTableIn, request: Request) -> dict[str, Any]:
    guard(request, "write_venue")
    try:
        return add_table(db_path_of(request), venue_id, body.tableId, body.matchId)
    except VenueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


@router.get("/venues/overview")
async def venues_overview_get(request: Request) -> dict[str, Any]:
    guard(request, "read")
    return venues_overview(db_path_of(request))


# ---------- insights / diagnostics / reports ----------


@router.get("/matches/{match_id}/insights")
async def match_insights(
    match_id: str,
    request: Request,
    inputPricePerMTok: float | None = Query(default=None, ge=0),
    outputPricePerMTok: float | None = Query(default=None, ge=0),
) -> dict[str, Any]:
    guard(request, "read")
    events = events_of(db_path_of(request), match_id)
    return build_insights(
        events,
        input_price_per_mtok=inputPricePerMTok,
        output_price_per_mtok=outputPricePerMTok,
    )


@router.get("/matches/{match_id}/diagnostic")
async def match_diagnostic(
    match_id: str,
    request: Request,
    format: str = Query(default="json", pattern="^(json|zip)$"),
) -> Any:
    guard(request, "read_ops")
    safe_match_id(match_id)
    db_path = db_path_of(request)
    if not has_match(db_path, match_id):
        raise HTTPException(status_code=404, detail="比赛不存在")
    trace_id = request.headers.get("x-trace-id", "")
    bundle = build_diagnostic(db_path, match_id, trace_id=trace_id)
    if format == "zip":
        return Response(
            content=diagnostic_zip(bundle),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="melee-diagnostic-{match_id}.zip"'},
        )
    return bundle


@router.get("/matches/{match_id}/report")
async def match_report(
    match_id: str,
    request: Request,
    format: str = Query(default="json", pattern="^(json|html)$"),
) -> Any:
    guard(request, "read")
    safe_match_id(match_id)
    db_path = db_path_of(request)
    if not has_match(db_path, match_id):
        raise HTTPException(status_code=404, detail="比赛不存在")
    report = build_report(db_path, match_id, lang=request_lang(request))
    if format == "html":
        return HTMLResponse(report_html(report))
    return JSONResponse(report)


class VerifyReportIn(BaseModel):
    report: dict[str, Any]


@router.post("/reports/verify")
async def report_verify(body: VerifyReportIn, request: Request) -> dict[str, Any]:
    guard(request, "read")
    return verify_report(body.report)


_RRWEB_BUNDLE = Path(__file__).resolve().parents[3] / "apps" / "web" / "vendor" / "rrweb" / "rrweb.umd.min.js"

_RECORDER_BOOTSTRAP = """
(function () {
  var cfg = __CONFIG__;
  var events = [];
  var stopFn = null;
  var stopped = false;
  var MAX_EVENTS = 3000;
  function send(type, extra) {
    try {
      parent.postMessage(Object.assign({
        source: 'melee-webcoding-record',
        type: type,
        matchId: cfg.matchId,
        player: cfg.player
      }, extra || {}), '*');
    } catch (e) {}
  }
  function finish(reason) {
    if (stopped) return;
    stopped = true;
    try { if (stopFn) stopFn(); } catch (e) {}
    send('stopped', { count: events.length, reason: reason || 'user' });
  }
  if (!window.rrweb || typeof window.rrweb.record !== 'function') {
    send('error', { message: 'rrweb-unavailable' });
    return;
  }
  try {
    stopFn = window.rrweb.record({
      emit: function (event) {
        if (stopped) return;
        events.push(event);
        send('event', { event: event });
        if (events.length >= MAX_EVENTS) finish('limit');
      },
      recordCanvas: false,
      collectFonts: false,
      inlineStylesheet: true,
      maskAllInputs: false
    });
    window.addEventListener('message', function (ev) {
      if (ev.source !== parent) return;
      var data = ev.data || {};
      if (data.source !== 'melee-webcoding-host' || data.type !== 'stop') return;
      finish('user');
    });
    send('ready', { count: 0 });
  } catch (err) {
    send('error', { message: String((err && err.message) || err) });
  }
})();
"""


def _recorder_script(match_id: str, player: str) -> str:
    """Inline rrweb + a tiny postMessage bridge for sandboxed preview frames."""
    try:
        bundle = _RRWEB_BUNDLE.read_text(encoding="utf-8")
    except OSError:
        return ""
    # 内联进 HTML 时避免脚本正文里出现 </script 提前闭合标签。
    import re

    bundle = re.sub(r"</script", r"<\\/script", bundle, flags=re.IGNORECASE)
    # JSON 本身不转义 `<`：如果路径参数里混入 `</script>` 会提前闭合标签。
    # 把 `<`、`>`、`&` 统一写成 Unicode 转义，JSON.parse 仍等价还原。
    config_json = (
        json.dumps({"matchId": match_id, "player": player}, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    bootstrap = _RECORDER_BOOTSTRAP.replace("__CONFIG__", config_json)
    return f"<script>{bundle}</script><script>{bootstrap}</script>"


def _inject_recorder(html: str, script: str) -> str:
    if not script:
        return html
    index = html.lower().rfind("</body>")
    if index >= 0:
        return html[:index] + script + html[index:]
    return html + script


@router.get("/matches/{match_id}/preview/{player}", include_in_schema=False)
async def web_coding_preview(
    match_id: str,
    player: str,
    request: Request,
    token: str = Query(default=""),
    record: bool = Query(default=False),
) -> HTMLResponse:
    """Serve one submitted HTML page in an isolated preview document.

    The response carries its own restrictive CSP: inline CSS/JS work for the
    preview, but no external network, no same-origin access (iframe uses
    sandbox="allow-scripts"), and the server never executes submitted markup.
    """
    from ..auth import AuthError, authenticate

    config = auth_config()
    if config.mode == "token":
        authorization = request.headers.get("authorization")
        if not authorization and token:
            authorization = f"Bearer {token}"
        try:
            authenticate(config, authorization)
        except AuthError as exc:
            raise HTTPException(status_code=exc.status, detail=str(exc)) from None
    # account 模式下预览是公开内容：未登录也能看已提交的页面，登录与否不影响只读展示。
    safe_match_id(match_id)
    db_path = db_path_of(request)
    if not has_match(db_path, match_id):
        raise HTTPException(status_code=404, detail="比赛不存在")
    events = read_match(db_path, match_id)
    html = ""
    for event in reversed(events):
        if event.get("type") != "state.changed":
            continue
        public = (event.get("payload") or {}).get("publicState") or {}
        for item in public.get("submissions") or []:
            if item.get("player") == player and isinstance(item.get("html"), str):
                html = item["html"]
                break
        if html:
            break
    if not html:
        raise HTTPException(status_code=404, detail="该选手尚未提交网页")
    headers = {
        "Content-Security-Policy": (
            # `sandbox allow-scripts` also isolates direct top-level opens
            # (`wcOpen`): model-authored HTML must never share the app origin.
            "sandbox allow-scripts; default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
            "img-src data: blob:; font-src data:; media-src 'none'; connect-src 'none'; "
            "form-action 'none'; base-uri 'none'; frame-ancestors 'self'"
        ),
        "X-Frame-Options": "SAMEORIGIN",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }
    if record:
        html = _inject_recorder(html, _recorder_script(match_id, player))
    return HTMLResponse(content=html, headers=headers)

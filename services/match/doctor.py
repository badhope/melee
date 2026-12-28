"""`melee doctor`: preflight checks for an agent endpoint before kickoff."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

_MINIMAL_ENVELOPE = {
    "model": "probe",
    "messages": [{"role": "user", "content": "Reply with the single word OK."}],
    "max_tokens": 8,
    "temperature": 0,
}


def _check_env(api_key_env: str) -> dict[str, Any]:
    if not api_key_env:
        return {"name": "env", "ok": True, "detail": "no API key variable specified (optional for local endpoints)"}
    reference = api_key_env.strip()
    if reference.startswith("{env:") and reference.endswith("}"):
        reference = reference[5:-1]
    value = os.environ.get(reference, "")
    if not value:
        return {"name": "env", "ok": False, "detail": f"environment variable {reference} is missing or empty"}
    return {"name": "env", "ok": True, "detail": f"environment variable {reference} is present"}


def _check_ssrf(base_url: str) -> dict[str, Any]:
    if not base_url:
        return {"name": "ssrf", "ok": True, "detail": "no base URL specified (advisory only)"}
    from .outbound import OutboundAddressError, check_base_url

    try:
        normalized = check_base_url(base_url)
    except OutboundAddressError as exc:
        return {"name": "ssrf", "ok": False, "detail": str(exc)}
    return {"name": "ssrf", "ok": True, "detail": f"endpoint allowed: {normalized}"}


def _check_protocol_json(model: str) -> dict[str, Any]:
    try:
        encoded = json.dumps(_MINIMAL_ENVELOPE)
        decoded = json.loads(encoded)
        if not (isinstance(decoded.get("messages"), list) and decoded["messages"][0].get("content")):
            return {"name": "protocol_json", "ok": False, "detail": "canonical request lost its messages"}
    except (TypeError, ValueError) as exc:
        return {"name": "protocol_json", "ok": False, "detail": f"canonical request is not JSON serializable: {exc}"}
    if not model:
        return {"name": "protocol_json", "ok": True, "detail": "canonical OpenAI-compatible request encodes cleanly (model unset)"}
    return {"name": "protocol_json", "ok": True, "detail": f"canonical request for model {model} encodes cleanly"}


def _check_probe(base_url: str, model: str, api_key_env: str, timeout: float) -> dict[str, Any]:
    if not base_url:
        return {"name": "probe", "ok": False, "detail": "probe requires --base-url"}
    if not model:
        return {"name": "probe", "ok": False, "detail": "probe requires --model"}
    from .outbound import OutboundAddressError, check_base_url, open_no_redirect

    try:
        normalized = check_base_url(base_url).rstrip("/")
    except OutboundAddressError as exc:
        return {"name": "probe", "ok": False, "detail": str(exc)}
    api_key = ""
    if api_key_env:
        reference = api_key_env.strip()
        if reference.startswith("{env:") and reference.endswith("}"):
            reference = reference[5:-1]
        api_key = os.environ.get(reference, "")
        if not api_key:
            return {"name": "probe", "ok": False, "detail": "API key environment variable is missing"}
    payload = {**_MINIMAL_ENVELOPE, "model": model}
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(
        normalized + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with open_no_redirect(request, timeout=timeout) as response:  # nosec B310 - scheme validated above
            body = json.loads(response.read().decode("utf-8", "replace"))
        choices = body.get("choices") if isinstance(body, dict) else None
        if not isinstance(choices, list) or not choices:
            return {"name": "probe", "ok": False, "detail": "endpoint replied 2xx but without a choices array"}
        return {"name": "probe", "ok": True, "detail": "minimal chat completion probe succeeded"}
    except urllib.error.HTTPError as exc:
        return {"name": "probe", "ok": False, "detail": f"endpoint returned HTTP {exc.code}"}
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        # Never echo request headers or keys; only the failure class/message.
        return {"name": "probe", "ok": False, "detail": f"probe failed: {type(exc).__name__}"}


def run_doctor(
    *,
    base_url: str = "",
    model: str = "",
    api_key_env: str = "",
    probe: bool = False,
    timeout: float = 8.0,
) -> dict[str, Any]:
    """Run preflight checks; never echoes API key values."""
    checks = [
        _check_env(api_key_env),
        _check_ssrf(base_url),
        _check_protocol_json(model),
    ]
    if probe:
        checks.append(_check_probe(base_url, model, api_key_env, timeout))
    return {
        "ok": all(check["ok"] for check in checks),
        "checks": checks,
        "model": model,
        "baseUrlConfigured": bool(base_url),
    }
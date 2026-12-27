"""Minimal multi-protocol model client for evaluation runs.

BYOK keys live only in the worker process after decryption. Error messages are
redacted before they touch run results or logs. Three wire protocols are
supported: OpenAI-compatible, Anthropic Messages and Gemini generateContent.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import httpx

from ..outbound import OutboundAddressError, check_base_url


class EvalModelError(RuntimeError):
    """Safe, user-facing model invocation failure (never contains the API key)."""

    def __init__(self, message: str, *, status: int | None = None, retryable: bool = False) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.retryable = retryable

    @property
    def fatal(self) -> bool:
        return self.status in {400, 401, 403, 404, 405, 422}


@dataclass
class EvalModelConfig:
    base_url: str
    api_key: str
    model: str
    protocol: str = "openai"
    temperature: float = 0.2
    max_tokens: int = 4096
    timeout_s: float = 90.0
    max_retries: int = 1


@dataclass
class CompletionResult:
    text: str
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    elapsed_ms: int


def redact_text(text: str, secret: str) -> str:
    value = str(text or "")
    if secret:
        value = value.replace(secret, "[redacted]")
    return value[:500]


def _as_int(value: Any) -> int | None:
    if isinstance(value, (int, float)) and value >= 0:
        return int(value)
    return None


def _content_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        parts: list[str] = []
        for item in value:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts)
    return ""


def _extract(protocol: str, body: dict[str, Any]) -> tuple[str, int | None, int | None, int | None]:
    if protocol == "openai":
        choices = body.get("choices") or []
        if not isinstance(choices, list) or not choices:
            raise EvalModelError("模型响应缺少 choices")
        message = (choices[0] or {}).get("message") or {}
        text = _content_text(message.get("content"))
        usage = body.get("usage") or {}
        return (
            text,
            _as_int(usage.get("prompt_tokens")),
            _as_int(usage.get("completion_tokens")),
            _as_int(usage.get("total_tokens")),
        )
    if protocol == "anthropic":
        blocks = body.get("content") or []
        if not isinstance(blocks, list):
            blocks = []
        text = "".join(str(block.get("text") or "") for block in blocks if isinstance(block, dict) and block.get("type") == "text")
        usage = body.get("usage") or {}
        input_tokens = _as_int(usage.get("input_tokens"))
        output_tokens = _as_int(usage.get("output_tokens"))
        total = input_tokens + output_tokens if input_tokens is not None and output_tokens is not None else None
        return text, input_tokens, output_tokens, total
    if protocol == "gemini":
        candidates = body.get("candidates") or []
        if not isinstance(candidates, list) or not candidates:
            raise EvalModelError("Gemini 响应缺少 candidates")
        parts = (((candidates[0] or {}).get("content") or {}).get("parts")) or []
        text = "".join(str(part.get("text") or "") for part in parts if isinstance(part, dict))
        usage = body.get("usageMetadata") or {}
        input_tokens = _as_int(usage.get("promptTokenCount"))
        output_tokens = _as_int(usage.get("candidatesTokenCount"))
        total = _as_int(usage.get("totalTokenCount"))
        if total is None and input_tokens is not None and output_tokens is not None:
            total = input_tokens + output_tokens
        return text, input_tokens, output_tokens, total
    raise EvalModelError(f"不支持的模型协议：{protocol}")


def _request_spec(
    config: EvalModelConfig,
    messages: list[dict[str, str]],
    *,
    max_tokens: int | None = None,
) -> tuple[str, dict[str, str], dict[str, Any]]:
    model_name = config.model
    max_tokens_value = int(max_tokens or config.max_tokens)
    if config.protocol == "openai":
        url = f"{config.base_url.rstrip('/')}/chat/completions"
        headers = {"Authorization": f"Bearer {config.api_key}", "Content-Type": "application/json"}
        payload = {
            "model": model_name,
            "messages": messages,
            "temperature": config.temperature,
            "max_tokens": max_tokens_value,
        }
        return url, headers, payload
    if config.protocol == "anthropic":
        url = f"{config.base_url.rstrip('/')}/messages"
        headers = {
            "x-api-key": config.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        system = "\n\n".join(item["content"] for item in messages if item.get("role") == "system")
        turns = [
            {"role": item["role"], "content": item["content"]}
            for item in messages
            if item.get("role") in {"user", "assistant"}
        ]
        payload: dict[str, Any] = {
            "model": model_name,
            "max_tokens": max_tokens_value,
            "temperature": config.temperature,
            "messages": turns or [{"role": "user", "content": ""}],
        }
        if system:
            payload["system"] = system
        return url, headers, payload
    if config.protocol == "gemini":
        url = f"{config.base_url.rstrip('/')}/models/{model_name}:generateContent"
        headers = {"x-goog-api-key": config.api_key, "Content-Type": "application/json"}
        system = "\n\n".join(item["content"] for item in messages if item.get("role") == "system")
        contents = [
            {"role": "model" if item.get("role") == "assistant" else "user", "parts": [{"text": item["content"]}]}
            for item in messages
            if item.get("role") in {"user", "assistant"}
        ]
        payload = {
            "contents": contents,
            "generationConfig": {"temperature": config.temperature, "maxOutputTokens": max_tokens_value},
        }
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        return url, headers, payload
    raise EvalModelError(f"不支持的模型协议：{config.protocol}")


def complete(
    config: EvalModelConfig,
    messages: list[dict[str, str]],
    *,
    max_tokens: int | None = None,
    client: httpx.Client | None = None,
) -> CompletionResult:
    """Call the configured model and return its text plus token usage."""
    try:
        check_base_url(config.base_url)
    except OutboundAddressError as exc:
        raise EvalModelError(f"模型端点地址被出站校验拒绝：{exc}") from None
    url, headers, payload = _request_spec(config, messages, max_tokens=max_tokens)
    started = time.monotonic()
    last_message = "模型请求失败"
    last_status: int | None = None
    own_client = client is None
    http = client or httpx.Client(timeout=config.timeout_s)
    try:
        for attempt in range(max(0, config.max_retries) + 1):
            try:
                response = http.post(url, headers=headers, json=payload)
            except httpx.HTTPError as exc:
                last_message = f"连接模型端点失败：{redact_text(str(exc), config.api_key)}"
                last_status = None
                if attempt < max(0, config.max_retries):
                    time.sleep(0.4 * (attempt + 1))
                    continue
                raise EvalModelError(last_message, status=None) from None
            if response.status_code >= 400:
                last_status = response.status_code
                last_message = f"模型端点返回 HTTP {response.status_code}：{redact_text(response.text, config.api_key)}"
                retryable = response.status_code in {408, 409, 425, 429, 500, 502, 503, 504}
                if retryable and attempt < max(0, config.max_retries):
                    time.sleep(0.5 * (attempt + 1))
                    continue
                raise EvalModelError(last_message, status=last_status, retryable=retryable)
            try:
                body = response.json()
            except ValueError:
                raise EvalModelError("模型端点返回的不是 JSON", status=None) from None
            try:
                text, input_tokens, output_tokens, total_tokens = _extract(config.protocol, body)
            except EvalModelError:
                raise
            except Exception as exc:  # noqa: BLE001
                raise EvalModelError(f"解析模型响应失败：{type(exc).__name__}") from None
            elapsed_ms = int((time.monotonic() - started) * 1000)
            if not text.strip():
                raise EvalModelError("模型返回空响应", status=last_status)
            return CompletionResult(
                text=text,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=total_tokens,
                elapsed_ms=elapsed_ms,
            )
        raise EvalModelError(last_message, status=last_status)
    finally:
        if own_client:
            http.close()


def probe(config: EvalModelConfig) -> dict[str, Any]:
    """Small connectivity probe used by POST /eval/models/{id}/test."""
    result = complete(
        config,
        [
            {"role": "system", "content": "You are a connectivity probe. Reply with OK only."},
            {"role": "user", "content": "Reply OK"},
        ],
        max_tokens=16,
    )
    return {
        "ok": True,
        "elapsedMs": result.elapsed_ms,
        "replyPreview": result.text.strip()[:120],
        "usage": {
            "inputTokens": result.input_tokens,
            "outputTokens": result.output_tokens,
            "totalTokens": result.total_tokens,
        },
    }
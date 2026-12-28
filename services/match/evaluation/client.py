"""Minimal multi-protocol model client for evaluation runs.

BYOK keys live only in the worker process after decryption. Error messages are
redacted before they touch run results or logs. Three wire protocols are
supported: OpenAI-compatible, Anthropic Messages and Gemini generateContent;
their wire format lives in ``services.match.model_wire`` (shared with the match
LLM player), and retries use ``tenacity``.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import httpx
from tenacity import Retrying, retry_if_exception_type, stop_after_attempt, wait_incrementing

from ..model_wire import (
    WireError,
    anthropic_request,
    decode_reply,
    gemini_request,
    openai_request,
)
from ..model_wire import (
    as_int as _as_int,  # noqa: F401 - 保留给现有测试/调用方从 client 导入
)
from ..model_wire import (
    content_text as _content_text,  # noqa: F401 - 保留给现有测试/调用方从 client 导入
)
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


def _extract(protocol: str, body: dict[str, Any]) -> tuple[str, int | None, int | None, int | None]:
    try:
        reply = decode_reply(protocol, body, strict=True)
    except WireError as exc:
        raise EvalModelError(str(exc)) from None
    return reply.text, reply.input_tokens, reply.output_tokens, reply.total_tokens


def _request_spec(
    config: EvalModelConfig,
    messages: list[dict[str, str]],
    *,
    max_tokens: int | None = None,
) -> tuple[str, dict[str, str], dict[str, Any]]:
    base = config.base_url.rstrip("/")
    max_tokens_value = int(max_tokens or config.max_tokens)
    if config.protocol == "openai":
        url = f"{base}/chat/completions"
        headers = {"Authorization": f"Bearer {config.api_key}", "Content-Type": "application/json"}
        payload = openai_request(
            model=config.model,
            messages=messages,
            max_tokens=max_tokens_value,
            temperature=config.temperature,
        )
        return url, headers, payload
    if config.protocol == "anthropic":
        url = f"{base}/messages"
        headers = {
            "x-api-key": config.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        payload = anthropic_request(
            model=config.model,
            messages=messages,
            max_tokens=max_tokens_value,
            temperature=config.temperature,
        )
        return url, headers, payload
    if config.protocol == "gemini":
        url = f"{base}/models/{config.model}:generateContent"
        headers = {"x-goog-api-key": config.api_key, "Content-Type": "application/json"}
        payload = gemini_request(
            model=config.model,
            messages=messages,
            max_tokens=max_tokens_value,
            temperature=config.temperature,
        )
        return url, headers, payload
    raise EvalModelError(f"不支持的模型协议：{config.protocol}")


class _RetryableCompletion(Exception):
    def __init__(self, message: str, *, status: int | None, retryable: bool) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.retryable = retryable


class _FatalCompletion(Exception):
    def __init__(self, message: str, *, status: int | None, retryable: bool = False) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.retryable = retryable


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
    own_client = client is None
    http = client or httpx.Client(timeout=config.timeout_s)

    def call_once() -> CompletionResult:
        try:
            response = http.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise _RetryableCompletion(
                f"连接模型端点失败：{redact_text(str(exc), config.api_key)}",
                status=None,
                retryable=False,
            ) from exc
        if response.status_code >= 400:
            message = f"模型端点返回 HTTP {response.status_code}：{redact_text(response.text, config.api_key)}"
            retryable = response.status_code in {408, 409, 425, 429, 500, 502, 503, 504}
            if retryable:
                raise _RetryableCompletion(message, status=response.status_code, retryable=True)
            raise _FatalCompletion(message, status=response.status_code)
        try:
            body = response.json()
        except ValueError:
            raise _FatalCompletion("模型端点返回的不是 JSON", status=None) from None
        try:
            text, input_tokens, output_tokens, total_tokens = _extract(config.protocol, body)
        except EvalModelError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise EvalModelError(f"解析模型响应失败：{type(exc).__name__}") from None
        if not text.strip():
            raise _FatalCompletion("模型返回空响应", status=None)
        return CompletionResult(
            text=text,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            elapsed_ms=int((time.monotonic() - started) * 1000),
        )

    attempts = max(0, config.max_retries) + 1
    retrying = Retrying(
        retry=retry_if_exception_type(_RetryableCompletion),
        stop=stop_after_attempt(attempts),
        wait=wait_incrementing(start=0.4, increment=0.4),
        reraise=True,
    )
    try:
        try:
            return retrying(call_once)
        except _RetryableCompletion as exc:
            raise EvalModelError(exc.message, status=exc.status, retryable=exc.retryable) from None
        except _FatalCompletion as exc:
            raise EvalModelError(exc.message, status=exc.status, retryable=exc.retryable) from None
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

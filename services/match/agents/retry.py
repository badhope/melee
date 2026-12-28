"""选手请求的公共重试骨架：预算检查、可重试判定、线性退避。

HTTPAgent 与 LLM 的三条请求路径此前各写一遍循环，连“最后一次失败直接
返回”的边界都各自维护。这里用 ``tenacity`` 统一控制流，业务差异
（URL、记账、解析）仍留在各自的 send() 里。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

import httpx
from tenacity import RetryError, Retrying, retry_if_exception_type, stop_after_attempt, wait_incrementing

from .errors import http_failure, transport_failure

T = TypeVar("T")
_TransportFormatter = Callable[[Exception, str], str]


class _RetryableFailure(Exception):
    """一次可重试的失败；消息已经脱敏，随异常带给 tenacity。"""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def with_retry(
    *,
    attempts: int,
    backoff_s: float,
    send: Callable[[], tuple[T | None, str | None]],
    api_key: str,
    ensure_budget: Callable[[], None] | None = None,
    error_chars: int = 500,
    transport_message: _TransportFormatter | None = None,
) -> tuple[T | None, str | None]:
    """执行 send()，失败按 429/5xx 重试；send() 也可直接返回终态失败。

    transport_message 用于给非 HTTP 状态类失败换前缀（流式路径用
    errors.stream_failure，保留 `[stream-error]` 区分于普通请求）。
    """
    format_transport = transport_message or transport_failure
    last = "[transport-error] 未知错误"
    total_attempts = max(1, int(attempts))
    backoff = max(0.0, float(backoff_s))

    def attempt_once() -> tuple[T | None, str | None]:
        nonlocal last
        # 预算检查放在每次尝试之前：重试也要计入；它不是 RetryableFailure，
        # 因此预算异常会直接冒泡，而不是被吞成一次普通犯规。
        if ensure_budget is not None:
            ensure_budget()
        try:
            result, failure = send()
        except httpx.HTTPStatusError as exc:
            last, retryable = http_failure(exc, api_key, error_chars)
            if not retryable:
                return None, last
            raise _RetryableFailure(last) from exc
        except Exception as exc:  # noqa: BLE001 - 任何失败都要变成一次可记录的犯规
            last = format_transport(exc, api_key)
            raise _RetryableFailure(last) from exc
        if failure is not None:
            return None, failure
        return result, None

    retrying = Retrying(
        retry=retry_if_exception_type(_RetryableFailure),
        stop=stop_after_attempt(total_attempts),
        wait=wait_incrementing(start=backoff, increment=backoff),
        reraise=False,
    )
    try:
        return retrying(attempt_once)
    except RetryError as exc:
        failure = exc.last_attempt.exception()
        return None, failure.message if isinstance(failure, _RetryableFailure) else last


def retry_for(
    config: object,
    send: Callable[[], tuple[T | None, str | None]],
    *,
    ensure_budget: Callable[[], None] | None = None,
    error_chars: int = 500,
    transport_message: _TransportFormatter | None = None,
) -> tuple[T | None, str | None]:
    """按选手配置里的 max_retries / retry_backoff_s 执行 with_retry。"""
    return with_retry(
        attempts=max(0, config.max_retries) + 1,  # type: ignore[attr-defined]
        backoff_s=config.retry_backoff_s,  # type: ignore[attr-defined]
        send=send,
        api_key=config.api_key,  # type: ignore[attr-defined]
        ensure_budget=ensure_budget,
        error_chars=error_chars,
        transport_message=transport_message,
    )

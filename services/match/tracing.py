"""分布式追踪：把 HTTP → 队列 → worker → Runner 串进同一条 OpenTelemetry trace。

为什么单独成模块：
- 追踪必须**默认关闭**：本地单测与单机部署不应该因为没起 collector 就变慢或报错。
  所以所有 OpenTelemetry 导入都延迟到真正启用时发生，关闭时热路径只有
  一个 `get_current_span()` 判断。
- trace 上下文要跨进程：HTTP 请求的 server span 用 W3C `traceparent` 写进
  `jobs.trace_parent` 列，worker 领取任务时再恢复父上下文。把 traceparent
  放在 payload JSON 里会污染任务载荷并可能被 `/jobs` 回显；独立列更干净。
- 追踪是"锦上添花"：任何 exporter 初始化失败只记日志、不影响服务启动。

启用方式（.env.example 有完整说明）：
    MELEE_TRACING=otlp
    MELEE_TRACING_ENDPOINT=http://127.0.0.1:4318/v1/traces
然后打开 Jaeger UI 按 traceId 搜索即可看到一次建场的完整路径。
"""

from __future__ import annotations

import atexit
import logging
import re
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

logger = logging.getLogger("melee.tracing")

_LOCK = threading.Lock()
_PROVIDER: Any | None = None
_EXPORTER: Any | None = None
_HTTPX_INSTRUMENTED = False
_ATEXIT_REGISTERED = False

_TRACEPARENT_RE = re.compile(r"^00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})$")
_ZERO_TRACE = "0" * 32

# 内部 span 名与属性都用常量：拼错属性名会导致 Jaeger 里查不到，测试也能守住。
SPAN_QUEUE_PUBLISH = "melee.queue.publish"
SPAN_JOB_PROCESS = "melee.job.process"
SPAN_MATCH_PLAY = "melee.match.play"
SPAN_MATCH_TURN = "melee.match.turn"
SPAN_AGENT_ACT = "melee.agent.act"

_ENABLED_MODES = {"otlp", "on", "1", "true", "jaeger"}


def _trace_api() -> Any:
    from opentelemetry import trace

    return trace


def tracing_enabled() -> bool:
    """配置上是否启用了追踪（不判断 provider 是否已建好）。"""
    from .settings import settings

    return settings().tracing.strip().lower() in _ENABLED_MODES


def _build_provider(exporter: Any, service_name: str, *, batch: bool) -> Any:
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor

    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    provider.add_span_processor(BatchSpanProcessor(exporter) if batch else SimpleSpanProcessor(exporter))
    return provider


def _otlp_exporter(endpoint: str, timeout: float) -> Any:
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

    return OTLPSpanExporter(endpoint=endpoint, timeout=timeout)


def _instrument_httpx(provider: Any) -> None:
    """给 httpx 出站调用加子 span（模型 API、webhook 等）。

    全局只挂一次；测试里 reset_tracing() 会摘掉，避免跨用例污染。
    """
    global _HTTPX_INSTRUMENTED
    try:
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

        instrumentor = HTTPXClientInstrumentor()
        if not instrumentor.is_instrumented_by_opentelemetry:
            instrumentor.instrument(tracer_provider=provider)
        _HTTPX_INSTRUMENTED = True
    # aqg: top-level boundary
    except Exception as exc:  # noqa: BLE001 - 追踪不能影响主流程
        logger.warning("httpx 追踪插桩失败（忽略）：%s", exc)


def configure_tracing(app: Any = None, *, exporter: Any | None = None, service_name: str | None = None) -> bool:
    """初始化追踪并给 FastAPI app 插桩。返回是否启用。

    - exporter 不为空：测试/嵌入方注入（如 InMemorySpanExporter），走 SimpleSpanProcessor。
    - 否则读 settings：MELEE_TRACING 关闭时直接返回 False，不导入 SDK。
    - 同一进程重复调用复用同一个 provider；新的 app 实例分别插桩。
    """
    global _PROVIDER, _EXPORTER, _ATEXIT_REGISTERED

    from .settings import settings

    cfg = settings()
    if _PROVIDER is None and exporter is None and not tracing_enabled():
        return False

    with _LOCK:
        if _PROVIDER is None:
            try:
                if exporter is None:
                    if not cfg.tracing_endpoint.strip():
                        logger.warning("MELEE_TRACING 已开启但 MELEE_TRACING_ENDPOINT 为空，跳过追踪")
                        return False
                    exporter = _otlp_exporter(cfg.tracing_endpoint.strip(), cfg.tracing_timeout)
                    provider = _build_provider(
                        exporter,
                        (service_name or cfg.tracing_service_name).strip() or "melee-match",
                        batch=True,
                    )
                else:
                    provider = _build_provider(
                        exporter, (service_name or cfg.tracing_service_name).strip() or "melee-test", batch=False
                    )
            # aqg: top-level boundary
            except Exception as exc:  # noqa: BLE001 - collector 配置错误不该阻止服务启动
                logger.warning("追踪初始化失败（继续无追踪运行）：%s", exc)
                return False
            _PROVIDER = provider
            _EXPORTER = exporter
            if not _ATEXIT_REGISTERED:
                atexit.register(_shutdown_provider)
                _ATEXIT_REGISTERED = True
        provider = _PROVIDER

    if app is not None:
        excluded = cfg.tracing_excluded_urls.strip()
        try:
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

            FastAPIInstrumentor.instrument_app(
                app,
                tracer_provider=provider,
                excluded_urls=excluded or None,
            )
        # aqg: top-level boundary
        except Exception as exc:  # noqa: BLE001
            logger.warning("FastAPI 追踪插桩失败（忽略）：%s", exc)
    _instrument_httpx(provider)
    return True


def reset_tracing() -> None:
    """测试与进程收尾用：关闭 provider 并摘掉全局 httpx 插桩。"""
    global _PROVIDER, _EXPORTER, _HTTPX_INSTRUMENTED
    with _LOCK:
        provider = _PROVIDER
        _PROVIDER = None
        _EXPORTER = None
    if _HTTPX_INSTRUMENTED:
        try:
            from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

            instrumentor = HTTPXClientInstrumentor()
            if instrumentor.is_instrumented_by_opentelemetry:
                instrumentor.uninstrument()
        # aqg: top-level boundary
        except Exception:  # noqa: BLE001
            pass
        _HTTPX_INSTRUMENTED = False
    if provider is not None:
        try:
            provider.shutdown()
        # aqg: top-level boundary
        except Exception:  # noqa: BLE001
            pass


def _shutdown_provider() -> None:
    if _PROVIDER is not None:
        reset_tracing()


def active() -> bool:
    """当前进程是否真的有可导出的 provider（不只是配置开着）。"""
    return _PROVIDER is not None


def flush_tracing(timeout_ms: int = 5000) -> None:
    """强制刷新待导出的 span（测试与脚本收尾用）；未启用时什么都不做。"""
    provider = _PROVIDER
    if provider is None:
        return
    try:
        provider.force_flush(timeout_ms)
    # aqg: top-level boundary
    except Exception:  # noqa: BLE001
        pass


def get_tracer() -> Any:
    """返回 tracer：启用时来自配置好的 provider，否则是 OpenTelemetry 的 no-op tracer。"""
    if _PROVIDER is not None:
        return _PROVIDER.get_tracer("melee.match")
    try:
        return _trace_api().get_tracer("melee.match")
    except Exception:  # noqa: BLE001 - 缺依赖时退回完全空实现
        return None


def _current_span() -> Any:
    try:
        return _trace_api().get_current_span()
    except Exception:  # noqa: BLE001
        return None


def current_trace_id() -> str | None:
    """当前上下文的 traceId（32 位 hex）；没有有效 span 时返回 None。"""
    span = _current_span()
    if span is None:
        return None
    try:
        context = span.get_span_context()
    except Exception:  # noqa: BLE001
        return None
    if context is None or not getattr(context, "is_valid", False):
        return None
    return f"{context.trace_id:032x}"


def current_traceparent() -> str | None:
    """把当前上下文注入成 W3C traceparent，供队列跨进程传递。"""
    if current_trace_id() is None:
        return None
    try:
        from opentelemetry.propagate import inject

        carrier: dict[str, str] = {}
        inject(carrier)
        value = carrier.get("traceparent")
        return value if value and trace_id_of(value) else None
    # aqg: top-level boundary
    except Exception:  # noqa: BLE001
        return None


def trace_id_of(traceparent: str | None) -> str | None:
    """从 traceparent 里取 traceId；格式不合法或全零时返回 None。"""
    if not isinstance(traceparent, str):
        return None
    match = _TRACEPARENT_RE.match(traceparent.strip().lower())
    if not match:
        return None
    trace_id = match.group(1)
    if trace_id == _ZERO_TRACE:
        return None
    return trace_id


def context_from_traceparent(traceparent: str | None) -> Any | None:
    """把 W3C traceparent 还原成父上下文；无效输入返回 None（当作新 trace 根）。"""
    if trace_id_of(traceparent) is None:
        return None
    try:
        from opentelemetry.propagate import extract

        ctx = extract({"traceparent": traceparent.strip().lower()})
        return ctx if ctx is not None else None
    # aqg: top-level boundary
    except Exception:  # noqa: BLE001
        return None


def _clean_attributes(attributes: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in attributes.items():
        if value is None:
            continue
        if isinstance(value, bool):
            out[key] = value
        elif isinstance(value, (int, float, str)):
            out[key] = value
        else:
            out[key] = str(value)
    return out


@contextmanager
def span(name: str, *, context: Any | None = None, kind: str = "internal", **attributes: Any) -> Iterator[Any]:
    """创建一个当前上下文里的子 span；未配置 SDK 时所有操作都是无害的空操作。"""
    tracer = get_tracer()
    if tracer is None:
        yield _NullSpan()
        return
    try:
        from opentelemetry.trace import SpanKind

        kind_enum = {
            "internal": SpanKind.INTERNAL,
            "server": SpanKind.SERVER,
            "client": SpanKind.CLIENT,
            "producer": SpanKind.PRODUCER,
            "consumer": SpanKind.CONSUMER,
        }.get(kind, SpanKind.INTERNAL)
        manager = tracer.start_as_current_span(
            name,
            context=context,
            kind=kind_enum,
            attributes=_clean_attributes(attributes),
            record_exception=True,
            set_status_on_exception=True,
        )
    # aqg: top-level boundary
    except Exception:  # noqa: BLE001 - 追踪故障不能打断业务
        yield _NullSpan()
        return
    with manager as current:
        yield current


class _NullSpan:
    """没有 SDK 时给业务代码一个可调 set_attribute 的空对象。"""

    def set_attribute(self, _key: str, _value: Any) -> None:
        return None

    def record_exception(self, _exc: BaseException) -> None:
        return None

    def set_status(self, *_args: Any, **_kwargs: Any) -> None:
        return None


def mark_error(span: Any, exc: BaseException) -> None:
    """把异常记到 span 并置 ERROR 状态；空 span / 未启用时静默跳过。"""
    if span is None or isinstance(span, _NullSpan):
        return
    try:
        from opentelemetry.trace import Status, StatusCode

        span.record_exception(exc)
        span.set_status(Status(StatusCode.ERROR, str(exc)[:200]))
    # aqg: top-level boundary
    except Exception:  # noqa: BLE001
        pass
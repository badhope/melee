"""比赛服务的 HTTP 组合根：中间件、生命周期、路由挂载。

路由实现按业务域拆在 `routes/` 下：
- `matches.py`   建场 / 事件 / 回放 / 战报 / 赛事库 / 统计 / SSE
- `season_routes.py` 赛季
- `media.py`     剪辑 / 分享卡 / 媒体票据
- `director.py`  导播台
- `share.py`     分享落地页
- `system.py`    健康探针 / 赛制清单 / 任务 / 调度

这里只保留跨域的东西：鉴权中间件、安全响应头、CORS、生命周期。
任何一个端点都不应该在这个文件里实现。
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from . import tracing
from .auth import AuthError, authenticate
from .observability import install_metrics
from .routes import ROUTERS
from .routes.common import auth_config, visible
from .scheduler import start_from_env, stop_current
from .settings import settings
from .version import APP_VERSION
from .worker import ensure_inline_worker, stop_inline_worker

logger = logging.getLogger("melee.match")

# 413 时丢弃请求体的时间上限（秒）。给慢客户端设硬边界，避免拖住工作线程。
_BODY_DRAIN_SECONDS = 2.0

# episode 导入走单列上限（8 MiB + 包装开销），不能被全局 2 MiB 请求体上限拦死。
_EPISODE_IMPORT_PATHS = frozenset({"/matches/import-episode", "/matches/import-episode/live"})


def _body_limit_for_path(path: str) -> int:
    """请求体上限只有一个来源：普通接口用全局设置，episode 导入用 episode 上限。"""
    limit = settings().max_body_bytes
    if path in _EPISODE_IMPORT_PATHS:
        from .episode import EPISODE_BODY_OVERHEAD, MAX_EPISODE_BYTES

        return max(limit, MAX_EPISODE_BYTES + EPISODE_BODY_OVERHEAD)
    return limit


class _BodyTooLarge(Exception):
    """ASGI receive 包装器内部信号：请求体实际字节超过当前路径上限。"""


class _BodySizeLimitMiddleware:
    """按实际收到的字节数限制请求体，堵住 chunked / 无 Content-Length 绕过。

    `security_headers` 只检查客户端声明的 Content-Length；声明为 chunked 或
    故意把 Content-Length 写小时，旧实现会把整个 body 读进内存。这里在
    receive 层累计字节数，超限就中断路由并向客户端返回可读 413。
    """

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        limit = _body_limit_for_path(str(scope.get("path") or ""))
        total = 0
        more_after_breach = False
        response_started = False

        async def limited_receive() -> dict[str, Any]:
            nonlocal total, more_after_breach
            message = await receive()
            if message.get("type") == "http.request":
                total += len(message.get("body", b""))
                if total > limit:
                    more_after_breach = bool(message.get("more_body", False))
                    raise _BodyTooLarge()
            return message

        async def tracking_send(message: dict[str, Any]) -> None:
            nonlocal response_started
            if message.get("type") == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
            return
        except _BodyTooLarge:
            pass
        if response_started:
            return
        # 和 security_headers 一样：把剩余 body 在时间预算内丢干净，客户端才读得到 413。
        if more_after_breach:
            deadline = asyncio.get_running_loop().time() + _BODY_DRAIN_SECONDS
            while True:
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    break
                try:
                    message = await asyncio.wait_for(receive(), timeout=remaining)
                except Exception:  # noqa: BLE001 - 客户端断开或超时都停止丢弃
                    break
                if message.get("type") != "http.request" or not message.get("more_body", False):
                    break
        response = JSONResponse(
            status_code=413,
            content={"detail": f"请求体超过 {limit} 字节上限"},
            headers={"Connection": "close"},
        )
        await response(scope, receive, send)

_SENSITIVE_FIELDS = {"apikey", "api_key", "authorization", "secret", "password", "token", "credential"}


def _safe_validation_value(value: Any, *, field: str = "") -> Any:
    field_name = field.lower()
    if any(marker in field_name for marker in _SENSITIVE_FIELDS):
        return "[redacted]"
    if isinstance(value, dict):
        return {key: _safe_validation_value(item, field=str(key)) for key, item in value.items()}
    if isinstance(value, list):
        return [_safe_validation_value(item, field=field) for item in value]
    if isinstance(value, tuple):
        return tuple(_safe_validation_value(item, field=field) for item in value)
    if isinstance(value, str):
        if "@" in value or "?" in value or "#" in value:
            from urllib.parse import urlsplit

            try:
                parsed = urlsplit(value)
            except ValueError:
                return "[redacted]"
            if parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment:
                return "[redacted]"
    return value


def _safe_validation_errors(exc: RequestValidationError) -> list[dict[str, Any]]:
    safe: list[dict[str, Any]] = []
    for error in exc.errors():
        item = dict(error)
        loc = tuple(item.get("loc") or ())
        field = str(loc[-1]) if loc else ""
        if any(marker in field.lower() for marker in _SENSITIVE_FIELDS):
            item["input"] = "[redacted]"
        elif "baseurl" in field.lower() or "endpoint" in field.lower():
            item["input"] = _safe_validation_value(item.get("input"), field=field)
        elif "input" in item:
            item["input"] = _safe_validation_value(item["input"], field=field)
        # Pydantic v2 stores the original ValueError in ctx.error; returning it
        # directly makes JSON serialization fail and may expose validator input.
        item.pop("ctx", None)
        item["msg"] = _safe_validation_value(item.get("msg"), field=field)
        safe.append(item)
    return safe


def _validation_error_response(_request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": _safe_validation_errors(exc)})


# 兼容旧调用点：DB_PATH 由 create_app 决定，模块级默认值来自配置。
DB_PATH = Path(settings().db)

# 事件可见性过滤对外仍以 api.visible 暴露（测试直接引用）。
__all__ = ["DB_PATH", "create_app", "app", "visible"]


def _apply_security_headers(app: FastAPI) -> None:
    origins = settings().origin_list

    @app.middleware("http")
    async def security_headers(request: Request, call_next: Any) -> Any:
        """安全响应头 + 请求体上限。

        没有这些头时，任何同源注入都能被浏览器当作脚本执行；
        没有体积上限时，一个 2.2MB 的 script 列表会被原样接收并落库。
        """
        limit = _body_limit_for_path(request.url.path)
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > limit:
            # 413 要"可读"，但**不能死等**。
            #
            # 协议事实：客户端发完整个 body 才会去读响应；服务端若不把 body
            # 读走就关闭，内核会给客户端 RST，客户端只看到 ConnectionResetError，
            # 永远读不到"请求体太大"这句话。而同步读满 3MB 又可能被慢客户端挂住。
            #
            # 折中：丢弃时给两个硬边界——最多丢 `content-length` 声明的大小
            # （它是客户端承诺要发的总量，多读无意义）、最多等 2 秒。
            # 关键：必须把**声明长度的全部**读走才能干净关闭，只读 limit 会剩
            # 余数据留在内核缓冲，客户端读响应时照样 RST（实测）。
            declared = int(length)
            dropped = 0
            deadline = asyncio.get_running_loop().time() + _BODY_DRAIN_SECONDS
            try:
                async for chunk in request.stream():
                    dropped += len(chunk)
                    if dropped >= declared or asyncio.get_running_loop().time() > deadline:
                        break
            except Exception:  # noqa: BLE001 - 客户端提前断开是正常路径
                pass
            return JSONResponse(
                status_code=413,
                content={"detail": f"请求体超过 {limit} 字节上限"},
                headers={"Connection": "close"},
            )
        response = await call_next(request)
        # 限流头由 guard() 挂在 request.state 上，这里统一落到响应：
        # 逐个端点写会漏（33 个端点，新增一个就漏一个）。
        for name, value in getattr(request.state, "rate_limit", {}).items():
            response.headers.setdefault(name, value)
        # 把当前 traceId 回给客户端：报障时贴上它，运维能在 Jaeger 直接定位整条链路。
        trace_id = tracing.current_trace_id()
        if trace_id:
            response.headers.setdefault("X-Trace-Id", trace_id)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-site")
        # 前端是零构建的原生 ES module，没有内联脚本；CSP 只放行同源资源与内联样式。
        # connect-src 跟随 CORS 配置：分端口部署时前端要能直连 API。
        connect = " ".join(["'self'", *[origin for origin in origins if origin != "*"]])
        embed_origins = settings().embed_origin_list
        embed_page = request.url.path.startswith("/embed/") or request.url.path == "/watch.html"
        frame_ancestors = "'self'" + (" " + " ".join(embed_origins) if embed_origins else "")
        frame_value = frame_ancestors if embed_page else "'none'"
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self' 'sha256-gh7NRJ7MEWdYUGMcXx0SUMJY93gUi2UqlztG1amlvwA='; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; media-src 'self'; "
            f"connect-src {connect}; frame-ancestors {frame_value}; "
            "base-uri 'self'; form-action 'self'",
        )
        if embed_page:
            if embed_origins:
                # 现代浏览器看 CSP；XFO 对跨域白名单只会误伤，去掉。
                response.headers["X-Frame-Options"] = ""
                del response.headers["X-Frame-Options"]
            else:
                response.headers["X-Frame-Options"] = "SAMEORIGIN"
        if auth_config().mode != "off":
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response


def _apply_metrics_auth(app: FastAPI) -> None:
    @app.middleware("http")
    async def guard_metrics(request: Request, call_next: Any) -> Any:
        """指标端点在 token 模式下同样要鉴权：请求量与错误率也是情报。"""
        if request.url.path in {"/metrics", "/metrics/business"} and auth_config().mode != "off":
            try:
                authenticate(auth_config(), request.headers.get("authorization"))
            except AuthError as exc:
                return JSONResponse(status_code=exc.status, content={"detail": str(exc)})
        return await call_next(request)


def _apply_account_csrf(app: FastAPI) -> None:
    """account 模式下的跨站写请求防线。

    HttpOnly cookie 由浏览器自动携带；SameSite=Lax 已挡住跨站 POST，这里再用
    Origin 的 host[:port] 做一层校验（无 Origin 的 curl/脚本请求放行，保持 API 兼容）。
    只比 hostname 会放过「同主机不同端口」的跨站写入，因此必须带上端口（含 IPv6 方括号）。
    """
    @app.middleware("http")
    async def guard_account_origin(request: Request, call_next: Any) -> Any:
        if settings().auth == "account" and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("origin")
            if origin:
                from urllib.parse import urlsplit

                try:
                    origin_netloc = (urlsplit(origin).netloc or "").lower()
                except ValueError:
                    origin_netloc = ""
                host_header = (request.headers.get("host") or "").strip().lower()
                if not host_header:
                    host_header = (request.url.netloc or "").lower()
                if not origin_netloc or not host_header or origin_netloc != host_header:
                    return JSONResponse(status_code=403, content={"detail": "跨站请求被拒绝"})
        return await call_next(request)


def create_app(db_path: Path | None = None) -> FastAPI:
    """构造 HTTP 应用。`db_path` 默认沿用模块级 `DB_PATH`（测试会 patch 它）。"""
    resolved = Path(db_path) if db_path is not None else Path(DB_PATH)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        start_from_env(resolved)
        if settings().inline_worker:
            ensure_inline_worker(resolved)
        try:
            yield
        finally:
            stop_inline_worker()
            stop_current()

    app = FastAPI(
        title="melee match service",
        version=APP_VERSION,
        lifespan=lifespan,
        # token 模式下不公开接口表：/docs 与 /openapi.json 之前无需鉴权即可读。
        docs_url=None if auth_config().mode != "off" else "/docs",
        redoc_url=None if auth_config().mode != "off" else "/redoc",
        openapi_url=None if auth_config().mode != "off" else "/openapi.json",
    )
    app.add_exception_handler(RequestValidationError, _validation_error_response)
    app.state.db_path = resolved

    # 观众端与比赛服务分开部署（静态站点 + API），本地开发跨端口。
    # 上线时用 MELEE_CORS_ORIGINS 收窄；默认 * 只适合本机演示。
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings().origin_list or ["*"],
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["*"],
    )
    # 事件列表是最大的响应体：一场长对局可达数 MB。gzip 只压缩
    # 大于 1KB 的普通响应；Starlette 默认跳过 text/event-stream，
    # 所以 SSE 的逐条推送不会被缓冲，直播延迟不受影响。
    app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=6)
    # 流式/无 Content-Length 请求的实际字节上限；必须位于 security_headers 内层，
    # 让声明了超大 Content-Length 的请求仍走上面那个可读 413 快速路径。
    app.add_middleware(_BodySizeLimitMiddleware)

    _apply_security_headers(app)
    _apply_account_csrf(app)
    install_metrics(app, resolved)
    _apply_metrics_auth(app)
    # 必须最后挂：Starlette 后添加的中间件在外层，OpenTelemetry 的 server span
    # 才能包住安全头中间件，`X-Trace-Id` 响应头也才有活跃 span 可读。
    tracing.configure_tracing(app)

    for router in ROUTERS:
        app.include_router(router)

    # 静态前端挂到根路径：单端口即可打开观战页，不用再起第二个 http.server。
    # 必须放在所有 API 路由之后，否则 "/" 的挂载会吞掉它们。
    web_dir = Path(__file__).resolve().parents[2] / "apps" / "web"
    if web_dir.is_dir():
        app.mount("/", StaticFiles(directory=str(web_dir), html=True), name="web")

    return app


app = create_app()

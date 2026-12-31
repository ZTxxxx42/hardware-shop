"""FastAPI 应用入口:实例、路由注册、CORS、结构化日志、探针与全局异常处理。

启动方式:uvicorn app.main:app --reload
"""
from __future__ import annotations

import logging
import os
import re
import sys
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.router import api_router
from app.core.config import settings
from app.core.db import engine
from app.core.exceptions import AppError
from app.core.logging import configure_logging, request_id_var
from app.services.wechat import close_wechat_client

_WEAK_SECRET_KEYS = {"", "change-me", "please-change-me"}
_MIN_SECRET_KEY_BYTES = 32
_REQUEST_ID_SAFE_RE = re.compile(r"^[a-zA-Z0-9._-]{1,64}$")

logger = logging.getLogger("app.http")


def _validate_runtime_security() -> None:
    if not settings.debug:
        secret = settings.secret_key.strip()
        if secret in _WEAK_SECRET_KEYS or len(secret.encode("utf-8")) < _MIN_SECRET_KEY_BYTES:
            raise RuntimeError(
                "生产环境(DEBUG=false)禁止使用默认或过短的 SECRET_KEY，"
                "请在环境变量中配置至少 32 字节的随机密钥"
            )
        if "*" in settings.cors_origins:
            raise RuntimeError("生产环境(DEBUG=false)禁止在 CORS_ORIGINS 中配置通配符 *")


def _print_dev_banner() -> None:
    if not settings.debug or "PYTEST_CURRENT_TEST" in os.environ:
        return
    banner = (
        "\n"
        "============================================================\n"
        "  恒泰五金 · 后端 API 已启动（本地开发模式）\n"
        "============================================================\n"
        "  API 根路径        http://127.0.0.1:8000/\n"
        "  Swagger 接口文档  http://127.0.0.1:8000/docs\n"
        "  ReDoc 接口文档    http://127.0.0.1:8000/redoc\n"
        "  健康检查          http://127.0.0.1:8000/healthz\n"
        "------------------------------------------------------------\n"
        "  前端页面（需另起前端服务，或直接运行根目录 dev.ps1 / dev.sh）：\n"
        "  买家端 shop-web   http://127.0.0.1:5173/\n"
        "  管理端 admin-web  http://127.0.0.1:5174/admin/\n"
        "  小程序 mp-shop    http://127.0.0.1:5175/\n"
        "============================================================\n"
    )
    sys.stderr.write(banner)
    sys.stderr.flush()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    configure_logging(settings.log_level)
    _validate_runtime_security()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    _print_dev_banner()
    try:
        yield
    finally:
        close_wechat_client()
        engine.dispose()


def _db_ready_response() -> JSONResponse:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        logger.warning("readiness_db_unavailable")
        return JSONResponse(status_code=503, content={"status": "degraded", "db": "unavailable"})
    return JSONResponse(status_code=200, content={"status": "ok", "db": "ok"})


def create_app() -> FastAPI:
    configure_logging(settings.log_level)
    app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=lifespan)

    if settings.enable_gzip:
        app.add_middleware(GZipMiddleware, minimum_size=500)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        inbound_id = (request.headers.get("X-Request-ID") or "").strip()
        req_id = inbound_id if _REQUEST_ID_SAFE_RE.match(inbound_id) else uuid4().hex
        request.state.request_id = req_id
        token = request_id_var.set(req_id)
        started = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Request-ID"] = req_id
            if request.url.path.startswith("/uploads/"):
                response.headers.setdefault("X-Content-Type-Options", "nosniff")
                response.headers.setdefault(
                    "Content-Security-Policy", "default-src 'none'; img-src 'self'"
                )
            return response
        except Exception:
            status_code = 500
            logger.exception(
                "unhandled_exception",
                extra={"method": request.method, "path": request.url.path, "request_id": req_id},
            )
            return JSONResponse(
                status_code=500,
                content={
                    "code": "INTERNAL_ERROR",
                    "message": "服务器内部错误",
                    "detail": "服务器内部错误",
                    "request_id": req_id,
                },
                headers={"X-Request-ID": req_id},
            )
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.info(
                "http_request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                },
            )
            request_id_var.reset(token)

    upload_path = Path(settings.upload_dir)
    upload_path.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(upload_path)), name="uploads")

    app.include_router(api_router)

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "code": "VALIDATION_ERROR",
                "message": "参数校验失败",
                "detail": jsonable_encoder(exc.errors()),
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
        req_id = getattr(request.state, "request_id", None) or request_id_var.get()
        logger.exception(
            "unhandled_exception",
            extra={"method": request.method, "path": request.url.path, "request_id": req_id},
        )
        return JSONResponse(
            status_code=500,
            content={
                "code": "INTERNAL_ERROR",
                "message": "服务器内部错误",
                "detail": "服务器内部错误",
                "request_id": req_id,
            },
            headers={"X-Request-ID": req_id},
        )

    @app.get("/", include_in_schema=False)
    def root_index() -> JSONResponse:
        """非 Docker 直连后端根路径的友好提示（Nginx 生产部署由前端接管 /）。"""
        return JSONResponse(
            status_code=200,
            content={
                "service": settings.app_name,
                "status": "ok",
                "api_prefix": settings.api_prefix,
                "docs": "/docs",
                "redoc": "/redoc",
                "health": "/healthz",
                "hint": "前端页面请访问 shop-web(http://127.0.0.1:5173/) / admin-web(http://127.0.0.1:5174/admin/)，或使用根目录 dev.ps1 / dev.sh 一键启动",
            },
        )

    @app.get("/livez", tags=["健康检查"])
    def livez() -> JSONResponse:
        """进程存活探针（不依赖外部数据库，避免 DB 抖动引起容器反复重启）。"""
        return JSONResponse(status_code=200, content={"status": "ok"})

    @app.get("/readyz", tags=["健康检查"])
    def readyz() -> JSONResponse:
        """就绪探针（检查数据库连通性）。"""
        return _db_ready_response()

    @app.get("/healthz", tags=["健康检查"])
    def healthz() -> JSONResponse:
        """向后兼容的健康检查端点（等价于 /readyz）。"""
        return _db_ready_response()

    return app


app = create_app()

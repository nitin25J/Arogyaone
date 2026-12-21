"""FastAPI application entry point and initialization."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging
import re
import time
import uuid

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.v1.endpoints.health import router as health_router
from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import ErrorResponse, register_exception_handlers
from app.core.logging import configure_logging, request_id_ctx
from app.core.rate_limit import RateLimitMiddleware, SlidingWindowRateLimiter
from app.db.session import dispose_engine


logger = logging.getLogger("arogyaone.http")
_SAFE_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class RequestContextMiddleware:
    """Pure ASGI middleware to attach request IDs and log request summaries."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming_id = self._extract_request_id(scope)
        request_id = incoming_id or f"req_{uuid.uuid4().hex[:12]}"
        scope.setdefault("state", {})["request_id"] = request_id

        token = request_id_ctx.set(request_id)
        start = time.perf_counter()
        status_code = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                headers = list(message.get("headers", []))
                if not any(k.lower() == b"x-request-id" for k, _ in headers):
                    headers.append((b"x-request-id", request_id.encode("ascii")))
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.info(
                "HTTP request completed",
                extra={
                    "request_id": request_id,
                    "http_method": scope.get("method", "UNKNOWN"),
                    "http_path": scope.get("path", ""),
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                },
            )
            request_id_ctx.reset(token)

    @staticmethod
    def _extract_request_id(scope: Scope) -> str | None:
        for key, value in scope.get("headers", []):
            if key.lower() == b"x-request-id":
                decoded = value.decode("ascii", errors="ignore").strip()
                if _SAFE_REQUEST_ID_RE.match(decoded):
                    return decoded
                return None
        return None


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and clean database engine disposal on shutdown."""
    yield
    dispose_engine()


def create_app(settings_override: Settings | None = None) -> FastAPI:
    """Create and configure the Arogyaone FastAPI application instance."""
    settings = settings_override or get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Arogyaone backend API for transparent healthcare facility discovery, "
            "reference pricing, and navigation focused initially on Madhya Pradesh."
        ),
        debug=settings.debug,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        responses={
            422: {"model": ErrorResponse, "description": "Validation Error"},
            500: {"model": ErrorResponse, "description": "Internal Server Error"},
        },
    )

    register_exception_handlers(application)

    rate_limiter = SlidingWindowRateLimiter(
        window_seconds=settings.rate_limit_window_seconds,
        default_limit=settings.rate_limit_default_per_window,
        compute_limit=settings.rate_limit_compute_per_window,
        assistant_limit=settings.rate_limit_assistant_per_window,
        max_tracked_clients=settings.rate_limit_max_tracked_clients,
    )
    application.state.rate_limiter = rate_limiter

    # Starlette executes middleware in reverse add order:
    # CORSMiddleware -> RequestContextMiddleware -> RateLimitMiddleware -> Router
    application.add_middleware(
        RateLimitMiddleware,
        limiter=rate_limiter,
        settings=settings,
    )
    application.add_middleware(RequestContextMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=[
            "X-Request-ID",
            "Retry-After",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset",
        ],
    )

    application.include_router(health_router)
    application.include_router(api_router, prefix=settings.api_v1_prefix)

    return application


app = create_app()

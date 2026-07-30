from __future__ import annotations

import hashlib
from collections.abc import Callable

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

from packages.core.config import get_settings
from packages.core.redis import get_redis

logger = structlog.get_logger(__name__)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; connect-src 'self' ws: wss:; img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'",
        )
        return response


class CSRFMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        settings = get_settings()
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.cookies.get(settings.access_cookie_name):
            cookie_token = request.cookies.get(settings.csrf_cookie_name)
            header_token = request.headers.get("x-csrf-token")
            if not cookie_token or not header_token or cookie_token != header_token:
                return JSONResponse({"detail": "CSRF token missing or invalid."}, status_code=403)
        return await call_next(request)


class RateLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:  # type: ignore[no-untyped-def]
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope, receive=receive)
        if request.url.path in {"/health", "/ready", "/metrics"} or request.url.path.startswith("/static/"):
            await self.app(scope, receive, send)
            return
        settings = get_settings()
        identity = request.headers.get("authorization") or request.headers.get("x-api-key")
        if not identity:
            identity = request.client.host if request.client else "anonymous"
        bucket = hashlib.sha256(identity.encode()).hexdigest()
        key = f"rate:{bucket}:{request.url.path}"
        try:
            redis = get_redis()
            count = await redis.incr(key)
            if count == 1:
                await redis.expire(key, 60)
            if count > settings.rate_limit_per_minute:
                response = JSONResponse({"detail": "Rate limit exceeded."}, status_code=429)
                await response(scope, receive, send)
                return
        except Exception as exc:
            logger.warning("rate_limit_unavailable", error=str(exc))
        await self.app(scope, receive, send)


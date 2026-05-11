"""Middleware de API key opcional.

Comportamento:
- Se `Settings.api_key` for vazia → middleware passa tudo (modo dev).
- Se configurada → toda rota exige header `X-API-Key: <valor>` (exceto /health).
"""
import structlog
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

API_KEY_HEADER = "X-API-Key"
EXEMPT_PATHS = {"/health", "/docs", "/openapi.json", "/redoc"}

_log = structlog.get_logger("api_key")


class ApiKeyMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, api_key: str):
        super().__init__(app)
        self._api_key = api_key.strip() if api_key else ""

    async def dispatch(self, request: Request, call_next):
        if not self._api_key:
            return await call_next(request)
        if request.url.path in EXEMPT_PATHS:
            return await call_next(request)

        provided = request.headers.get(API_KEY_HEADER, "")
        if provided != self._api_key:
            _log.warning(
                "api_key_invalid",
                path=request.url.path,
                provided=bool(provided),
            )
            return JSONResponse(
                status_code=401,
                content={"detail": "API key inválida ou ausente."},
            )
        return await call_next(request)

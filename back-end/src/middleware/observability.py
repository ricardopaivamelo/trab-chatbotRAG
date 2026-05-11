"""Middleware de observabilidade: correlation ID + timing + log de request."""
import time
import uuid

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

REQUEST_ID_HEADER = "X-Request-ID"

_log = structlog.get_logger("http")


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Injeta X-Request-ID, mede duração e propaga contexto para todos os loggers.

    Como funciona:
    - Lê o header X-Request-ID do cliente OU gera um novo UUID.
    - Bind nas contextvars do structlog — qualquer logger.info() dentro do
      request automaticamente carrega request_id, method, path.
    - Mede duração total e devolve no header de resposta também.
    """

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get(REQUEST_ID_HEADER) or str(uuid.uuid4())

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            method=request.method,
            path=request.url.path,
        )

        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            _log.exception("request_failed", duration_ms=duration_ms)
            raise

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers[REQUEST_ID_HEADER] = request_id

        # Não logar /health (polled pelo Docker healthcheck a cada 15s).
        if request.url.path != "/health":
            _log.info(
                "request_completed",
                status_code=response.status_code,
                duration_ms=duration_ms,
            )
        return response

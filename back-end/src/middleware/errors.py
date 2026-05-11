"""Handlers globais de exceção.

Garantem que nenhuma exceção vaze stacktrace HTML pelo HTTP — sempre JSON limpo.
E que toda exceção fica logada com contexto (request_id já vem dos contextvars).
"""
import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

_log = structlog.get_logger("http")


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_exception_handler(
        request: Request, exc: HTTPException
    ) -> JSONResponse:
        _log.warning(
            "http_exception",
            status_code=exc.status_code,
            detail=exc.detail,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        _log.exception(
            "unhandled_exception",
            exception_type=type(exc).__name__,
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "Erro interno do servidor."},
        )

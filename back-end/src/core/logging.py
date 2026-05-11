"""Configuração de logging via structlog.

Modo dev (default): saída legível com chaves coloridas.
Modo produção (ENVIRONMENT=production): saída JSON estruturada
pronta para ingestão em sistemas como Datadog, Loki, ELK.
"""
import logging
import sys

import structlog

from src.core.settings import get_settings


class HealthcheckFilter(logging.Filter):
    """Suprime spam de /health no log de acesso do uvicorn."""

    def filter(self, record: logging.LogRecord) -> bool:
        return "/health" not in record.getMessage()


def configure_logging() -> None:
    settings = get_settings()
    is_prod = settings.environment == "production"
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
    ]

    if is_prod:
        renderer = structlog.processors.JSONRenderer()
    else:
        # colors=False: containers Docker nem sempre renderizam ANSI
        renderer = structlog.dev.ConsoleRenderer(colors=False)

    structlog.configure(
        processors=shared_processors + [renderer],
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )

    # Healthcheck do Docker bate /health a cada 15s — ruído puro no log.
    logging.getLogger("uvicorn.access").addFilter(HealthcheckFilter())


def get_logger(name: str | None = None):
    return structlog.get_logger(name)

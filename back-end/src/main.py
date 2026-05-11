from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from src.core.logging import configure_logging, get_logger
from src.core.settings import get_settings
from src.middleware.api_key import ApiKeyMiddleware
from src.middleware.errors import register_exception_handlers
from src.middleware.observability import CorrelationIdMiddleware
from src.middleware.rate_limit import limiter
from src.routes.chat import router as chat_router
from src.routes.collections import router as collections_router

configure_logging()
log = get_logger("app")

settings = get_settings()

app = FastAPI(title="Trabalho Chatbot RAG", version="0.4.0")

# Rate limiter (slowapi) — precisa estar no app.state ANTES dos routers
app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)

# Ordem importa: add_middleware adiciona como camada EXTERNA (LIFO no request).
# 1º adicionado = innermost.   Último adicionado = roda primeiro.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# API key (se configurada) — barreira de acesso antes de qualquer rota
app.add_middleware(ApiKeyMiddleware, api_key=settings.api_key)
# Correlation ID — camada mais externa, request_id disponível pra tudo
app.add_middleware(CorrelationIdMiddleware)

# Handlers globais
register_exception_handlers(app)


# slowapi precisa de handler dedicado pra 429
@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request, exc: RateLimitExceeded):
    from fastapi.responses import JSONResponse
    log.warning("rate_limit_exceeded", path=request.url.path)
    return JSONResponse(
        status_code=429,
        content={"detail": f"Muitas requisições. Limite: {exc.detail}"},
    )


app.include_router(chat_router)
app.include_router(collections_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "llm_provider": settings.llm_provider}


log.info(
    "app_ready",
    llm_provider=settings.llm_provider,
    env=settings.environment,
    api_key_protected=bool(settings.api_key),
    rate_limit_chat=settings.rate_limit_chat_per_minute,
    rate_limit_upload=settings.rate_limit_upload_per_minute,
)

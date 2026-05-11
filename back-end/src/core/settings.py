"""Configurações tipadas carregadas de variáveis de ambiente / .env.

Usa pydantic-settings (v2) para validação automática + um único ponto
canônico de configuração. Substitui chamadas espalhadas a os.getenv().
"""
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ---------- LLM ----------
    llm_provider: Literal["openai", "ollama"] = "ollama"

    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_chat_model: str = "gemma2:2b"

    # OpenAI
    openai_api_key: str = ""
    openai_chat_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    openai_embedding_dimension: int = 1536

    # ---------- Vector DB ----------
    qdrant_endpoint: str = "http://localhost:6333"
    qdrant_api_key: str = ""

    # ---------- App ----------
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"
    environment: Literal["development", "production"] = "development"

    # ---------- CORS ----------
    cors_allowed_origins: str = "http://localhost:8501"

    # ---------- Rate limit ----------
    rate_limit_chat_per_minute: int = 20
    rate_limit_upload_per_minute: int = 5

    # ---------- Security ----------
    api_key: str = ""
    max_upload_mb: int = 10

    # ---------- RAG ----------
    rag_top_k: int = 4
    rag_chunk_size: int = 800
    rag_chunk_overlap: int = 120
    rag_min_score: float = 0.0

    # ---------- Cache ----------
    embedding_cache_size: int = 1024

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]

    @property
    def qdrant_api_key_or_none(self) -> str | None:
        # Empty string causes qdrant-client to emit insecure-connection warning.
        return self.qdrant_api_key or None


@lru_cache
def get_settings() -> Settings:
    return Settings()

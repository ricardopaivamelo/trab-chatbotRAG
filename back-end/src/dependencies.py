"""Provedores de dependências do FastAPI.

Cada getter é um singleton via lru_cache: instancia uma vez no primeiro
request e reutiliza. Trocas durante testes: app.dependency_overrides[...].
"""
from functools import lru_cache

from src.core.interfaces import EmbeddingsProvider, LLMProvider, VectorStore
from src.core.settings import get_settings
from src.services.cache import CachedEmbeddingsProvider
from src.services.chat_service import ChatService
from src.services.providers.ollama_provider import OllamaChatProvider
from src.services.providers.openai_provider import (
    OpenAIChatProvider,
    OpenAIEmbeddingsProvider,
)
from src.services.qdrant_service import QdrantService


@lru_cache
def get_llm_provider() -> LLMProvider:
    s = get_settings()
    if s.llm_provider == "ollama":
        return OllamaChatProvider(
            base_url=s.ollama_base_url,
            model=s.ollama_chat_model,
        )
    if s.llm_provider == "openai":
        return OpenAIChatProvider(
            api_key=s.openai_api_key,
            model=s.openai_chat_model,
        )
    raise ValueError(f"LLM_PROVIDER desconhecido: {s.llm_provider}")


@lru_cache
def get_embeddings_provider() -> EmbeddingsProvider:
    s = get_settings()
    base = OpenAIEmbeddingsProvider(
        api_key=s.openai_api_key,
        model=s.openai_embedding_model,
        dimension=s.openai_embedding_dimension,
    )
    if s.embedding_cache_size > 0:
        return CachedEmbeddingsProvider(base, max_size=s.embedding_cache_size)
    return base


@lru_cache
def get_vector_store() -> VectorStore:
    s = get_settings()
    return QdrantService(
        endpoint=s.qdrant_endpoint,
        embeddings=get_embeddings_provider(),
        api_key=s.qdrant_api_key_or_none,
        chunk_size=s.rag_chunk_size,
        chunk_overlap=s.rag_chunk_overlap,
        min_score=s.rag_min_score,
    )


@lru_cache
def get_chat_service() -> ChatService:
    s = get_settings()
    return ChatService(
        llm=get_llm_provider(),
        vector_store=get_vector_store(),
        top_k=s.rag_top_k,
    )

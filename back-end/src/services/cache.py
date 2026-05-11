"""Cache LRU em memória para embeddings.

Decorator que envolve qualquer EmbeddingsProvider — vive em memória do
processo (não persiste em disco). Útil porque o mesmo texto re-embedded
custa $$ na OpenAI e ~100ms de latência por chamada.

Chave: SHA-256 hex completo do texto (colisão astronomicamente improvável).
Eviction: LRU via OrderedDict.move_to_end.
"""
import hashlib
from collections import OrderedDict

import structlog

from src.core.interfaces import EmbeddingsProvider

_log = structlog.get_logger("embed_cache")


class CachedEmbeddingsProvider:
    """Decorator LRU sobre um EmbeddingsProvider concreto."""

    def __init__(self, inner: EmbeddingsProvider, max_size: int = 1024):
        if max_size <= 0:
            raise ValueError("max_size precisa ser positivo.")
        self._inner = inner
        self._cache: OrderedDict[str, list[float]] = OrderedDict()
        self._max_size = max_size
        self._hits = 0
        self._misses = 0

    @property
    def name(self) -> str:
        return f"cached:{self._inner.name}"

    @property
    def dimension(self) -> int:
        return self._inner.dimension

    def embed(self, text: str) -> list[float]:
        key = self._key(text)
        if key in self._cache:
            self._hits += 1
            self._cache.move_to_end(key)  # marca como mais recente
            _log.info(
                "embed_cache_hit",
                hits=self._hits,
                misses=self._misses,
                cache_size=len(self._cache),
                hit_rate=round(self._hits / (self._hits + self._misses), 3),
            )
            return self._cache[key]

        vector = self._inner.embed(text)
        self._misses += 1
        self._cache[key] = vector
        if len(self._cache) > self._max_size:
            evicted_key, _ = self._cache.popitem(last=False)
            _log.info("embed_cache_evict", evicted_key=evicted_key[:16])

        _log.info(
            "embed_cache_miss",
            hits=self._hits,
            misses=self._misses,
            cache_size=len(self._cache),
            inner_provider=self._inner.name,
            hit_rate=round(self._hits / (self._hits + self._misses), 3),
        )
        return vector

    @staticmethod
    def _key(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

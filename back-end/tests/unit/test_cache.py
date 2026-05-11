"""Testa o CachedEmbeddingsProvider (LRU)."""
from __future__ import annotations

import pytest

from src.services.cache import CachedEmbeddingsProvider
from tests.conftest import FakeEmbeddings


def test_first_call_is_miss_subsequent_is_hit():
    fake = FakeEmbeddings()
    cache = CachedEmbeddingsProvider(fake, max_size=10)

    v1 = cache.embed("hello world")
    v2 = cache.embed("hello world")
    v3 = cache.embed("hello world")

    assert v1 == v2 == v3
    assert len(fake.calls) == 1  # apenas 1 chamada real ao inner provider


def test_different_texts_are_separate_entries():
    fake = FakeEmbeddings()
    cache = CachedEmbeddingsProvider(fake, max_size=10)

    cache.embed("a")
    cache.embed("b")
    cache.embed("a")  # hit
    cache.embed("c")

    assert len(fake.calls) == 3  # a, b, c — sem repetir o "a"


def test_lru_evicts_oldest_at_max_size():
    fake = FakeEmbeddings()
    cache = CachedEmbeddingsProvider(fake, max_size=2)

    cache.embed("a")  # cache: [a]
    cache.embed("b")  # cache: [a, b]
    cache.embed("c")  # cache: [b, c] — 'a' evicted

    fake.calls.clear()
    cache.embed("a")  # miss porque foi evicted
    assert len(fake.calls) == 1


def test_lru_promotes_on_access():
    fake = FakeEmbeddings()
    cache = CachedEmbeddingsProvider(fake, max_size=2)

    cache.embed("a")
    cache.embed("b")
    cache.embed("a")  # hit: 'a' agora é mais recente
    cache.embed("c")  # evicts 'b' (não 'a')

    fake.calls.clear()
    cache.embed("a")  # hit
    cache.embed("b")  # miss (foi evicted)
    assert len(fake.calls) == 1


def test_dimension_proxied_from_inner():
    fake = FakeEmbeddings()
    cache = CachedEmbeddingsProvider(fake, max_size=5)
    assert cache.dimension == fake.dimension


def test_name_marks_as_cached():
    fake = FakeEmbeddings()
    cache = CachedEmbeddingsProvider(fake, max_size=5)
    assert cache.name == "cached:fake-embed"


def test_rejects_invalid_max_size():
    fake = FakeEmbeddings()
    with pytest.raises(ValueError):
        CachedEmbeddingsProvider(fake, max_size=0)
    with pytest.raises(ValueError):
        CachedEmbeddingsProvider(fake, max_size=-1)

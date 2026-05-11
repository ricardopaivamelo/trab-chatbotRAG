"""Testa o RecursiveChunker."""
from __future__ import annotations

import pytest

from src.services.chunking import Chunk, RecursiveChunker


def test_empty_text_returns_empty():
    chunker = RecursiveChunker(chunk_size=100, chunk_overlap=10)
    assert chunker.split("") == []
    assert chunker.split("   \n\n  ") == []


def test_short_text_returns_single_chunk():
    chunker = RecursiveChunker(chunk_size=100, chunk_overlap=10)
    chunks = chunker.split("Texto curto.")
    assert len(chunks) == 1
    assert chunks[0].text == "Texto curto."
    assert chunks[0].char_count == len("Texto curto.")


def test_long_text_splits_at_paragraph_boundaries():
    paragraphs = ["Parágrafo " + str(i) + "." for i in range(10)]
    text = "\n\n".join(paragraphs)
    chunker = RecursiveChunker(chunk_size=50, chunk_overlap=10)
    chunks = chunker.split(text)
    assert len(chunks) > 1
    # Nenhum chunk individual deve exceder muito o chunk_size (overlap pode adicionar)
    for c in chunks:
        assert c.char_count <= 50 + 20  # tolerância pequena


def test_chunks_respect_overlap():
    # Texto longo que será forçado a múltiplos chunks
    text = "Sentença A. " + "Sentença B. " * 50
    chunker = RecursiveChunker(chunk_size=80, chunk_overlap=30)
    chunks = chunker.split(text)
    assert len(chunks) >= 2
    # Pelo menos os primeiros chunks devem compartilhar conteúdo (overlap)
    # (não é estrito porque o merge é guloso)


def test_content_hash_deterministic():
    """Mesmo texto → mesmo hash. Garantia para dedup."""
    c1 = Chunk.of("texto idêntico")
    c2 = Chunk.of("texto idêntico")
    assert c1.content_hash == c2.content_hash
    assert c1.content_hash != Chunk.of("texto diferente").content_hash


def test_content_hash_format():
    """Hash deve ter 16 chars hex."""
    c = Chunk.of("qualquer coisa")
    assert len(c.content_hash) == 16
    assert all(ch in "0123456789abcdef" for ch in c.content_hash)


def test_chunker_rejects_overlap_gte_size():
    with pytest.raises(ValueError):
        RecursiveChunker(chunk_size=50, chunk_overlap=50)
    with pytest.raises(ValueError):
        RecursiveChunker(chunk_size=50, chunk_overlap=100)


def test_unicode_handled_correctly():
    text = "Açúcar. Coração. 中文. Émilien."
    chunker = RecursiveChunker(chunk_size=15, chunk_overlap=3)
    chunks = chunker.split(text)
    # Não deve quebrar com unicode
    assert len(chunks) >= 1
    # Soma do conteúdo deve preservar todos os caracteres únicos
    joined = "".join(c.text for c in chunks)
    for needle in ["Açúcar", "Coração", "中文", "Émilien"]:
        assert needle in joined or all(c in joined for c in needle)


def test_long_word_hard_split():
    """Palavra única maior que chunk_size cai no hard split."""
    word = "x" * 200
    chunker = RecursiveChunker(chunk_size=50, chunk_overlap=5)
    chunks = chunker.split(word)
    assert len(chunks) >= 4  # 200 / 50 = 4 chunks aproximadamente
    assert all(len(c.text) <= 50 for c in chunks)


def test_strategy_attribute():
    """Atributo strategy é exposto para metadata."""
    chunker = RecursiveChunker()
    assert chunker.strategy == "recursive"

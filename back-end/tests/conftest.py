"""Fixtures compartilhados entre os testes.

Inclui mocks estruturais que satisfazem os Protocols sem precisar herdar
de nada — vantagem do PEP 544 Protocol.
"""
from __future__ import annotations

import pytest


# -------------------- Fakes que satisfazem os Protocols --------------------


class FakeLLM:
    """Implementação fake que satisfaz LLMProvider."""

    name = "fake-llm"

    def __init__(self, response: str = "RESPOSTA MOCKADA"):
        self.response = response
        self.calls: list[dict] = []

    def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        history: list[dict] | None = None,
        temperature: float = 0.7,
    ) -> str:
        self.calls.append(
            {
                "prompt": prompt,
                "system": system,
                "history": history or [],
                "temperature": temperature,
            }
        )
        return self.response


class FakeEmbeddings:
    """Implementação fake que satisfaz EmbeddingsProvider."""

    name = "fake-embed"
    dimension = 8

    def __init__(self):
        self.calls: list[str] = []

    def embed(self, text: str) -> list[float]:
        self.calls.append(text)
        # vetor determinístico baseado no texto pra estabilidade dos testes
        return [(ord(c) % 7) / 7.0 for c in text[: self.dimension].ljust(self.dimension)]


class FakeVectorStore:
    """Implementação fake que satisfaz VectorStore.

    Coleções e seus resultados são programáveis via construtor.
    """

    def __init__(
        self,
        collections: dict[str, list[dict]] | None = None,
    ):
        self._collections = collections or {}
        self.search_calls: list[tuple[str, str, int]] = []
        self.upload_calls: list[tuple[str, str, str | None]] = []

    def list_collections(self) -> list[str]:
        return list(self._collections.keys())

    def collection_exists(self, name: str) -> bool:
        return name in self._collections

    def create_collection(
        self, name: str, vector_size: int | None = None
    ) -> None:
        self._collections.setdefault(name, [])

    def delete_collection(self, name: str) -> None:
        self._collections.pop(name, None)

    def upload_file(
        self,
        collection_name: str,
        file_path: str,
        source_name: str | None = None,
    ) -> int:
        self.upload_calls.append((collection_name, file_path, source_name))
        # simula que indexou 3 chunks
        return 3

    def search(
        self, collection_name: str, query: str, limit: int = 5
    ) -> list[dict]:
        self.search_calls.append((collection_name, query, limit))
        return self._collections.get(collection_name, [])[:limit]


# -------------------- pytest fixtures --------------------


@pytest.fixture
def fake_llm():
    return FakeLLM()


@pytest.fixture
def fake_embeddings():
    return FakeEmbeddings()


@pytest.fixture
def fake_vector_store():
    return FakeVectorStore(
        collections={
            "vazia": [],
            "com-dados": [
                {
                    "id": "1",
                    "score": 0.95,
                    "payload": {
                        "text": "Trecho A sobre RAG.",
                        "source": "doc.pdf",
                        "page": 1,
                    },
                },
                {
                    "id": "2",
                    "score": 0.80,
                    "payload": {
                        "text": "Trecho B sobre embeddings.",
                        "source": "doc.pdf",
                        "page": 2,
                    },
                },
            ],
        }
    )

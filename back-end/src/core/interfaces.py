"""Interfaces de domínio (PEP 544 Protocols).

Qualquer classe que exponha a mesma forma satisfaz o Protocol —
sem precisar herdar. Isso desacopla totalmente as implementações.
"""
from typing import Protocol, runtime_checkable


@runtime_checkable
class LLMProvider(Protocol):
    """Modelo de linguagem capaz de gerar respostas conversacionais."""

    name: str

    def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        history: list[dict] | None = None,
        temperature: float = 0.7,
    ) -> str: ...


@runtime_checkable
class EmbeddingsProvider(Protocol):
    """Gera vetores densos a partir de texto."""

    name: str
    dimension: int

    def embed(self, text: str) -> list[float]: ...


@runtime_checkable
class VectorStore(Protocol):
    """Banco vetorial: CRUD de coleções + busca semântica."""

    def list_collections(self) -> list[str]: ...

    def collection_exists(self, name: str) -> bool: ...

    def create_collection(self, name: str, vector_size: int | None = None) -> None: ...

    def delete_collection(self, name: str) -> None: ...

    def upload_file(
        self,
        collection_name: str,
        file_path: str,
        source_name: str | None = None,
    ) -> int: ...

    def search(
        self, collection_name: str, query: str, limit: int = 5
    ) -> list[dict]: ...

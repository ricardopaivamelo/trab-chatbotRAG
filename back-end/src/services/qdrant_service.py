"""Implementação de VectorStore em cima do Qdrant."""
import uuid
from datetime import datetime, timezone
from pathlib import Path

import structlog
from pypdf import PdfReader
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from src.core.interfaces import EmbeddingsProvider
from src.services.chunking import RecursiveChunker

_log = structlog.get_logger("vector_store")

DEFAULT_DISTANCE = Distance.COSINE
DEFAULT_CLIENT_TIMEOUT = 60


class QdrantService:
    """Implementa o protocol VectorStore (ver src/core/interfaces.py)."""

    def __init__(
        self,
        endpoint: str,
        embeddings: EmbeddingsProvider,
        api_key: str | None = None,
        chunk_size: int = 800,
        chunk_overlap: int = 120,
        min_score: float = 0.0,
    ):
        if not endpoint:
            raise ValueError("QDRANT_ENDPOINT não configurada.")
        self._client = QdrantClient(
            url=endpoint,
            api_key=api_key,
            timeout=DEFAULT_CLIENT_TIMEOUT,
        )
        self._embeddings = embeddings
        self._chunker = RecursiveChunker(chunk_size, chunk_overlap)
        self._min_score = min_score

    # ---------- collections CRUD ----------

    def list_collections(self) -> list[str]:
        return [c.name for c in self._client.get_collections().collections]

    def collection_exists(self, name: str) -> bool:
        return self._client.collection_exists(collection_name=name)

    def create_collection(
        self, name: str, vector_size: int | None = None
    ) -> None:
        if self.collection_exists(name):
            return
        size = vector_size or self._embeddings.dimension
        self._client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=size, distance=DEFAULT_DISTANCE),
        )

    def delete_collection(self, name: str) -> None:
        self._client.delete_collection(collection_name=name)

    # ---------- ingestion ----------

    def upload_file(
        self,
        collection_name: str,
        file_path: str,
        source_name: str | None = None,
    ) -> int:
        path = Path(file_path)
        source = source_name or path.name
        if path.suffix.lower() == ".pdf":
            entries = self._extract_pdf(path, source)
        else:
            text = path.read_text(encoding="utf-8")
            chunks = self._chunker.split(text)
            entries = [
                (
                    c.text,
                    {
                        "source": source,
                        "chunk_index": i,
                        "char_count": c.char_count,
                        "content_hash": c.content_hash,
                    },
                )
                for i, c in enumerate(chunks)
            ]

        if not entries:
            _log.warning(
                "indexed_empty", source=source, collection=collection_name
            )
            return 0

        total = self._upload_entries(collection_name, entries)
        total_chars = sum(len(t) for t, _ in entries)
        _log.info(
            "indexed",
            source=source,
            collection=collection_name,
            chunks=total,
            avg_chars=total_chars // total if total else 0,
            total_chars=total_chars,
            chunk_strategy=self._chunker.strategy,
        )
        return total

    def _extract_pdf(self, path: Path, source: str) -> list[tuple[str, dict]]:
        reader = PdfReader(str(path))
        entries: list[tuple[str, dict]] = []
        global_idx = 0
        for page_num, page in enumerate(reader.pages, start=1):
            page_text = page.extract_text() or ""
            if not page_text.strip():
                continue
            page_chunks = self._chunker.split(page_text)
            for i, c in enumerate(page_chunks):
                entries.append(
                    (
                        c.text,
                        {
                            "source": source,
                            "page": page_num,
                            "chunk_index": global_idx,
                            "chunk_index_in_page": i,
                            "char_count": c.char_count,
                            "content_hash": c.content_hash,
                        },
                    )
                )
                global_idx += 1
        return entries

    def _upload_entries(
        self,
        collection_name: str,
        entries: list[tuple[str, dict]],
    ) -> int:
        now = datetime.now(timezone.utc).isoformat()
        texts = [t for t, _ in entries]
        vectors = [self._embeddings.embed(t) for t in texts]
        payloads = [
            {
                "text": text,
                "created_at": now,
                "chunk_strategy": self._chunker.strategy,
                **meta,
            }
            for text, (_, meta) in zip(texts, entries)
        ]
        ids = [str(uuid.uuid4()) for _ in texts]
        points = [
            PointStruct(id=i, vector=v, payload=p)
            for i, v, p in zip(ids, vectors, payloads)
        ]
        self._client.upsert(collection_name=collection_name, points=points)
        return len(texts)

    # ---------- retrieval ----------

    def search(
        self, collection_name: str, query: str, limit: int = 5
    ) -> list[dict]:
        vector = self._embeddings.embed(query)
        score_threshold = self._min_score if self._min_score > 0 else None
        result = self._client.query_points(
            collection_name=collection_name,
            query=vector,
            limit=limit,
            score_threshold=score_threshold,
        )
        return [
            {"id": p.id, "score": p.score, "payload": p.payload}
            for p in result.points
        ]

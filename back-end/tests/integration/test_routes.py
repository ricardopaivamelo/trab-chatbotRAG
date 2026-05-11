"""Testa as rotas HTTP com FastAPI TestClient + dependency_overrides."""
from __future__ import annotations

import os
from collections.abc import Iterator

# Forçar config mínima antes de importar a app (que lê Settings na inicialização)
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("QDRANT_ENDPOINT", "http://qdrant:6333")
os.environ.setdefault("LLM_PROVIDER", "openai")

import pytest
from fastapi.testclient import TestClient

from src.dependencies import (
    get_chat_service,
    get_embeddings_provider,
    get_llm_provider,
    get_vector_store,
)
from src.main import app
from src.services.chat_service import ChatService
from tests.conftest import FakeEmbeddings, FakeLLM, FakeVectorStore


@pytest.fixture
def client_and_fakes() -> Iterator[tuple[TestClient, FakeLLM, FakeVectorStore]]:
    """Cliente HTTP com todas as dependências reais substituídas por fakes."""
    fake_llm = FakeLLM()
    fake_embed = FakeEmbeddings()
    fake_store = FakeVectorStore(
        collections={
            "existe": [
                {
                    "id": "1",
                    "score": 0.9,
                    "payload": {"text": "trecho", "source": "x.pdf", "page": 1},
                }
            ]
        }
    )

    app.dependency_overrides[get_llm_provider] = lambda: fake_llm
    app.dependency_overrides[get_embeddings_provider] = lambda: fake_embed
    app.dependency_overrides[get_vector_store] = lambda: fake_store
    app.dependency_overrides[get_chat_service] = lambda: ChatService(
        llm=fake_llm, vector_store=fake_store
    )

    with TestClient(app) as c:
        yield c, fake_llm, fake_store

    app.dependency_overrides.clear()


def test_health_returns_ok(client_and_fakes):
    client, _, _ = client_and_fakes
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_health_includes_correlation_id_header(client_and_fakes):
    client, _, _ = client_and_fakes
    r = client.get("/health")
    assert "x-request-id" in {k.lower() for k in r.headers}


def test_chat_valid_message_returns_200(client_and_fakes):
    client, fake_llm, _ = client_and_fakes
    r = client.post("/chat", json={"message": "Oi"})
    assert r.status_code == 200
    assert r.json()["response"] == "RESPOSTA MOCKADA"
    assert len(fake_llm.calls) == 1


def test_chat_empty_message_returns_422(client_and_fakes):
    client, _, _ = client_and_fakes
    r = client.post("/chat", json={"message": ""})
    assert r.status_code == 422


def test_chat_oversize_message_returns_422(client_and_fakes):
    client, _, _ = client_and_fakes
    r = client.post("/chat", json={"message": "x" * 2500})
    assert r.status_code == 422


def test_chat_invalid_collection_name_returns_422(client_and_fakes):
    client, _, _ = client_and_fakes
    r = client.post(
        "/chat", json={"message": "oi", "collection": "nome com espaço"}
    )
    assert r.status_code == 422


def test_chat_with_existing_collection_calls_rag(client_and_fakes):
    client, fake_llm, fake_store = client_and_fakes
    r = client.post(
        "/chat", json={"message": "p", "collection": "existe"}
    )
    assert r.status_code == 200
    assert len(fake_store.search_calls) == 1
    assert "trecho" in fake_llm.calls[0]["prompt"]


def test_chat_with_missing_collection_returns_friendly(client_and_fakes):
    client, fake_llm, _ = client_and_fakes
    r = client.post(
        "/chat", json={"message": "p", "collection": "nao-existe"}
    )
    assert r.status_code == 200
    assert "não existe" in r.json()["response"]
    assert fake_llm.calls == []  # LLM nunca foi chamado


def test_list_collections_returns_overrides(client_and_fakes):
    client, _, _ = client_and_fakes
    r = client.get("/collections")
    assert r.status_code == 200
    assert r.json()["collections"] == ["existe"]


def test_create_collection_with_invalid_name_returns_422(client_and_fakes):
    client, _, _ = client_and_fakes
    for bad in ["nome com espaço", "nome/com/barras", "céu", ""]:
        r = client.post("/collections", json={"name": bad})
        assert r.status_code == 422, f"Falhou para nome: {bad!r}"


def test_create_collection_valid_returns_201(client_and_fakes):
    client, _, fake_store = client_and_fakes
    r = client.post("/collections", json={"name": "nova-collection"})
    assert r.status_code == 201
    assert "nova-collection" in fake_store.list_collections()


def test_create_collection_duplicate_returns_409(client_and_fakes):
    client, _, _ = client_and_fakes
    r = client.post("/collections", json={"name": "existe"})
    assert r.status_code == 409

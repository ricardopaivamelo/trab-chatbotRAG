"""Testa o ChatService — orquestração de free-chat vs RAG."""
from __future__ import annotations

from src.services.chat_service import ChatService


def test_empty_message_returns_friendly_error(fake_llm, fake_vector_store):
    service = ChatService(llm=fake_llm, vector_store=fake_vector_store)
    assert "válida" in service.generate_response("")
    assert "válida" in service.generate_response("   ")
    # LLM nunca foi chamado
    assert fake_llm.calls == []


def test_free_chat_uses_system_prompt(fake_llm, fake_vector_store):
    service = ChatService(llm=fake_llm, vector_store=fake_vector_store)
    response = service.generate_response("Oi")
    assert response == "RESPOSTA MOCKADA"
    assert len(fake_llm.calls) == 1
    assert "FIAP AI" in fake_llm.calls[0]["system"]
    # Não é RAG → sem prefixo de contexto
    assert fake_llm.calls[0]["prompt"] == "Oi"


def test_rag_with_existing_collection_passes_context(fake_llm, fake_vector_store):
    service = ChatService(llm=fake_llm, vector_store=fake_vector_store)
    response = service.generate_response("Pergunta", collection="com-dados")
    assert response == "RESPOSTA MOCKADA"
    # Vector store foi consultado
    assert len(fake_vector_store.search_calls) == 1
    name, query, _ = fake_vector_store.search_calls[0]
    assert name == "com-dados"
    assert query == "Pergunta"
    # Prompt enviado ao LLM inclui contexto
    prompt = fake_llm.calls[0]["prompt"]
    assert "Trecho A sobre RAG" in prompt
    assert "Trecho B sobre embeddings" in prompt
    assert "doc.pdf, página 1" in prompt
    # System prompt diferente — modo RAG é estrito
    assert "exclusivamente" in fake_llm.calls[0]["system"]


def test_rag_missing_collection_returns_friendly(fake_llm, fake_vector_store):
    """Bug fix da Fase 6: coleção inexistente não pode quebrar com 500."""
    service = ChatService(llm=fake_llm, vector_store=fake_vector_store)
    response = service.generate_response("oi", collection="nao-existe")
    assert "não existe" in response
    # LLM e search NÃO foram chamados
    assert fake_llm.calls == []
    assert fake_vector_store.search_calls == []


def test_rag_empty_results_returns_friendly(fake_llm, fake_vector_store):
    service = ChatService(llm=fake_llm, vector_store=fake_vector_store)
    response = service.generate_response("X", collection="vazia")
    assert "Não encontrei trechos" in response
    # Search foi chamada (coleção existe), LLM não
    assert len(fake_vector_store.search_calls) == 1
    assert fake_llm.calls == []


def test_history_trimmed_to_limit(fake_llm, fake_vector_store):
    service = ChatService(
        llm=fake_llm, vector_store=fake_vector_store, history_limit=3
    )
    history = [{"role": "user", "content": f"m{i}"} for i in range(10)]
    service.generate_response("nova", history=history)
    sent = fake_llm.calls[0]["history"]
    assert len(sent) == 3
    # Pega os 3 mais recentes
    assert sent == history[-3:]


def test_top_k_passed_to_search(fake_llm, fake_vector_store):
    service = ChatService(
        llm=fake_llm, vector_store=fake_vector_store, top_k=7
    )
    service.generate_response("q", collection="com-dados")
    _, _, limit = fake_vector_store.search_calls[0]
    assert limit == 7

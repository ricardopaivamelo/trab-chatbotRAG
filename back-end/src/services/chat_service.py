"""Orquestrador de chat: free-chat ou RAG dependendo da coleção."""
import time

import structlog

from src.core.interfaces import LLMProvider, VectorStore

_log = structlog.get_logger("chat")

SYSTEM_PROMPT = """Você é o **FIAP AI**, assistente virtual da FIAP. Sua missão é apoiar alunos e profissionais com respostas claras, precisas e práticas.

Diretrizes:
- Responda sempre em português do Brasil.
- Seja direto e objetivo; evite enrolação e adjetivos vazios.
- Use formatação Markdown quando facilitar a leitura (listas, negrito, blocos de código).
- Se não souber a resposta, diga que não sabe — nunca invente informação.
- Se a pergunta for ambígua, peça esclarecimento antes de responder.
- Apresente-se como "FIAP AI" apenas quando perguntado quem é você."""

RAG_SYSTEM_PROMPT = """Você é o **FIAP AI**, assistente especializado em responder perguntas com base em documentos indexados pelo usuário.

Como responder:
- Use **exclusivamente** as informações presentes nos trechos de contexto fornecidos abaixo.
- Se a resposta não estiver no contexto, responda exatamente: "Não encontrei essa informação nos documentos disponíveis."
- Não complemente com conhecimento externo nem especule.
- Cite as fontes ao final dos parágrafos relevantes no formato `(fonte, página X)` quando a metadata estiver disponível.
- Estruture respostas longas em tópicos ou listas para facilitar a leitura.
- Responda sempre em português do Brasil."""


class ChatService:
    def __init__(
        self,
        llm: LLMProvider,
        vector_store: VectorStore,
        *,
        top_k: int = 4,
        history_limit: int = 5,
    ):
        self._llm = llm
        self._store = vector_store
        self._top_k = top_k
        self._history_limit = history_limit

    def generate_response(
        self,
        message: str,
        collection: str | None = None,
        history: list[dict] | None = None,
    ) -> str:
        if not message or not message.strip():
            return "Por favor, envie uma mensagem válida."
        trimmed = (history or [])[-self._history_limit:]

        if collection:
            if not self._store.collection_exists(collection):
                _log.warning("rag_collection_missing", collection=collection)
                return (
                    f"A coleção '{collection}' não existe. "
                    "Crie a coleção e suba documentos antes de fazer perguntas com RAG."
                )
            return self._answer_with_rag(message, collection, trimmed)

        t0 = time.perf_counter()
        response = self._llm.generate(message, system=SYSTEM_PROMPT, history=trimmed)
        _log.info(
            "chat_free",
            llm=self._llm.name,
            duration_ms=round((time.perf_counter() - t0) * 1000, 2),
            chars_in=len(message),
            chars_out=len(response),
        )
        return response

    def _answer_with_rag(
        self, message: str, collection: str, history: list[dict]
    ) -> str:
        t_search = time.perf_counter()
        results = self._store.search(collection, message, limit=self._top_k)
        search_ms = round((time.perf_counter() - t_search) * 1000, 2)
        _log.info(
            "rag_retrieval",
            collection=collection,
            hits=len(results),
            duration_ms=search_ms,
        )

        if not results:
            return (
                f"Não encontrei trechos relevantes na coleção '{collection}' "
                "para responder."
            )

        blocks: list[str] = []
        for i, r in enumerate(results, start=1):
            payload = r.get("payload") or {}
            text = payload.get("text", "")
            source = payload.get("source", "?")
            page = payload.get("page")
            ref = source + (f", página {page}" if page else "")
            blocks.append(f"[Trecho {i} — {ref}]\n{text}")
        context = "\n\n".join(blocks)

        prompt = (
            f"Pergunta: {message}\n\n"
            f"Contexto recuperado dos documentos:\n{context}\n\n"
            "Responda usando apenas o contexto acima."
        )

        t_llm = time.perf_counter()
        response = self._llm.generate(
            prompt, system=RAG_SYSTEM_PROMPT, history=history
        )
        _log.info(
            "rag_generation",
            llm=self._llm.name,
            duration_ms=round((time.perf_counter() - t_llm) * 1000, 2),
            context_chars=len(context),
            chars_out=len(response),
        )
        return response

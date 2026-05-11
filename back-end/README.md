# Back-end — Chatbot RAG API

FastAPI integrado a Qdrant + OpenAI/Ollama, com 7 frentes de melhoria implementadas.
**Veja o [README.md raiz](../README.md) para a visão completa** (arquitetura, endpoints, setup).

## Setup local (sem Docker)

```bash
cd back-end
python -m venv .venv
source .venv/bin/activate          # Linux/Mac
# .venv\Scripts\activate            # Windows
pip install -r requirements.txt
cp .env.example .env                # edite e coloque OPENAI_API_KEY
uvicorn src.main:app --reload --port 8000
```

Note: Qdrant precisa estar rodando separadamente. Sugestão:
```bash
docker run -d -p 6333:6333 -v $(pwd)/qdrant_storage:/qdrant/storage qdrant/qdrant:v1.12.4
```

## Setup com Docker (recomendado)

A partir do diretório raiz do projeto:
```bash
docker compose up -d --build
```
Sobe Qdrant + back-end juntos com hot reload em dev.

## Endpoints

| Método | Rota | Descrição |
|---|---|---|
| GET | `/health` | Status + provider ativo |
| GET | `/collections` | Lista coleções |
| POST | `/collections` | Cria coleção (body: `{"name":"..."}`) |
| POST | `/collections/{name}/documents` | Upload de PDF/TXT/MD para indexar |
| POST | `/chat` | Chat livre ou RAG (body: `{"message":"...","collection":"..."}`) |

Documentação OpenAPI interativa: http://localhost:8000/docs

## Estrutura `src/`

```
src/
├── main.py              # entrypoint: configura logging, monta middlewares
├── dependencies.py      # FastAPI Depends + @lru_cache singletons
├── core/
│   ├── settings.py      # pydantic-settings (todas as env vars)
│   ├── interfaces.py    # Protocols: LLMProvider, EmbeddingsProvider, VectorStore
│   └── logging.py       # structlog config
├── middleware/
│   ├── observability.py # correlation ID + timing
│   ├── errors.py        # handlers globais 500/HTTPException
│   ├── rate_limit.py    # slowapi limiter
│   └── api_key.py       # auth opcional via X-API-Key
├── models/              # Pydantic schemas (request/response)
├── routes/              # chat.py, collections.py
└── services/
    ├── chat_service.py  # orquestrador free-chat vs RAG
    ├── qdrant_service.py # implementa VectorStore
    ├── chunking.py      # RecursiveChunker
    ├── cache.py         # CachedEmbeddingsProvider (decorator LRU)
    └── providers/
        ├── openai_provider.py  # chat + embeddings via OpenAI
        └── ollama_provider.py  # chat via Ollama (httpx, sem SDK)
```

## Testes

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

Ou via container ephemeral (do projeto raiz):
```powershell
.\scripts\dev.ps1 test
```

36 testes, ~2.5s, mocks via Protocols (sem chamar OpenAI/Qdrant).

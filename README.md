# Trabalho Chatbot RAG — Generative AI Advanced Net (2TIAPF 2026)

Back-end FastAPI evoluído a partir do projeto referência do Prof. Julles Mitoura,
integrando banco vetorial real (Qdrant), LLM configurável (OpenAI/Ollama) e
sete frentes de melhoria de design implementadas com justificativa técnica.

> **Atendimento ao enunciado** ([`ENUNCIADO.pdf`](ENUNCIADO.pdf)):
> - ✅ Requisito 1: banco vetorial real provisionado (Qdrant via Docker)
> - ✅ Requisito 2: integração com LLM configurável + embeddings via env vars
> - ✅ Requisito 3: 7 frentes de melhoria (mínimo eram 3) — ver [`docs/DECISOES.md`](docs/DECISOES.md)

---

## Pré-requisitos

- **Docker Desktop** (Win/Mac) ou **Docker Engine** (Linux) — versão 20+
- **PowerShell 7+** (apenas se for usar os scripts em `scripts/`)
- (Opcional) **Ollama** rodando no host se quiser usar LLM local — não obrigatório

---

## Setup rápido

```powershell
# 1. Copiar template de configuração
cd back-end
Copy-Item .env.example .env
# Edite .env: cole sua OPENAI_API_KEY
```

```powershell
# 2. Subir a stack (Qdrant + back-end)
docker compose up -d --build

# 3. Conferir
.\scripts\dev.ps1 status
```

Saída esperada:
```
backend  /health  -> {"status":"ok","llm_provider":"openai"}
qdrant   /healthz -> healthz check passed
```

---

## Arquitetura

```
┌────────────────┐   HTTP    ┌──────────────────────────────────────┐
│  Streamlit     │ ────────► │  FastAPI back-end (porta 8000)       │
│  (front-end,   │           │                                      │
│   intocado)    │           │  /chat        POST  RAG ou free-chat │
└────────────────┘           │  /collections CRUD coleções + upload │
                             │                                      │
                             │  Camadas:                            │
                             │   routes/    ───► dependencies (DI)  │
                             │   services/  ───► providers (LLM)    │
                             │                ───► qdrant_service   │
                             │                ───► cache (LRU)      │
                             │                ───► chunking         │
                             │   middleware/  observability, errors,│
                             │                rate_limit, api_key   │
                             │   core/      settings, interfaces    │
                             └──────────────┬───────────────────────┘
                                            │ gRPC/REST
                                            ▼
                                  ┌──────────────────┐
                                  │  Qdrant          │
                                  │  (porta 6333)    │
                                  │  vetores + meta  │
                                  └──────────────────┘
```

**Pontos arquiteturais:**
- **Inversão de dependência** via `Protocol` (PEP 544): `LLMProvider`, `EmbeddingsProvider`, `VectorStore` desacoplam routes/services das implementações concretas
- **DI via FastAPI `Depends`**: providers são singletons (lru_cache) injetados nas rotas — substituíveis em testes via `app.dependency_overrides`
- **Configuração 100% por env vars** via `pydantic-settings` (zero `os.getenv` espalhado)

---

## Variáveis de ambiente

Ver [`back-end/.env.example`](back-end/.env.example) para o template completo. Principais:

| Variável | Default | Descrição |
|---|---|---|
| `LLM_PROVIDER` | `ollama` | `openai` ou `ollama` |
| `OPENAI_API_KEY` | (vazio) | Necessária para chat OpenAI E embeddings |
| `OPENAI_CHAT_MODEL` | `gpt-4o-mini` | Modelo de chat |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | 1536 dim |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Se LLM_PROVIDER=ollama |
| `QDRANT_ENDPOINT` | `http://localhost:6333` | (auto-sobreescrito no Docker para `http://qdrant:6333`) |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:8501` | Lista separada por vírgula |
| `RATE_LIMIT_CHAT_PER_MINUTE` | `20` | Rate limit por IP em `/chat` |
| `RATE_LIMIT_UPLOAD_PER_MINUTE` | `5` | Rate limit em `/collections/*/documents` |
| `API_KEY` | (vazio) | Se definido, exige header `X-API-Key` |
| `RAG_TOP_K` | `4` | Chunks recuperados por consulta |
| `RAG_CHUNK_SIZE` | `800` | Tamanho alvo dos chunks (chars) |
| `RAG_MIN_SCORE` | `0.0` | Threshold de similaridade para filtrar resultados |
| `EMBEDDING_CACHE_SIZE` | `1024` | Quantos embeddings cabem em memória |

---

## Endpoints

### `GET /health`
```bash
curl http://localhost:8000/health
# {"status":"ok","llm_provider":"openai"}
```

### `GET /collections`
```bash
curl http://localhost:8000/collections
# {"collections":["trabalho-rag"]}
```

### `POST /collections` — criar coleção
```bash
curl -X POST http://localhost:8000/collections \
  -H "Content-Type: application/json" \
  -d '{"name":"trabalho-rag"}'
# {"collections":["trabalho-rag"]}
```

### `POST /collections/{name}/documents` — indexar arquivo
```bash
curl -X POST http://localhost:8000/collections/trabalho-rag/documents \
  -F "file=@ENUNCIADO.pdf"
# {"collection":"trabalho-rag","chunks":9}
```
Aceita: `.txt`, `.md`, `.pdf`. Limite default: 10 MB.

### `POST /chat`
```bash
# Free chat (sem coleção)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Em uma frase, o que é RAG?"}'

# Chat com RAG (com coleção)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Quais são os requisitos obrigatórios?","collection":"trabalho-rag"}'
```

Resposta:
```json
{"response":"Os três requisitos obrigatórios são: 1. Provisionamento... (fonte, página 1)"}
```

Cada response inclui o header `X-Request-ID` para rastreamento em logs.

---

## Comandos úteis (scripts/dev.ps1)

```powershell
.\scripts\dev.ps1 up         # sobe Qdrant + backend
.\scripts\dev.ps1 status     # status + endpoints saudaveis
.\scripts\dev.ps1 logs       # tail dos logs estruturados
.\scripts\dev.ps1 test       # roda 36 testes em ~3s
.\scripts\dev.ps1 shell      # shell dentro do container
.\scripts\dev.ps1 down       # derruba (dados persistem)
.\scripts\dev.ps1 clean      # derruba + apaga volume
```

---

## Rodando os testes

```powershell
.\scripts\dev.ps1 test
```

Saída esperada:
```
==================== 36 passed in 2.45s ====================
```

Cobertura:
- `test_chunking.py` (10 testes): boundary cases, hash, overlap, unicode, hard split
- `test_cache.py` (7 testes): LRU eviction, promotion, dimensão proxiada
- `test_chat_service.py` (7 testes): free-chat, RAG, missing collection, history limit
- `test_routes.py` (12 testes): integration com TestClient + dependency_overrides

---

## Modo desenvolvimento (hot reload)

O `docker-compose.override.yml` é lido automaticamente pelo Docker Compose e:
- Volume-mounta `./back-end/src` no container
- Roda `uvicorn` com `--reload`
- Salva no IDE → reinício automático em ~1s sem rebuild

Para rodar em modo "produção" (sem override):
```bash
docker compose -f docker-compose.yml up
```

---

## As 7 melhorias de design

Ver justificativa técnica completa em [`docs/DECISOES.md`](docs/DECISOES.md).

1. **Separação de camadas + DI + interfaces** — Protocols (PEP 544), pydantic-settings, FastAPI Depends
2. **Observabilidade** — structlog JSON/pretty, correlation ID middleware, error handlers globais
3. **Chunking + metadados** — RecursiveChunker, payload com source/page/hash/timestamp
4. **Cache de embeddings** — LRU em memória com hit/miss/eviction loggados
5. **Segurança** — CORS restrito, slowapi rate limit, validação Pydantic estrita, API key opcional, limite de upload
6. **Testes** — 36 testes pytest cobrindo unit + integration, ~2.5s
7. **Empacotamento** — Dockerfile multi-stage, docker-compose com override de dev, healthchecks

---

## Estrutura de pastas

```
trab-chatbotRAG/
├── docker-compose.yml          # qdrant + backend (produção)
├── docker-compose.override.yml # overrides de dev (hot reload)
├── README.md                   # este arquivo
├── ENUNCIADO.pdf               # enunciado original
├── back-end/                   # ÚNICO escopo do trabalho
│   ├── Dockerfile              # multi-stage, non-root, healthcheck
│   ├── .env.example
│   ├── requirements.txt
│   ├── requirements-dev.txt    # pytest etc — não vai pra imagem prod
│   ├── pytest.ini
│   ├── src/
│   │   ├── main.py
│   │   ├── dependencies.py
│   │   ├── core/
│   │   │   ├── settings.py     # pydantic-settings
│   │   │   ├── interfaces.py   # Protocols
│   │   │   └── logging.py      # structlog config
│   │   ├── middleware/
│   │   │   ├── observability.py
│   │   │   ├── errors.py
│   │   │   ├── rate_limit.py
│   │   │   └── api_key.py
│   │   ├── models/             # Pydantic schemas
│   │   ├── routes/
│   │   └── services/
│   │       ├── chat_service.py
│   │       ├── qdrant_service.py
│   │       ├── chunking.py
│   │       ├── cache.py
│   │       └── providers/
│   │           ├── openai_provider.py
│   │           └── ollama_provider.py
│   └── tests/
│       ├── conftest.py         # FakeLLM, FakeEmbeddings, FakeVectorStore
│       ├── unit/
│       └── integration/
├── front-end/                  # NÃO MODIFICADO (fora do escopo)
├── scripts/
│   └── dev.ps1                 # 8 atalhos pra dev
└── docs/
    ├── PLAN.md                 # plano de execução das 10 fases
    └── DECISOES.md             # documento entregável (≤ 1 página)
```

---

## Aluno e turma

- **Disciplina:** Generative AI Advanced Net
- **Turma:** 2TIAPF 2026
- **Aluno:** Ricardo — RM 565522

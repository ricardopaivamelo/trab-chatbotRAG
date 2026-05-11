# PLAN.md — Trabalho Chatbot RAG (Generative AI Advanced Net · 2TIAPF 2026)

> **Objetivo do trabalho** (do enunciado): Evoluir exclusivamente o back-end do projeto referência,
> entregando versão funcional integrada a banco vetorial real + LLM real + ≥ 3 melhorias de design
> justificadas.
>
> **Nosso objetivo pessoal**: Excelência. Implementar **todas as 7 frentes de melhoria** para maximizar
> o critério de avaliação 3 ("qualidade e profundidade das melhorias de design").

---

## Decisões arquiteturais (já tomadas)

| Decisão | Escolha | Justificativa |
|---|---|---|
| **Banco vetorial** | Qdrant local via Docker Compose | Mantém código atual do `qdrant_service.py`, FREE, zero signup, demonstra IaC (frente 7), funciona offline |
| **LLM (chat)** | Multi-provedor: Ollama (default) + OpenAI (fallback) | Strategy pattern justifica frente 1 (interfaces) + aproveita Gemma local na RTX 2060S + degradação graciosa se Ollama cair |
| **Embeddings** | OpenAI `text-embedding-3-small` (1536 dim) | Indexação roda 1x por chunk (barato, ~$0.02/1M tokens), qualidade PT-BR superior à maioria locais, mantém `vector_size=1536` do código |

---

## Roadmap (10 fases)

### Fase 0 — Setup base ✅ (parcial)
- [x] Criar pasta `trab-chatbotRAG/`
- [x] Copiar back-end + front-end (sem lixo `__pycache__`/`__MACOSX`)
- [x] `.gitignore`
- [x] VSCode aberto
- [ ] `git init` (a fazer quando você quiser)
- [ ] `docs/PLAN.md`, `docs/DECISOES.md` (skeleton)
- [ ] `back-end/.env.example`

### Fase 1 — Infraestrutura local (Qdrant + ambiente)
**Cobre:** Requisito 1 (banco vetorial real provisionado) + Frente 7 (IaC)

- [x] `docker-compose.yml` na raiz: serviço `qdrant` + volume persistente
- [x] `back-end/Dockerfile` multi-stage (build deps + runtime slim, non-root user)
- [x] Adicionar back-end ao docker-compose com `depends_on` + `extra_hosts`
- [x] `back-end/.dockerignore`
- [x] `back-end/.env.example` (template completo de env vars)
- [x] Smoke test: backend healthy, qdrant up, `/health`, `/healthz`, `/collections` verdes (2026-05-11)
- [ ] Atualizar `requirements.txt` (próximas fases conforme aparecerem)

### Fase 2 — Arquitetura: interfaces + DI + settings ✅
**Cobre:** Frente 1 (separação de camadas, DI, padronização)

- [x] `src/core/settings.py` — classe `Settings` com pydantic-settings (lê tudo do `.env`)
- [x] `src/core/interfaces.py` — `Protocol LLMProvider` + `EmbeddingsProvider` + `VectorStore`
- [x] `src/services/providers/openai_provider.py` — implementa `LLMProvider` + `EmbeddingsProvider`
- [x] `src/services/providers/ollama_provider.py` — implementa `LLMProvider` via httpx
- [x] `src/dependencies.py` — fábrica + getters singleton via `@lru_cache`
- [x] Refatorar `routes/chat.py` e `routes/collections.py` para usar `Depends` nova
- [x] Refatorar `chat_service.py` (recebe LLMProvider + VectorStore) e `qdrant_service.py` (recebe EmbeddingsProvider)
- [x] Deletar `openai_service.py` legado
- [x] Atualizar `main.py` (CORS via settings, /health expõe provider ativo)
- [x] Atualizar `requirements.txt` (+ pydantic-settings, + httpx pinado)
- [x] Smoke test: rebuild + `/health` + `/collections` + `/chat` (POST real para GPT-4o-mini) — 2026-05-11

### Fase 3 — Observabilidade: logging + erros + correlation ID ✅
**Cobre:** Frente 2 (tratamento de erros, observabilidade, logging estruturado)

- [x] `src/core/logging.py` — config structlog (JSON em prod, console em dev) + filtro `/health`
- [x] `src/middleware/observability.py` — `CorrelationIdMiddleware` (X-Request-ID + timing)
- [x] `src/middleware/errors.py` — handlers globais (HTTPException + Exception genérico)
- [x] Logs estruturados no `ChatService` (chat_free, rag_retrieval, rag_generation)
- [x] Métricas básicas: `duration_ms`, `chars_in/out`, `hits`, `llm`, `collection`
- [x] Smoke test: POST /chat estruturado, X-Request-ID retornado, error 400 capturado, /health silenciado — 2026-05-11

### Fase 4 — Chunking inteligente + metadados ricos ✅
**Cobre:** Frente 3 (chunking, metadados, qualidade da recuperação)

- [x] `src/services/chunking.py` — `RecursiveChunker` com 9 níveis de separadores + dataclass `Chunk`
- [x] Metadata expandida: `source`, `page`, `chunk_index`, `chunk_index_in_page`, `char_count`, `content_hash`, `created_at`, `chunk_strategy`
- [x] Refatorar `qdrant_service.upload_file()` para usar novo chunker + aceitar `source_name`
- [x] Score threshold no retrieval via `RAG_MIN_SCORE` (env var)
- [x] Fix do bug do source: rota passa `file.filename` em vez de tempfile path
- [x] Validado: indexação de ENUNCIADO.pdf (9 chunks, avg 645 chars) + 3 perguntas com citação correta de página — 2026-05-11

### Fase 5 — Cache de embeddings ✅
**Cobre:** Frente 4 (cache, redução de latência)

- [x] `src/services/cache.py` — `CachedEmbeddingsProvider` (decorator LRU sobre Protocol)
- [x] Dependencies wrap automático quando `EMBEDDING_CACHE_SIZE > 0`
- [x] Log estruturado de hit/miss/evict + hit_rate computado
- [x] Smoke test: 3 chamadas iguais → 465ms → 7ms → 7ms — 2026-05-11

### Fase 6 — Segurança + validação + rate limit ✅
**Cobre:** Frente 5 (segurança, controle de acesso, validação)

- [x] CORS restrito via `Settings.CORS_ALLOWED_ORIGINS` (sem `["*"]`)
- [x] Rate limit com `slowapi`: chat 20/min, upload 5/min, configurável via env
- [x] Handler 429 estruturado com log warning
- [x] Validação Pydantic: `message` 1-2000 chars, `collection` regex `^[a-zA-Z0-9_-]+$` 1-64 chars
- [x] Limite de tamanho de upload via `MAX_UPLOAD_MB` (default 10MB) → 413
- [x] API key middleware opcional (header `X-API-Key`) — desliga se `API_KEY=` vazia
- [x] Fix bonus: coleção inexistente no chat retorna 200 amigável em vez de 500
- [x] Smoke test: 4 testes de validação + 25 rapid-fire (rate limit) — 2026-05-11

### Fase 7 — Testes automatizados ✅
**Cobre:** Frente 6 (cobertura de testes sobre serviços e rotas)

- [x] `requirements-dev.txt` separado (pytest, pytest-asyncio, pytest-cov)
- [x] `pytest.ini` com pythonpath + asyncio auto mode
- [x] `tests/conftest.py` — fakes estruturais (FakeLLM, FakeEmbeddings, FakeVectorStore) que satisfazem Protocols sem herdar
- [x] `tests/unit/test_chunking.py` — 10 testes (boundaries, overlap, hash, unicode, hard split)
- [x] `tests/unit/test_cache.py` — 7 testes (LRU eviction, promotion, dimensão proxiada)
- [x] `tests/unit/test_chat_service.py` — 7 testes (free chat, RAG, missing collection, history limit)
- [x] `tests/integration/test_routes.py` — 12 testes via TestClient + dependency_overrides
- [x] **36 testes, 2.45s, todos passando** rodando em container ephemeral — 2026-05-11

### Fase 8 — Empacotamento + Docker final ✅
**Cobre:** Frente 7 (Docker, Docker Compose, automação)

- [x] `Dockerfile` multi-stage (builder + runtime), non-root user, healthcheck (Fase 1)
- [x] `docker-compose.yml` com `qdrant` + `backend`, networks, depends_on, extra_hosts (Fase 1)
- [x] `docker-compose.override.yml` para dev mode (volume mount + uvicorn --reload + LOG_LEVEL=DEBUG)
- [x] `scripts/dev.ps1` com 8 comandos: up/down/logs/test/shell/rebuild/clean/status
- [x] Verificado: hot reload funciona, dev script testado, endpoints saudáveis — 2026-05-11

### Fase 9 — Documentação ✅
**Cobre:** Entregável 2 + 3 do enunciado

- [x] `README.md` raiz: pré-requisitos, setup, arquitetura ASCII, env vars, endpoints com curl, scripts/dev.ps1, estrutura completa
- [x] `back-end/README.md`: setup local + Docker, endpoints, estrutura `src/`, como rodar testes
- [x] `docs/DECISOES.md`: documento entregável (≤ 1 página) com escolhas de DB/LLM + tabela das 7 frentes com justificativa técnica
- [x] Diagrama textual da arquitetura embutido no README raiz (em vez de arquivo separado)

### Fase 10 — Demo + verificação end-to-end ✅
**Cobre:** Critério de avaliação 1 (funcionamento ponta a ponta)

- [x] ENUNCIADO.pdf indexado: 9 chunks, source="ENUNCIADO.pdf", chunk_strategy="recursive"
- [x] Stack subindo via `docker compose up -d --build`
- [x] 3 perguntas respondidas corretamente com citação de página
- [x] Suíte de testes 36/36 verde em 2.92s
- [x] Logs estruturados visíveis: indexed, rag_retrieval, embed_cache_miss
- [ ] (Pendente) `git init` + commit final + screenshots (opcional para entrega)

---

## Estimativa de tempo

| Fase | Tempo focado | Acumulado |
|---|---|---|
| 0 | 10 min | 10 min |
| 1 | 30 min | 40 min |
| 2 | 60 min | 1h40 |
| 3 | 30 min | 2h10 |
| 4 | 45 min | 2h55 |
| 5 | 20 min | 3h15 |
| 6 | 30 min | 3h45 |
| 7 | 60 min | 4h45 |
| 8 | 30 min | 5h15 |
| 9 | 30 min | 5h45 |
| 10 | 20 min | 6h05 |

**Total estimado:** ~6 horas focadas. Realista quebrar em 2-3 sessões.

---

## Cobertura dos critérios de avaliação

| Critério (peso implícito) | Coberto por |
|---|---|
| 1. Funcionamento ponta a ponta | Fase 10 (demo) + Fase 1 (infra) |
| 2. Adequação/justificativa de DB e LLM | `docs/DECISOES.md` (Fase 9) |
| 3. Qualidade/profundidade das melhorias | Fases 2-8 (7 frentes implementadas) |
| 4. Clareza da documentação técnica | Fase 9 (READMEs + DECISOES + ARQUITETURA) |
| 5. Boas práticas + configs sensíveis | Fase 2 (settings via env) + Fase 6 (segurança) + Fase 7 (testes) |

---

## Riscos e mitigações

| Risco | Mitigação |
|---|---|
| Ollama travar na demo | Multi-provider faz fallback automático para OpenAI |
| Embedding cache crescer demais | LRU com `maxsize` configurável via env |
| Qdrant local perder dados em restart | Volume Docker persistente em `./qdrant_storage` |
| Custos OpenAI subirem | Embeddings cached + apenas chat fallback usa OpenAI |
| Time limit | Fases independentes — pode parar em qualquer ponto após Fase 3 e ainda passar |

---

## Estado atual

- ✅ Fase 0: setup base concluído
- ✅ Fase 1: infra rodando — `docker compose up` validado
- ✅ Fase 2: arquitetura refatorada — settings, interfaces, providers, DI
- ✅ Fase 3: observabilidade — structlog + correlation ID + error handler
- ✅ Fase 4: chunking recursivo + metadados ricos, RAG citando páginas do PDF
- ✅ Fase 5: cache LRU de embeddings, 60x speedup no retrieval em hits
- ✅ Fase 6: segurança — rate limit, validação Pydantic estrita, API key opcional, fix de erro 500
- ✅ Fase 7: 36 testes (10 chunking + 7 cache + 7 chat_service + 12 routes), 2.45s, 100% verdes
- ✅ Fase 8: Docker override pra dev (hot reload) + scripts/dev.ps1 com 8 atalhos
- ✅ Fase 9: documentação completa — README raiz, README back-end, DECISOES.md
- ✅ Fase 10: smoke test final ponta-a-ponta verde — 36 testes + indexação + 3 perguntas
- 🟢 **TRABALHO COMPLETO** — pronto para entregar. Pendente apenas `git init` + commit (decisão do aluno)

# Decisões Técnicas — Trabalho Chatbot RAG

> **Disciplina:** Generative AI Advanced Net · **Turma:** 2TIAPF 2026
> Documento exigido pelo Entregável 3 do enunciado.

## 1. Banco vetorial: **Qdrant** auto-hospedado via Docker Compose

**Justificativa:** Qdrant é mantido pelo cliente oficial usado no projeto referência (`qdrant-client==1.12.1`) — substituí-lo exigiria reescrever o `qdrant_service.py` sem ganho técnico. A versão self-hosted via Docker provisiona uma instância real (atende ao Requisito 1) sem cadastro em nuvem, demonstra **Infrastructure as Code** (frente 7 de melhoria), funciona offline para demo e persiste em volume Docker. Vector size = 1536 (compatível com OpenAI `text-embedding-3-small`), distância cosseno. Endpoint e API key configurados exclusivamente por env vars (`QDRANT_ENDPOINT`, `QDRANT_API_KEY`).

## 2. Modelo de linguagem: **Multi-provedor (OpenAI + Ollama)** via Protocol pattern

**Justificativa:** o enunciado destaca explicitamente flexibilidade de provedor ("OpenAI, Anthropic, Google, Meta, Mistral, Ollama, vLLM"). Implementei um `Protocol LLMProvider` com duas implementações (`OpenAIChatProvider`, `OllamaChatProvider`) selecionáveis pela env var `LLM_PROVIDER`. Vantagens: trocar de provedor não requer mudar código; em produção, fallback gracioso é trivial; embeddings ficam sempre em OpenAI `text-embedding-3-small` (1536 dim) — custo desprezível (~$0.02/1M tokens), excelente qualidade em PT-BR. Chat default é OpenAI `gpt-4o-mini` por relação custo/qualidade; Ollama disponível para execução 100% local sem custos de inferência.

## 3. Sete melhorias de design implementadas

| # | Frente | Implementação | Por quê |
|---|---|---|---|
| 1 | **Camadas + DI + interfaces** | `Protocol` (PEP 544) para LLM/Embeddings/VectorStore; `pydantic-settings` centraliza config; FastAPI `Depends` + `@lru_cache` para singletons | Testabilidade (`app.dependency_overrides`), substituibilidade de providers, zero `os.getenv` espalhado |
| 2 | **Observabilidade** | `structlog` com renderer dev/JSON conforme ambiente; `CorrelationIdMiddleware` injeta `X-Request-ID` em `contextvars`; handlers globais de exceção serializam erros como JSON; filtro silencia spam de `/health` | Rastreabilidade em produção sem grep cego: cada request tem ID único propagado em todos os logs daquele fluxo |
| 3 | **Chunking + metadados ricos** | `RecursiveChunker` com 9 níveis de separadores (parágrafo→linha→sentença→palavra); payload no Qdrant inclui `source`, `page`, `chunk_index`, `char_count`, `content_hash` (SHA-256[:16]), `created_at`, `chunk_strategy`; `RAG_MIN_SCORE` filtra resultados fracos | Chunker antigo cortava palavras no meio; agora preserva semântica. Metadata permite citação de página, dedup e filtros futuros |
| 4 | **Cache de embeddings** | `CachedEmbeddingsProvider` (decorator LRU sobre o Protocol) com `OrderedDict.move_to_end` para promoção; logs estruturados de hit/miss/evict com `hit_rate` computado | Indexar mesmo conteúdo 2x → 0 chamadas pagas. Smoke test mostrou 60x speedup (465ms→7ms) no embed da query repetida |
| 5 | **Segurança** | CORS restrito por env (não `["*"]`); `slowapi` rate limit (chat 20/min, upload 5/min); validação Pydantic com `Field(max_length, pattern)` em todos os inputs; limite de upload por `MAX_UPLOAD_MB`; `ApiKeyMiddleware` opcional via header `X-API-Key` | Defesa em profundidade: validação no schema, throttling por IP, controle de acesso configurável, sem exposição de stacktrace em erro 500 |
| 6 | **Testes automatizados** | 36 testes pytest (10 chunking + 7 cache + 7 chat_service + 12 routes); fakes estruturais usando Protocol sem herança; `requirements-dev.txt` separado para não bloatar imagem; testes rodam em ~2.5s em container ephemeral | Cobertura de unidade (services, chunker, cache) + integração (rotas via TestClient + `dependency_overrides`); zero chamadas à API real durante testes |
| 7 | **Empacotamento + IaC** | `Dockerfile` multi-stage (builder→runtime slim), usuário não-root, healthcheck embutido; `docker-compose.yml` orquestra Qdrant + backend com rede dedicada, `extra_hosts` para `host.docker.internal`; `docker-compose.override.yml` para dev (volume mount + `--reload` + `LOG_LEVEL=DEBUG`); `scripts/dev.ps1` com 8 atalhos | Build reprodutível em qualquer máquina; produção e dev convivem sem flag switch (override é automático); imagem final ~150MB sem deps de teste |

**Resultado prático demonstrado:** indexação do `ENUNCIADO.pdf` em 9 chunks; perguntas "Quais os 3 requisitos?", "Quais as 7 frentes?", "Qual a turma?" retornam respostas precisas com citação de página (`(fonte, página 1)`); 36 testes passam em 2.45s; rate limit testado com 25 chamadas rapid-fire (19 OK + 6 × 429).

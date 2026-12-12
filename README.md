# FDE Prep Agent

A local study loop for the Forward Deployed Engineer interview process. It ingests a small corpus of notes, answers with citations using hybrid retrieval, runs mock interview turns, and remembers weak spots across sessions.

It is also a compact reference implementation of the patterns behind enterprise agent design: requirement-driven prompting, hybrid RAG, a small LangGraph, explicit memory tiers, dependency injection for testability, and an evaluation-friendly API.

## Stack

| Layer | Choice |
| --- | --- |
| API | FastAPI + Uvicorn |
| Store | Postgres 17 + pgvector (HNSW) + `tsvector` (GIN) |
| Embeddings | `BAAI/bge-small-en-v1.5` via fastembed (384 dims, CPU, ONNX) |
| Orchestration | LangGraph: `plan → retrieve → respond` |
| LLM | Any OpenAI-compatible endpoint; OpenRouter by default |
| UI | Vanilla JS, no build step |

## Architecture

```
browser (web/)
   │  REST
   ▼
FastAPI (app/api.py)
   │
   ├── LangGraph (app/agent.py)
   │      plan ──► retrieve ──► respond
   │                 │            │
   │                 ▼            ▼
   │        hybrid search      LLM (OpenRouter/OpenAI)
   │        vectors + BM25
   │        fused with RRF
   │
   └── memory: sessions, messages, facts (app/db.py)
```

- **Corpus chunks** carry provenance metadata (`round`, `topic`, `source`) and are filtered inside both retrieval queries.
- **Hybrid retrieval** runs a dense query and a lexical `websearch_to_tsquery` query, then merges them with reciprocal rank fusion (`k = 60`).
- **Answers must cite** numbered context blocks. The citation metadata is returned to the UI for audit.
- **Memory is explicit**: graded weak spots are written as facts, injected into later system prompts, and can be deleted from the sidebar.

## Quick start (Docker)

```bash
cp .env.example .env          # add LLM_API_KEY
docker compose up -d --build
docker compose exec api python -m app.ingest
```

Open <http://127.0.0.1:8000>. Ingestion is idempotent: unchanged files are skipped by content hash. Use `python -m app.ingest --reset` to rebuild after changing the embedding model.

## Local development

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -e ".[dev]"

docker compose up -d db
cp .env.example .env          # add LLM_API_KEY
python -m app.ingest
uvicorn app.api:app --reload
```

The embedding model downloads on first use (~130 MB). The Docker image bakes it in at build time.

## Corpus format

Markdown files under `corpus/` with optional front matter:

```markdown
---
title: Applied AI design interview framework
round: 2
topic: applied-ai-design
source: original study notes
---

# ...
```

`round` is `1`, `2` or `3` and maps to the interview stages. Files in `corpus/private/` and files whose path segments start with `_` are ignored. Chunks are heading-aware, packed to a character budget, and always keep their section heading.

Drop your own notes into `corpus/private/` (gitignored), then run ingestion again.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/chat` | `{message, mode, session_id?, round?}` → answer + citations |
| `POST` | `/api/grade` | Grade a question/answer pair against the rubric; optionally write weak spots |
| `GET` | `/api/search?q=&round=&limit=` | Hybrid retrieval without generation |
| `GET` | `/api/sessions` | Recent sessions |
| `GET` | `/api/sessions/{id}/messages` | Transcript |
| `GET`/`DELETE` | `/api/facts[/{id}]` | Inspect or delete long-term memory |
| `GET` | `/api/health`, `/api/config` | Readiness and UI metadata |

Modes: `explain` (grounded answer), `mock` (one question at a time, rubric-graded), `design` (applied AI design drill).

## Tests

```bash
pytest                                  # unit + API tests, no network or database
RUN_DB_TESTS=1 DATABASE_URL=postgresql://prep:prep@localhost:5432/prep pytest
ruff check .
```

Unit tests use a fake embedder, retriever, LLM and in-memory DB, so they run offline. The integration test exercises the real schema, HNSW index, lexical index, sessions and facts against a live pgvector instance; CI runs it with a service container.

## Design decisions worth defending

- **Hybrid over pure vectors.** Names, error codes and acronyms break dense retrieval; BM25 covers them. RRF avoids score calibration.
- **Chunking by structure.** Heading-aware chunks keep citations meaningful; a fixed token window splits tables and checklists.
- **Bounded agency.** Three explicit nodes are easy to trace, evaluate and replace. Autonomy is added only where the path genuinely varies.
- **Memory write policy.** Only grader-produced weak spots are persisted, deduplicated by content, capped in the prompt, and deletable. Conversational memory stays episodic and session-scoped.
- **Injection at the boundary.** The LLM client, retriever, database and settings are injected into `create_app`, which keeps tests fast and makes swapping providers a one-line change.
- **Grounded answers.** Prompts require inline citations, instruct the model to name missing context, and treat retrieved text as data rather than instructions.

## Using it as an interview artifact

For the Applied AI Design round, walk the interviewer through:

1. The requirement discovery method (the `design` mode prompt sequence).
2. Corpus and memory modeling: metadata, freshness, provenance, deletion.
3. Retrieval: dense + lexical + RRF, filters at query time, HNSW trade-off.
4. Evaluation: labelled question set, retrieval recall, citation precision, rubric grading.
5. Production path: auth and tenant filters, index refresh, cost/latency budgets, tracing.
6. What you would change at 10x: reranking, summarization of old turns, per-tenant indexes, streaming.

## Limitations

- Single user, no authentication; bind to localhost or put it behind an authenticator before exposing it.
- Fixed 384-dimension embeddings; changing models means re-ingesting.
- English lexical configuration; other languages need a different `tsvector` configuration.
- No token streaming and no automatic summarization of long sessions.
- The sample corpus is original study writing, not the employer's internal material.

## Privacy

`.env`, `corpus/private/` and local data are gitignored. Everything runs locally except the LLM call and the one-time embedding-model download. Facts are user data: they are listed in the UI and can be deleted at any time.

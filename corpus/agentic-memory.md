---
title: RAG and agent memory design primer
round: 2
topic: applied-ai-design
source: original study notes
---

# RAG and agent memory design primer

Retrieval-augmented generation grounds answers in a corpus. Memory extends that idea across time: the agent remembers what happened, what it learned and what procedure worked. Enterprise designs need both, with clear boundaries.

## Three kinds of memory

- **Episodic.** What happened in a session: messages, decisions, tool outputs. Store with session id and timestamps. Retrieve recent turns for continuity; summarize older turns instead of replaying everything.
- **Semantic.** Durable facts: customer preferences, system topology, terminology, prior findings. Each fact needs a source, a timestamp and a confidence. Facts go stale; retrieval should prefer fresh, high-confidence entries and allow deletion.
- **Procedural.** How to do a task: runbooks, tool-use patterns, checklists. Usually retrieved as documents or encoded as deterministic workflows, not free-form chat memory.

## Ingestion pipeline

1. Parse and normalize the source; keep stable identifiers.
2. Chunk semantically. Heading-aware chunks of a few hundred tokens with modest overlap outperform fixed windows on structured documents.
3. Attach metadata: source, section, owner, freshness, access scope, round or topic.
4. Embed with a small model (for example a 384-dimension sentence-transformer variant) and store the vector alongside a full-text index.
5. Hash the source and skip unchanged documents on re-ingest.

## Hybrid retrieval

Dense vectors capture paraphrase; BM25 captures names, error codes and acronyms. Run both, then merge. Reciprocal rank fusion is a strong default: each result list contributes 1/(k + rank), with k around 60. It needs no score calibration and is hard to beat with a naive weighted sum. Apply metadata filters (tenant, round, freshness) inside both queries.

## Generation contract

Give the model numbered context blocks and require inline citations. Instruct it to say what is missing when context is insufficient. Return the citation metadata to the UI so the user can audit the answer. Keep retrieved content clearly separated from instructions to reduce prompt-injection risk.

## Write policy for memory

Not everything belongs in long-term memory. Write a fact only when it is durable, useful later, and low risk. Prefer structured fields over prose. Deduplicate by normalized content. Cap the number of facts injected into a prompt and rank by recency and relevance. Always expose a delete control; treat memory as user data.

## Evaluation

- **Retrieval:** recall at k on a labelled question set, plus a check that the right section, not just the right document, is retrieved.
- **Groundedness:** percentage of claims supported by a cited chunk; citation precision.
- **Answer quality:** rubric-graded correctness and completeness on a fixed set.
- **Memory:** does retrieved memory improve task success without leaking stale or private facts?

Log the rewritten or planned queries, retrieved ids and scores for each turn. Without that trace, debugging a bad answer becomes guesswork.

## Production concerns

Index freshness and re-embedding when the model changes, permission filtering at query time, cost per query from embedding plus generation, latency budgets for multi-query retrieval, and a fallback path when the vector store is unavailable. For regulated data, document retention and deletion across vectors, text indexes and logs.

## A small reference graph

A useful minimal agent for study or support: a planning step that turns the user turn into one or two search queries, a retrieval step that fuses vector and keyword results, and a response step that answers with citations. Add a grading or verification step when the output feeds a decision. Keep each step observable and independently testable.

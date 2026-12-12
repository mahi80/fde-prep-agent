from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from app.embeddings import Embedder


@dataclass(frozen=True)
class RetrievedChunk:
    id: int
    content: str
    title: str
    source: str | None
    round: str | None
    topic: str | None
    score: float

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def reciprocal_rank_fusion(
    ranked_lists: list[list[dict[str, Any]]], limit: int = 8, k: int = 60
) -> list[dict[str, Any]]:
    """Merge ranked result lists with RRF. Each list contributes 1/(k + rank)."""
    scores: dict[int, float] = {}
    best: dict[int, dict[str, Any]] = {}
    for results in ranked_lists:
        for rank, row in enumerate(results, start=1):
            chunk_id = int(row["id"])
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
            if chunk_id not in best or float(row.get("score") or 0) > float(
                best[chunk_id].get("score") or 0
            ):
                best[chunk_id] = row
    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)[:limit]
    return [dict(best[chunk_id], fused_score=score) for chunk_id, score in ordered]


class Retriever:
    def __init__(self, db: Any, embedder: Embedder, default_limit: int = 8):
        self.db = db
        self.embedder = embedder
        self.default_limit = default_limit

    def search(
        self,
        queries: list[str],
        limit: int | None = None,
        round_: str | None = None,
    ) -> list[RetrievedChunk]:
        limit = limit or self.default_limit
        lists: list[list[dict[str, Any]]] = []
        for query in queries:
            lists.append(self.db.vector_search(self.embedder.embed_query(query), limit, round_))
            lists.append(self.db.lexical_search(query, limit, round_))

        fused = reciprocal_rank_fusion(lists, limit=limit)
        return [
            RetrievedChunk(
                id=int(row["id"]),
                content=str(row["content"]),
                title=str(row.get("title") or "Untitled"),
                source=row.get("source"),
                round=str(row["round"]) if row.get("round") else None,
                topic=row.get("topic"),
                score=round(float(row.get("fused_score") or 0.0), 6),
            )
            for row in fused
        ]

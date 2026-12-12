from __future__ import annotations

from app.retrieval import reciprocal_rank_fusion


def row(chunk_id: int, score: float = 0.0, title: str = "doc") -> dict:
    return {"id": chunk_id, "content": f"chunk {chunk_id}", "title": title, "score": score}


def test_rrf_prefers_items_in_both_lists():
    fused = reciprocal_rank_fusion(
        [
            [row(1), row(2), row(3)],
            [row(2), row(4)],
        ],
        limit=4,
    )
    assert next(item["id"] for item in fused) == 2
    assert {item["id"] for item in fused} == {1, 2, 3, 4}


def test_rrf_respects_limit():
    fused = reciprocal_rank_fusion([[row(1), row(2)], [row(3)]], limit=2)
    assert len(fused) == 2


def test_rrf_keeps_best_metadata():
    fused = reciprocal_rank_fusion(
        [[row(7, score=0.1, title="first")], [row(7, score=0.9, title="second")]],
        limit=1,
    )
    assert fused[0]["title"] == "second"
    assert fused[0]["fused_score"] > 0

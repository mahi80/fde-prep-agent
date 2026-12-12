from __future__ import annotations

import pytest

from app.chunking import chunk_markdown, parse_front_matter


def test_front_matter_is_parsed():
    text = "---\ntitle: Applied AI design\nround: 2\ntopic: design\n---\n# Heading\nBody."
    meta, body = parse_front_matter(text)
    assert meta == {"title": "Applied AI design", "round": "2", "topic": "design"}
    assert body.startswith("# Heading")


def test_missing_front_matter_is_ignored():
    meta, body = parse_front_matter("# Just content\n\nHello")
    assert meta == {}
    assert body.startswith("# Just content")


def test_chunks_keep_their_heading():
    text = "# Retrieval\n\nDense retrieval finds paraphrase. " * 20 + "\n\n## Fusion\n\nRRF merges lists."
    chunks = chunk_markdown(text, max_chars=400)
    assert len(chunks) > 1
    assert all("Retrieval" in chunk for chunk in chunks if "Dense" in chunk)
    assert any(chunk.startswith("## Fusion") for chunk in chunks)


def test_chunks_respect_budget():
    text = "# Long\n\n" + ("word " * 2000)
    chunks = chunk_markdown(text, max_chars=500, overlap_chars=80)
    assert len(chunks) > 3
    assert all(len(chunk) <= 500 for chunk in chunks)


def test_long_paragraph_overlap_repeats_content():
    paragraph = "".join(f"sentence {i}. " for i in range(200))
    chunks = chunk_markdown(paragraph, max_chars=400, overlap_chars=120)
    assert len(chunks) > 1
    assert chunks[0][-40:] in chunks[1] or chunks[1][:40] in chunks[0]


def test_invalid_budget_rejected():
    with pytest.raises(ValueError):
        chunk_markdown("text", max_chars=0)

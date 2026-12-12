from __future__ import annotations

import os

import pytest

from app.db import Database

pytestmark = pytest.mark.skipif(
    not os.environ.get("RUN_DB_TESTS"),
    reason="set RUN_DB_TESTS=1 and DATABASE_URL to a pgvector database",
)


@pytest.fixture(scope="module")
def db():
    database = Database(os.environ["DATABASE_URL"], embed_dim=384)
    database.migrate()
    yield database
    database.close()


def test_corpus_sessions_and_facts_roundtrip(db: Database):
    db.reset_corpus()
    vector = [0.1] * 384
    text = "Hybrid retrieval fuses BM25 and dense vectors with reciprocal rank fusion."

    document_id = db.upsert_document(
        path="integration/retrieval.md",
        title="Integration retrieval",
        round_="2",
        topic="applied-ai-design",
        source="test",
        content=text,
        content_hash="hash-1",
    )
    assert document_id is not None
    assert db.upsert_document(
        path="integration/retrieval.md",
        title="Integration retrieval",
        round_="2",
        topic="applied-ai-design",
        source="test",
        content=text,
        content_hash="hash-1",
    ) is None

    db.insert_chunks(document_id, [text], [vector])
    assert db.corpus_stats()["chunks"] == 1

    vector_hits = db.vector_search(vector, limit=5, round_="2")
    assert vector_hits and vector_hits[0]["title"] == "Integration retrieval"

    lexical_hits = db.lexical_search("reciprocal rank fusion", limit=5)
    assert lexical_hits and lexical_hits[0]["id"] == vector_hits[0]["id"]
    assert db.lexical_search("zzzz-unfindable-token", limit=5) == []

    session_id = db.create_session("Integration session")
    assert db.session_exists(session_id)
    db.add_message(session_id, "user", "question")
    db.add_message(session_id, "assistant", "answer", [{"index": 1, "title": "t"}])
    messages = db.get_messages(session_id)
    assert [message["role"] for message in messages] == ["user", "assistant"]
    assert messages[1]["citations"][0]["title"] == "t"

    fact_id = db.add_fact("study evaluation design")
    assert db.list_facts()[0]["content"] == "study evaluation design"
    assert db.delete_fact(fact_id) is True
    assert db.delete_fact(fact_id) is False

    db.reset_corpus()
    assert db.corpus_stats() == {"documents": 0, "chunks": 0}

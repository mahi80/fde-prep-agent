from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from app.retrieval import RetrievedChunk


def sample_chunk(**overrides) -> RetrievedChunk:
    values = {
        "id": 1,
        "content": "Hybrid retrieval fuses BM25 and dense vectors with reciprocal rank fusion.",
        "title": "RAG and agent memory design primer",
        "source": "original study notes",
        "round": "2",
        "topic": "applied-ai-design",
        "score": 0.5,
    }
    values.update(overrides)
    return RetrievedChunk(**values)


class FakeEmbedder:
    def __init__(self, dim: int = 384):
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[0.01] * self.dim for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return [0.01] * self.dim


class FakeRetriever:
    def __init__(self, chunks: list[RetrievedChunk] | None = None):
        self.chunks = chunks if chunks is not None else [sample_chunk()]
        self.last: dict | None = None

    def search(self, queries, limit=8, round_=None):
        self.last = {"queries": queries, "limit": limit, "round": round_}
        return self.chunks[:limit]


class FakeLLM:
    def __init__(self, content: str = "Grounded answer with citations [1]."):
        self.content = content
        self.calls: list[list] = []

    def invoke(self, messages):
        self.calls.append(messages)
        return SimpleNamespace(content=self.content)


class FakeDB:
    def __init__(self):
        self.sessions: dict[str, dict] = {}
        self.messages: dict[str, list[dict]] = {}
        self.facts: list[dict] = []
        self._session_seq = 0
        self._fact_seq = 0

    def corpus_stats(self):
        return {"documents": 1, "chunks": 1}

    def session_exists(self, session_id: str) -> bool:
        return session_id in self.sessions

    def create_session(self, title: str) -> str:
        self._session_seq += 1
        session_id = str(uuid.UUID(int=self._session_seq))
        self.sessions[session_id] = {
            "id": session_id,
            "title": title,
            "messages": 0,
            "created_at": datetime.now(UTC).isoformat(),
        }
        self.messages[session_id] = []
        return session_id

    def list_sessions(self, limit: int = 20):
        return list(self.sessions.values())[:limit]

    def add_message(self, session_id: str, role: str, content: str, citations=None):
        entry = {
            "role": role,
            "content": content,
            "citations": citations or [],
            "created_at": datetime.now(UTC).isoformat(),
        }
        self.messages[session_id].append(entry)
        self.sessions[session_id]["messages"] += 1

    def get_messages(self, session_id: str, limit: int = 8):
        return self.messages[session_id][-limit:]

    def add_fact(self, content: str, kind: str = "weak_spot", source: str = "grading") -> int:
        self._fact_seq += 1
        self.facts.append(
            {
                "id": self._fact_seq,
                "content": content,
                "kind": kind,
                "source": source,
                "created_at": datetime.now(UTC).isoformat(),
            }
        )
        return self._fact_seq

    def list_facts(self, limit: int = 30):
        return list(reversed(self.facts))[:limit]

    def delete_fact(self, fact_id: int) -> bool:
        before = len(self.facts)
        self.facts = [fact for fact in self.facts if fact["id"] != fact_id]
        return len(self.facts) != before


@pytest.fixture
def fakes():
    return FakeDB(), FakeRetriever(), FakeLLM()


@pytest.fixture
def fakes_cls():
    return FakeDB, FakeRetriever, FakeLLM

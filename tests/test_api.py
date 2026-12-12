from __future__ import annotations

from fastapi.testclient import TestClient

from app.api import create_app
from app.config import Settings
from tests.conftest import FakeDB, FakeLLM, FakeRetriever


def make_client(llm=None, retriever=None):
    database = FakeDB()
    retriever = retriever or FakeRetriever()
    app = create_app(
        settings=Settings(_env_file=None),
        database=database,
        retriever=retriever,
        llm=llm if llm is not None else FakeLLM(),
    )
    return TestClient(app), database, retriever


def test_chat_persists_turn_and_returns_citations():
    client, database, retriever = make_client()
    response = client.post(
        "/api/chat",
        json={"message": "How should I design an enterprise agent?", "mode": "design"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["answer"].startswith("Grounded answer")
    assert data["session_id"]
    assert data["citations"][0]["title"] == "RAG and agent memory design primer"
    assert data["queries"]
    assert retriever.last is not None

    messages = client.get(f"/api/sessions/{data['session_id']}/messages").json()["messages"]
    assert [message["role"] for message in messages] == ["user", "assistant"]
    assert database.sessions[data["session_id"]]["messages"] == 2


def test_chat_rejects_unknown_mode_and_bad_session():
    client, _, _ = make_client()
    assert client.post("/api/chat", json={"message": "hi", "mode": "nonsense"}).status_code == 400
    bad = client.post(
        "/api/chat",
        json={"message": "hi", "session_id": "00000000-0000-4000-8000-000000000099"},
    )
    assert bad.status_code == 404


def test_chat_requires_an_llm_key():
    with TestClient(
        create_app(
            settings=Settings(_env_file=None, llm_api_key=""),
            database=FakeDB(),
            retriever=FakeRetriever(),
        )
    ) as bare:
        assert bare.post("/api/chat", json={"message": "hi"}).status_code == 503


def test_grade_writes_and_deletes_memory():
    grading_json = (
        '{"score": 3, "strengths": ["clear structure"], "gaps": ["no eval plan"], '
        '"next_step": "write an eval plan", "weak_spots": ["evaluation design for agents"]}'
    )
    client, _, _ = make_client(llm=FakeLLM(grading_json))

    response = client.post(
        "/api/grade",
        json={
            "question": "Design a support triage agent",
            "answer": "I would use a classifier and a queue.",
            "remember": True,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["grading"]["score"] == 3
    assert data["facts_added"] == 1
    assert data["citations"]

    facts = client.get("/api/facts").json()["facts"]
    assert facts[0]["content"] == "evaluation design for agents"

    deleted = client.delete(f"/api/facts/{facts[0]['id']}")
    assert deleted.status_code == 200
    assert client.get("/api/facts").json()["facts"] == []


def test_grade_can_skip_memory():
    grading_json = '{"score": 4, "strengths": [], "gaps": [], "weak_spots": ["freshness"]}'
    client, database, _ = make_client(llm=FakeLLM(grading_json))
    response = client.post(
        "/api/grade",
        json={"question": "q", "answer": "a", "remember": False},
    )
    assert response.status_code == 200
    assert database.facts == []


def test_health_and_config():
    client, _, _ = make_client()
    health = client.get("/api/health").json()
    assert health["ok"] is True
    assert health["llm_configured"] is True
    assert health["database"]["documents"] == 1

    config = client.get("/api/config").json()
    assert config["modes"] == ["explain", "mock", "design"]
    assert config["rounds"][0]["id"] == "1"


def test_search_endpoint_validates_query():
    client, _, _ = make_client()
    assert client.get("/api/search").status_code == 422
    assert client.get("/api/search", params={"q": "hybrid retrieval"}).status_code == 200

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.agent import build_graph, content_text
from app.config import Settings, get_settings
from app.db import Database
from app.embeddings import FastEmbedder
from app.prompts import GRADING_SYSTEM, build_grading_prompt
from app.retrieval import Retriever

WEB_DIR = Path(__file__).resolve().parents[1] / "web"

MODES = ["explain", "mock", "design"]
ROUNDS = [
    {"id": "1", "label": "Stage 1 · Technical deep dive"},
    {"id": "2", "label": "Stage 2 · Coding + Applied AI design"},
    {"id": "3", "label": "Stage 3 · AI coding + Leadership"},
]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    mode: str = "explain"
    session_id: str | None = None
    round: str | None = None


class GradeRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    answer: str = Field(min_length=1, max_length=8000)
    session_id: str | None = None
    round: str | None = None
    remember: bool = True


def build_llm(settings: Settings) -> Any:
    if not settings.llm_api_key.strip():
        return None
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        temperature=0.2,
    )


def create_app(
    settings: Settings | None = None,
    database: Any = None,
    retriever: Any = None,
    llm: Any = None,
) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        owns_db = False
        if app.state.db is None:
            app.state.db = Database(settings.database_url, settings.embed_dim)
            app.state.db.migrate()
            owns_db = True
        if app.state.retriever is None:
            embedder = FastEmbedder(settings.embed_model)
            app.state.retriever = Retriever(app.state.db, embedder, settings.top_k)
        if app.state.llm is None:
            app.state.llm = build_llm(settings)
        if app.state.graph is None and app.state.llm is not None:
            app.state.graph = build_graph(app.state.retriever, app.state.llm, settings.top_k)
        try:
            yield
        finally:
            if owns_db:
                app.state.db.close()

    app = FastAPI(title="FDE Prep Agent", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.db = database
    app.state.retriever = retriever
    app.state.llm = llm
    app.state.graph = (
        build_graph(retriever, llm, settings.top_k)
        if retriever is not None and llm is not None
        else None
    )

    @app.get("/api/health")
    def health(request: Request) -> dict[str, Any]:
        state = request.app.state
        stats: dict[str, Any]
        try:
            stats = state.db.corpus_stats()
        except Exception as error:  # noqa: BLE001 - health must not raise
            stats = {"documents": 0, "chunks": 0, "error": str(error)[:200]}
        return {
            "ok": True,
            "database": stats,
            "llm_configured": state.llm is not None,
            "model": state.settings.llm_model,
        }

    @app.get("/api/config")
    def config(request: Request) -> dict[str, Any]:
        state = request.app.state
        return {
            "modes": MODES,
            "rounds": ROUNDS,
            "model": state.settings.llm_model,
            "llm_configured": state.llm is not None,
            "top_k": state.settings.top_k,
        }

    @app.post("/api/chat")
    def chat(payload: ChatRequest, request: Request) -> dict[str, Any]:
        state = request.app.state
        if state.graph is None:
            raise HTTPException(503, "LLM_API_KEY is not set. Add it to .env and restart.")
        if payload.mode not in MODES:
            raise HTTPException(400, f"mode must be one of {MODES}")

        db = state.db
        session_id = payload.session_id
        if session_id:
            _require_uuid(session_id)
            if not db.session_exists(session_id):
                raise HTTPException(404, "Session not found")
        else:
            title = " ".join(payload.message.split())[:60] or "Untitled session"
            session_id = db.create_session(title)

        history = db.get_messages(session_id, state.settings.history_messages)
        facts = [fact["content"] for fact in db.list_facts(limit=20)]
        db.add_message(session_id, "user", payload.message)

        result = state.graph.invoke(
            {
                "mode": payload.mode,
                "message": payload.message,
                "round": payload.round or None,
                "history": history,
                "facts": facts,
            }
        )
        answer = result.get("answer", "")
        citations = [
            {
                "index": index,
                "id": row["id"],
                "title": row["title"],
                "source": row.get("source"),
                "round": row.get("round"),
                "topic": row.get("topic"),
                "score": row.get("score"),
            }
            for index, row in enumerate(result.get("contexts", []), start=1)
        ]
        db.add_message(session_id, "assistant", answer, citations)
        return {
            "session_id": session_id,
            "answer": answer,
            "citations": citations,
            "queries": result.get("queries", []),
        }

    @app.post("/api/grade")
    def grade(payload: GradeRequest, request: Request) -> dict[str, Any]:
        state = request.app.state
        if state.llm is None:
            raise HTTPException(503, "LLM_API_KEY is not set. Add it to .env and restart.")

        contexts = state.retriever.search(
            [f"{payload.question} rubric evaluation criteria", payload.answer[:400]],
            limit=5,
            round_=payload.round or None,
        )
        reply = state.llm.invoke(
            [
                SystemMessage(GRADING_SYSTEM),
                HumanMessage(build_grading_prompt(payload.question, payload.answer, contexts)),
            ]
        )
        grading = _parse_grading(content_text(reply))

        weak_spots = [
            str(spot).strip()[:300]
            for spot in grading.get("weak_spots") or []
            if str(spot).strip()
        ][:5]
        facts_added = 0
        if payload.remember:
            for spot in weak_spots:
                state.db.add_fact(spot, kind="weak_spot", source="grading")
                facts_added += 1

        if payload.session_id:
            _require_uuid(payload.session_id)
            if state.db.session_exists(payload.session_id):
                summary = _grading_summary(grading)
                state.db.add_message(payload.session_id, "coach", summary)

        return {
            "grading": grading,
            "weak_spots": weak_spots,
            "facts_added": facts_added,
            "citations": [
                {"index": i, "id": c.id, "title": c.title, "score": c.score}
                for i, c in enumerate(contexts, start=1)
            ],
        }

    @app.get("/api/sessions")
    def sessions(request: Request) -> dict[str, Any]:
        return {"sessions": request.app.state.db.list_sessions()}

    @app.get("/api/sessions/{session_id}/messages")
    def session_messages(session_id: str, request: Request) -> dict[str, Any]:
        _require_uuid(session_id)
        db = request.app.state.db
        if not db.session_exists(session_id):
            raise HTTPException(404, "Session not found")
        return {"messages": db.get_messages(session_id, limit=200)}

    @app.get("/api/facts")
    def facts(request: Request) -> dict[str, Any]:
        return {"facts": request.app.state.db.list_facts(limit=100)}

    @app.delete("/api/facts/{fact_id}")
    def delete_fact(fact_id: int, request: Request) -> dict[str, Any]:
        deleted = request.app.state.db.delete_fact(fact_id)
        if not deleted:
            raise HTTPException(404, "Fact not found")
        return {"deleted": fact_id}

    @app.get("/api/search")
    def search(request: Request, q: str, round: str | None = None, limit: int = 8) -> dict[str, Any]:
        if not q.strip():
            raise HTTPException(400, "q must not be empty")
        limit = max(1, min(limit, 20))
        results = request.app.state.retriever.search([q], limit=limit, round_=round or None)
        return {"results": [chunk.as_dict() for chunk in results]}

    if WEB_DIR.is_dir():
        app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

    return app


def _require_uuid(value: str) -> None:
    try:
        UUID(value)
    except ValueError as error:
        raise HTTPException(400, "session_id must be a UUID") from error


def _parse_grading(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            data = json.loads(cleaned[start : end + 1])
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
    return {
        "score": None,
        "strengths": [],
        "gaps": [],
        "next_step": "",
        "weak_spots": [],
        "raw": text,
    }


def _grading_summary(grading: dict[str, Any]) -> str:
    score = grading.get("score")
    lines = [f"Graded {score}/5." if score is not None else "Graded answer."]
    strengths = grading.get("strengths") or []
    gaps = grading.get("gaps") or []
    if strengths:
        lines.append("Strengths: " + "; ".join(map(str, strengths)))
    if gaps:
        lines.append("Gaps: " + "; ".join(map(str, gaps)))
    if grading.get("next_step"):
        lines.append("Next: " + str(grading["next_step"]))
    return "\n".join(lines)


app = create_app()

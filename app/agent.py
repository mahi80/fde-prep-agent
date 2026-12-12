from __future__ import annotations

from typing import Any, TypedDict

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from app.prompts import build_system_prompt, build_user_prompt
from app.retrieval import RetrievedChunk, Retriever

MODE_QUERY_HINTS = {
    "explain": [],
    "mock": ["interview rubric evaluation criteria strong answer"],
    "design": ["enterprise agent architecture requirements data model evaluation"],
}


class PrepState(TypedDict, total=False):
    mode: str
    message: str
    round: str | None
    history: list[dict[str, str]]
    facts: list[str]
    queries: list[str]
    contexts: list[dict[str, Any]]
    answer: str


def plan_queries(state: PrepState) -> list[str]:
    message = state["message"].strip()
    queries = [message[:500]]
    for hint in MODE_QUERY_HINTS.get(state.get("mode", "explain"), []):
        queries.append(f"{message[:300]} {hint}")
    return queries


def build_graph(retriever: Retriever, llm: Any, limit: int = 8):
    def plan(state: PrepState) -> dict[str, Any]:
        return {"queries": plan_queries(state)}

    def retrieve(state: PrepState) -> dict[str, Any]:
        chunks: list[RetrievedChunk] = retriever.search(
            state["queries"], limit=limit, round_=state.get("round")
        )
        return {"contexts": [chunk.as_dict() for chunk in chunks]}

    def respond(state: PrepState) -> dict[str, Any]:
        contexts = [
            RetrievedChunk(
                id=row["id"],
                content=row["content"],
                title=row["title"],
                source=row.get("source"),
                round=row.get("round"),
                topic=row.get("topic"),
                score=float(row.get("score") or 0.0),
            )
            for row in state.get("contexts", [])
        ]
        messages: list[Any] = [
            SystemMessage(build_system_prompt(state.get("mode", "explain"), state.get("facts")))
        ]
        for entry in state.get("history", []):
            if entry["role"] == "user":
                messages.append(HumanMessage(entry["content"]))
            elif entry["role"] in {"assistant", "coach"}:
                messages.append(AIMessage(entry["content"]))
        messages.append(HumanMessage(build_user_prompt(state["message"], contexts)))

        reply = llm.invoke(messages)
        return {"answer": content_text(reply)}

    graph = StateGraph(PrepState)
    graph.add_node("plan", plan)
    graph.add_node("retrieve", retrieve)
    graph.add_node("respond", respond)
    graph.add_edge(START, "plan")
    graph.add_edge("plan", "retrieve")
    graph.add_edge("retrieve", "respond")
    graph.add_edge("respond", END)
    return graph.compile()


def content_text(reply: Any) -> str:
    content = getattr(reply, "content", reply)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            block.get("text", "") if isinstance(block, dict) else str(block) for block in content
        )
    return str(content)

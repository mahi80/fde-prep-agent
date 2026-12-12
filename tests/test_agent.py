from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage

from app.agent import build_graph, plan_queries
from tests.conftest import FakeLLM, FakeRetriever, sample_chunk


def test_plan_adds_hints_for_mock_mode():
    assert len(plan_queries({"mode": "explain", "message": "What is RRF?"})) == 1
    assert len(plan_queries({"mode": "mock", "message": "Ask me a design question"})) == 2


def test_graph_wires_retrieval_into_the_prompt():
    retriever = FakeRetriever([sample_chunk()])
    llm = FakeLLM("Answer [1].")
    graph = build_graph(retriever, llm, limit=5)

    result = graph.invoke(
        {
            "mode": "design",
            "message": "How do I design an enterprise agent?",
            "round": "2",
            "history": [
                {"role": "user", "content": "Earlier question"},
                {"role": "assistant", "content": "Earlier answer"},
            ],
            "facts": ["Needs work on evaluation design"],
        }
    )

    assert result["answer"] == "Answer [1]."
    assert len(result["contexts"]) == 1
    assert retriever.last["round"] == "2"
    assert len(result["queries"]) == 2

    messages = llm.calls[0]
    assert "Needs work on evaluation design" in messages[0].content
    assert "Mode: applied AI design" in messages[0].content
    assert isinstance(messages[1], HumanMessage)
    assert isinstance(messages[2], AIMessage)

    final_prompt = messages[-1].content
    assert '<context id="1"' in final_prompt
    assert "Hybrid retrieval fuses BM25" in final_prompt
    assert "How do I design an enterprise agent?" in final_prompt

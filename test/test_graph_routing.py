"""Graph routing test: clear request goes straight through.

Input: clear hiring request with mocked deps. Output: done state assertions.
Run: .venv/bin/python -m pytest test/test_graph_routing.py -q
"""

from langgraph.checkpoint.memory import MemorySaver

from support_fakes import patch_graph_deps

from talent_scout.graph import build_graph
from talent_scout.state import initial_state


def test_clear_request_completes_without_clarification_pause(monkeypatch):
    monkeypatch.setenv("AUTO_APPROVE_PLAN", "true")
    patch_graph_deps(monkeypatch, postings_per_call=35)
    graph = build_graph(checkpointer=MemorySaver())
    result = graph.invoke(
        initial_state("Data Analyst, Bangalore"),
        config={"configurable": {"thread_id": "test-clear"}},
    )
    assert result.get("__interrupt__") in (None, [])
    assert result["status"] == "done"
    assert result["brief"] is not None
    assert result["analysis"].total_postings > 0

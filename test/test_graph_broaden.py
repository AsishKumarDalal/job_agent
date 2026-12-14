"""Broaden/retry-cap graph test.

Input: fetch that always returns too few postings. Output: retry assertions.
Run: .venv/bin/python -m pytest test/test_graph_broaden.py -q
"""

from langgraph.checkpoint.memory import MemorySaver

from support_fakes import patch_graph_deps

from talent_scout.graph import build_graph
from talent_scout.state import initial_state


def test_broaden_stops_at_two_retries(monkeypatch):
    monkeypatch.setenv("AUTO_APPROVE_PLAN", "true")
    patch_graph_deps(monkeypatch, postings_per_call=2)
    graph = build_graph(checkpointer=MemorySaver())
    result = graph.invoke(
        initial_state("Data Analyst, Bangalore"),
        config={"configurable": {"thread_id": "test-broaden"}},
    )
    assert result["retry_count"] == 2
    assert result["status"] == "done"
    assert any("thin evidence" in text for text in result["brief"].run_notes.assumptions)

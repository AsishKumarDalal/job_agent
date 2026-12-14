"""Send fan-out and merge totals test with more than 200 postings.

Input: 210 fake postings. Output: merged analysis assertions.
Run: .venv/bin/python -m pytest test/test_send_merge.py -q
"""

from langgraph.checkpoint.memory import MemorySaver

from support_fakes import patch_graph_deps

from talent_scout.graph import build_graph
from talent_scout.state import initial_state


def test_more_than_200_postings_merge_without_loss(monkeypatch):
    monkeypatch.setenv("AUTO_APPROVE_PLAN", "true")
    # Plan has 2 title variants; 105 per fetch call = 210 postings total.
    patch_graph_deps(monkeypatch, postings_per_call=105)
    graph = build_graph(checkpointer=MemorySaver())
    result = graph.invoke(
        initial_state("Data Analyst, Bangalore"),
        config={"configurable": {"thread_id": "test-send"}},
    )
    assert result["status"] == "done"
    assert result["analysis"].total_postings == 210
    assert len(result["batches"]) > 1
    assert sum(len(b.postings) for b in result["batches"]) >= 210

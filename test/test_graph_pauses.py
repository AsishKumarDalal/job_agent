"""Graph pause/resume tests for clarification and plan approval.

Input: vague then clear requests. Output: interrupt/resume assertions.
Run: .venv/bin/python -m pytest test/test_graph_pauses.py -q
"""

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from support_fakes import patch_graph_deps

from talent_scout.graph import build_graph
from talent_scout.state import initial_state


def _graph():
    return build_graph(checkpointer=MemorySaver())


def test_clarification_pause_then_plan_approval(monkeypatch):
    monkeypatch.setenv("AUTO_APPROVE_PLAN", "false")
    patch_graph_deps(monkeypatch, postings_per_call=35)
    graph = _graph()
    config = {"configurable": {"thread_id": "test-pauses"}}
    first = graph.invoke(initial_state("Engineer, Texas"), config=config)
    payload = first["__interrupt__"][0].value
    assert payload["type"] == "clarification"
    assert 1 <= len(payload["questions"]) <= 3

    second = graph.invoke(
        Command(resume={"role_family": "software", "location_detail": "Austin"}),
        config=config,
    )
    payload2 = second["__interrupt__"][0].value
    assert payload2["type"] == "plan_approval"

    final = graph.invoke(Command(resume={"action": "approve"}), config=config)
    assert final["status"] == "done"
    assert final["answers"]["location_detail"] == "Austin"


def test_plan_edit_and_invalid_edit(monkeypatch):
    monkeypatch.setenv("AUTO_APPROVE_PLAN", "false")
    patch_graph_deps(monkeypatch, postings_per_call=35)
    graph = _graph()
    config = {"configurable": {"thread_id": "test-edit"}}
    first = graph.invoke(initial_state("Data Analyst, Bangalore"), config=config)
    assert first["__interrupt__"][0].value["type"] == "plan_approval"

    invalid = graph.invoke(
        Command(resume={"action": "edit", "search_plan": {"bogus": 1}}),
        config=config,
    )
    assert invalid["__interrupt__"][0].value["type"] == "plan_approval"
    assert "error" in invalid["__interrupt__"][0].value

    edited_plan = {
        "title_variants": ["data analyst"],
        "location": "Pune",
        "country_code": "in",
        "max_days_old": 30,
        "target_postings": 10,
        "sort_by": "date",
    }
    final = graph.invoke(Command(resume={"action": "edit", "search_plan": edited_plan}), config=config)
    assert final["status"] == "done"
    assert final["plan_approval"].edited is True
    assert final["search_plan"].location == "Pune"

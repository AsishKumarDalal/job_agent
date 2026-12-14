"""Initial-state factory tests.

Input: raw request text. Output: default AgentState assertions.
Run: .venv/bin/python -m pytest test/test_state.py -q
"""

from talent_scout.state import initial_state, new_run_id


def test_initial_state_defaults():
    state = initial_state("Data Analyst, Bangalore")
    assert state["status"] == "start"
    assert state["retry_count"] == 0
    assert state["postings"] == []
    assert state["batch_results"] == []
    assert state["plan_approval"] is None


def test_run_ids_are_unique():
    assert new_run_id() != new_run_id()

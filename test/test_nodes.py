"""Node unit tests with mocked structured calls and JobSpy.

Input: crafted state dicts. Output: node update assertions.
Run: .venv/bin/python -m pytest test/test_nodes.py -q
"""

from talent_scout.nodes.clean import clean_node
from talent_scout.nodes.evaluate import evaluate_coverage_node
from talent_scout.nodes.fetch import fetch_node
from talent_scout.nodes.intake import heuristic_intake
from talent_scout.nodes.plan_search import deterministic_plan
from talent_scout.schemas import HiringRequest, Posting, SearchPlan
from talent_scout.state import initial_state


def test_heuristic_clear_request():
    result = heuristic_intake("Data Analyst, Bangalore")
    assert result.needs_clarification is False
    assert result.country_code == "in"


def test_heuristic_vague_request_asks_questions():
    result = heuristic_intake("Engineer, Texas")
    assert result.needs_clarification is True
    assert 1 <= len(result.questions) <= 3


def test_deterministic_plan():
    plan = deterministic_plan(HiringRequest(raw_text="x", role="Data Analyst", location="Bangalore", country_code="in"))
    assert "business analyst" in plan.title_variants
    assert plan.target_postings == 60


def test_clean_drops_junk_dupes_and_irrelevant():
    postings = [
        Posting(id="1", title="Data Analyst", company="Acme", location="Bangalore", url="https://x/1"),
        Posting(id="2", title="Data Analyst", company="Acme", location="Bangalore", url="https://x/2"),
        Posting(id="3", title="Financial Advisor", company="Beta", location="Bangalore", url="https://x/3"),
        Posting(id="4", title="", company="Beta", location="Bangalore", url=""),
    ]
    state = initial_state("Data Analyst, Bangalore")
    state["postings"] = postings
    state["request"] = HiringRequest(raw_text="Data Analyst, Bangalore", role="Data Analyst", location="Bangalore")
    state["search_plan"] = SearchPlan(title_variants=["data analyst"], location="Bangalore", country_code="in")
    out = clean_node(state)
    assert [p.id for p in out["clean_postings"]] == ["1"]


def test_evaluate_coverage():
    state = initial_state("x")
    state["clean_postings"] = [Posting(id=str(i), title="T", company="C", url="https://x") for i in range(60)]
    state["search_plan"] = SearchPlan(title_variants=["t"], location="L", country_code="in", target_postings=60)
    assert evaluate_coverage_node(state)["enough_postings"] is True


def test_fetch_deterministic_fallback(monkeypatch):
    def fake_search(**kwargs):
        return [Posting(id="p1", title="Data Analyst", company="Acme", url="https://x/1")], []

    monkeypatch.setattr("talent_scout.nodes.fetch.run_jobspy_search", fake_search)
    monkeypatch.setattr(
        "talent_scout.nodes.fetch.get_chat_model",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no model")),
    )
    state = initial_state("Data Analyst, Bangalore")
    state["search_plan"] = SearchPlan(title_variants=["data analyst"], location="Bangalore", country_code="in")
    out = fetch_node(state)
    assert [p.id for p in out["postings"]] == ["p1"]

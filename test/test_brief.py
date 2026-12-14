"""Brief writing tests: invented numbers rejected, confidence capped.

Input: crafted analysis state. Output: template/capped brief assertions.
Run: .venv/bin/python -m pytest test/test_brief.py -q
"""

from talent_scout.nodes.write_brief import _salary_band, write_brief_node
from talent_scout.schemas import (
    Insight,
    MarketAnalysis,
    MarketBrief,
    Posting,
    Recommendations,
    SalaryStats,
    SkillCount,
)
from talent_scout.state import initial_state
from talent_scout.schemas import HiringRequest


def _state():
    state = initial_state("Data Analyst, Bangalore")
    state["request"] = HiringRequest(raw_text="Data Analyst, Bangalore", role="Data Analyst", location="Bangalore", country_code="in")
    state["clean_postings"] = [
        Posting(id=f"p{i}", title="Data Analyst", company="Acme", url=f"https://x/{i}") for i in range(3)
    ]
    state["analysis"] = MarketAnalysis(
        total_postings=60,
        employers_count=20,
        salary=SalaryStats(count_disclosed=30, median=1200000.0, p25=1000000.0, p75=1500000.0, currency="INR", disclosure_share=0.5),
        top_skills=[SkillCount(name="SQL", count=40)],
        top_employers=[],
    )
    return state


def test_invented_number_falls_back_to_template(monkeypatch):
    def fake(schema, messages, node=None, **kwargs):
        brief = MarketBrief(
            role="Data Analyst",
            location="Bangalore",
            generated_at="2026-12-12T00:00:00+00:00",
            summary="Salaries are around 999999999 rupees for everyone.",
            insights=[Insight(category="Pay", finding="Very high pay", confidence="High", evidence_count=3, evidence_ids=["p0", "p1", "p2"])],
            recommendations=Recommendations(suggested_title="Data Analyst", salary_band=_salary_band(_state()), top_skills=["SQL"]),
            hiring_outlook="Hard to fill",
            outlook_reason="Invented reason with a number 999999999.",
        )
        return brief, []

    monkeypatch.setattr("talent_scout.nodes.write_brief.structured_call", fake)
    out = write_brief_node(_state())
    assert "999999999" not in out["brief"].summary
    assert any("template fallback" in e for e in out["errors"])


def test_confidence_never_upgraded(monkeypatch):
    def fake(schema, messages, node=None, **kwargs):
        brief = MarketBrief(
            role="Data Analyst",
            location="Bangalore",
            generated_at="2026-12-12T00:00:00+00:00",
            summary="We found 60 postings for Data Analyst in Bangalore across 20 employers.",
            insights=[Insight(category="Demand", finding="60 postings from 20 employers", confidence="High", evidence_count=3, evidence_ids=["p0", "p1", "p2"])],
            recommendations=Recommendations(suggested_title="Data Analyst", salary_band=_salary_band(_state()), top_skills=["SQL"]),
            hiring_outlook="Hard to fill",
            outlook_reason="60 postings from 20 employers.",
        )
        return brief, []

    monkeypatch.setattr("talent_scout.nodes.write_brief.structured_call", fake)
    out = write_brief_node(_state())
    assert out["brief"].insights[0].confidence == "Low"

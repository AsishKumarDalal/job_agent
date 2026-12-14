"""Schema validation tests.

Input: crafted model payloads. Output: pass/fail assertions.
Run: .venv/bin/python -m pytest test/test_schemas.py -q
"""

import pytest
from pydantic import ValidationError

from talent_scout.schemas import Insight, MarketBrief, Recommendations, SearchPlan


def test_search_plan_rejects_zero_target():
    with pytest.raises(ValidationError):
        SearchPlan(title_variants=["data analyst"], location="Bangalore", country_code="in", target_postings=0)


def test_insight_rejects_unknown_confidence():
    with pytest.raises(ValidationError):
        Insight(category="Pay", finding="Median is X", confidence="Urgent", evidence_count=3)


def test_brief_round_trip():
    brief = MarketBrief(
        role="Data Analyst",
        location="Bangalore",
        generated_at="2026-12-12T00:00:00+00:00",
        summary="Demand is steady.",
        insights=[Insight(category="Demand", finding="60 postings found", confidence="High", evidence_count=60)],
        recommendations=Recommendations(suggested_title="Data Analyst", salary_band="10-15 LPA", top_skills=["SQL"]),
        hiring_outlook="Competitive",
        outlook_reason="60 postings from 30 employers.",
    )
    restored = MarketBrief.model_validate_json(brief.model_dump_json())
    assert restored.hiring_outlook == "Competitive"
    assert restored.insights[0].confidence == "High"

"""Shared graph-test fakes (not a test module itself).

Input: none. Output: fake structured-call and JobSpy helpers for graph tests.
Run: .venv/bin/python -m pytest test/test_graph_routing.py -q
"""

from __future__ import annotations

from talent_scout.schemas import (
    BatchAnalysisOut,
    ClarifyingQuestion,
    IntakeResult,
    Posting,
    SearchPlan,
)


def make_posting(counter: list[int], term: str = "Data Analyst", location: str = "Bangalore") -> Posting:
    counter[0] += 1
    i = counter[0]
    return Posting(
        id=f"p{i}",
        title=f"{term} {i}",
        company=f"Company{i}",
        location=location,
        description="SQL Python dashboards role",
        salary_min=1000000,
        salary_max=1500000,
        salary_currency="INR",
        salary_period="year",
        created_date="2026-12-10",
        url=f"https://jobs.example/{i}",
        source="naukri",
    )


def fake_structured_factory(postings_per_call: int = 35):
    counter = [0]

    def fake_structured(schema, messages, node=None, **kwargs):
        # Only the user turn decides the branch: system prompts mention examples like "Texas".
        text = str(messages[-1]) if messages else ""
        if schema is IntakeResult:
            if "Texas" in text:
                return IntakeResult(
                    role="Engineer",
                    location="Texas",
                    country_code="us",
                    needs_clarification=True,
                    questions=[
                        ClarifyingQuestion(id="role_family", question="Which kind of engineer?", why="Role family matters"),
                        ClarifyingQuestion(id="location_detail", question="Whole Texas or a city?", why="Volume differs"),
                    ],
                ), []
            return IntakeResult(
                role="Data Analyst", location="Bangalore", country_code="in", needs_clarification=False
            ), []
        if schema is SearchPlan:
            location = "Austin" if "Austin" in text else "Bangalore"
            country = "us" if location == "Austin" else "in"
            return SearchPlan(
                title_variants=["data analyst", "business analyst"],
                location=location,
                country_code=country,
                max_days_old=30,
                target_postings=60,
            ), []
        if schema is BatchAnalysisOut:
            return BatchAnalysisOut(postings=[], employers=[], notes="fake batch"), []
        raise AssertionError(f"unexpected schema in fake: {schema}")

    def fake_fetch(counter_ref=counter, per_call=postings_per_call):
        def _fetch(**kwargs):
            term = kwargs.get("search_term") or "Data Analyst"
            location = kwargs.get("location") or "Bangalore"
            return [make_posting(counter_ref, term=term, location=location) for _ in range(per_call)], []

        return _fetch

    return fake_structured, fake_fetch(counter), counter


def patch_graph_deps(monkeypatch, postings_per_call: int = 35):
    fake_structured, fake_fetch, counter = fake_structured_factory(postings_per_call)
    monkeypatch.setattr("talent_scout.nodes.intake.structured_call", fake_structured)
    monkeypatch.setattr("talent_scout.nodes.plan_search.structured_call", fake_structured)
    monkeypatch.setattr("talent_scout.nodes.analyse.structured_call", fake_structured)
    monkeypatch.setattr("talent_scout.nodes.fetch.run_jobspy_search", fake_fetch)
    monkeypatch.setattr(
        "talent_scout.nodes.fetch.get_chat_model",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no model in test")),
    )

    def brief_failure(schema, messages, node=None, **kwargs):
        from talent_scout.llm import StructuredOutputError

        raise StructuredOutputError("fake brief failure", log=["write_brief: fake failure"])

    monkeypatch.setattr("talent_scout.nodes.write_brief.structured_call", brief_failure)
    return counter

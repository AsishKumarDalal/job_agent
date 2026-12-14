"""Draft the search plan (titles, location, dates, target) before fetching.

Input: state.request and state.answers. Output: state.search_plan.
Run: .venv/bin/python -m pytest test/test_nodes.py -q
"""

from __future__ import annotations

from talent_scout.llm import structured_call
from talent_scout.nodes import load_prompt, merge_errors
from talent_scout.nodes.intake import _infer_country
from talent_scout.schemas import HiringRequest, SearchPlan

_SYNONYMS = {
    "data analyst": ["data analyst", "business analyst", "analytics analyst"],
    "software engineer": ["software engineer", "software developer"],
    "backend engineer": ["backend engineer", "software engineer"],
    "data scientist": ["data scientist", "machine learning engineer"],
}


def deterministic_plan(request: HiringRequest) -> SearchPlan:
    role = (request.role or "analyst").strip()
    low = role.lower()
    variants: list[str] = []
    for key, values in _SYNONYMS.items():
        if key in low:
            variants = list(values)
            break
    if not variants:
        variants = [role]
    country = request.country_code or _infer_country(f"{request.location or ''} {role}")[0] or "in"
    return SearchPlan(
        title_variants=list(dict.fromkeys(variants))[:5],
        location=request.location or "India",
        country_code=country,
        max_days_old=30,
        target_postings=60,
        sort_by="date",
        approved_by_user=False,
    )


def plan_search_node(state: dict) -> dict:
    request: HiringRequest = state.get("request") or HiringRequest(raw_text="")
    answers = state.get("answers") or {}
    errors: list[str] = []
    try:
        plan, log = structured_call(
            SearchPlan,
            [
                ("system", load_prompt("plan_search")),
                (
                    "user",
                    f"Request: {request.model_dump_json()}\nAnswers: {answers}",
                ),
            ],
            node="plan_search",
        )
        errors.extend(log)
        plan = plan.model_copy(
            update={
                "title_variants": list(dict.fromkeys(plan.title_variants or [request.role or "analyst"]))[:5],
                "approved_by_user": False,
            }
        )
    except Exception as exc:
        errors.extend(getattr(exc, "log", [f"plan_search: structured call failed: {exc}"]))
        plan = deterministic_plan(request)
        errors.append("plan_search: used deterministic plan fallback")

    return {
        "search_plan": plan,
        "status": "awaiting_user",
        "errors": merge_errors(state, errors),
    }

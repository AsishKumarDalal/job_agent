"""Widen the search plan one ladder step and count the retry.

Input: search_plan and retry_count. Output: wider search_plan, retry_count + 1.
Run: .venv/bin/python -m pytest test/test_graph_broaden.py -q
"""

from __future__ import annotations

from talent_scout.nodes import merge_errors
from talent_scout.schemas import SearchPlan

_COUNTRY_NAMES = {
    "in": "India",
    "us": "United States",
    "gb": "United Kingdom",
    "de": "Germany",
}
_SYNONYMS = {
    "analyst": ["business analyst"],
    "engineer": ["software engineer", "developer"],
    "developer": ["software engineer"],
}


def broaden_node(state: dict) -> dict:
    plan: SearchPlan = state.get("search_plan")
    retry_count = int(state.get("retry_count") or 0)
    attempt = retry_count + 1  # 1 = first broaden, 2 = last allowed broaden

    variants = list(plan.title_variants or [])
    for variant in list(variants):
        for key, extra in _SYNONYMS.items():
            if key in variant.lower():
                for item in extra:
                    if item not in variants:
                        variants.append(item)
    variants = variants[:6]

    country_name = _COUNTRY_NAMES.get(plan.country_code.lower(), plan.country_code.upper())
    if attempt == 1:
        location, max_days = country_name, 60
    else:
        location, max_days = country_name, 90

    new_plan = plan.model_copy(
        update={
            "title_variants": variants,
            "location": location,
            "max_days_old": max_days,
            "approved_by_user": True,
        }
    )
    return {
        "search_plan": new_plan,
        "retry_count": attempt,
        "status": "fetching",
        "errors": merge_errors(state, [f"broaden: attempt {attempt} widened search to {location} ({max_days} days)"]),
    }

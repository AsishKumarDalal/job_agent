"""Fetch postings with JobSpy: model-decided tool calls, deterministic fallback.

Input: state.search_plan. Output: postings appended to state, errors, status.
Run: .venv/bin/python -m pytest test/test_nodes.py -q
"""

from __future__ import annotations

from talent_scout.config import load_settings
from talent_scout.llm import get_chat_model
from talent_scout.nodes import merge_errors
from talent_scout.schemas import Posting, SearchPlan
from talent_scout.tools.jobspy import run_jobspy_search
from talent_scout.tools.jobspy import search_jobs as search_jobs_tool

_MAX_CALLS = 6


def _deterministic_fetch(plan: SearchPlan) -> tuple[list[Posting], list[str]]:
    postings: list[Posting] = []
    errors: list[str] = []
    variants = plan.title_variants or ["analyst"]
    per_variant = max(5, min(25, plan.target_postings // max(1, len(variants))))
    for variant in variants[:_MAX_CALLS]:
        try:
            found, site_errors = run_jobspy_search(
                search_term=variant,
                location=plan.location,
                country_code=plan.country_code,
                max_days_old=plan.max_days_old,
                results_wanted=per_variant,
            )
        except Exception as exc:
            # One bad variant/site must not sink the run; other variants may still return jobs.
            errors.append(f"fetch: '{variant}' failed: {exc}")
            continue
        postings.extend(found)
        errors.extend(site_errors)
    return postings, errors


def _model_fetch(state: dict, plan: SearchPlan) -> list[Posting]:
    settings = load_settings()
    model = get_chat_model("primary", settings)
    bound = model.bind_tools([search_jobs_tool])
    request = state.get("request")
    response = bound.invoke(
        [
            (
                "user",
                "Run job searches for this approved plan. Use the search_jobs tool. "
                f"Plan: {plan.model_dump_json()}. Request: {request.model_dump_json() if request else {}}",
            )
        ]
    )
    tool_calls = getattr(response, "tool_calls", None) or []
    postings: list[Posting] = []
    for call in tool_calls[:_MAX_CALLS]:
        args = call.get("args") if isinstance(call, dict) else {}
        args = args or {}
        # Plan values win over model guesses: the user already approved this
        # location/country, so a hallucinated city must not redirect the fetch.
        tool_args = {
            "search_term": args.get("search_term") or args.get("what") or plan.title_variants[0],
            "location": plan.location,
            "country_code": plan.country_code,
            "max_days_old": plan.max_days_old,
            "results_wanted": min(25, int(args.get("results_wanted") or 20)),
            "is_remote": bool(args.get("is_remote") or False),
        }
        result = search_jobs_tool.invoke(tool_args)
        for item in result or []:
            postings.append(Posting.model_validate(item))
    return postings


def fetch_node(state: dict) -> dict:
    plan: SearchPlan = state.get("search_plan")
    errors: list[str] = []
    postings: list[Posting] = []
    try:
        postings = _model_fetch(state, plan)
    except Exception as exc:
        errors.append(f"fetch: model tool path unavailable ({exc}); using deterministic fetch")

    if not postings:
        found, site_errors = _deterministic_fetch(plan)
        postings = found
        errors.extend(site_errors)

    return {
        "postings": list(state.get("postings") or []) + postings,
        "status": "fetching",
        "errors": merge_errors(state, errors),
    }

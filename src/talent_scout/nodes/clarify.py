"""Pause for clarifying questions, then merge answers into the request.

Input: state.questions. Output: answers, updated request, status.
Run: .venv/bin/python -m pytest test/test_graph_pauses.py -q
"""

from __future__ import annotations

from langgraph.types import interrupt

from talent_scout.nodes import merge_errors
from talent_scout.schemas import HiringRequest


def merge_answers(request: HiringRequest, answers: dict) -> HiringRequest:
    data = request.model_dump()
    clean = {str(k): str(v).strip() for k, v in (answers or {}).items() if str(v).strip()}
    role_keys = ("role", "role_type", "engineer_type", "role_family")
    location_keys = ("location_detail", "location", "city")
    for key in role_keys:
        if clean.get(key):
            data["role"] = clean[key]
            break
    for key in location_keys:
        if clean.get(key):
            data["location"] = clean[key]
            break
    for field in ("seniority", "work_mode", "currency", "country_code"):
        if clean.get(field):
            data[field] = clean[field]
    return HiringRequest(**data)


def _still_vague(request: HiringRequest) -> bool:
    return not request.role or not request.location


def clarify_node(state: dict) -> dict:
    request: HiringRequest = state.get("request") or HiringRequest(raw_text="")
    questions = state.get("questions") or []
    payload = {
        "type": "clarification",
        "questions": [q.model_dump() if hasattr(q, "model_dump") else q for q in questions],
    }
    answers = interrupt(payload)
    if not isinstance(answers, dict):
        answers = {}
    request = merge_answers(request, answers)
    errors: list[str] = []

    if _still_vague(request):
        # One follow-up maximum: a second vague round-trip would trap the user
        # in a questionnaire instead of producing a brief with stated assumptions.
        follow_up = {
            "type": "clarification",
            "follow_up": True,
            "questions": [
                {
                    "id": "role_and_location",
                    "question": "Please confirm the specific role and city (or country) to search.",
                    "why": "Role and location are still missing after the first answers.",
                }
            ],
        }
        second = interrupt(follow_up)
        if isinstance(second, dict):
            answers = {**answers, **second}
            request = merge_answers(request, second)
        if _still_vague(request):
            errors.append("clarify: proceeded with logged assumptions after one follow-up")

    return {
        "answers": {str(k): str(v) for k, v in answers.items()},
        "request": request,
        "status": "answers_received",
        "errors": merge_errors(state, errors),
    }

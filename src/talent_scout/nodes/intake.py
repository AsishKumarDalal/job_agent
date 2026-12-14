"""Parse free-text hiring requests into a typed HiringRequest.

Input: state.request.raw_text. Output: request, needs_clarification, questions, status.
Run: .venv/bin/python -m pytest test/test_nodes.py -q
"""

from __future__ import annotations

import re

from talent_scout.llm import StructuredOutputError, structured_call
from talent_scout.nodes import load_prompt, merge_errors
from talent_scout.schemas import ClarifyingQuestion, HiringRequest, IntakeResult

_GENERIC_ROLES = {"engineer", "developer", "analyst", "manager", "designer", "consultant"}
_COUNTRY_HINTS = [
    (("india", "bangalore", "bengaluru", "mumbai", "delhi", "hyderabad", "pune", "chennai"), "in", "INR"),
    (("texas", "austin", "california", "new york", "seattle", "usa", "united states"), "us", "USD"),
    (("berlin", "germany", "munich"), "de", "EUR"),
    (("london", "united kingdom", "uk"), "gb", "GBP"),
]
_SENIORITY = ("senior", "sr.", "sr ", "staff", "principal", "lead", "junior", "entry")


def _infer_country(text: str) -> tuple[str | None, str | None]:
    low = text.lower()
    for hints, code, currency in _COUNTRY_HINTS:
        if any(h in low for h in hints):
            return code, currency
    return None, None


def heuristic_intake(raw_text: str) -> IntakeResult:
    parts = [p.strip() for p in (raw_text or "").split(",") if p.strip()]
    role = parts[0] if parts else None
    location = parts[1] if len(parts) > 1 else None
    seniority = next((word for word in _SENIORITY if word in (raw_text or "").lower()), None)
    work_mode = "remote" if "remote" in (raw_text or "").lower() else None
    country, currency = _infer_country(raw_text or "")
    if currency is None and "usd" in (raw_text or "").lower():
        currency = "USD"
    if currency is None and "inr" in (raw_text or "").lower():
        currency = "INR"

    questions: list[ClarifyingQuestion] = []
    role_words = re.findall(r"[a-z]+", (role or "").lower())
    if not role or (len(role_words) == 1 and role_words[0] in _GENERIC_ROLES):
        questions.append(
            ClarifyingQuestion(
                id="role_family",
                question=f"Which kind of {role or 'role'} do you mean (for example software, data, civil, or mechanical)?",
                why="The search titles and skills differ completely by role family.",
            )
        )
    if not location or location.lower() in {"texas", "usa", "united states", "india", "uk", "germany"}:
        questions.append(
            ClarifyingQuestion(
                id="location_detail",
                question="Do you mean the whole region/country, or a specific city?",
                why="A city search and a whole-country search return very different volumes.",
            )
        )

    return IntakeResult(
        role=role,
        location=location,
        seniority=seniority.title() if seniority else None,
        work_mode=work_mode,
        currency=currency,
        country_code=country,
        needs_clarification=bool(questions),
        questions=questions[:3],
        assumptions=[],
    )


def intake_node(state: dict) -> dict:
    request_in: HiringRequest = state.get("request") or HiringRequest(raw_text="")
    raw_text = request_in.raw_text or ""
    errors: list[str] = []
    try:
        result, log = structured_call(
            IntakeResult,
            [
                ("system", load_prompt("intake")),
                ("user", f"Hiring request: {raw_text}"),
            ],
            node="intake",
        )
        errors.extend(log)
    except Exception as exc:  # deterministic fallback keeps the run alive without a model
        errors.extend(getattr(exc, "log", [f"intake: structured call failed: {exc}"]))
        result = heuristic_intake(raw_text)
        errors.append("intake: used deterministic parsing fallback")

    request = HiringRequest(
        raw_text=raw_text,
        role=result.role,
        location=result.location,
        seniority=result.seniority,
        work_mode=result.work_mode,
        currency=result.currency,
        country_code=result.country_code,
        extra_details=list(result.assumptions or []),
    )
    needs = bool(result.needs_clarification and result.questions)
    return {
        "request": request,
        "needs_clarification": needs,
        "questions": (result.questions or [])[:3] if needs else [],
        "status": "awaiting_user" if needs else "intake_done",
        "errors": merge_errors(state, errors),
    }

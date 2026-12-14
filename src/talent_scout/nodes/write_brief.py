"""Write the structured MarketBrief from the fact sheet only.

Input: analysis, request, llm_context. Output: validated MarketBrief.
Run: .venv/bin/python -m pytest test/test_brief.py -q
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from talent_scout.llm import structured_call
from talent_scout.nodes import load_prompt, merge_errors
from talent_scout.nodes.resize_context import build_fact_sheet
from talent_scout.schemas import Insight, MarketBrief, Recommendations, RunNotes
from talent_scout.utils.confidence import confidence_for, outlook_for

_ORDER = {"Low": 0, "Medium": 1, "High": 2}


def _salary_band(state: dict) -> str:
    analysis = state.get("analysis")
    if analysis is None or analysis.salary.median is None:
        return "Not disclosed in enough postings to state a band."
    s = analysis.salary
    currency = s.currency or ""
    return f"{s.p25:,.0f}–{s.p75:,.0f} {currency} per year (median {s.median:,.0f})".strip()


def _allowed_numbers(state: dict) -> set[str]:
    analysis = state.get("analysis")
    allowed: set[str] = set()
    if analysis is None:
        return allowed
    values = [
        analysis.total_postings,
        analysis.employers_count,
        analysis.last_7d,
        analysis.last_30d,
        analysis.last_90d,
        analysis.salary.count_disclosed,
        analysis.salary.count_predicted,
    ]
    for value in values:
        allowed.add(str(value))
        allowed.add(f"{value:,}")
    for value in [analysis.salary.median, analysis.salary.p25, analysis.salary.p75, analysis.salary.minimum, analysis.salary.maximum]:
        if value is not None:
            allowed.add(str(int(value)))
            allowed.add(f"{int(value):,}")
            allowed.add(str(value))
    for skill in analysis.top_skills:
        allowed.add(str(skill.count))
    return allowed


def _numbers_in(text: str) -> set[str]:
    return {m.replace(",", "") for m in re.findall(r"\d[\d,]*", text or "")}


def _allowed_numbers_normalised(state: dict) -> set[str]:
    return {v.replace(",", "") for v in _allowed_numbers(state)}


def _template_brief(state: dict) -> MarketBrief:
    analysis = state.get("analysis")
    request = state.get("request")
    role = (request.role if request else None) or "the role"
    location = (request.location if request else None) or "the location"
    total = analysis.total_postings if analysis else 0
    employers = analysis.employers_count if analysis else 0
    median = analysis.salary.median if analysis else None
    top_skill = analysis.top_skills[0].name if analysis and analysis.top_skills else "core skills"
    pay_part = f"Median pay is {median:,.0f} (based on {analysis.salary.count_disclosed} disclosures). " if median else "Pay is largely undisclosed. "
    outlook, reason = outlook_for(analysis) if analysis else ("Favourable", "No postings were analysed.")
    evidence_ids = [p.id for p in (state.get("clean_postings") or [])[:10]]
    return MarketBrief(
        role=role,
        location=location,
        generated_at=datetime.now(timezone.utc).isoformat(),
        summary=f"We found {total} postings for {role} in {location} across {employers} employers. {pay_part}The most requested skill is {top_skill}.",
        insights=[
            Insight(
                category="Demand",
                finding=f"{total} relevant postings from {employers} employers were analysed.",
                confidence=confidence_for(total, analysis.salary.disclosure_share if analysis else 0.0, used_fallback=True),
                evidence_count=len(evidence_ids),
                evidence_ids=evidence_ids,
            ),
            Insight(
                category="Skills",
                finding=f"The most requested skill is {top_skill}.",
                confidence=confidence_for(total, analysis.salary.disclosure_share if analysis else 0.0, used_fallback=True),
                evidence_count=len(evidence_ids),
                evidence_ids=evidence_ids,
            ),
        ],
        recommendations=Recommendations(
            suggested_title=role,
            salary_band=_salary_band(state),
            top_skills=[s.name for s in (analysis.top_skills[:5] if analysis else [])],
            seniority=(request.seniority if request and request.seniority else "") or "",
        ),
        hiring_outlook=outlook,
        outlook_reason=reason,
        run_notes=RunNotes(),
    )


def write_brief_node(state: dict) -> dict:
    errors: list[str] = []
    fact_sheet = state.get("llm_context") or build_fact_sheet(state)
    analysis = state.get("analysis")
    outlook, _reason = outlook_for(analysis) if analysis else ("Favourable", "")
    known_ids = {p.id for p in (state.get("clean_postings") or [])}
    disclosure = analysis.salary.disclosure_share if analysis else 0.0

    try:
        brief, log = structured_call(
            MarketBrief,
            [
                ("system", load_prompt("brief")),
                (
                    "user",
                    f"Required hiring outlook (use exactly this): {outlook}\n"
                    f"Required salary band (use exactly this): {_salary_band(state)}\n\n"
                    f"Fact sheet:\n{fact_sheet}",
                ),
            ],
            node="write_brief",
        )
        errors.extend(log)
        if brief.hiring_outlook != outlook:
            raise ValueError(f"outlook mismatch: model said {brief.hiring_outlook}, required {outlook}")
        invented = _numbers_in(brief.summary + " " + brief.recommendations.salary_band) - _allowed_numbers_normalised(state)
        # Years like 2026 from generated_at are not market numbers; ignore 4-digit years >= 2020.
        invented = {n for n in invented if not (len(n) == 4 and int(n) >= 2020)}
        if invented:
            raise ValueError(f"brief invented numbers not in fact sheet: {sorted(invented)}")

        capped_insights: list[Insight] = []
        for insight in brief.insights:
            ids = [i for i in insight.evidence_ids if i in known_ids]
            ceiling = confidence_for(insight.evidence_count, disclosure, used_fallback=False)
            confidence = insight.confidence if _ORDER[insight.confidence] <= _ORDER[ceiling] else ceiling
            capped_insights.append(
                insight.model_copy(update={"confidence": confidence, "evidence_ids": ids, "evidence_count": len(ids) if ids else insight.evidence_count})
            )
        brief = brief.model_copy(update={"insights": capped_insights})
    except Exception as exc:
        errors.extend(getattr(exc, "log", [f"write_brief: structured call failed: {exc}"]))
        brief = _template_brief(state)
        errors.append("write_brief: used deterministic template fallback")

    return {"brief": brief, "status": "analysing", "errors": merge_errors(state, errors)}

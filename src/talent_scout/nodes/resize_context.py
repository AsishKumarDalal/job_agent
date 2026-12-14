"""Context guard: trim/split analysis batches; compact only a copy for the brief.

Input: clean postings (analysis) or aggregated analysis (brief).
Output: batches or llm_context, plus a ContextReport. Raw evidence is never mutated.
Run: .venv/bin/python -m pytest test/test_tokens_resize.py -q
"""

from __future__ import annotations

from talent_scout.config import load_settings
from talent_scout.llm import structured_call
from talent_scout.nodes import load_prompt, merge_errors
from talent_scout.schemas import ContextReport, ContextSummary
from talent_scout.utils.tokens import batch_prompt_tokens, build_batches, estimate_tokens, trim_description


def _trimmed(postings):
    return [p.model_copy(update={"description": trim_description(p.description)}) for p in postings]


def resize_for_analysis(state: dict) -> dict:
    settings = load_settings()
    source = list(state.get("clean_postings") or state.get("postings") or [])
    trimmed = _trimmed(source)
    budget = settings.max_prompt_tokens
    batch_size = max(1, settings.batch_size)
    before_batches = build_batches(source, batch_size)
    tokens_before = max([batch_prompt_tokens(b) for b in before_batches], default=0)

    batches = build_batches(trimmed, batch_size)
    method = "trim" if trimmed != source else "none"
    # Splitting is the only safe shrink in analysis mode: summarising postings
    # here would make skill/salary counts untraceable to real listings.
    while batches and max(batch_prompt_tokens(b) for b in batches) > budget and batch_size > 1:
        batch_size = max(1, batch_size // 2)
        batches = build_batches(trimmed, batch_size)
        method = "trim+split"
    tokens_after = max([batch_prompt_tokens(b) for b in batches], default=0)

    report = ContextReport(
        tokens_before=tokens_before,
        tokens_after=tokens_after,
        method=method,
        summarized=False,
        kept=[f"{len(batches)} batches", f"{len(trimmed)} postings"],
        dropped=["long descriptions trimmed"] if method != "none" else [],
    )
    return {
        "batches": batches,
        "context_report": report,
        "status": "analysing",
        "errors": merge_errors(state, []),
    }


def build_fact_sheet(state: dict) -> str:
    analysis = state.get("analysis")
    request = state.get("request")
    lines: list[str] = []
    if request is not None:
        lines.append(f"Request: role={request.role} location={request.location} country={request.country_code}")
    if state.get("answers"):
        lines.append(f"Answers: {state['answers']}")
    approval = state.get("plan_approval")
    if approval is not None:
        lines.append(f"Plan edited by user: {approval.edited} ({approval.notes})")
    if analysis is not None:
        s = analysis.salary
        lines.append(f"Total relevant postings: {analysis.total_postings}")
        lines.append(f"Distinct employers: {analysis.employers_count}")
        lines.append(f"Postings last 7d: {analysis.last_7d}; last 30d: {analysis.last_30d}; last 90d: {analysis.last_90d}")
        lines.append(
            f"Salary disclosed: {s.count_disclosed}; predicted: {s.count_predicted}; "
            f"share: {s.disclosure_share:.2f}; median: {s.median}; p25: {s.p25}; p75: {s.p75}; currency: {s.currency}"
        )
        lines.append("Top skills: " + ", ".join(f"{sk.name} ({sk.count})" for sk in analysis.top_skills))
        lines.append("Top employers: " + ", ".join(f"{e.name} ({e.count})" for e in analysis.top_employers))
        evidence = [p.id for p in (state.get("clean_postings") or [])[:50]]
        lines.append("Evidence ids: " + ", ".join(evidence))
    if state.get("errors"):
        lines.append(f"Errors/assumptions: {state['errors']}")
    return "\n".join(lines)


def _summary_is_faithful(state: dict, summary_text: str) -> bool:
    analysis = state.get("analysis")
    if analysis is None:
        return False
    required = [str(analysis.total_postings), str(analysis.employers_count)]
    if analysis.salary.median:
        required.append(str(int(analysis.salary.median)))
    if any(token not in summary_text for token in required):
        return False
    evidence = [p.id for p in (state.get("clean_postings") or [])[:10]]
    return all(token in summary_text for token in evidence)


def resize_for_brief(state: dict) -> dict:
    settings = load_settings()
    fact_sheet = build_fact_sheet(state)
    before = estimate_tokens(fact_sheet)
    budget = settings.max_prompt_tokens
    errors: list[str] = []

    if before <= budget:
        report = ContextReport(tokens_before=before, tokens_after=before, method="none", kept=["fact sheet unchanged"])
        return {"llm_context": fact_sheet, "context_report": report, "status": "analysing", "errors": merge_errors(state, errors)}

    # Deterministic pack first: keep the header facts, drop trailing detail lines.
    lines = fact_sheet.splitlines()
    packed = "\n".join(lines[:6])
    if estimate_tokens(packed) <= budget:
        report = ContextReport(
            tokens_before=before,
            tokens_after=estimate_tokens(packed),
            method="trim",
            kept=["header facts"],
            dropped=[f"{max(0, len(lines) - 6)} detail lines"],
        )
        return {"llm_context": packed, "context_report": report, "status": "analysing", "errors": merge_errors(state, errors)}

    try:
        summary, log = structured_call(
            ContextSummary,
            [
                ("system", load_prompt("resize")),
                ("user", fact_sheet),
            ],
            node="resize_context",
        )
        errors.extend(log)
        if not _summary_is_faithful(state, summary.text):
            raise ValueError("summary dropped a required count or evidence id")
        report = ContextReport(
            tokens_before=before,
            tokens_after=estimate_tokens(summary.text),
            method="summary",
            summarized=True,
            kept=summary.kept or ["counts", "salary values", "evidence ids"],
        )
        return {"llm_context": summary.text, "context_report": report, "status": "analysing", "errors": merge_errors(state, errors)}
    except Exception as exc:
        errors.extend(getattr(exc, "log", [f"resize_context: summary failed: {exc}"]))
        errors.append("resize_context: used deterministic fact pack after summary failure")
        report = ContextReport(
            tokens_before=before,
            tokens_after=estimate_tokens(packed),
            method="trim",
            kept=["header facts"],
            dropped=["summary unusable"],
        )
        return {"llm_context": packed, "context_report": report, "status": "analysing", "errors": merge_errors(state, errors)}


def resize_context_node(state: dict) -> dict:
    # Graph wiring uses the two mode wrappers; this entry point defaults to brief mode.
    return resize_for_brief(state)

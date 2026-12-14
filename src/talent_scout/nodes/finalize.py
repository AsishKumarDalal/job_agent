"""Attach run notes to the brief and mark the run done.

Input: brief, questions/answers, counts, errors. Output: brief with run_notes, status done.
Run: .venv/bin/python -m pytest test/test_brief.py -q
"""

from __future__ import annotations

from talent_scout.schemas import QA, RunNotes


def finalize_node(state: dict) -> dict:
    brief = state.get("brief")
    if brief is None:
        return {"status": "failed"}

    questions = state.get("questions") or []
    answers = state.get("answers") or {}
    qas: list[QA] = []
    for question in questions:
        qid = getattr(question, "id", None) or (question.get("id") if isinstance(question, dict) else "")
        qtext = getattr(question, "question", None) or (question.get("question") if isinstance(question, dict) else str(question))
        if qid in answers:
            qas.append(QA(question=str(qtext), answer=str(answers[qid])))

    assumptions: list[str] = []
    request = state.get("request")
    if request is not None and request.extra_details:
        assumptions.extend(request.extra_details)
    approval = state.get("plan_approval")
    if approval is not None and approval.edited:
        o, f = approval.original, approval.final
        if o.location != f.location:
            assumptions.append(f"User changed search location from {o.location} to {f.location}.")
        if o.title_variants != f.title_variants:
            assumptions.append(f"User changed search titles to {f.title_variants}.")
    if int(state.get("retry_count") or 0) >= 2 and not (state.get("enough_postings") or False):
        assumptions.append("Search exhausted broadened retries; brief is based on thin evidence.")

    notes = RunNotes(
        questions=qas,
        fetched=len(state.get("postings") or []),
        analysed=len(state.get("clean_postings") or []),
        retries=int(state.get("retry_count") or 0),
        assumptions=assumptions,
        errors=list(state.get("errors") or []),
    )
    return {"brief": brief.model_copy(update={"run_notes": notes}), "status": "done"}

"""Second pause: let the user approve or edit the search plan before fetching.

Input: state.search_plan. Output: plan_approval, final search_plan, status.
Run: .venv/bin/python -m pytest test/test_graph_pauses.py -q
"""

from __future__ import annotations

from langgraph.types import interrupt

from talent_scout.config import load_settings
from talent_scout.nodes import merge_errors
from talent_scout.schemas import PlanApproval, SearchPlan


def _why(plan: SearchPlan) -> str:
    return (
        f"Search {', '.join(plan.title_variants)} in {plan.location} "
        f"from the last {plan.max_days_old} days; target {plan.target_postings} postings."
    )


def _approved(plan: SearchPlan) -> SearchPlan:
    return plan.model_copy(update={"approved_by_user": True})


def approve_plan_node(state: dict) -> dict:
    original: SearchPlan = state.get("search_plan")
    settings = load_settings()
    errors: list[str] = []

    if settings.auto_approve_plan:
        final = _approved(original)
        approval = PlanApproval(original=original, final=final, edited=False, notes="Auto-approved (AUTO_APPROVE_PLAN).")
        return {
            "search_plan": final,
            "plan_approval": approval,
            "status": "plan_approved",
            "errors": merge_errors(state, errors),
        }

    payload: dict = {
        "type": "plan_approval",
        "search_plan": original.model_dump(),
        "why": _why(original),
    }
    while True:
        decision = interrupt(payload)
        if isinstance(decision, str) and decision.strip().lower() == "approve":
            decision = {"action": "approve"}
        if isinstance(decision, dict) and decision.get("action") == "approve":
            final = _approved(original)
            approval = PlanApproval(original=original, final=final, edited=False, notes="Approved as proposed.")
            break
        edit_data = decision.get("search_plan") if isinstance(decision, dict) else decision
        try:
            edited_plan = SearchPlan.model_validate(edit_data)
        except Exception as exc:
            # Invalid edits re-pause with the error instead of silently fetching
            # the wrong market and wasting the user's approval.
            errors.append(f"approve_plan: invalid edit rejected: {exc}")
            payload = {
                "type": "plan_approval",
                "search_plan": original.model_dump(),
                "why": _why(original),
                "error": f"Invalid plan edit: {exc}",
            }
            continue
        final = _approved(edited_plan)
        approval = PlanApproval(original=original, final=final, edited=True, notes="User edited the search plan.")
        break

    return {
        "search_plan": final,
        "plan_approval": approval,
        "status": "plan_approved",
        "errors": merge_errors(state, errors),
    }

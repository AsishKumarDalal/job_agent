"""Typed LangGraph state and initial-state factory.

Input: raw hiring request text. Output: AgentState dict for StateGraph.
Run: .venv/bin/python -m pytest test/test_state.py -q
"""

import operator
import uuid
from typing import Annotated, TypedDict

from talent_scout.schemas import (
    Batch,
    BatchResult,
    ClarifyingQuestion,
    ContextReport,
    HiringRequest,
    MarketAnalysis,
    MarketBrief,
    PlanApproval,
    Posting,
    SearchPlan,
)


class AgentState(TypedDict, total=False):
    request: HiringRequest
    needs_clarification: bool
    questions: list[ClarifyingQuestion]
    answers: dict[str, str]
    search_plan: SearchPlan
    plan_approval: PlanApproval | None
    postings: list[Posting]
    clean_postings: list[Posting]
    retry_count: int
    enough_postings: bool
    batches: list[Batch]
    # operator.add is required: parallel batch nodes append at the same time,
    # and the default last-write-wins merge would silently drop whole batches.
    batch_results: Annotated[list[BatchResult], operator.add]
    analysis: MarketAnalysis
    llm_context: str
    context_report: ContextReport
    brief: MarketBrief
    errors: list[str]
    status: str


def new_run_id() -> str:
    """Run id doubles as the LangGraph thread_id for the whole run."""
    return uuid.uuid4().hex


def initial_state(raw_text: str) -> AgentState:
    return AgentState(
        request=HiringRequest(raw_text=raw_text),
        needs_clarification=False,
        questions=[],
        answers={},
        search_plan=None,  # type: ignore[typeddict-item]
        plan_approval=None,
        postings=[],
        clean_postings=[],
        retry_count=0,
        enough_postings=False,
        batches=[],
        batch_results=[],
        analysis=None,  # type: ignore[typeddict-item]
        llm_context="",
        context_report=ContextReport(),
        brief=None,  # type: ignore[typeddict-item]
        errors=[],
        status="start",
    )

"""Compile the LangGraph StateGraph with both routing decisions and Send fan-out.

Input: checkpointer instance. Output: compiled graph ready for invoke/resume.
Run: .venv/bin/python -m pytest test/test_graph_routing.py test/test_graph_pauses.py test/test_send_merge.py -q
"""

from __future__ import annotations

import sqlite3
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from talent_scout.config import Settings, load_settings
from talent_scout.nodes.analyse import analyse_batch_node
from talent_scout.nodes.approve_plan import approve_plan_node
from talent_scout.nodes.broaden import broaden_node
from talent_scout.nodes.clarify import clarify_node
from talent_scout.nodes.clean import clean_node
from talent_scout.nodes.evaluate import evaluate_coverage_node
from talent_scout.nodes.fetch import fetch_node
from talent_scout.nodes.finalize import finalize_node
from talent_scout.nodes.intake import intake_node
from talent_scout.nodes.merge import merge_node
from talent_scout.nodes.plan_search import plan_search_node
from talent_scout.nodes.resize_context import resize_for_analysis, resize_for_brief
from talent_scout.nodes.write_brief import write_brief_node
from talent_scout.schemas import (
    Batch,
    BatchResult,
    ClarifyingQuestion,
    ContextReport,
    EmployerCount,
    HiringRequest,
    Insight,
    MarketAnalysis,
    MarketBrief,
    PlanApproval,
    Posting,
    QA,
    Recommendations,
    RunNotes,
    SalaryStats,
    SearchPlan,
    SkillCount,
)
from talent_scout.state import AgentState


def route_after_intake(state: dict) -> str:
    return "clarify" if state.get("needs_clarification") else "plan_search"


def route_after_evaluate(state: dict) -> str:
    if state.get("enough_postings") or int(state.get("retry_count") or 0) >= 2:
        return "resize_analysis"
    return "broaden"


def route_batches(state: dict):
    batches = state.get("batches") or []
    if not batches:
        return "merge"
    request = state.get("request")
    sends = []
    for batch in batches:
        payload = {
            "batch": batch.model_dump() if hasattr(batch, "model_dump") else batch,
            "request": request.model_dump() if request is not None and hasattr(request, "model_dump") else {},
        }
        sends.append(Send("analyse_batch", payload))
    return sends


def _checkpoint_serde() -> JsonPlusSerializer:
    """Allow our own Pydantic types in checkpoints without the spammy
    'unregistered type' warnings (and future strict-mode breakage)."""
    return JsonPlusSerializer(
        allowed_msgpack_modules=[
            HiringRequest,
            ClarifyingQuestion,
            SearchPlan,
            PlanApproval,
            Posting,
            Batch,
            SkillCount,
            EmployerCount,
            BatchResult,
            SalaryStats,
            MarketAnalysis,
            Insight,
            Recommendations,
            QA,
            RunNotes,
            MarketBrief,
            ContextReport,
        ]
    )


def default_checkpointer(settings: Settings | None = None):
    s = settings or load_settings()
    if s.checkpointer == "memory":
        return MemorySaver(serde=_checkpoint_serde())
    path = s.checkpoint_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    # check_same_thread=False: Streamlit may invoke the cached graph from a
    # different request thread than the one that created the connection.
    conn = sqlite3.connect(str(path), check_same_thread=False)
    return SqliteSaver(conn, serde=_checkpoint_serde())


def build_graph(checkpointer: Any = None, settings: Settings | None = None):
    builder = StateGraph(AgentState)
    builder.add_node("intake", intake_node)
    builder.add_node("clarify", clarify_node)
    builder.add_node("plan_search", plan_search_node)
    builder.add_node("approve_plan", approve_plan_node)
    builder.add_node("fetch", fetch_node)
    builder.add_node("clean", clean_node)
    builder.add_node("evaluate_coverage", evaluate_coverage_node)
    builder.add_node("broaden", broaden_node)
    builder.add_node("resize_analysis", resize_for_analysis)
    builder.add_node("analyse_batch", analyse_batch_node)
    builder.add_node("merge", merge_node)
    builder.add_node("resize_brief", resize_for_brief)
    builder.add_node("write_brief", write_brief_node)
    builder.add_node("finalize", finalize_node)

    builder.add_edge(START, "intake")
    builder.add_conditional_edges(
        "intake",
        route_after_intake,
        {"clarify": "clarify", "plan_search": "plan_search"},
    )
    builder.add_edge("clarify", "plan_search")
    builder.add_edge("plan_search", "approve_plan")
    builder.add_edge("approve_plan", "fetch")
    builder.add_edge("fetch", "clean")
    builder.add_edge("clean", "evaluate_coverage")
    builder.add_conditional_edges(
        "evaluate_coverage",
        route_after_evaluate,
        {"broaden": "broaden", "resize_analysis": "resize_analysis"},
    )
    builder.add_edge("broaden", "fetch")
    builder.add_conditional_edges(
        "resize_analysis",
        route_batches,
        {"analyse_batch": "analyse_batch", "merge": "merge"},
    )
    builder.add_edge("analyse_batch", "merge")
    builder.add_edge("merge", "resize_brief")
    builder.add_edge("resize_brief", "write_brief")
    builder.add_edge("write_brief", "finalize")
    builder.add_edge("finalize", END)

    saver = checkpointer if checkpointer is not None else default_checkpointer(settings)
    # Callers may pass a bare MemorySaver()/SqliteSaver(); give it the same
    # allowlist so resume works the same in tests and in the UI.
    try:
        saver.serde = _checkpoint_serde()
    except Exception:
        pass
    return builder.compile(checkpointer=saver)

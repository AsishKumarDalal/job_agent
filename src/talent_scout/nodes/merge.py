"""Merge batch results into one deterministic MarketAnalysis (no LLM).

Input: batch_results plus clean_postings. Output: analysis, status.
Run: .venv/bin/python -m pytest test/test_send_merge.py test/test_stats.py -q
"""

from __future__ import annotations

from talent_scout.utils.stats import compute_analysis


def merge_node(state: dict) -> dict:
    analysis = compute_analysis(
        list(state.get("clean_postings") or []),
        list(state.get("batch_results") or []),
    )
    return {"analysis": analysis, "status": "analysing"}

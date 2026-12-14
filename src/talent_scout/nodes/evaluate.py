"""Coverage decision: enough postings, or broaden, or proceed with a warning.

Input: clean_postings count vs plan target. Output: enough_postings flag.
Run: .venv/bin/python -m pytest test/test_graph_broaden.py -q
"""

from __future__ import annotations


def evaluate_coverage_node(state: dict) -> dict:
    plan = state.get("search_plan")
    target = int(getattr(plan, "target_postings", 60) or 60)
    count = len(state.get("clean_postings") or [])
    enough = count >= target
    retries_done = int(state.get("retry_count") or 0) >= 2
    return {
        "enough_postings": enough,
        "status": "analysing" if (enough or retries_done) else "fetching",
    }

"""Clean raw JobSpy postings: drop junk, filter relevance, dedupe.

Input: state.postings. Output: state.clean_postings plus drop logs in errors.
Run: .venv/bin/python -m pytest test/test_nodes.py test/test_dedupe.py -q
"""

from __future__ import annotations

import re

from talent_scout.nodes import merge_errors
from talent_scout.schemas import Posting
from talent_scout.utils.dedupe import dedupe_postings


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) > 2}


def relevant_postings(postings: list[Posting], wanted_tokens: set[str]) -> list[Posting]:
    if not wanted_tokens:
        return list(postings)
    kept: list[Posting] = []
    for posting in postings:
        haystack = f"{posting.title} {posting.description}".lower()
        # Title overlap decides relevance; description-only matches from board
        # "similar jobs" blocks are the main source of false positives here.
        if _tokens(posting.title) & wanted_tokens or wanted_tokens.issubset(_tokens(haystack)):
            kept.append(posting)
    return kept


def clean_node(state: dict) -> dict:
    raw = list(state.get("postings") or [])
    errors: list[str] = []

    usable = [p for p in raw if p.title and p.company and p.url]
    dropped_junk = len(raw) - len(usable)
    if dropped_junk:
        errors.append(f"clean: dropped {dropped_junk} postings missing title/company/url")

    plan = state.get("search_plan")
    request = state.get("request")
    wanted_text = " ".join((plan.title_variants if plan else []) + [(request.role if request else "") or ""])
    relevant = relevant_postings(usable, _tokens(wanted_text))
    dropped_irrelevant = len(usable) - len(relevant)

    deduped, dropped_dupes = dedupe_postings(relevant)
    if dropped_irrelevant:
        errors.append(f"clean: dropped {dropped_irrelevant} irrelevant postings")
    if dropped_dupes:
        errors.append(f"clean: dropped {dropped_dupes} duplicate postings")

    return {
        "clean_postings": deduped,
        "status": "fetching",
        "errors": merge_errors(state, errors),
    }

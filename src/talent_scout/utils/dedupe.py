"""Deduplicate postings across sites and repeated fetches.

Input: raw Posting list. Output: (kept postings newest-first by date, dropped count).
Run: .venv/bin/python -m pytest test/test_dedupe.py -q
"""

from __future__ import annotations

from difflib import SequenceMatcher

from talent_scout.schemas import Posting


def _city(location: str) -> str:
    return (location or "").split(",")[0].strip().lower()


def _exact_key(p: Posting) -> tuple[str, str, str]:
    return (p.title.strip().lower(), p.company.strip().lower(), _city(p.location))


def _is_near_duplicate(a: Posting, b: Posting) -> bool:
    if a.company.strip().lower() != b.company.strip().lower():
        return False
    if _city(a.location) != _city(b.location):
        return False
    # 0.90 similarity keeps template reposts together without merging
    # genuinely different roles at the same company ("Analyst" vs "Sr Analyst").
    return SequenceMatcher(None, a.title.lower(), b.title.lower()).ratio() >= 0.90


def dedupe_postings(postings: list[Posting]) -> tuple[list[Posting], int]:
    kept: list[Posting] = []
    seen_exact: dict[tuple[str, str, str], Posting] = {}
    dropped = 0
    # Newest first so the copy we keep is the most recent repost.
    ordered = sorted(postings, key=lambda p: p.created_date or "", reverse=True)
    for posting in ordered:
        key = _exact_key(posting)
        if key in seen_exact:
            dropped += 1
            continue
        if any(_is_near_duplicate(posting, other) for other in kept):
            dropped += 1
            continue
        seen_exact[key] = posting
        kept.append(posting)
    return kept, dropped

"""Posting dedupe tests.

Input: duplicate Posting lists. Output: kept/dropped assertions.
Run: .venv/bin/python -m pytest test/test_dedupe.py -q
"""

from talent_scout.schemas import Posting
from talent_scout.utils.dedupe import dedupe_postings


def _posting(pid, title, company, location, created):
    return Posting(id=pid, title=title, company=company, location=location, created_date=created, url=f"https://x/{pid}")


def test_exact_duplicates_keep_newest():
    older = _posting("1", "Data Analyst", "Acme", "Bangalore", "2026-12-01")
    newer = _posting("2", "Data Analyst", "Acme", "Bangalore", "2026-12-10")
    kept, dropped = dedupe_postings([older, newer])
    assert [p.id for p in kept] == ["2"]
    assert dropped == 1


def test_distinct_postings_kept():
    a = _posting("1", "Data Analyst", "Acme", "Bangalore", "2026-12-01")
    b = _posting("2", "Business Analyst", "Beta", "Pune", "2026-12-02")
    kept, dropped = dedupe_postings([a, b])
    assert len(kept) == 2
    assert dropped == 0

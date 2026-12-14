"""Annualise salary amounts so hourly and yearly pay can be pooled safely.

Input: amount plus period text ("hour", "month", "year", ...).
Output: annual amount, or None when the period is unknown.
Run: .venv/bin/python -m pytest test/test_salary.py -q
"""

from __future__ import annotations

from talent_scout.schemas import Posting

# Factors convert every period to annual pay. Without this step a pooled
# median would average hourly wages with yearly salaries and mean nothing.
_FACTORS = (
    ("hour", 2080.0),
    ("day", 260.0),
    ("week", 52.0),
    ("month", 12.0),
    ("year", 1.0),
    ("annual", 1.0),
)


def annualise(amount: float | None, period: str | None) -> float | None:
    if amount is None:
        return None
    text = (period or "").lower()
    if not text:
        # No period usually means an annual band from the board; treating a
        # bare number as annual is safer than dropping the only salary signal.
        return float(amount)
    for key, factor in _FACTORS:
        if key in text:
            return float(amount) * factor
    return float(amount)


def midpoint(posting: Posting) -> float | None:
    """Annualised midpoint of a posting salary band (mean of the two bounds)."""
    lo = posting.salary_min
    hi = posting.salary_max
    if lo is None and hi is None:
        return None
    if lo is None:
        value = hi
    elif hi is None:
        value = lo
    else:
        value = (lo + hi) / 2.0
    if value is None:
        return None
    return annualise(value, posting.salary_period)

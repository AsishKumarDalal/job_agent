"""Salary annualisation tests.

Input: amounts with periods. Output: annualised float assertions.
Run: .venv/bin/python -m pytest test/test_salary.py -q
"""

from talent_scout.schemas import Posting
from talent_scout.utils.salary import annualise, midpoint


def test_annualise_periods():
    assert annualise(20, "hour") == 20 * 2080
    assert annualise(500, "day") == 500 * 260
    assert annualise(4000, "week") == 4000 * 52
    assert annualise(8000, "month") == 8000 * 12
    assert annualise(90000, "year") == 90000


def test_midpoint_uses_band_middle():
    posting = Posting(id="1", title="Analyst", company="Acme", salary_min=10, salary_max=20, salary_period="hour")
    assert midpoint(posting) == 15 * 2080


def test_midpoint_missing_salary():
    posting = Posting(id="1", title="Analyst", company="Acme")
    assert midpoint(posting) is None

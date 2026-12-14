"""Confidence and outlook threshold tests.

Input: counts and analysis objects. Output: label assertions.
Run: .venv/bin/python -m pytest test/test_confidence.py -q
"""

from talent_scout.schemas import MarketAnalysis
from talent_scout.utils.confidence import confidence_for, outlook_for


def test_confidence_thresholds():
    assert confidence_for(40, 0.5) == "High"
    assert confidence_for(10, 0.5) == "Medium"
    assert confidence_for(3, 0.9) == "Low"
    assert confidence_for(40, 0.9, used_fallback=True) == "Low"


def test_outlook_rules():
    hard = MarketAnalysis(total_postings=80, employers_count=30)
    easy = MarketAnalysis(total_postings=5, employers_count=2)
    assert outlook_for(hard)[0] == "Hard to fill"
    assert outlook_for(easy)[0] == "Favourable"

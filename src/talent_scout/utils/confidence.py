"""Confidence tags and hiring-outlook heuristic.

Input: evidence counts and MarketAnalysis. Output: confidence label and outlook.
Run: .venv/bin/python -m pytest test/test_confidence.py -q
"""

from __future__ import annotations

from talent_scout.schemas import Confidence, HiringOutlook, MarketAnalysis


def confidence_for(
    evidence_count: int, disclosure_share: float = 1.0, used_fallback: bool = False
) -> Confidence:
    # Fallback prose is capped at Low: the numbers may be right, but a human
    # should not present template text as strong evidence.
    if used_fallback or evidence_count < 8:
        return "Low"
    if evidence_count >= 30 and disclosure_share >= 0.30:
        return "High"
    return "Medium"


def outlook_for(analysis: MarketAnalysis) -> tuple[HiringOutlook, str]:
    total = analysis.total_postings
    employers = analysis.employers_count
    median = analysis.salary.median
    pay_text = f"median pay {median:,.0f}" if median else "pay largely undisclosed"
    if total >= 50 and employers >= 20:
        return (
            "Hard to fill",
            f"{total} postings from {employers} employers with {pay_text} signal scarce talent and heavy competition.",
        )
    if total >= 20 and employers >= 8:
        return (
            "Competitive",
            f"{total} postings from {employers} employers with {pay_text} means several employers chase the same profile.",
        )
    return (
        "Favourable",
        f"{total} postings from {employers} employers with {pay_text} suggests a thinner, easier-to-fill market.",
    )

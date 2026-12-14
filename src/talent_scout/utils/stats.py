"""Deterministic market statistics from cleaned postings and batch results.

Input: clean_postings plus BatchResult list. Output: MarketAnalysis.
Run: .venv/bin/python -m pytest test/test_stats.py -q
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date, datetime

from talent_scout.schemas import (
    BatchResult,
    EmployerCount,
    MarketAnalysis,
    Posting,
    SalaryStats,
    SkillCount,
)
from talent_scout.utils.salary import midpoint


def _percentile(sorted_values: list[float], pct: float) -> float | None:
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return sorted_values[0]
    # Linear interpolation between closest ranks; statistics.quantiles uses
    # exclusive endpoints which surprises on tiny salary samples.
    rank = pct / 100.0 * (len(sorted_values) - 1)
    low = int(rank)
    high = min(low + 1, len(sorted_values) - 1)
    frac = rank - low
    return sorted_values[low] * (1 - frac) + sorted_values[high] * frac


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(text[:19], fmt).date()
        except ValueError:
            continue
    m = re.search(r"(\d{4}-\d{2}-\d{2})", text)
    if m:
        try:
            return datetime.strptime(m.group(1), "%Y-%m-%d").date()
        except ValueError:
            return None
    return None


def compute_analysis(
    clean_postings: list[Posting], batch_results: list[BatchResult]
) -> MarketAnalysis:
    skill_counts: Counter[str] = Counter()
    for result in batch_results or []:
        for skill in result.skills or []:
            skill_counts[skill.name] += skill.count

    pooled_salaries: list[float] = []
    for result in batch_results or []:
        pooled_salaries.extend(result.salaries or [])
    pooled_salaries = sorted(float(v) for v in pooled_salaries if v is not None)

    disclosed = [p for p in clean_postings if midpoint(p) is not None]
    predicted = [p for p in clean_postings if midpoint(p) is not None and p.salary_predicted]
    currency = next((p.salary_currency for p in clean_postings if p.salary_currency), None)

    salary = SalaryStats(
        count_disclosed=len(disclosed),
        count_predicted=len(predicted),
        median=_percentile(pooled_salaries, 50) if len(pooled_salaries) >= 5 else None,
        p25=_percentile(pooled_salaries, 25) if len(pooled_salaries) >= 5 else None,
        p75=_percentile(pooled_salaries, 75) if len(pooled_salaries) >= 5 else None,
        minimum=min(pooled_salaries) if pooled_salaries else None,
        maximum=max(pooled_salaries) if pooled_salaries else None,
        currency=currency,
        disclosure_share=(len(disclosed) / len(clean_postings)) if clean_postings else 0.0,
    )

    employer_counter: Counter[str] = Counter(p.company for p in clean_postings if p.company)
    dates = [d for d in (_parse_date(p.created_date) for p in clean_postings) if d]
    reference = max(dates) if dates else None

    def within(days: int) -> int:
        if reference is None:
            return 0
        return sum(1 for d in dates if 0 <= (reference - d).days <= days)

    distinct_role_company = {(p.title.strip().lower(), p.company.strip().lower()) for p in clean_postings}
    repost_rate = 0.0
    if clean_postings:
        repost_rate = 1.0 - (len(distinct_role_company) / len(clean_postings))

    return MarketAnalysis(
        total_postings=len(clean_postings),
        employers_count=len(employer_counter),
        salary=salary,
        top_skills=[SkillCount(name=n, count=c) for n, c in skill_counts.most_common(15)],
        top_employers=[EmployerCount(name=n, count=c) for n, c in employer_counter.most_common(10)],
        last_7d=within(7),
        last_30d=within(30),
        last_90d=within(90),
        repost_rate=round(repost_rate, 4),
    )

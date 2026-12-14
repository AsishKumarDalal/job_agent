"""Statistics merge tests.

Input: postings plus batch results. Output: MarketAnalysis assertions.
Run: .venv/bin/python -m pytest test/test_stats.py -q
"""

from talent_scout.schemas import BatchResult, Posting, SkillCount
from talent_scout.utils.stats import compute_analysis


def _postings(n=10):
    return [
        Posting(
            id=str(i),
            title=f"Data Analyst {i}",
            company=f"Co{i % 3}",
            location="Bangalore",
            salary_min=100000 + i * 10000,
            salary_max=120000 + i * 10000,
            salary_currency="INR",
            salary_period="year",
            created_date="2026-12-10",
            url=f"https://x/{i}",
        )
        for i in range(n)
    ]


def test_pooled_median_not_average_of_medians():
    batches = [
        BatchResult(batch_id=1, salaries=[100.0, 200.0, 300.0, 400.0], skills=[SkillCount(name="Python", count=2)]),
        BatchResult(batch_id=2, salaries=[100000.0], skills=[SkillCount(name="SQL", count=1)]),
    ]
    analysis = compute_analysis(_postings(10), batches)
    assert analysis.salary.median == 300.0
    assert analysis.salary.count_disclosed == 10
    assert analysis.salary.disclosure_share == 1.0
    assert analysis.top_skills[0].name == "Python"


def test_salary_stats_need_five_values():
    analysis = compute_analysis(_postings(3), [BatchResult(batch_id=1, salaries=[1.0, 2.0])])
    assert analysis.salary.median is None

"""JobSpy tool mapping tests with a fake scrape_jobs.

Input: synthetic DataFrame rows. Output: Posting mapping assertions.
Run: .venv/bin/python -m pytest test/test_jobspy_tool.py -q
"""

import math

import pandas as pd

from talent_scout.tools import jobspy as jobspy_tool


def _fake_df():
    df = pd.DataFrame(
        [
            {
                "id": "a1", "title": "Data Analyst", "company": "Acme", "location": "Bangalore",
                "description": "SQL work", "min_amount": 1000000.0, "max_amount": 1500000.0,
                "currency": "INR", "interval": "year", "salary_source": "direct_data",
                "date_posted": "2026-12-10", "job_url_direct": "https://x/1", "job_url": "https://x/1",
                "site": "naukri", "job_type": "fulltime", "is_remote": False,
            },
            {
                "id": "a2", "title": "Analyst", "company": "Beta", "location": "Pune",
                "description": "", "min_amount": math.nan, "max_amount": math.nan,
                "currency": math.nan, "interval": math.nan, "salary_source": math.nan,
                "date_posted": math.nan, "job_url_direct": math.nan, "job_url": "https://x/2",
                "site": "indeed", "job_type": math.nan, "is_remote": math.nan,
            },
        ]
    )
    df.attrs["errors"] = {"linkedin": "response status code 429"}
    return df


def test_row_mapping_and_nan_handling(monkeypatch):
    monkeypatch.setattr(jobspy_tool, "scrape_jobs", lambda **kwargs: _fake_df())
    postings, errors = jobspy_tool.run_jobspy_search(
        search_term="data analyst", location="Bangalore", country_code="in", results_wanted=5
    )
    assert errors == ["linkedin: response status code 429"]
    assert len(postings) == 2
    assert postings[0].salary_min == 1000000.0
    assert postings[0].salary_predicted is False
    assert postings[0].source == "naukri"
    assert postings[1].salary_min is None
    assert postings[1].url == "https://x/2"
    assert postings[1].is_remote is False


def test_country_site_mapping():
    assert jobspy_tool.sites_for_country("in") == (["naukri", "indeed"], "india")
    assert jobspy_tool.sites_for_country("us") == (["indeed", "glassdoor", "linkedin"], "USA")

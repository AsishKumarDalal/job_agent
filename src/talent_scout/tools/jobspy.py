"""Wrap JobSpy scrape_jobs as the single typed job-search tool.

Input: search term, location, country code, age limit, result count.
Output: Posting list plus per-site error strings for run notes.
Run: .venv/bin/python -m pytest test/test_jobspy_tool.py -q
"""

from __future__ import annotations

import hashlib
import math
from datetime import date, datetime
from typing import Any

from jobspy import scrape_jobs
from langchain_core.tools import tool

from talent_scout.config import Settings, load_settings
from talent_scout.schemas import Posting

# Site sets are deterministic per market. Google/ZipRecruiter/Seek stay off by
# default: smoke tests showed no-data/307/empty results for them here.
SITES_BY_COUNTRY: dict[str, tuple[list[str], str]] = {
    "in": (["naukri", "indeed"], "india"),
    "us": (["indeed", "glassdoor", "linkedin"], "USA"),
    "gb": (["indeed"], "uk"),
    "de": (["indeed"], "germany"),
    "au": (["indeed"], "australia"),
    "fr": (["indeed"], "france"),
    "ca": (["indeed"], "canada"),
}


def _clean(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, str) and value.strip().lower() in {"nan", "none", ""}:
        return None
    return value


def _as_float(value: Any) -> float | None:
    value = _clean(value)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_bool(value: Any) -> bool:
    value = _clean(value)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes"}
    return bool(value)


def _as_date_text(value: Any) -> str | None:
    value = _clean(value)
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _row_to_posting(row: dict[str, Any]) -> Posting | None:
    title = _clean(row.get("title"))
    company = _clean(row.get("company"))
    url = _clean(row.get("job_url_direct")) or _clean(row.get("job_url")) or ""
    if not title or not company or not url:
        # Rows without all three cannot be cited as evidence in the brief.
        return None

    raw_id = _clean(row.get("id"))
    posting_id = str(raw_id) if raw_id else hashlib.sha256(f"{url}|{title}|{company}".encode()).hexdigest()[:16]

    salary_min = _as_float(row.get("min_amount"))
    salary_max = _as_float(row.get("max_amount"))
    salary_source = str(_clean(row.get("salary_source")) or "").lower()
    has_salary = salary_min is not None or salary_max is not None

    return Posting(
        id=posting_id,
        title=str(title),
        company=str(company),
        location=str(_clean(row.get("location")) or ""),
        description=str(_clean(row.get("description")) or ""),
        salary_min=salary_min,
        salary_max=salary_max,
        salary_currency=str(_clean(row.get("currency"))) if _clean(row.get("currency")) else None,
        salary_period=str(_clean(row.get("interval"))) if _clean(row.get("interval")) else None,
        salary_predicted=bool(has_salary and salary_source not in {"", "direct_data", "direct"}),
        created_date=_as_date_text(row.get("date_posted")),
        url=str(url),
        source=str(_clean(row.get("site")) or "jobspy"),
        job_type=str(_clean(row.get("job_type"))) if _clean(row.get("job_type")) else None,
        is_remote=_as_bool(row.get("is_remote")),
    )


def sites_for_country(country_code: str) -> tuple[list[str], str]:
    code = (country_code or "").strip().lower()
    if code in SITES_BY_COUNTRY:
        return SITES_BY_COUNTRY[code]
    return ["indeed"], (code or "india")


def run_jobspy_search(
    *,
    search_term: str,
    location: str,
    country_code: str,
    max_days_old: int = 30,
    results_wanted: int = 20,
    is_remote: bool = False,
    settings: Settings | None = None,
) -> tuple[list[Posting], list[str]]:
    s = settings or load_settings()
    sites, country_indeed = sites_for_country(country_code)
    capped = max(1, min(int(results_wanted or 20), 25))
    kwargs: dict[str, Any] = {
        "site_name": sites,
        "search_term": search_term,
        "location": location or None,
        "results_wanted": capped,
        "hours_old": max(24, int(max_days_old or 30) * 24),
        "country_indeed": country_indeed,
        "is_remote": bool(is_remote),
    }
    if s.jobspy_proxy:
        kwargs["proxies"] = [s.jobspy_proxy]

    df = scrape_jobs(**kwargs)
    errors = [f"{site}: {msg}" for site, msg in (df.attrs.get("errors") or {}).items()]

    postings: list[Posting] = []
    if df is None or len(df) == 0:
        return postings, errors
    for row in df.to_dict("records"):
        posting = _row_to_posting(row)
        if posting is not None:
            postings.append(posting)
    return postings, errors


@tool
def search_jobs(
    search_term: str,
    location: str,
    country_code: str,
    max_days_old: int = 30,
    results_wanted: int = 20,
    is_remote: bool = False,
) -> list[dict]:
    """Search live job postings via JobSpy. Returns normalised posting dicts."""
    postings, _errors = run_jobspy_search(
        search_term=search_term,
        location=location,
        country_code=country_code,
        max_days_old=max_days_old,
        results_wanted=results_wanted,
        is_remote=is_remote,
    )
    return [p.model_dump() for p in postings]

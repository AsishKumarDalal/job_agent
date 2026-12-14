"""Structured-call retry/fallback tests with fake models.

Input: scripted fake chat models. Output: retry-log and error assertions.
Run: .venv/bin/python -m pytest test/test_llm_structured.py -q
"""

import pytest

from talent_scout.config import Settings
from talent_scout.llm import StructuredOutputError, structured_call
from talent_scout.schemas import SearchPlan

VALID = {"title_variants": ["data analyst"], "location": "Bangalore, India", "country_code": "in"}
INVALID = {"title_variants": []}


class _Runnable:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)

    def invoke(self, messages):
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class FakeModel:
    def __init__(self, outcomes):
        self.runnable = _Runnable(outcomes)

    def with_structured_output(self, schema):
        return self.runnable


def _settings():
    return Settings(llm_max_retries=2)


def test_repair_retry_succeeds():
    fake = FakeModel([INVALID, VALID])
    result, log = structured_call(SearchPlan, [("user", "plan")], settings=_settings(), primary_model=fake)
    assert result.location == "Bangalore, India"
    assert any("repair" in line or "attempt 2" in line for line in log)


def test_fallback_model_used_after_primary_retries():
    primary = FakeModel([INVALID, INVALID, INVALID])
    fallback = FakeModel([VALID])
    result, log = structured_call(
        SearchPlan, [("user", "plan")], settings=_settings(), primary_model=primary, fallback_model=fallback
    )
    assert result.country_code == "in"
    assert any("fallback" in line for line in log)


def test_all_failures_raise_with_log():
    primary = FakeModel([RuntimeError("boom")] * 3)
    fallback = FakeModel([RuntimeError("still boom")])
    with pytest.raises(StructuredOutputError) as excinfo:
        structured_call(SearchPlan, [("user", "plan")], settings=_settings(), primary_model=primary, fallback_model=fallback)
    assert excinfo.value.log

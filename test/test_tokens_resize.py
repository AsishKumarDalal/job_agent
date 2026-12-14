"""Token estimation and resize-context tests.

Input: long posting text and oversized batches. Output: trimmed/split assertions.
Run: .venv/bin/python -m pytest test/test_tokens_resize.py -q
"""

from talent_scout.nodes.resize_context import resize_for_analysis
from talent_scout.schemas import Posting
from talent_scout.state import initial_state
from talent_scout.utils.tokens import build_batches, estimate_tokens, trim_description


def test_estimate_and_trim():
    assert estimate_tokens("") == 0
    assert estimate_tokens("abcd" * 25) == 25
    assert trim_description("<p>Hello   <b>world</b></p> " + "x" * 1000) == ("Hello world " + "x" * 1000)[:600]


def test_build_batches():
    postings = [Posting(id=str(i), title="T", company="C", url=f"https://x/{i}") for i in range(5)]
    batches = build_batches(postings, 2)
    assert [len(b.postings) for b in batches] == [2, 2, 1]


def test_resize_analysis_splits_and_preserves_raw(monkeypatch):
    monkeypatch.setenv("MAX_PROMPT_TOKENS", "50")
    postings = [
        Posting(id=str(i), title="Data Analyst", company="Acme", description="word " * 200, url=f"https://x/{i}")
        for i in range(10)
    ]
    state = initial_state("Data Analyst, Bangalore")
    state["clean_postings"] = postings
    out = resize_for_analysis(dict(state))
    assert out["context_report"].method == "trim+split"
    assert len(out["batches"]) > 1
    # Raw evidence in the input state object is untouched (copies were trimmed).
    assert postings[0].description == "word " * 200

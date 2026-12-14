"""Rough token estimation, description trimming, and batch splitting.

Input: posting text and batch size. Output: token estimate and Batch list.
Run: .venv/bin/python -m pytest test/test_tokens_resize.py -q
"""

from __future__ import annotations

import math
import re

from talent_scout.schemas import Batch, Posting

# HTML stripping must run before length caps: a 600-char cap on raw HTML would
# keep tags and throw away the actual job text.
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return math.ceil(len(text) / 4)


def trim_description(text: str, max_chars: int = 600) -> str:
    plain = _TAG_RE.sub(" ", text or "")
    plain = _WS_RE.sub(" ", plain).strip()
    return plain[:max_chars]


def build_batches(postings: list[Posting], batch_size: int) -> list[Batch]:
    size = max(1, int(batch_size or 40))
    batches: list[Batch] = []
    for start in range(0, len(postings), size):
        chunk = postings[start : start + size]
        batches.append(Batch(batch_id=len(batches) + 1, postings=chunk))
    return batches


def batch_prompt_tokens(batch: Batch) -> int:
    text = "\n".join(
        f"{p.id} {p.title} {p.company} {p.location} {trim_description(p.description)}"
        for p in batch.postings
    )
    return estimate_tokens(text)

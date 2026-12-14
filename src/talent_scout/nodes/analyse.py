"""Analyse one batch: extract skills per posting, return a small BatchResult.

Input: Send payload {"batch": Batch, "request": ...}. Output: {"batch_results": [result]}.
Run: .venv/bin/python -m pytest test/test_send_merge.py -q
"""

from __future__ import annotations

from collections import Counter

from talent_scout.llm import structured_call
from talent_scout.nodes import load_prompt
from talent_scout.schemas import Batch, BatchAnalysisOut, BatchResult, PostingSkillOut, SkillCount
from talent_scout.utils.salary import midpoint
from talent_scout.utils.skills import canonical_skill_set
from talent_scout.utils.tokens import trim_description

# Fallback lexicon only: when the LLM is unavailable, keyword hits keep batch
# counts traceable to posting text instead of failing the whole run.
_FALLBACK_SKILLS = [
    "python", "sql", "postgresql", "postgres", "javascript", "typescript", "react",
    "node.js", "aws", "azure", "gcp", "kubernetes", "docker", "machine learning",
    "excel", "tableau", "power bi", "java", "spring", ".net", "c#",
]


def _fallback_batch_result(batch: Batch, note: str) -> BatchResult:
    counts: Counter[str] = Counter()
    for posting in batch.postings:
        text = f"{posting.title} {posting.description}".lower()
        found = {skill for skill in _FALLBACK_SKILLS if skill in text}
        for skill in canonical_skill_set(sorted(found)):
            counts[skill] += 1
    return BatchResult(
        batch_id=batch.batch_id,
        posting_ids=[p.id for p in batch.postings],
        skills=[SkillCount(name=n, count=c) for n, c in counts.most_common()],
        salaries=[v for p in batch.postings if (v := midpoint(p)) is not None],
        employers=sorted({p.company for p in batch.postings if p.company}),
        evidence=[p.id for p in batch.postings],
        notes=note,
    )


def analyse_batch_node(state: dict) -> dict:
    batch: Batch = state.get("batch")
    if batch is None:
        return {"batch_results": []}
    if isinstance(batch, dict):
        batch = Batch.model_validate(batch)

    listing = "\n".join(
        f"{p.id} | {p.title} | {p.company} | {trim_description(p.description, 400)}"
        for p in batch.postings
    )
    try:
        out, _log = structured_call(
            BatchAnalysisOut,
            [
                ("system", load_prompt("analyse")),
                ("user", f"Batch {batch.batch_id} postings:\n{listing}"),
            ],
            node="analyse_batch",
        )
    except Exception as exc:
        return {"batch_results": [_fallback_batch_result(batch, f"deterministic fallback: {exc}")]}

    by_id = {p.id: p for p in batch.postings}
    counts: Counter[str] = Counter()
    seen_ids: set[str] = set()
    for item in out.postings or []:
        skill_out: PostingSkillOut = item
        if skill_out.posting_id not in by_id:
            continue
        seen_ids.add(skill_out.posting_id)
        # Set per posting: "Python" five times in one ad still counts once.
        for skill in canonical_skill_set(skill_out.skills or []):
            counts[skill] += 1

    employers = sorted({p.company for p in batch.postings if p.company} | set(out.employers or []))
    return {
        "batch_results": [
            BatchResult(
                batch_id=batch.batch_id,
                posting_ids=[p.id for p in batch.postings],
                skills=[SkillCount(name=n, count=c) for n, c in counts.most_common()],
                salaries=[v for p in batch.postings if (v := midpoint(p)) is not None],
                employers=employers,
                evidence=[p.id for p in batch.postings],
                notes=out.notes or "",
            )
        ]
    }

"""Skill canonicalisation tests.

Input: raw skill spellings. Output: canonical-name assertions.
Run: .venv/bin/python -m pytest test/test_skills.py -q
"""

from talent_scout.utils.skills import canonical_skill, canonical_skill_set


def test_aliases_merge():
    assert canonical_skill("Postgres") == "PostgreSQL"
    assert canonical_skill("postgresql") == "PostgreSQL"
    assert canonical_skill("JS") == "JavaScript"
    assert canonical_skill("ML") == "Machine Learning"


def test_set_dedupes_variants():
    assert canonical_skill_set(["Postgres", "PostgreSQL", "Python", "python"]) == {"PostgreSQL", "Python"}

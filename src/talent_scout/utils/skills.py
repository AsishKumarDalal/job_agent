"""Canonicalise skill names so spelling variants count as one skill.

Input: raw skill strings from batch analysis. Output: canonical skill names.
Run: .venv/bin/python -m pytest test/test_skills.py -q
"""

from __future__ import annotations

import re

_ALIASES = {
    "sql": "SQL",
    "gcp": "GCP",
    "aws": "AWS",
    "api": "API",
    "power bi": "Power BI",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "js": "JavaScript",
    "javascript": "JavaScript",
    "java script": "JavaScript",
    "ml": "Machine Learning",
    "machine-learning": "Machine Learning",
    "machine learning": "Machine Learning",
    "k8s": "Kubernetes",
    "golang": "Go",
    "reactjs": "React",
    "react.js": "React",
    "nodejs": "Node.js",
    "node js": "Node.js",
    "node.js": "Node.js",
}


def canonical_skill(name: str) -> str:
    # Regextrim keeps punctuation variants ("C++" stays intact via the lookahead
    # guard on +/#) while stripping surrounding noise from LLM lists.
    cleaned = re.sub(r"^\s+|\s+$", "", name or "")
    cleaned = re.sub(r"(?<![+#])\.$", "", cleaned)
    key = re.sub(r"\s+", " ", cleaned.lower())
    if key in _ALIASES:
        return _ALIASES[key]
    if not cleaned:
        return cleaned
    # Title-case ordinary words, but preserve known acronyms and mixed-case names.
    if cleaned.isupper() and len(cleaned) <= 4:
        return cleaned
    return " ".join(word if word.isupper() or any(ch.isupper() for ch in word[1:]) else word.capitalize() for word in cleaned.split())


def canonical_skill_set(names: list[str]) -> set[str]:
    return {canonical_skill(n) for n in (names or []) if n and n.strip()}

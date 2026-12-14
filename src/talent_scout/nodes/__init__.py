"""Graph node helpers: prompt loading and error merging.

Input: prompt file names and state errors. Output: prompt text, merged errors.
Run: .venv/bin/python -m pytest test/test_nodes.py -q
"""

from __future__ import annotations

from pathlib import Path

_PROMPTS = Path(__file__).resolve().parent.parent / "prompts"


def load_prompt(name: str) -> str:
    path = _PROMPTS / f"{name}.md"
    try:
        return path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return ""


def merge_errors(state: dict, new_errors: list[str]) -> list[str]:
    merged = list(state.get("errors") or [])
    for error in new_errors or []:
        if error and error not in merged:
            merged.append(error)
    return merged

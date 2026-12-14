"""Render a MarketBrief object as Markdown.

Input: MarketBrief Pydantic object. Output: Markdown string.
Run: .venv/bin/python -m pytest test/test_brief.py -q
"""

from __future__ import annotations

from talent_scout.schemas import MarketBrief


def render_markdown(brief: MarketBrief) -> str:
    lines: list[str] = []
    lines.append(f"# Talent Market Brief — {brief.role} in {brief.location}")
    lines.append("")
    lines.append(f"_Generated {brief.generated_at}_")
    lines.append("")
    lines.append("## Summary")
    lines.append(brief.summary.strip())
    lines.append("")
    lines.append("## Insights")
    for insight in brief.insights:
        lines.append(
            f"- **[{insight.confidence}] {insight.category}:** {insight.finding} "
            f"(evidence: {insight.evidence_count} postings)"
        )
    if not brief.insights:
        lines.append("- No insights were produced.")
    lines.append("")
    lines.append("## Recommendations")
    rec = brief.recommendations
    lines.append(f"- Suggested title: {rec.suggested_title}")
    lines.append(f"- Salary band: {rec.salary_band}")
    lines.append(f"- Top skills: {', '.join(rec.top_skills) if rec.top_skills else '—'}")
    if rec.seniority:
        lines.append(f"- Seniority: {rec.seniority}")
    lines.append("")
    lines.append("## Hiring outlook")
    lines.append(f"**{brief.hiring_outlook}** — {brief.outlook_reason}")
    lines.append("")
    lines.append("## Run notes")
    notes = brief.run_notes
    lines.append(f"- Postings fetched: {notes.fetched}; analysed: {notes.analysed}; retries: {notes.retries}")
    for qa in notes.questions:
        lines.append(f"- Q: {qa.question} · A: {qa.answer}")
    for item in notes.assumptions:
        lines.append(f"- Assumption: {item}")
    for item in notes.errors:
        lines.append(f"- Note: {item}")
    lines.append("")
    return "\n".join(lines)

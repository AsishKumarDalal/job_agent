"""Pydantic models for request, plan, postings, analysis, and brief.

Input: LLM outputs and JobSpy rows. Output: validated typed objects.
Run: .venv/bin/python -m pytest test/test_schemas.py -q
"""

from typing import Literal

from pydantic import BaseModel, Field

Confidence = Literal["High", "Medium", "Low"]
HiringOutlook = Literal["Favourable", "Competitive", "Hard to fill"]


class HiringRequest(BaseModel):
    raw_text: str
    role: str | None = None
    location: str | None = None
    seniority: str | None = None
    work_mode: str | None = None
    currency: str | None = None
    country_code: str | None = None
    extra_details: list[str] = Field(default_factory=list)


class ClarifyingQuestion(BaseModel):
    id: str
    question: str
    why: str = ""


class SearchPlan(BaseModel):
    title_variants: list[str] = Field(min_length=1)
    location: str
    country_code: str
    max_days_old: int = Field(default=30, ge=1, le=365)
    target_postings: int = Field(default=60, ge=1)
    sort_by: str = "date"
    approved_by_user: bool = False


class PlanApproval(BaseModel):
    original: SearchPlan
    final: SearchPlan
    edited: bool = False
    notes: str = ""


class Posting(BaseModel):
    id: str
    title: str
    company: str
    location: str = ""
    description: str = ""
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    salary_period: str | None = None
    salary_predicted: bool = False
    created_date: str | None = None
    url: str = ""
    source: str = ""
    job_type: str | None = None
    is_remote: bool = False


class Batch(BaseModel):
    batch_id: int
    postings: list[Posting] = Field(default_factory=list)


class SkillCount(BaseModel):
    name: str
    count: int


class EmployerCount(BaseModel):
    name: str
    count: int


class BatchResult(BaseModel):
    batch_id: int
    posting_ids: list[str] = Field(default_factory=list)
    skills: list[SkillCount] = Field(default_factory=list)
    salaries: list[float] = Field(default_factory=list)
    employers: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    notes: str = ""


class SalaryStats(BaseModel):
    count_disclosed: int = 0
    count_predicted: int = 0
    median: float | None = None
    p25: float | None = None
    p75: float | None = None
    minimum: float | None = None
    maximum: float | None = None
    currency: str | None = None
    disclosure_share: float = 0.0


class MarketAnalysis(BaseModel):
    total_postings: int = 0
    employers_count: int = 0
    salary: SalaryStats = Field(default_factory=SalaryStats)
    top_skills: list[SkillCount] = Field(default_factory=list)
    top_employers: list[EmployerCount] = Field(default_factory=list)
    last_7d: int = 0
    last_30d: int = 0
    last_90d: int = 0
    repost_rate: float = 0.0


class Insight(BaseModel):
    category: str
    finding: str
    confidence: Confidence
    evidence_count: int
    evidence_ids: list[str] = Field(default_factory=list)


class Recommendations(BaseModel):
    suggested_title: str
    salary_band: str
    top_skills: list[str] = Field(default_factory=list)
    seniority: str = ""


class QA(BaseModel):
    question: str
    answer: str


class RunNotes(BaseModel):
    questions: list[QA] = Field(default_factory=list)
    fetched: int = 0
    analysed: int = 0
    retries: int = 0
    assumptions: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class MarketBrief(BaseModel):
    role: str
    location: str
    generated_at: str
    summary: str
    insights: list[Insight] = Field(default_factory=list)
    recommendations: Recommendations
    hiring_outlook: HiringOutlook
    outlook_reason: str
    run_notes: RunNotes = Field(default_factory=RunNotes)


class ContextReport(BaseModel):
    tokens_before: int = 0
    tokens_after: int = 0
    method: str = "none"
    summarized: bool = False
    kept: list[str] = Field(default_factory=list)
    dropped: list[str] = Field(default_factory=list)


class IntakeResult(BaseModel):
    role: str | None = None
    location: str | None = None
    seniority: str | None = None
    work_mode: str | None = None
    currency: str | None = None
    country_code: str | None = None
    needs_clarification: bool = False
    questions: list[ClarifyingQuestion] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)


class PostingSkillOut(BaseModel):
    posting_id: str
    skills: list[str] = Field(default_factory=list)


class BatchAnalysisOut(BaseModel):
    postings: list[PostingSkillOut] = Field(default_factory=list)
    employers: list[str] = Field(default_factory=list)
    notes: str = ""


class ContextSummary(BaseModel):
    text: str
    kept: list[str] = Field(default_factory=list)

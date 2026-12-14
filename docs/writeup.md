# Talent Market Scout Agent — Write-up

A LangGraph agent that turns a hiring request (“Data Analyst, Bangalore”)
into an evidence-backed market brief (JSON + Markdown): demand, pay,
skills, confidence-tagged insights, recommendations, hiring outlook, and
run notes. Every number is recomputed in code from real postings — the LLM
never averages its own prose.

## Architecture

The graph (`src/talent_scout/graph.py`) is one explicit `StateGraph` over a
typed `AgentState` (`state.py`): the `HiringRequest`, questions/answers,
`SearchPlan` + approval, raw/clean postings, retry state, batches,
`MarketAnalysis`, `MarketBrief`, errors, status. Decisions live in
**conditional edges**, not prompts: *clarify-or-skip* after intake, and
*enough-postings-or-broaden* after cleaning (retry capped at 2, then
continue with what we have and say so). Postings are analysed in parallel
batches via `Send`; `batch_results`
uses an `operator.add` reducer so parallel batches append rather than
overwrite. `merge` recomputes statistics deterministically: median/p25/p75
pay (suppressed below 5 disclosed salaries), disclosure share, top
employers, recency, skills counted **once per posting** with variants
merged (“Postgres” = “PostgreSQL”). Salaries are annualised first (hourly
× 2080, monthly × 12, …); predicted salaries reported separately.

Fetching uses JobSpy behind one typed `@tool` (`search_jobs`), bound to the
model in the fetch node — but guarded: ≤6 variants, ≤25 results each, the
approved plan’s location/country override model guesses, and a deterministic
fetch runs if the model path fails. JobSpy replaced Adzuna (free tier ≈25
requests, then a credit card; no key needed). All LLM output is structured
into Pydantic schemas. Confidence/outlook are computed in code, not prompted:
High needs ≥30 postings and ≥30% salary disclosure, Low below 8 (or any
fallback prose), Medium otherwise; `write_brief` caps the model’s tag at that
ceiling and rewrites evidence ids/counts from the actual postings.

## Human-in-the-loop

Two pauses, both `interrupt()` resumed with `Command(resume=...)` on the
same `thread_id` (= run id) under a SQLite checkpointer (`MemorySaver` for
tests). Pause 1 (required): a vague request gets 1–3 targeted questions;
answers merge into the typed request and the graph resumes in place. Clear
requests skip it. Still vague after answering → exactly one follow-up, then
proceed on logged assumptions rather than trap the user. Pause 2 (extra):
the search plan must be approved/edited before any fetch is spent; an
invalid edit re-pauses with the error. The web layer saves the run row
*before* invoking the graph and updates it at every pause (both SQLite files
on Render’s persistent disk), so a stopped run remains resumable from “My Runs”.

## Failure modes

- **Data source is the weakest link.** Boards vary: Naukri often omits
  salary, LinkedIn rate-limited (429) under volume, Google/ZipRecruiter/Seek
  were unreliable and are off by default. Site errors go to run notes; thin
  evidence lowers confidence instead of being dressed up.
- **Salary messiness.** Disclosure is often low; a bare salary is assumed
  annual (can skew a band); currency is first-seen, not enforced — mixed
  pooling is possible in principle, though single-location searches are
  normally single-currency.
- **LLM failure degrades honestly.** Calls retry twice with the validation
  error, then one fallback model, then a template capped at Low. Numbers
  stay correct; fallback prose may be generic — flagged, never silent.
- **Operations.** SQLite = single instance (stated in `render.yaml`); login
  is demo-grade (PBKDF2 hashes, no reset/rate-limiting); no long-term
  `Store` memory, so e.g. preferred currency is not recalled across runs.

## What's next

An official jobs API behind the same `@tool` interface to remove scraping
fragility; enforce one currency;
Postgres checkpoints/history for multi-instance scaling plus real auth; a
golden-request evaluation set to regression-test prompts; a richer
skill-alias taxonomy; fetch caching/cost caps; and a `Store` for per-user
preferences. The hardest problem is not the graph — it is getting complete
postings, especially pay, from sources not designed to be read this way.

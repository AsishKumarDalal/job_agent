# AGENT.md

Read this and `notepad.md` first, every session.

## Layout

- `src/` — main application code only.
- `docs/` — documentation only (currently just `writeup.md`). No app code.
- `test/` — all test code.
- `notepad.md`, `.venv/`, `requirements.txt` — project root.

## Venv

- Always use `.venv/bin/python` / `.venv/bin/pip`; never system Python/pip.
- If `.venv` is missing: `python3 -m venv .venv`, then
  `.venv/bin/python -m pip install -r requirements.txt`.
- Quirk (Python 3.14 here): venv may be created without pip — bootstrap with
  `~/.local/bin/pip3 --python .venv/bin/python install pip` (details in `notepad.md`).
- `.venv/` is gitignored; never commit it.

## notepad.md

- Agent's long-term memory for later reference: env quirks, decisions (+why),
  late-found mistakes/fixes, dead ends, anything worth remembering.
- **Append only, never rewrite** earlier entries; add a new dated entry at the
  end. If a note is wrong, append a correction.
- Write each new entry heading in this exact format:
  `## YYYY-MM-DD HH:MM IST — <title>`
  (e.g. `## 2026-12-12 20:00 IST — Job source changed from Adzuna to JobSpy`).
  Always include the current IST date **and** time (`HH:MM`, 24-hour) for new
  entries — never a date alone; get it with
  `TZ=Asia/Kolkata date '+%Y-%m-%d %H:%M'`.
- Don't apply or log obvious, unnecessary, or no-impact things — only
  act/record what could change a future decision or action; skip the rest.
- It is agent memory, not project docs  (those go in `docs/`).

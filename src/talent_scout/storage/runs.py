"""Per-user run history rows and events in app.db.

Input: run ids, statuses, interrupt/plan/brief payloads. Output: history rows.
Run: .venv/bin/python -m pytest test/test_storage_runs.py -q
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _dumps(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if hasattr(value, "model_dump"):
        return json.dumps(value.model_dump(), default=str)
    return json.dumps(value, default=str)


def insert_run(conn: sqlite3.Connection, run_id: str, user_id: int, request_text: str) -> None:
    now = _now()
    conn.execute(
        "INSERT INTO runs (id, user_id, request_text, status, created_at, updated_at) "
        "VALUES (?, ?, ?, 'started', ?, ?)",
        (run_id, user_id, request_text, now, now),
    )
    conn.commit()
    append_event(conn, run_id, "started", {"request": request_text})


def append_event(conn: sqlite3.Connection, run_id: str, event: str, detail: Any = None) -> None:
    conn.execute(
        "INSERT INTO run_events (run_id, event, detail_json, created_at) VALUES (?, ?, ?, ?)",
        (run_id, event, _dumps(detail), _now()),
    )
    conn.commit()


def update_run(
    conn: sqlite3.Connection,
    run_id: str,
    *,
    status: str | None = None,
    last_node: str | None = None,
    pending_interrupt: Any = None,
    plan: Any = None,
    brief: Any = None,
    error: str | None = None,
) -> None:
    fields: list[str] = ["updated_at = ?"]
    values: list[Any] = [_now()]
    if status is not None:
        fields.append("status = ?")
        values.append(status)
    if last_node is not None:
        fields.append("last_node = ?")
        values.append(last_node)
    if pending_interrupt is not None:
        fields.append("pending_interrupt_json = ?")
        values.append(_dumps(pending_interrupt))
    if plan is not None:
        fields.append("plan_json = ?")
        values.append(_dumps(plan))
    if brief is not None:
        fields.append("brief_json = ?")
        values.append(_dumps(brief))
    if error is not None:
        fields.append("error_text = ?")
        values.append(error)
    values.append(run_id)
    conn.execute(f"UPDATE runs SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()


def list_runs(conn: sqlite3.Connection, user_id: int, limit: int = 50) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM runs WHERE user_id = ? ORDER BY updated_at DESC, created_at DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()


def get_run(conn: sqlite3.Connection, run_id: str, user_id: int) -> sqlite3.Row | None:
    # Ownership lives in the WHERE clause: a guessed run_id from another user
    # must look exactly like "not found", never like someone else's history.
    return conn.execute("SELECT * FROM runs WHERE id = ? AND user_id = ?", (run_id, user_id)).fetchone()

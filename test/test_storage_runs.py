"""Run history storage tests.

Input: run rows on a temp DB. Output: history/ownership assertions.
Run: .venv/bin/python -m pytest test/test_storage_runs.py -q
"""

import pytest

from talent_scout.storage.db import connect_app_db, init_schema
from talent_scout.storage.runs import get_run, insert_run, list_runs, update_run
from talent_scout.storage.users import get_or_create_user


@pytest.fixture()
def conn(tmp_path):
    connection = connect_app_db(tmp_path / "app.db")
    init_schema(connection)
    yield connection
    connection.close()


def test_run_saved_at_start_and_updated(conn):
    uid = get_or_create_user(conn, "user1", "x")
    insert_run(conn, "run-1", uid, "Data Analyst, Bangalore")
    row = get_run(conn, "run-1", uid)
    assert row["status"] == "started"

    update_run(conn, "run-1", status="awaiting_user", pending_interrupt={"type": "clarification", "questions": []})
    row = get_run(conn, "run-1", uid)
    assert row["status"] == "awaiting_user"
    assert "clarification" in row["pending_interrupt_json"]


def test_history_scoped_to_owner(conn):
    alice = get_or_create_user(conn, "alice", "x")
    bob = get_or_create_user(conn, "bob", "y")
    insert_run(conn, "run-a", alice, "Data Analyst, Bangalore")
    assert [r["id"] for r in list_runs(conn, alice)] == ["run-a"]
    assert list_runs(conn, bob) == []
    assert get_run(conn, "run-a", bob) is None

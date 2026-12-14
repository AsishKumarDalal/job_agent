"""User storage tests.

Input: usernames and passwords on a temp DB. Output: account assertions.
Run: .venv/bin/python -m pytest test/test_storage_users.py -q
"""

import pytest

from talent_scout.storage.db import connect_app_db, init_schema
from talent_scout.storage.users import get_or_create_user


@pytest.fixture()
def conn(tmp_path):
    connection = connect_app_db(tmp_path / "app.db")
    init_schema(connection)
    yield connection
    connection.close()


def test_auto_create_and_login(conn):
    uid = get_or_create_user(conn, "user1", "x")
    assert get_or_create_user(conn, "user1", "x") == uid
    stored = conn.execute("SELECT password_hash FROM users WHERE id = ?", (uid,)).fetchone()["password_hash"]
    assert stored != "x"
    assert stored.startswith("pbkdf2_sha256$")


def test_wrong_password_rejected(conn):
    get_or_create_user(conn, "user1", "secret")
    with pytest.raises(ValueError):
        get_or_create_user(conn, "USER1", "wrong")


def test_empty_credentials_rejected(conn):
    with pytest.raises(ValueError):
        get_or_create_user(conn, "  ", "x")
    with pytest.raises(ValueError):
        get_or_create_user(conn, "user1", "")

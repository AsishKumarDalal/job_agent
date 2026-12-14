"""Simple demo accounts: auto-create on first login, PBKDF2 password hashing.

Input: username and password. Output: user id, or ValueError on bad credentials.
Run: .venv/bin/python -m pytest test/test_storage_users.py -q
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import sqlite3
from datetime import datetime, timezone

_ITERATIONS = 200_000


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return "pbkdf2_sha256${}${}${}".format(
        _ITERATIONS,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(digest).decode("ascii"),
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iterations, salt_b64, digest_b64 = stored.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def get_or_create_user(conn: sqlite3.Connection, username: str, password: str) -> int:
    """Unknown usernames are created; known usernames must match their password.

    No complexity rules by design for this demo, but the stored value is always
    a salted hash — a leaked DB must not reveal usable passwords.
    """
    name = (username or "").strip()
    if not name:
        raise ValueError("Username is required.")
    if not password:
        raise ValueError("Password is required.")

    row = conn.execute(
        "SELECT id, password_hash FROM users WHERE username = ? COLLATE NOCASE", (name,)
    ).fetchone()
    now = _now()
    if row is None:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, created_at, last_login_at) VALUES (?, ?, ?, ?)",
            (name, hash_password(password), now, now),
        )
        conn.commit()
        return int(cur.lastrowid)

    if not verify_password(password, row["password_hash"]):
        raise ValueError("Wrong username or password.")
    conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now, row["id"]))
    conn.commit()
    return int(row["id"])

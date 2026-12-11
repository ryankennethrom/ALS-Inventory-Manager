"""Database operations for the admin password hash."""

import sqlite3


_SETTINGS_KEY = "AdminPasswordHash"


def get_admin_password_hash(conn: sqlite3.Connection) -> str | None:
    """Return the stored hash, or None if no admin password has been set."""
    row = conn.execute(
        "SELECT Value FROM Settings WHERE Key = ?",
        (_SETTINGS_KEY,),
    ).fetchone()
    return row[0] if row is not None else None


def set_admin_password_hash(
    conn: sqlite3.Connection, password_hash: str
) -> None:
    """Insert or replace the stored admin password hash."""
    conn.execute(
        """
        INSERT INTO Settings (Key, Value)
        VALUES (?, ?)
        ON CONFLICT(Key) DO UPDATE SET Value = excluded.Value
        """,
        (_SETTINGS_KEY, password_hash),
    )
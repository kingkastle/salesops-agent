from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Optional

from salesops.config import DATA_DIR

STATE_DB_PATH = DATA_DIR / "state.db"


def _connect(db_path: Optional[Path] = None) -> sqlite3.Connection:
    path = db_path or STATE_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS session_state (
            user_id TEXT NOT NULL,
            session_id TEXT NOT NULL,
            thread_id TEXT,
            last_account TEXT,
            updated_at TEXT,
            PRIMARY KEY (user_id, session_id)
        )
        """
    )
    return conn


def get_last_account(user_id: str, session_id: str, db_path: Optional[Path] = None) -> Optional[str]:
    with closing(_connect(db_path)) as conn:
        row = conn.execute(
            "SELECT last_account FROM session_state WHERE user_id = ? AND session_id = ?",
            (user_id, session_id),
        ).fetchone()
    return row[0] if row else None


def set_last_account(
    user_id: str,
    session_id: str,
    account_name: str,
    thread_id: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> None:
    from salesops.logging_utils import utc_now_iso

    with closing(_connect(db_path)) as conn:
        conn.execute(
            """
            INSERT INTO session_state (user_id, session_id, thread_id, last_account, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id, session_id) DO UPDATE SET
                thread_id = excluded.thread_id,
                last_account = excluded.last_account,
                updated_at = excluded.updated_at
            """,
            (user_id, session_id, thread_id, account_name, utc_now_iso()),
        )
        conn.commit()

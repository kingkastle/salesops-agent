from __future__ import annotations

import tempfile
from pathlib import Path

from salesops.state import get_last_account, set_last_account


def test_memory_is_isolated_across_users_and_sessions():
    db_path = Path(tempfile.mktemp(suffix=".db"))
    try:
        set_last_account("alice", "s1", "Acme Corp", db_path=db_path)
        set_last_account("bob", "s1", "GlobalRetail Ltd", db_path=db_path)

        assert get_last_account("alice", "s1", db_path=db_path) == "Acme Corp"
        assert get_last_account("bob", "s1", db_path=db_path) == "GlobalRetail Ltd"
        assert get_last_account("alice", "s2", db_path=db_path) is None
        assert get_last_account("carol", "s1", db_path=db_path) is None
    finally:
        if db_path.exists():
            db_path.unlink()


def test_updating_state_does_not_leak_into_other_sessions():
    db_path = Path(tempfile.mktemp(suffix=".db"))
    try:
        set_last_account("alice", "s1", "Acme Corp", db_path=db_path)
        set_last_account("alice", "s1", "TechStart Inc", db_path=db_path)

        assert get_last_account("alice", "s1", db_path=db_path) == "TechStart Inc"
        assert get_last_account("bob", "s1", db_path=db_path) is None
    finally:
        if db_path.exists():
            db_path.unlink()

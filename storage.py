"""
storage.py

SQLite persistence for AgentForge runs.

This module is intentionally independent of:
- agents/
- tools/
- graph.py
- state.py

app.py will be the main caller of this module.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone


DEFAULT_DB_PATH = "runs.db"


@contextmanager
def _connect(db_path: str = DEFAULT_DB_PATH):
    """Open a SQLite connection and close it safely."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: str = DEFAULT_DB_PATH) -> None:
    """Create the runs table if it does not already exist."""

    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS runs (
                run_id          TEXT PRIMARY KEY,
                task            TEXT NOT NULL,
                status          TEXT NOT NULL,
                attempt_count   INTEGER NOT NULL,
                max_attempts    INTEGER NOT NULL,
                created_at      TEXT NOT NULL,
                final_code      TEXT,
                test_result_json TEXT NOT NULL,
                history_json    TEXT NOT NULL
            )
            """
        )


def save_run(
    state: dict,
    run_id: str | None = None,
    db_path: str = DEFAULT_DB_PATH,
) -> str:
    """
    Save an AgentState as a run.

    If run_id already exists, update that run.
    Otherwise create a new run.
    """

    run_id = run_id or str(uuid.uuid4())

    test_result = state.get(
        "test_result",
        {
            "passed": False,
            "total_tests": 0,
            "passed_tests": 0,
            "failures": [],
        },
    )

    history = state.get("history", [])

    with _connect(db_path) as conn:

        existing = conn.execute(
            """
            SELECT run_id
            FROM runs
            WHERE run_id = ?
            """,
            (run_id,),
        ).fetchone()

        if existing:
            conn.execute(
                """
                UPDATE runs
                SET
                    task = ?,
                    status = ?,
                    attempt_count = ?,
                    max_attempts = ?,
                    final_code = ?,
                    test_result_json = ?,
                    history_json = ?
                WHERE run_id = ?
                """,
                (
                    state.get("task", ""),
                    state.get("status", "in_progress"),
                    state.get("attempt_count", 0),
                    state.get("max_attempts", 0),
                    state.get("code", ""),
                    json.dumps(test_result),
                    json.dumps(history),
                    run_id,
                ),
            )

        else:
            conn.execute(
                """
                INSERT INTO runs (
                    run_id,
                    task,
                    status,
                    attempt_count,
                    max_attempts,
                    created_at,
                    final_code,
                    test_result_json,
                    history_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    state.get("task", ""),
                    state.get("status", "in_progress"),
                    state.get("attempt_count", 0),
                    state.get("max_attempts", 0),
                    datetime.now(timezone.utc).isoformat(),
                    state.get("code", ""),
                    json.dumps(test_result),
                    json.dumps(history),
                ),
            )

    return run_id


def load_run(
    run_id: str,
    db_path: str = DEFAULT_DB_PATH,
) -> dict | None:
    """Load one run from SQLite."""

    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT *
            FROM runs
            WHERE run_id = ?
            """,
            (run_id,),
        ).fetchone()

    if row is None:
        return None

    result = dict(row)

    result["test_result"] = json.loads(
        result.pop("test_result_json")
    )

    result["history"] = json.loads(
        result.pop("history_json")
    )

    return result


def list_runs(
    db_path: str = DEFAULT_DB_PATH,
    limit: int = 20,
) -> list[dict]:
    """Return recent runs."""

    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                run_id,
                task,
                status,
                attempt_count,
                max_attempts,
                created_at
            FROM runs
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [dict(row) for row in rows]
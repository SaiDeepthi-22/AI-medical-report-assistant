"""SQLite persistence. Every read/write of report data is scoped by user_id."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    report_date TEXT,
    raw_text TEXT NOT NULL,
    summary TEXT,
    summary_source TEXT,
    warnings TEXT
);
CREATE TABLE IF NOT EXISTS parameters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    key TEXT NOT NULL,
    value REAL NOT NULL,
    unit TEXT,
    ref_low REAL,
    ref_high REAL,
    low_strict INTEGER NOT NULL DEFAULT 0,
    high_strict INTEGER NOT NULL DEFAULT 0,
    range_source TEXT NOT NULL,
    reported_flag TEXT,
    status TEXT NOT NULL,
    raw_line TEXT
);
CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    sources TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reports_user ON reports(user_id);
CREATE INDEX IF NOT EXISTS idx_params_report ON parameters(report_id);
CREATE INDEX IF NOT EXISTS idx_chat_report ON chat_messages(report_id);
"""

PARAM_COLUMNS = ("name", "key", "value", "unit", "ref_low", "ref_high", "low_strict",
                 "high_strict", "range_source", "reported_flag", "status", "raw_line")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def connect():
    path = config.db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)


# ----------------------------------------------------------------- users
def create_user(username: str, password_hash: str) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
            (username, password_hash, _now()),
        )
        return cur.lastrowid


def get_user_by_username(username: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    return dict(row) if row else None


def get_user(user_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def update_password(user_id: int, password_hash: str) -> None:
    with connect() as conn:
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))


def delete_user(user_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))


# --------------------------------------------------------------- reports
def add_report(user_id: int, filename: str, file_type: str, raw_text: str,
               report_date: str | None, summary: str | None, summary_source: str | None,
               warnings: list[str], params: list[dict]) -> int:
    with connect() as conn:
        cur = conn.execute(
            """INSERT INTO reports (user_id, filename, file_type, uploaded_at, report_date,
                                    raw_text, summary, summary_source, warnings)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (user_id, filename, file_type, _now(), report_date, raw_text, summary,
             summary_source, json.dumps(warnings)),
        )
        report_id = cur.lastrowid
        for p in params:
            conn.execute(
                f"""INSERT INTO parameters (report_id, {", ".join(PARAM_COLUMNS)})
                    VALUES (?, {", ".join("?" for _ in PARAM_COLUMNS)})""",
                (report_id, *[p.get(c) for c in PARAM_COLUMNS]),
            )
        return report_id


def list_reports(user_id: int) -> list[dict]:
    """Report metadata (no raw text) newest first, with parameter counts."""
    with connect() as conn:
        rows = conn.execute(
            """SELECT r.id, r.filename, r.file_type, r.uploaded_at, r.report_date,
                      r.summary, r.summary_source,
                      (SELECT COUNT(*) FROM parameters p WHERE p.report_id = r.id) AS n_params,
                      (SELECT COUNT(*) FROM parameters p
                        WHERE p.report_id = r.id AND p.status IN ('Low', 'High')) AS n_abnormal
               FROM reports r WHERE r.user_id = ?
               ORDER BY COALESCE(r.report_date, substr(r.uploaded_at, 1, 10)) DESC, r.id DESC""",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_report(user_id: int, report_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM reports WHERE id = ? AND user_id = ?", (report_id, user_id)
        ).fetchone()
    if not row:
        return None
    report = dict(row)
    report["warnings"] = json.loads(report["warnings"] or "[]")
    return report


def get_parameters(user_id: int, report_id: int) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            """SELECT p.* FROM parameters p JOIN reports r ON r.id = p.report_id
               WHERE p.report_id = ? AND r.user_id = ? ORDER BY p.id""",
            (report_id, user_id),
        ).fetchall()
    return [dict(r) for r in rows]


def all_user_parameters(user_id: int) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            """SELECT p.*, r.filename, r.uploaded_at, r.report_date,
                      COALESCE(r.report_date, substr(r.uploaded_at, 1, 10)) AS sort_date
               FROM parameters p JOIN reports r ON r.id = p.report_id
               WHERE r.user_id = ? ORDER BY sort_date, r.id, p.id""",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def update_report_summary(user_id: int, report_id: int, summary: str, source: str) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE reports SET summary = ?, summary_source = ? WHERE id = ? AND user_id = ?",
            (summary, source, report_id, user_id),
        )


def delete_report(user_id: int, report_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM reports WHERE id = ? AND user_id = ?", (report_id, user_id))


def delete_all_reports(user_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM reports WHERE user_id = ?", (user_id,))


# ------------------------------------------------------------------ chat
def add_chat_message(user_id: int, report_id: int, role: str, content: str,
                     sources: list[str] | None = None) -> None:
    if get_report(user_id, report_id) is None:
        raise PermissionError("Report not found for this user.")
    with connect() as conn:
        conn.execute(
            "INSERT INTO chat_messages (report_id, role, content, sources, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (report_id, role, content, json.dumps(sources or []), _now()),
        )


def get_chat_messages(user_id: int, report_id: int) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            """SELECT c.role, c.content, c.sources FROM chat_messages c
               JOIN reports r ON r.id = c.report_id
               WHERE c.report_id = ? AND r.user_id = ? ORDER BY c.id""",
            (report_id, user_id),
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["sources"] = json.loads(d["sources"] or "[]")
        out.append(d)
    return out


def clear_chat(user_id: int, report_id: int) -> None:
    with connect() as conn:
        conn.execute(
            """DELETE FROM chat_messages WHERE report_id = ?
               AND report_id IN (SELECT id FROM reports WHERE user_id = ?)""",
            (report_id, user_id),
        )

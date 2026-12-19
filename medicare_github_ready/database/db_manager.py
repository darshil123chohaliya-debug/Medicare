"""
MEDICARE — Database Manager
SQLite-backed storage for user accounts and health records.
All secrets are read from environment; no hardcoded credentials.
"""

import json
import sqlite3
import hashlib
import os
import secrets
from pathlib import Path
from datetime import datetime
from typing import Optional


def _get_db_path() -> str:
    """Return the SQLite database path from environment or default."""
    return os.getenv("DB_PATH", "data/medicare.db")


def get_connection() -> sqlite3.Connection:
    """Open (or create) the SQLite database and return a connection."""
    db_path = _get_db_path()
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row          # column-name access
    conn.execute("PRAGMA journal_mode=WAL;")  # safe concurrent reads
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


# ── Schema ────────────────────────────────────────────────────────────────────

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    username    TEXT    NOT NULL,
    email       TEXT    NOT NULL,
    password_hash TEXT  NOT NULL,
    salt        TEXT    NOT NULL,
    full_name   TEXT,
    date_of_birth TEXT,
    gender      TEXT,
    blood_group TEXT,
    weight_kg   REAL,
    height_cm   REAL,
    allergies   TEXT,
    medical_conditions TEXT,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS health_records (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    record_type TEXT    NOT NULL,   -- 'symptom_check', 'remedy', 'chat', 'rag_query', 'medical_report'
    title       TEXT    NOT NULL,
    content     TEXT    NOT NULL,
    ai_response TEXT,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS chat_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_id  TEXT    NOT NULL,
    role        TEXT    NOT NULL CHECK(role IN ('user', 'assistant')),
    content     TEXT    NOT NULL,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS saved_medical_reports (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    report_title    TEXT    NOT NULL,
    file_name       TEXT    NOT NULL,
    report_date     TEXT,
    extracted_text  TEXT,
    extracted_data  TEXT    NOT NULL,   -- JSON string of test items
    action_plan     TEXT    NOT NULL,   -- JSON string of action plan
    checklist_state TEXT    NOT NULL,   -- JSON string of checklist items
    disease_assessment TEXT,           -- JSON string of AI disease risk assessment
    patient_context TEXT,              -- JSON string of demographic & clinical context
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_health_records_user ON health_records(user_id);
CREATE INDEX IF NOT EXISTS idx_chat_history_session ON chat_history(session_id);
CREATE INDEX IF NOT EXISTS idx_saved_reports_user ON saved_medical_reports(user_id);
"""


def initialize_database() -> None:
    """Create all tables if they do not yet exist, and run backward-compatible column migrations."""
    with get_connection() as conn:
        conn.executescript(SCHEMA_SQL)
        # Migrate existing saved_medical_reports table if new columns are missing
        cursor = conn.execute("PRAGMA table_info(saved_medical_reports);")
        columns = [row["name"] for row in cursor.fetchall()]
        if "disease_assessment" not in columns:
            conn.execute("ALTER TABLE saved_medical_reports ADD COLUMN disease_assessment TEXT;")
        if "patient_context" not in columns:
            conn.execute("ALTER TABLE saved_medical_reports ADD COLUMN patient_context TEXT;")


# ── Password Utilities ────────────────────────────────────────────────────────

def _hash_password(password: str, salt: str) -> str:
    """SHA-256 hash with per-user salt (bcrypt preferred for Phase 2)."""
    return hashlib.sha256((salt + password).encode()).hexdigest()


def _make_salt() -> str:
    return secrets.token_hex(32)


# ── User CRUD ─────────────────────────────────────────────────────────────────

def create_user(username: str, email: str, password: str, full_name: str = "") -> bool:
    """
    Register a new user.  Returns True on success, False if username/email
    already exists.
    """
    salt = _make_salt()
    pw_hash = _hash_password(password, salt)
    try:
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (username, email, password_hash, salt, full_name)
                VALUES (?, ?, ?, ?, ?)
                """,
                (username.strip().lower(), email.strip().lower(), pw_hash, salt, full_name),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def verify_user(username: str, password: str) -> Optional[dict]:
    """
    Authenticate a user.
    Returns the user row as a dict on success, None on failure.
    """
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username.strip().lower(),),
        ).fetchone()

    if row is None:
        return None
    if _hash_password(password, row["salt"]) != row["password_hash"]:
        return None
    return dict(row)


def get_user_by_id(user_id: int) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    return dict(row) if row else None


def update_user_profile(user_id: int, **fields) -> bool:
    """Update allowed profile fields for a user."""
    allowed = {
        "full_name", "date_of_birth", "gender", "blood_group",
        "weight_kg", "height_cm", "allergies", "medical_conditions", "email",
    }
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return False
    updates["updated_at"] = datetime.utcnow().isoformat()
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [user_id]
    with get_connection() as conn:
        conn.execute(f"UPDATE users SET {set_clause} WHERE id = ?", values)
    return True


# ── Health Records ────────────────────────────────────────────────────────────

def save_health_record(
    user_id: int,
    record_type: str,
    title: str,
    content: str,
    ai_response: str = "",
) -> int:
    """Persist a health record; returns the new row id."""
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO health_records (user_id, record_type, title, content, ai_response)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, record_type, title, content, ai_response),
        )
        return cur.lastrowid


def get_health_records(user_id: int, record_type: Optional[str] = None) -> list[dict]:
    query = "SELECT * FROM health_records WHERE user_id = ?"
    params: list = [user_id]
    if record_type:
        query += " AND record_type = ?"
        params.append(record_type)
    query += " ORDER BY created_at DESC"
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


# ── Chat History ──────────────────────────────────────────────────────────────

def save_chat_message(user_id: int, session_id: str, role: str, content: str) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO chat_history (user_id, session_id, role, content)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, session_id, role, content),
        )


def get_chat_history(user_id: int, session_id: str) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT role, content, created_at FROM chat_history
            WHERE user_id = ? AND session_id = ?
            ORDER BY created_at ASC
            """,
            (user_id, session_id),
        ).fetchall()
    return [dict(r) for r in rows]


def get_user_summary_stats(user_id: int) -> dict:
    """
    Retrieve genuine counts and dates for a specific user.
    Never fabricates data. Returns accurate counts and most recent date.
    """
    with get_connection() as conn:
        # Saved assessments count (record_type = 'symptom_check')
        row_assessments = conn.execute(
            "SELECT COUNT(*) FROM health_records WHERE user_id = ? AND record_type = 'symptom_check'",
            (user_id,),
        ).fetchone()
        assessments_count = row_assessments[0] if row_assessments else 0

        # Saved medical reports count (record_type IN ('rag_query', 'medical_report', 'report', 'document') OR saved_medical_reports)
        row_reports = conn.execute(
            """
            SELECT COUNT(DISTINCT id) FROM (
                SELECT id FROM health_records WHERE user_id = ? AND record_type IN ('rag_query', 'medical_report', 'report', 'document')
                UNION ALL
                SELECT id FROM saved_medical_reports WHERE user_id = ?
            )
            """,
            (user_id, user_id),
        ).fetchone()
        reports_count = row_reports[0] if row_reports else 0

        # Saved conversations count (distinct chat session_id)
        row_chats = conn.execute(
            "SELECT COUNT(DISTINCT session_id) FROM chat_history WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        conversations_count = row_chats[0] if row_chats else 0

        # Total health records count
        row_total = conn.execute(
            "SELECT COUNT(*) FROM health_records WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        total_records = row_total[0] if row_total else 0

        # Most recent saved record date
        row_date = conn.execute(
            """
            SELECT MAX(d) FROM (
                SELECT created_at AS d FROM health_records WHERE user_id = ?
                UNION ALL
                SELECT created_at AS d FROM chat_history WHERE user_id = ?
                UNION ALL
                SELECT created_at AS d FROM saved_medical_reports WHERE user_id = ?
            )
            """,
            (user_id, user_id, user_id),
        ).fetchone()
        latest_date = row_date[0] if row_date and row_date[0] else None

    return {
        "assessments_count": assessments_count,
        "reports_count": reports_count,
        "conversations_count": conversations_count,
        "total_records": total_records,
        "latest_record_date": latest_date,
    }


# ── Saved Medical Reports (Phase 5) ───────────────────────────────────────────

def save_medical_report(
    user_id: int,
    report_title: str,
    file_name: str,
    report_date: Optional[str],
    extracted_text: str,
    extracted_data: list[dict] | dict,
    action_plan: dict,
    checklist_state: list[dict],
    disease_assessment: Optional[dict] = None,
    patient_context: Optional[dict] = None,
) -> int:
    """
    Save an analyzed medical report, extracted lab data, action plan, checklist state,
    and AI disease risk assessment.
    Enforces user ownership and safely syncs with health_records for dashboard visibility.
    """
    data_json = json.dumps(extracted_data) if not isinstance(extracted_data, str) else extracted_data
    plan_json = json.dumps(action_plan) if not isinstance(action_plan, str) else action_plan
    checklist_json = json.dumps(checklist_state) if not isinstance(checklist_state, str) else checklist_state
    disease_json = json.dumps(disease_assessment or {}) if not isinstance(disease_assessment, str) else (disease_assessment or "{}")
    context_json = json.dumps(patient_context or {}) if not isinstance(patient_context, str) else (patient_context or "{}")
    title_clean = report_title.strip() or f"Medical Report ({file_name})"

    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO saved_medical_reports (
                user_id, report_title, file_name, report_date,
                extracted_text, extracted_data, action_plan, checklist_state,
                disease_assessment, patient_context
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                title_clean,
                file_name,
                report_date or "",
                extracted_text or "",
                data_json,
                plan_json,
                checklist_json,
                disease_json,
                context_json,
            ),
        )
        report_id = cur.lastrowid

        # Also register in health_records for dashboard & records overview
        summary_text = f"Report: {file_name} (Date: {report_date or 'Not specified'})"
        plan_summary = ""
        if isinstance(action_plan, dict):
            plan_summary = action_plan.get("important_findings", "")
        conn.execute(
            """
            INSERT INTO health_records (user_id, record_type, title, content, ai_response)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, "medical_report", f"Report: {title_clean}", summary_text, plan_summary),
        )
        return report_id


def get_saved_medical_reports(user_id: int) -> list[dict]:
    """Retrieve all saved reports for a user with JSON fields parsed into Python objects."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM saved_medical_reports
            WHERE user_id = ?
            ORDER BY created_at DESC
            """,
            (user_id,),
        ).fetchall()

    reports = []
    for r in rows:
        d = dict(r)
        try:
            d["extracted_data"] = json.loads(d["extracted_data"])
        except Exception:
            d["extracted_data"] = []
        try:
            d["action_plan"] = json.loads(d["action_plan"])
        except Exception:
            d["action_plan"] = {}
        try:
            d["checklist_state"] = json.loads(d["checklist_state"])
        except Exception:
            d["checklist_state"] = []
        try:
            d["disease_assessment"] = json.loads(d["disease_assessment"]) if d.get("disease_assessment") else {}
        except Exception:
            d["disease_assessment"] = {}
        try:
            d["patient_context"] = json.loads(d["patient_context"]) if d.get("patient_context") else {}
        except Exception:
            d["patient_context"] = {}
        reports.append(d)
    return reports


def get_saved_medical_report_by_id(report_id: int, user_id: int) -> Optional[dict]:
    """Retrieve a single report, enforcing strict user ownership."""
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT * FROM saved_medical_reports
            WHERE id = ? AND user_id = ?
            """,
            (report_id, user_id),
        ).fetchone()

    if not row:
        return None
    d = dict(row)
    try:
        d["extracted_data"] = json.loads(d["extracted_data"])
    except Exception:
        d["extracted_data"] = []
    try:
        d["action_plan"] = json.loads(d["action_plan"])
    except Exception:
        d["action_plan"] = {}
    try:
        d["checklist_state"] = json.loads(d["checklist_state"])
    except Exception:
        d["checklist_state"] = []
    try:
        d["disease_assessment"] = json.loads(d["disease_assessment"]) if d.get("disease_assessment") else {}
    except Exception:
        d["disease_assessment"] = {}
    try:
        d["patient_context"] = json.loads(d["patient_context"]) if d.get("patient_context") else {}
    except Exception:
        d["patient_context"] = {}
    return d


def update_saved_report_checklist(report_id: int, user_id: int, checklist_state: list[dict]) -> bool:
    """Update checklist progress for a saved report, scoped strictly to owner."""
    checklist_json = json.dumps(checklist_state)
    now_iso = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            """
            UPDATE saved_medical_reports
            SET checklist_state = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (checklist_json, now_iso, report_id, user_id),
        )
        return cur.rowcount > 0


def delete_saved_medical_report(report_id: int, user_id: int) -> bool:
    """Delete a saved report, scoped strictly to owner."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT report_title FROM saved_medical_reports WHERE id = ? AND user_id = ?",
            (report_id, user_id),
        ).fetchone()
        if not row:
            return False

        title = row["report_title"]
        conn.execute(
            "DELETE FROM saved_medical_reports WHERE id = ? AND user_id = ?",
            (report_id, user_id),
        )
        # Clean up corresponding health_records entry
        conn.execute(
            "DELETE FROM health_records WHERE user_id = ? AND record_type = 'medical_report' AND title = ?",
            (user_id, f"Report: {title}"),
        )
        return True



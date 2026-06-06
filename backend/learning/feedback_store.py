"""
SQLite store for user feedback and Q-Learning weights.
Tables:
  - feedback: job_id, action, state_key, reward, profile_id, timestamp
  - weights: profile_id (PK), weights_json, updated_at
  - qtable: profile_id + state_key + action (PK), q_value
"""
import hashlib
import json
import logging
import re
import sqlite3
from pathlib import Path

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent.parent / "data" / "feedback.db"

DEFAULT_WEIGHTS = {
    "w1_embedding": 0.33,
    "w2_skill": 0.28,
    "w3_salary": 0.14,
    "w4_location": 0.10,
    "w5_industry": 0.10,
    "w6_experience": 0.05,
}


def derive_profile_id(profile: dict) -> str:
    """Stable profile ID: slug of name, fallback to hash of title+skills."""
    name = (profile.get("name") or "").strip()
    if name:
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        if slug:
            return slug
    title = profile.get("current_title", "")
    skills = sorted(profile.get("skills", []))
    raw = f"{name}|{title}|{','.join(skills)}"
    return hashlib.sha256(raw.encode()).hexdigest()[:8]


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def _migrate_if_needed(conn: sqlite3.Connection):
    """Drop old single-user tables if they predate per-profile schema."""
    try:
        conn.execute("SELECT profile_id FROM weights LIMIT 1")
    except sqlite3.OperationalError:
        conn.executescript("""
            DROP TABLE IF EXISTS weights;
            DROP TABLE IF EXISTS qtable;
            DROP TABLE IF EXISTS feedback;
        """)


def init_db():
    with get_connection() as conn:
        _migrate_if_needed(conn)
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL,
                action TEXT NOT NULL,
                state_key TEXT,
                reward REAL,
                profile_id TEXT NOT NULL DEFAULT 'global',
                timestamp TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS weights (
                profile_id TEXT PRIMARY KEY,
                weights_json TEXT NOT NULL,
                updated_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS qtable (
                profile_id TEXT NOT NULL,
                state_key TEXT NOT NULL,
                action TEXT NOT NULL,
                q_value REAL NOT NULL DEFAULT 0.0,
                PRIMARY KEY (profile_id, state_key, action)
            );
        """)


def save_feedback(job_id: str, action: str, state_key: str, reward: float, profile_id: str = "global"):
    init_db()
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO feedback (job_id, action, state_key, reward, profile_id) VALUES (?, ?, ?, ?, ?)",
            (job_id, action, state_key, reward, profile_id),
        )


def load_weights(profile_id: str = "global") -> dict:
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT weights_json FROM weights WHERE profile_id = ?", (profile_id,)
        ).fetchone()
        if row:
            return json.loads(row["weights_json"])
        # Fall back to global row, then hard-coded defaults
        if profile_id != "global":
            row = conn.execute(
                "SELECT weights_json FROM weights WHERE profile_id = 'global'"
            ).fetchone()
            if row:
                return json.loads(row["weights_json"])
        return dict(DEFAULT_WEIGHTS)


def save_weights(weights: dict, profile_id: str = "global"):
    init_db()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO weights (profile_id, weights_json, updated_at)
               VALUES (?, ?, datetime('now'))
               ON CONFLICT(profile_id) DO UPDATE SET
                 weights_json = excluded.weights_json,
                 updated_at = excluded.updated_at""",
            (profile_id, json.dumps(weights)),
        )


def load_qtable(profile_id: str = "global") -> dict:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT profile_id, state_key, action, q_value FROM qtable WHERE profile_id IN (?, 'global')",
            (profile_id,),
        ).fetchall()
        qtable: dict = {}
        # Insert global entries first; per-profile entries overwrite them
        for row in sorted(rows, key=lambda r: r["profile_id"] == profile_id):
            qtable[(row["state_key"], row["action"])] = row["q_value"]
        return qtable


def save_qtable_entry(state_key: str, action: str, q_value: float, profile_id: str = "global"):
    init_db()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO qtable (profile_id, state_key, action, q_value)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(profile_id, state_key, action) DO UPDATE SET q_value = excluded.q_value""",
            (profile_id, state_key, action, q_value),
        )


def get_feedback_count() -> int:
    init_db()
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) as cnt FROM feedback").fetchone()
        return row["cnt"] if row else 0


def get_feedback_history() -> list[dict]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT job_id, action, reward, timestamp FROM feedback ORDER BY timestamp DESC LIMIT 100"
        ).fetchall()
        return [dict(r) for r in rows]

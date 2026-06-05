"""
SQLite store for user feedback and Q-Learning weights.
Tables:
  - feedback: job_id, action, state_key, reward, timestamp
  - weights: w1..w5, updated_at
"""
import json
import logging
import sqlite3
from datetime import datetime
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


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL,
                action TEXT NOT NULL,
                state_key TEXT,
                reward REAL,
                timestamp TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS weights (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                weights_json TEXT NOT NULL,
                updated_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS qtable (
                state_key TEXT NOT NULL,
                action TEXT NOT NULL,
                q_value REAL NOT NULL DEFAULT 0.0,
                PRIMARY KEY (state_key, action)
            );
        """)


def save_feedback(job_id: str, action: str, state_key: str, reward: float):
    init_db()
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO feedback (job_id, action, state_key, reward) VALUES (?, ?, ?, ?)",
            (job_id, action, state_key, reward),
        )


def load_weights() -> dict:
    init_db()
    with get_connection() as conn:
        row = conn.execute("SELECT weights_json FROM weights WHERE id = 1").fetchone()
        if row:
            return json.loads(row["weights_json"])
        return dict(DEFAULT_WEIGHTS)


def save_weights(weights: dict):
    init_db()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO weights (id, weights_json, updated_at)
               VALUES (1, ?, datetime('now'))
               ON CONFLICT(id) DO UPDATE SET weights_json=excluded.weights_json, updated_at=excluded.updated_at""",
            (json.dumps(weights),),
        )


def load_qtable() -> dict:
    init_db()
    with get_connection() as conn:
        rows = conn.execute("SELECT state_key, action, q_value FROM qtable").fetchall()
        qtable = {}
        for row in rows:
            key = (row["state_key"], row["action"])
            qtable[key] = row["q_value"]
        return qtable


def save_qtable_entry(state_key: str, action: str, q_value: float):
    init_db()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO qtable (state_key, action, q_value)
               VALUES (?, ?, ?)
               ON CONFLICT(state_key, action) DO UPDATE SET q_value=excluded.q_value""",
            (state_key, action, q_value),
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

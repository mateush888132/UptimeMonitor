import sqlite3
from datetime import datetime, timezone

DEFAULT_DB_PATH = "uptime.db"
ONLINE_STATUSES = ("up", "slow")


def get_connection(db_path=DEFAULT_DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path=DEFAULT_DB_PATH):
    with get_connection(db_path) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS monitors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                current_status TEXT NOT NULL DEFAULT 'unknown',
                last_alerted_status TEXT,
                consecutive_failures INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                monitor_id INTEGER NOT NULL,
                status TEXT NOT NULL,
                http_code INTEGER,
                response_time_ms INTEGER,
                reason TEXT NOT NULL,
                checked_at TEXT NOT NULL,
                FOREIGN KEY (monitor_id) REFERENCES monitors (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                monitor_id INTEGER NOT NULL,
                alert_type TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (monitor_id) REFERENCES monitors (id) ON DELETE CASCADE
            );
        """)


def _now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def add_monitor(name, url, db_path=DEFAULT_DB_PATH):
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "INSERT INTO monitors (name, url, created_at) VALUES (?, ?, ?)",
            (name.strip(), url.strip(), _now_iso()),
        )
        return cursor.lastrowid


def list_monitors(db_path=DEFAULT_DB_PATH):
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM monitors ORDER BY id DESC"
        ).fetchall()
        return [dict(row) for row in rows]


def get_monitor(monitor_id, db_path=DEFAULT_DB_PATH):
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM monitors WHERE id = ?",
            (monitor_id,),
        ).fetchone()
        return dict(row) if row else None


def save_check(monitor_id, status, http_code, response_time_ms, reason, db_path=DEFAULT_DB_PATH):
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO checks (monitor_id, status, http_code, response_time_ms, reason, checked_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (monitor_id, status, http_code, response_time_ms, reason, _now_iso()),
        )


def update_monitor_state(monitor_id, current_status, last_alerted_status, consecutive_failures, db_path=DEFAULT_DB_PATH):
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE monitors
            SET current_status = ?, last_alerted_status = ?, consecutive_failures = ?
            WHERE id = ?
            """,
            (current_status, last_alerted_status, consecutive_failures, monitor_id),
        )


def save_alert(monitor_id, alert_type, message, db_path=DEFAULT_DB_PATH):
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO alerts (monitor_id, alert_type, message, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (monitor_id, alert_type, message, _now_iso()),
        )


def get_recent_checks(monitor_id, limit=30, db_path=DEFAULT_DB_PATH):
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM checks
            WHERE monitor_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (monitor_id, limit),
        ).fetchall()
        return [dict(row) for row in rows]


def get_recent_alerts(limit=20, db_path=DEFAULT_DB_PATH):
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT a.*, m.name AS monitor_name
            FROM alerts a
            JOIN monitors m ON m.id = a.monitor_id
            ORDER BY a.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]


def calculate_uptime(monitor_id, db_path=DEFAULT_DB_PATH):
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status IN (?, ?) THEN 1 ELSE 0 END) AS online
            FROM checks
            WHERE monitor_id = ?
            """,
            (*ONLINE_STATUSES, monitor_id),
        ).fetchone()

    total = row["total"]
    if total == 0:
        return None
    online = row["online"] or 0
    return round((online / total) * 100, 2)

def delete_monitor(monitor_id, db_path=DEFAULT_DB_PATH):
    with get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM monitors WHERE id = ?", (monitor_id,))
        return cursor.rowcount > 0
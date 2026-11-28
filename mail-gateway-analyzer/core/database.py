"""SQLite storage for imported DDEI sessions and normalized messages."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from core.paths import default_database_path


SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    imported_at TEXT NOT NULL,
    period_start TEXT,
    period_end TEXT,
    source_files TEXT NOT NULL DEFAULT '[]',
    dataset_types TEXT NOT NULL DEFAULT '[]',
    total_messages INTEGER NOT NULL DEFAULT 0,
    distinct_messages INTEGER NOT NULL DEFAULT 0,
    risky_messages INTEGER NOT NULL DEFAULT 0,
    risky_delivered INTEGER NOT NULL DEFAULT 0,
    invalid_records INTEGER NOT NULL DEFAULT 0,
    duplicate_records INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'completed',
    notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    message_id TEXT,
    internal_id TEXT,
    timestamp TEXT,
    sender TEXT,
    sender_domain TEXT,
    recipient TEXT,
    recipient_domain TEXT,
    subject TEXT,
    direction TEXT,
    source_ip TEXT,
    size_bytes INTEGER,
    action_raw TEXT,
    status_raw TEXT,
    policy TEXT,
    rule_name TEXT,
    risk_level TEXT,
    threat_type TEXT,
    threat_type_raw TEXT,
    threat_name TEXT,
    engine TEXT,
    attachment TEXT,
    file_hash TEXT,
    urls TEXT,
    final_status TEXT,
    delivery_confidence TEXT,
    outcome_class TEXT,
    is_risky INTEGER NOT NULL DEFAULT 0,
    is_risky_delivered INTEGER NOT NULL DEFAULT 0,
    description TEXT,
    raw_json TEXT,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_row_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    timestamp TEXT,
    event_name TEXT,
    action TEXT,
    status TEXT,
    description TEXT,
    source TEXT,
    raw_json TEXT
);

CREATE TABLE IF NOT EXISTS column_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    dataset_type TEXT NOT NULL,
    mapping_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id);
CREATE INDEX IF NOT EXISTS idx_messages_ts ON messages(timestamp);
CREATE INDEX IF NOT EXISTS idx_messages_sender ON messages(sender);
CREATE INDEX IF NOT EXISTS idx_messages_recipient ON messages(recipient);
CREATE INDEX IF NOT EXISTS idx_messages_msgid ON messages(message_id);
CREATE INDEX IF NOT EXISTS idx_messages_status ON messages(final_status);
CREATE INDEX IF NOT EXISTS idx_messages_risk ON messages(risk_level);
CREATE INDEX IF NOT EXISTS idx_messages_direction ON messages(direction);
CREATE INDEX IF NOT EXISTS idx_messages_sdomain ON messages(sender_domain);
CREATE INDEX IF NOT EXISTS idx_messages_rdomain ON messages(recipient_domain);
CREATE INDEX IF NOT EXISTS idx_messages_threat ON messages(threat_type);
CREATE INDEX IF NOT EXISTS idx_messages_outcome ON messages(outcome_class);
CREATE INDEX IF NOT EXISTS idx_events_message ON events(message_row_id);
"""


class Database:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else default_database_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA journal_mode = WAL")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def reconnect(self, path: Path) -> None:
        self.close()
        self.__init__(path)

    @property
    def connection(self) -> sqlite3.Connection:
        return self._conn

    def execute(self, sql: str, params: tuple | list = ()) -> sqlite3.Cursor:
        return self._conn.execute(sql, params)

    def executemany(self, sql: str, rows: list) -> None:
        self._conn.executemany(sql, rows)

    def commit(self) -> None:
        self._conn.commit()

    def query(self, sql: str, params: tuple | list = ()) -> list[dict]:
        cursor = self._conn.execute(sql, params)
        return [dict(row) for row in cursor.fetchall()]

    def query_one(self, sql: str, params: tuple | list = ()) -> dict | None:
        cursor = self._conn.execute(sql, params)
        row = cursor.fetchone()
        return dict(row) if row else None

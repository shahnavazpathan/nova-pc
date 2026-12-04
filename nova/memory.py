"""Small SQLite store for chat history, notes and facts."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from .config import APP_DIR


class Memory:
    def __init__(self, path: Path | None = None) -> None:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        self.path = path or (APP_DIR / "nova.db")
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._init()

    def _init(self) -> None:
        with self._lock, self._db:
            self._db.executescript(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    meta TEXT,
                    created REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    text TEXT NOT NULL,
                    created REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS facts (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated REAL NOT NULL
                );
                """
            )

    # ---- chat -------------------------------------------------------------
    def add_message(self, role: str, content: str, meta: dict | None = None) -> None:
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO messages(role, content, meta, created) VALUES(?,?,?,?)",
                (role, content, json.dumps(meta or {}), time.time()),
            )

    def history(self, limit: int = 40) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT role, content, meta, created FROM messages ORDER BY id DESC LIMIT ?",
                (max(1, limit),),
            ).fetchall()
        out = []
        for row in reversed(rows):
            out.append(
                {
                    "role": row["role"],
                    "content": row["content"],
                    "meta": json.loads(row["meta"] or "{}"),
                    "created": row["created"],
                }
            )
        return out

    def clear_chat(self) -> None:
        with self._lock, self._db:
            self._db.execute("DELETE FROM messages")

    # ---- notes ------------------------------------------------------------
    def add_note(self, text: str) -> int:
        with self._lock, self._db:
            cur = self._db.execute(
                "INSERT INTO notes(text, created) VALUES(?,?)", (text.strip(), time.time())
            )
            return int(cur.lastrowid)

    def notes(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT id, text, created FROM notes ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_note(self, note_id: int) -> bool:
        with self._lock, self._db:
            cur = self._db.execute("DELETE FROM notes WHERE id=?", (note_id,))
            return cur.rowcount > 0

    # ---- facts ------------------------------------------------------------
    def set_fact(self, key: str, value: str) -> None:
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO facts(key, value, updated) VALUES(?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated=excluded.updated",
                (key, value, time.time()),
            )

    def facts(self) -> dict[str, str]:
        with self._lock:
            rows = self._db.execute("SELECT key, value FROM facts").fetchall()
        return {row["key"]: row["value"] for row in rows}

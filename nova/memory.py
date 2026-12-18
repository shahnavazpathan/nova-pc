"""Small SQLite store for chat sessions, notes and facts."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from .config import APP_DIR


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


def _title(text: str, limit: int = 46) -> str:
    clean = " ".join(str(text or "").split())
    if not clean:
        return "New chat"
    return clean[:limit].rstrip() + ("…" if len(clean) > limit else "")


class Memory:
    def __init__(self, path: Path | None = None) -> None:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        self.path = path or (APP_DIR / "nova.db")
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self.active_chat_id = ""
        self._init()

    def _init(self) -> None:
        with self._lock, self._db:
            self._db.executescript(
                """
                CREATE TABLE IF NOT EXISTS chats (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created REAL NOT NULL,
                    updated REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id TEXT,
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
            columns = [str(row[1]) for row in self._db.execute("PRAGMA table_info(messages)").fetchall()]
            if "chat_id" not in columns:
                self._db.execute("ALTER TABLE messages ADD COLUMN chat_id TEXT")
            self._db.execute(
                "CREATE INDEX IF NOT EXISTS idx_messages_chat ON messages(chat_id, id)"
            )

            chats = self._db.execute("SELECT id, title FROM chats ORDER BY updated DESC").fetchall()
            if not chats:
                chat_id = _new_id()
                now = time.time()
                self._db.execute(
                    "INSERT INTO chats(id, title, created, updated) VALUES(?,?,?,?)",
                    (chat_id, "New chat", now, now),
                )
                # Move the old single-conversation history into the first chat.
                first = self._db.execute(
                    "SELECT content FROM messages WHERE role='user' ORDER BY id LIMIT 1"
                ).fetchone()
                title = _title(first["content"]) if first else "New chat"
                self._db.execute("UPDATE chats SET title=? WHERE id=?", (title, chat_id))
                self._db.execute(
                    "UPDATE messages SET chat_id=? WHERE chat_id IS NULL OR chat_id=''",
                    (chat_id,),
                )
                self.active_chat_id = chat_id
            else:
                self.active_chat_id = str(chats[0]["id"])
                # A partially migrated database may still have orphan messages.
                self._db.execute(
                    "UPDATE messages SET chat_id=? WHERE chat_id IS NULL OR chat_id=''",
                    (self.active_chat_id,),
                )

    # ---- chats ------------------------------------------------------------
    def new_chat(self, title: str = "New chat") -> dict[str, Any]:
        chat_id = _new_id()
        now = time.time()
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO chats(id, title, created, updated) VALUES(?,?,?,?)",
                (chat_id, title.strip() or "New chat", now, now),
            )
        self.active_chat_id = chat_id
        return self.chat(chat_id) or {"id": chat_id, "title": title, "created": now, "updated": now}

    def chat(self, chat_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute(
                "SELECT id, title, created, updated FROM chats WHERE id=?", (chat_id,)
            ).fetchone()
        return dict(row) if row else None

    def ensure_chat(self, chat_id: str | None = None) -> dict[str, Any]:
        if chat_id:
            found = self.chat(chat_id)
            if found:
                self.active_chat_id = str(found["id"])
                return found
        if self.active_chat_id:
            found = self.chat(self.active_chat_id)
            if found:
                return found
        with self._lock:
            row = self._db.execute(
                "SELECT id, title, created, updated FROM chats ORDER BY updated DESC LIMIT 1"
            ).fetchone()
        if row:
            self.active_chat_id = str(row["id"])
            return dict(row)
        return self.new_chat()

    def chats(self, limit: int = 60) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._db.execute(
                """
                SELECT c.id, c.title, c.created, c.updated,
                       (SELECT COUNT(*) FROM messages m WHERE m.chat_id=c.id) AS count,
                       (SELECT content FROM messages m WHERE m.chat_id=c.id
                        ORDER BY m.id DESC LIMIT 1) AS preview
                FROM chats c
                ORDER BY c.updated DESC
                LIMIT ?
                """,
                (max(1, limit),),
            ).fetchall()
        return [dict(row) for row in rows]

    def set_active_chat(self, chat_id: str) -> dict[str, Any] | None:
        found = self.chat(chat_id)
        if found:
            self.active_chat_id = str(found["id"])
        return found

    def delete_chat(self, chat_id: str) -> dict[str, Any]:
        with self._lock, self._db:
            self._db.execute("DELETE FROM messages WHERE chat_id=?", (chat_id,))
            self._db.execute("DELETE FROM chats WHERE id=?", (chat_id,))
        if self.active_chat_id == chat_id or not self.chat(self.active_chat_id):
            with self._lock:
                row = self._db.execute(
                    "SELECT id FROM chats ORDER BY updated DESC LIMIT 1"
                ).fetchone()
            if row:
                self.active_chat_id = str(row["id"])
            else:
                self.new_chat()
        return self.ensure_chat(self.active_chat_id)

    def rename_chat(self, chat_id: str, title: str) -> bool:
        clean = " ".join(str(title or "").split())[:80]
        if not clean:
            return False
        with self._lock, self._db:
            cur = self._db.execute(
                "UPDATE chats SET title=?, updated=? WHERE id=?",
                (clean, time.time(), chat_id),
            )
            return cur.rowcount > 0

    def clear_chat(self, chat_id: str | None = None) -> None:
        chat_id = chat_id or self.active_chat_id
        if not chat_id:
            return
        with self._lock, self._db:
            self._db.execute("DELETE FROM messages WHERE chat_id=?", (chat_id,))
            self._db.execute(
                "UPDATE chats SET title='New chat', updated=? WHERE id=?",
                (time.time(), chat_id),
            )

    def clear_all_chats(self) -> dict[str, Any]:
        with self._lock, self._db:
            self._db.execute("DELETE FROM messages")
            self._db.execute("DELETE FROM chats")
        return self.new_chat()

    # ---- messages ---------------------------------------------------------
    def add_message(
        self,
        role: str,
        content: str,
        meta: dict | None = None,
        chat_id: str | None = None,
    ) -> None:
        chat_id = chat_id or self.active_chat_id
        if not chat_id:
            chat_id = str(self.ensure_chat()["id"])
        now = time.time()
        title = _title(content) if role == "user" else ""
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO messages(chat_id, role, content, meta, created) VALUES(?,?,?,?,?)",
                (chat_id, role, content, json.dumps(meta or {}), now),
            )
            if role == "user":
                self._db.execute(
                    "UPDATE chats SET updated=?, "
                    "title=CASE WHEN title='New chat' THEN ? ELSE title END WHERE id=?",
                    (now, title, chat_id),
                )
            else:
                self._db.execute("UPDATE chats SET updated=? WHERE id=?", (now, chat_id))

    def history(self, limit: int = 40, chat_id: str | None = None) -> list[dict[str, Any]]:
        chat_id = chat_id or self.active_chat_id
        if not chat_id:
            return []
        with self._lock:
            rows = self._db.execute(
                "SELECT role, content, meta, created FROM messages "
                "WHERE chat_id=? ORDER BY id DESC LIMIT ?",
                (chat_id, max(1, limit)),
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

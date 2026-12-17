"""SQLite-backed cross-device persistence and semantic vector memory."""

from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import math
import os
import re
import sqlite3
from typing import Any, Callable
import uuid


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _local_embed(text: str, dims: int = 128) -> list[float]:
    """Deterministic lightweight character-trigram + token hashing embedding for offline recall."""
    vec = [0.0] * dims
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    tokens = [t for t in cleaned.split() if len(t) > 1]
    features = list(tokens)
    for tok in tokens:
        if len(tok) >= 3:
            features.extend(tok[i : i + 3] for i in range(len(tok) - 2))
    if not features:
        return vec
    for feat in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dims
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    return [v / norm for v in vec] if norm > 0 else vec


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))


class MemoryStore:
    """Thread-safe SQLite repository with vector memory and productivity CRUD."""

    def __init__(
        self,
        db_path: str,
        embed_fn: Callable[[str], list[float] | None] | None = None,
    ):
        self.db_path = db_path
        self.embed_fn = embed_fn
        parent = os.path.dirname(os.path.abspath(db_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._init_schema()

    def _embed(self, text: str) -> list[float]:
        if self.embed_fn is not None:
            vec = self.embed_fn(text)
            if vec:
                return vec
        return _local_embed(text)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _init_schema(self) -> None:
        with closing(self._connect()) as conn, conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    model TEXT DEFAULT '',
                    action_json TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    task TEXT NOT NULL,
                    priority INTEGER DEFAULT 1,
                    due_date TEXT DEFAULT '',
                    completed INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS contacts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    phone TEXT DEFAULT '',
                    email TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    task TEXT NOT NULL,
                    trigger_at TEXT NOT NULL,
                    delivered INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    fact TEXT NOT NULL,
                    category TEXT DEFAULT 'general',
                    embedding_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS user_preferences (
                    user_id TEXT PRIMARY KEY,
                    address_as TEXT DEFAULT 'Sir',
                    persona_mode TEXT DEFAULT 'friday_classic',
                    home_city TEXT DEFAULT '',
                    voice_name TEXT DEFAULT 'Charon',
                    voice_rate REAL DEFAULT 1.0,
                    voice_pitch REAL DEFAULT 0.94,
                    proactive_briefings INTEGER DEFAULT 1,
                    updated_at TEXT NOT NULL
                );
                """
            )
            cols = {r[1] for r in conn.execute("PRAGMA table_info(user_preferences)").fetchall()}
            if "voice_name" not in cols:
                conn.execute("ALTER TABLE user_preferences ADD COLUMN voice_name TEXT DEFAULT 'Charon'")
            conn.execute(
                "UPDATE user_preferences SET persona_mode = 'friday_classic' WHERE persona_mode = 'jarvis_classic'"
            )
            conn.execute(
                "INSERT OR IGNORE INTO users (id, username, password_hash, display_name, created_at) VALUES (?, ?, ?, ?, ?)",
                ("guest", "guest", "", "Guest", _utc_now()),
            )

    def create_user(self, username: str, password_hash: str, display_name: str = "") -> dict[str, Any]:
        uid = uuid.uuid4().hex[:16]
        now = _utc_now()
        uname = username.lower().strip()
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO users (id, username, password_hash, display_name, created_at) VALUES (?, ?, ?, ?, ?)",
                (uid, uname, password_hash, display_name or uname, now),
            )
        return {"id": uid, "username": uname, "display_name": display_name or uname}

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT id, username, password_hash, display_name, created_at FROM users WHERE username = ?",
                (username.lower().strip(),),
            ).fetchone()
            return dict(row) if row else None

    def get_user(self, user_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT id, username, display_name, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            return dict(row) if row else None

    def ensure_conversation(self, user_id: str, conversation_id: str | None = None, title: str = "New Session") -> str:
        cid = conversation_id or f"conv_{uuid.uuid4().hex[:12]}"
        now = _utc_now()
        with closing(self._connect()) as conn, conn:
            existing = conn.execute(
                "SELECT id FROM conversations WHERE id = ? AND user_id = ?",
                (cid, user_id),
            ).fetchone()
            if not existing:
                conn.execute(
                    "INSERT INTO conversations (id, user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (cid, user_id, title[:80], now, now),
                )
        return cid

    def add_message(
        self,
        user_id: str,
        conversation_id: str,
        role: str,
        content: str,
        model: str = "",
        action: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        cid = self.ensure_conversation(user_id, conversation_id, title=content[:50] or "Session")
        mid = f"msg_{uuid.uuid4().hex[:12]}"
        now = _utc_now()
        action_json = json.dumps(action) if action else ""
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                INSERT INTO messages (id, conversation_id, user_id, role, content, model, action_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (mid, cid, user_id, role, content, model, action_json, now),
            )
            conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, cid))
        return {
            "id": mid,
            "conversation_id": cid,
            "role": role,
            "content": content,
            "model": model,
            "action": action,
            "created_at": now,
        }

    def get_recent_messages(self, user_id: str, conversation_id: str, limit: int = 16) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT id, conversation_id, role, content, model, action_json, created_at
                FROM messages
                WHERE user_id = ? AND conversation_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (user_id, conversation_id, limit),
            ).fetchall()
        items = []
        for row in reversed(rows):
            d = dict(row)
            raw_action = d.pop("action_json", "")
            d["action"] = json.loads(raw_action) if raw_action else None
            items.append(d)
        return items

    def list_conversations(self, user_id: str, limit: int = 20) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT id, title, created_at, updated_at FROM conversations WHERE user_id = ? ORDER BY updated_at DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def save_note(self, user_id: str, title: str, content: str) -> dict[str, Any]:
        now = _utc_now()
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(
                "INSERT INTO notes (user_id, title, content, created_at) VALUES (?, ?, ?, ?)",
                (user_id, title, content, now),
            )
            nid = cur.lastrowid
        return {"id": nid, "title": title, "content": content, "created_at": now}

    def list_notes(self, user_id: str, limit: int = 50) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT id, title, content, created_at FROM notes WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def delete_note(self, user_id: str, note_id: int) -> bool:
        with closing(self._connect()) as conn, conn:
            cur = conn.execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id))
            return cur.rowcount > 0

    def add_task(self, user_id: str, task: str, priority: int = 1, due_date: str = "") -> dict[str, Any]:
        now = _utc_now()
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(
                "INSERT INTO tasks (user_id, task, priority, due_date, completed, created_at) VALUES (?, ?, ?, ?, 0, ?)",
                (user_id, task, priority, due_date, now),
            )
            tid = cur.lastrowid
        return {"id": tid, "task": task, "priority": priority, "due_date": due_date, "completed": False, "created_at": now}

    def list_tasks(self, user_id: str, include_completed: bool = True, limit: int = 100) -> list[dict[str, Any]]:
        query = "SELECT id, task, priority, due_date, completed, created_at FROM tasks WHERE user_id = ?"
        if not include_completed:
            query += " AND completed = 0"
        query += " ORDER BY completed ASC, priority DESC, id DESC LIMIT ?"
        with closing(self._connect()) as conn:
            rows = conn.execute(query, (user_id, limit)).fetchall()
        return [{**dict(r), "completed": bool(r["completed"])} for r in rows]

    def complete_task(self, user_id: str, task_id: int, completed: bool = True) -> bool:
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(
                "UPDATE tasks SET completed = ? WHERE id = ? AND user_id = ?",
                (1 if completed else 0, task_id, user_id),
            )
            return cur.rowcount > 0

    def delete_task(self, user_id: str, task_id: int) -> bool:
        with closing(self._connect()) as conn, conn:
            cur = conn.execute("DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id))
            return cur.rowcount > 0

    def add_contact(self, user_id: str, name: str, phone: str = "", email: str = "") -> dict[str, Any]:
        now = _utc_now()
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(
                "INSERT INTO contacts (user_id, name, phone, email, created_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, name, phone, email, now),
            )
            cid = cur.lastrowid
        return {"id": cid, "name": name, "phone": phone, "email": email, "created_at": now}

    def find_contacts(self, user_id: str, query: str = "", limit: int = 20) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            if query:
                rows = conn.execute(
                    "SELECT id, name, phone, email, created_at FROM contacts WHERE user_id = ? AND name LIKE ? ORDER BY name LIMIT ?",
                    (user_id, f"%{query}%", limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, name, phone, email, created_at FROM contacts WHERE user_id = ? ORDER BY name LIMIT ?",
                    (user_id, limit),
                ).fetchall()
        return [dict(r) for r in rows]

    def add_reminder(self, user_id: str, task: str, trigger_at: str) -> dict[str, Any]:
        now = _utc_now()
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(
                "INSERT INTO reminders (user_id, task, trigger_at, delivered, created_at) VALUES (?, ?, ?, 0, ?)",
                (user_id, task, trigger_at, now),
            )
            rid = cur.lastrowid
        return {"id": rid, "task": task, "trigger_at": trigger_at, "delivered": False, "created_at": now}

    def list_reminders(self, user_id: str, pending_only: bool = True) -> list[dict[str, Any]]:
        query = "SELECT id, task, trigger_at, delivered, created_at FROM reminders WHERE user_id = ?"
        if pending_only:
            query += " AND delivered = 0"
        query += " ORDER BY trigger_at ASC"
        with closing(self._connect()) as conn:
            rows = conn.execute(query, (user_id,)).fetchall()
        return [{**dict(r), "delivered": bool(r["delivered"])} for r in rows]

    def pop_due_reminders(self, user_id: str) -> list[dict[str, Any]]:
        now = _utc_now()
        with closing(self._connect()) as conn, conn:
            rows = conn.execute(
                "SELECT id, task, trigger_at FROM reminders WHERE user_id = ? AND delivered = 0 AND trigger_at <= ?",
                (user_id, now),
            ).fetchall()
            ids = [r["id"] for r in rows]
            if ids:
                placeholders = ",".join("?" for _ in ids)
                conn.execute(f"UPDATE reminders SET delivered = 1 WHERE id IN ({placeholders})", ids)
        return [dict(r) for r in rows]

    def remember(self, user_id: str, fact: str, category: str = "general") -> dict[str, Any]:
        emb = self._embed(fact)
        now = _utc_now()
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(
                "INSERT INTO memories (user_id, fact, category, embedding_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, fact.strip(), category, json.dumps(emb), now),
            )
            mid = cur.lastrowid
        return {"id": mid, "fact": fact.strip(), "category": category, "created_at": now}

    def recall(self, user_id: str, query: str, limit: int = 5, min_score: float = 0.12) -> list[dict[str, Any]]:
        q_emb = self._embed(query)
        q_local = _local_embed(query)
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT id, fact, category, embedding_json, created_at FROM memories WHERE user_id = ? ORDER BY id DESC LIMIT 200",
                (user_id,),
            ).fetchall()
        scored: list[tuple[float, dict[str, Any]]] = []
        for r in rows:
            emb = json.loads(r["embedding_json"])
            score = (
                _cosine(q_emb, emb)
                if len(emb) == len(q_emb)
                else _cosine(q_local, emb if len(emb) == len(q_local) else _local_embed(r["fact"]))
            )
            if score >= min_score:
                scored.append((
                    score,
                    {
                        "id": r["id"],
                        "fact": r["fact"],
                        "category": r["category"],
                        "score": round(score, 3),
                        "created_at": r["created_at"],
                    },
                ))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:limit]]

    def list_memories(self, user_id: str, limit: int = 50) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT id, fact, category, created_at FROM memories WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def delete_memory(self, user_id: str, memory_id: int) -> bool:
        with closing(self._connect()) as conn, conn:
            cur = conn.execute("DELETE FROM memories WHERE id = ? AND user_id = ?", (memory_id, user_id))
            return cur.rowcount > 0

    def get_preferences(self, user_id: str) -> dict[str, Any]:
        defaults = {
            "user_id": user_id,
            "address_as": "Sir",
            "persona_mode": "friday_classic",
            "home_city": "",
            "voice_name": "Charon",
            "voice_rate": 1.0,
            "voice_pitch": 0.94,
            "proactive_briefings": True,
        }
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT user_id, address_as, persona_mode, home_city, voice_name, voice_rate, voice_pitch, proactive_briefings FROM user_preferences WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if not row:
            return defaults
        data = dict(row)
        data["proactive_briefings"] = bool(data["proactive_briefings"])
        return data

    def update_preferences(self, user_id: str, **updates: Any) -> dict[str, Any]:
        current = self.get_preferences(user_id)
        allowed = {"address_as", "persona_mode", "home_city", "voice_name", "voice_rate", "voice_pitch", "proactive_briefings"}
        for key, val in updates.items():
            if key in allowed and val is not None:
                current[key] = val
        now = _utc_now()
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                INSERT INTO user_preferences (
                    user_id, address_as, persona_mode, home_city, voice_name, voice_rate, voice_pitch, proactive_briefings, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    address_as = excluded.address_as,
                    persona_mode = excluded.persona_mode,
                    home_city = excluded.home_city,
                    voice_name = excluded.voice_name,
                    voice_rate = excluded.voice_rate,
                    voice_pitch = excluded.voice_pitch,
                    proactive_briefings = excluded.proactive_briefings,
                    updated_at = excluded.updated_at
                """,
                (
                    user_id,
                    str(current["address_as"])[:40] or "Sir",
                    str(current["persona_mode"])[:32],
                    str(current["home_city"])[:80],
                    str(current.get("voice_name") or "Charon")[:32],
                    max(0.6, min(float(current["voice_rate"]), 1.6)),
                    max(0.6, min(float(current["voice_pitch"]), 1.5)),
                    1 if current["proactive_briefings"] else 0,
                    now,
                ),
            )
        return self.get_preferences(user_id)

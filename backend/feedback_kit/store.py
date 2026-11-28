"""SQLite document store for the feedback kit.

Each collection is a table of (id, created_at, data JSON). It needs no setup
and is safe for a single server process. Swap it for Postgres before running
several workers in production.
"""

from __future__ import annotations

import base64
import json
import os
import re
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

COLLECTIONS = ("bugs", "ideas", "conversations", "faqs", "announcements", "macros")
SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def new_id() -> str:
    return uuid.uuid4().hex[:16]


class Store:
    def __init__(self, data_dir: str | os.PathLike[str]):
        self.dir = Path(data_dir)
        self.uploads = self.dir / "uploads"
        self.replays = self.dir / "replays"
        self.uploads.mkdir(parents=True, exist_ok=True)
        self.replays.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(self.dir / "feedback.db", check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")
        for name in COLLECTIONS:
            self._db.execute(f"CREATE TABLE IF NOT EXISTS {name} (id TEXT PRIMARY KEY, created_at TEXT, data TEXT NOT NULL)")
        self._db.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
        self._db.commit()

    # --- documents -------------------------------------------------------
    def is_empty(self) -> bool:
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM faqs").fetchone()[0] == 0 and \
                self._db.execute("SELECT COUNT(*) FROM bugs").fetchone()[0] == 0

    def all(self, coll: str) -> list[dict[str, Any]]:
        assert coll in COLLECTIONS
        with self._lock:
            rows = self._db.execute(f"SELECT data FROM {coll} ORDER BY created_at DESC").fetchall()
        return [json.loads(r[0]) for r in rows]

    def get(self, coll: str, doc_id: str) -> dict[str, Any] | None:
        assert coll in COLLECTIONS
        with self._lock:
            row = self._db.execute(f"SELECT data FROM {coll} WHERE id = ?", (doc_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, coll: str, doc: dict[str, Any]) -> dict[str, Any]:
        assert coll in COLLECTIONS
        with self._lock:
            self._db.execute(
                f"INSERT INTO {coll} (id, created_at, data) VALUES (?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET data = excluded.data",
                (doc["id"], doc.get("createdAt", now_iso()), json.dumps(doc)),
            )
            self._db.commit()
        return doc

    def delete(self, coll: str, doc_id: str) -> bool:
        assert coll in COLLECTIONS
        with self._lock:
            cur = self._db.execute(f"DELETE FROM {coll} WHERE id = ?", (doc_id,))
            self._db.commit()
        return cur.rowcount > 0

    def update(self, coll: str, doc_id: str, fn: Callable[[dict[str, Any]], None]) -> dict[str, Any] | None:
        """Read, change and write one document atomically."""
        with self._lock:
            doc = self.get(coll, doc_id)
            if doc is None:
                return None
            fn(doc)
            return self.put(coll, doc)

    def next_number(self, key: str, start: int) -> int:
        with self._lock:
            row = self._db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
            value = int(row[0]) if row else start
            self._db.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, str(value + 1)))
            self._db.commit()
        return value

    # --- files ---------------------------------------------------------------
    def save_image(self, data_url: str, name_id: str) -> str | None:
        m = re.match(r"^data:image/(png|jpeg|webp);base64,(.+)$", data_url, re.S)
        if not m or not SAFE_ID.match(name_id):
            return None
        ext = "jpg" if m.group(1) == "jpeg" else m.group(1)
        raw = base64.b64decode(m.group(2))
        if len(raw) > 12 * 1024 * 1024:
            return None
        name = f"{name_id}.{ext}"
        (self.uploads / name).write_bytes(raw)
        return name

    def upload_path(self, name: str) -> Path | None:
        if not re.match(r"^[A-Za-z0-9_-]{1,64}\.(png|jpg|webp)$", name):
            return None
        path = self.uploads / name
        return path if path.exists() else None

    def save_replay(self, replay_id: str, events: list[Any]) -> None:
        (self.replays / f"{replay_id}.json").write_text(json.dumps(events), encoding="utf-8")

    def read_replay(self, replay_id: str) -> list[Any] | None:
        if not SAFE_ID.match(replay_id):
            return None
        path = self.replays / f"{replay_id}.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

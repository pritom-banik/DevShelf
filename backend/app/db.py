"""SQLite storage. Notes, collections and history are keyed by
(manager, environment/location, name) so they survive rescans."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import time

from .models import item_key

SCHEMA = """
CREATE TABLE IF NOT EXISTS scan_cache (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    scanned_at TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notes (
    manager TEXT NOT NULL, environment TEXT NOT NULL, name TEXT NOT NULL,
    note TEXT NOT NULL, updated_at REAL NOT NULL,
    PRIMARY KEY (manager, environment, name)
);
CREATE TABLE IF NOT EXISTS collections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS collection_items (
    collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
    manager TEXT NOT NULL, environment TEXT NOT NULL, name TEXT NOT NULL,
    PRIMARY KEY (collection_id, manager, environment, name)
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    action TEXT NOT NULL,
    manager TEXT NOT NULL, environment TEXT NOT NULL, name TEXT NOT NULL,
    version TEXT, status TEXT NOT NULL, summary TEXT, details TEXT, reason TEXT
);
CREATE INDEX IF NOT EXISTS history_key ON history (manager, environment, name);
"""


class DuplicateName(Exception):
    pass


class UnknownCollection(Exception):
    pass


class NotInCollection(Exception):
    pass


def default_db_path() -> str:
    if os.environ.get("DEVSHELF_DB"):
        return os.environ["DEVSHELF_DB"]
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(root, "data", "devshelf.db")


class Database:
    def __init__(self, path: str | None = None):
        self.path = path or default_db_path()
        if self.path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock:
            self.conn.execute("PRAGMA foreign_keys = ON")
            self.conn.executescript(SCHEMA)
            self.conn.commit()

    # ---- scan cache ----
    def save_scan(self, payload: dict) -> None:
        with self.lock:
            self.conn.execute(
                "INSERT INTO scan_cache (id, scanned_at, data) VALUES (1, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET scanned_at=excluded.scanned_at, data=excluded.data",
                (payload.get("scanned_at", ""), json.dumps(payload)))
            self.conn.commit()

    def load_scan(self) -> dict | None:
        with self.lock:
            row = self.conn.execute("SELECT data FROM scan_cache WHERE id = 1").fetchone()
        if not row:
            return None
        try:
            return json.loads(row["data"])
        except ValueError:
            return None

    # ---- notes ----
    def set_note(self, manager: str, env: str, name: str, note: str) -> None:
        k = item_key(manager, env, name)
        with self.lock:
            if note and note.strip():
                self.conn.execute(
                    "INSERT INTO notes (manager, environment, name, note, updated_at) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(manager, environment, name) DO UPDATE SET note=excluded.note, "
                    "updated_at=excluded.updated_at", (*k, note.strip(), time.time()))
            else:
                self.conn.execute("DELETE FROM notes WHERE manager=? AND environment=? AND name=?", k)
            self.conn.commit()

    def get_note(self, manager: str, env: str, name: str) -> str | None:
        with self.lock:
            row = self.conn.execute("SELECT note FROM notes WHERE manager=? AND environment=? AND name=?",
                                    item_key(manager, env, name)).fetchone()
        return row["note"] if row else None

    def notes_map(self) -> dict[tuple[str, str, str], str]:
        with self.lock:
            rows = self.conn.execute("SELECT manager, environment, name, note FROM notes").fetchall()
        return {(r["manager"], r["environment"], r["name"]): r["note"] for r in rows}

    # ---- collections ----
    # Collections only group items inside DevShelf. Nothing here touches installed files.
    def list_collections(self) -> list[dict]:
        with self.lock:
            rows = self.conn.execute(
                "SELECT c.id, c.name, COUNT(ci.name) AS count FROM collections c "
                "LEFT JOIN collection_items ci ON ci.collection_id = c.id GROUP BY c.id ORDER BY c.name COLLATE NOCASE").fetchall()
        return [dict(r) for r in rows]

    def get_collection(self, cid: int) -> dict | None:
        with self.lock:
            row = self.conn.execute("SELECT id, name FROM collections WHERE id=?", (cid,)).fetchone()
        return dict(row) if row else None

    def create_collection(self, name: str) -> dict:
        with self.lock:
            try:
                cur = self.conn.execute("INSERT INTO collections (name, created_at) VALUES (?, ?)", (name, time.time()))
                self.conn.commit()
            except sqlite3.IntegrityError as e:
                self.conn.rollback()
                raise DuplicateName(name) from e
            return {"id": int(cur.lastrowid), "name": name, "count": 0}

    def rename_collection(self, cid: int, name: str) -> bool:
        with self.lock:
            try:
                cur = self.conn.execute("UPDATE collections SET name=? WHERE id=?", (name, cid))
                self.conn.commit()
            except sqlite3.IntegrityError as e:
                self.conn.rollback()
                raise DuplicateName(name) from e
            return cur.rowcount > 0

    def delete_collection(self, cid: int) -> bool:
        with self.lock:
            self.conn.execute("DELETE FROM collection_items WHERE collection_id=?", (cid,))
            cur = self.conn.execute("DELETE FROM collections WHERE id=?", (cid,))
            self.conn.commit()
            return cur.rowcount > 0

    def item_collection_ids(self, manager: str, env: str, name: str) -> list[int]:
        with self.lock:
            rows = self.conn.execute(
                "SELECT collection_id FROM collection_items WHERE manager=? AND environment=? AND name=? "
                "ORDER BY collection_id", item_key(manager, env, name)).fetchall()
        return [r["collection_id"] for r in rows]

    def _existing_ids(self, ids) -> set[int]:
        ids = list(set(ids))
        if not ids:
            return set()
        q = ",".join("?" * len(ids))
        return {r["id"] for r in self.conn.execute(f"SELECT id FROM collections WHERE id IN ({q})", ids)}

    def set_item_collections(self, manager: str, env: str, name: str, ids: list[int]) -> list[int]:
        k = item_key(manager, env, name)
        with self.lock:
            missing = set(ids) - self._existing_ids(ids)
            if missing:
                raise UnknownCollection(sorted(missing))
            self.conn.execute("DELETE FROM collection_items WHERE manager=? AND environment=? AND name=?", k)
            self.conn.executemany(
                "INSERT INTO collection_items (collection_id, manager, environment, name) VALUES (?,?,?,?)",
                [(cid, *k) for cid in sorted(set(ids))])
            self.conn.commit()
        return self.item_collection_ids(manager, env, name)

    def move_item(self, manager: str, env: str, name: str, from_id: int, to_id: int) -> list[int]:
        """Move = take the item out of one collection and put it in another, in one step."""
        k = item_key(manager, env, name)
        with self.lock:
            missing = {from_id, to_id} - self._existing_ids([from_id, to_id])
            if missing:
                raise UnknownCollection(sorted(missing))
            in_from = self.conn.execute(
                "SELECT 1 FROM collection_items WHERE collection_id=? AND manager=? AND environment=? AND name=?",
                (from_id, *k)).fetchone()
            if not in_from:
                raise NotInCollection(from_id)
            self.conn.execute(
                "DELETE FROM collection_items WHERE collection_id=? AND manager=? AND environment=? AND name=?",
                (from_id, *k))
            self.conn.execute(
                "INSERT OR IGNORE INTO collection_items (collection_id, manager, environment, name) VALUES (?,?,?,?)",
                (to_id, *k))
            self.conn.commit()
        return self.item_collection_ids(manager, env, name)

    def collections_map(self) -> dict[tuple[str, str, str], list[dict]]:
        with self.lock:
            rows = self.conn.execute(
                "SELECT ci.manager, ci.environment, ci.name, c.id AS cid, c.name AS cname FROM collection_items ci "
                "JOIN collections c ON c.id = ci.collection_id ORDER BY c.name COLLATE NOCASE").fetchall()
        out: dict[tuple[str, str, str], list[dict]] = {}
        for r in rows:
            out.setdefault((r["manager"], r["environment"], r["name"]), []).append({"id": r["cid"], "name": r["cname"]})
        return out

    # ---- history ----
    def add_history(self, action: str, manager: str, env: str, name: str, status: str,
                    version: str | None = None, summary: str | None = None,
                    details: str | None = None, reason: str | None = None,
                    ts: float | None = None) -> int:
        k = item_key(manager, env, name)
        with self.lock:
            cur = self.conn.execute(
                "INSERT INTO history (ts, action, manager, environment, name, version, status, summary, "
                "details, reason) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (ts or time.time(), action, *k, version, status, summary, details, reason))
            self.conn.commit()
            return int(cur.lastrowid)

    def list_history(self, limit: int = 200) -> list[dict]:
        with self.lock:
            rows = self.conn.execute(
                "SELECT id, ts, action, manager, environment, name, version, status, summary, details, reason "
                "FROM history ORDER BY ts DESC, id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def install_times(self) -> dict[tuple[str, str, str], float]:
        """Latest successful DevShelf install per item."""
        with self.lock:
            rows = self.conn.execute(
                "SELECT manager, environment, name, MAX(ts) AS ts FROM history "
                "WHERE action='install' AND status='success' GROUP BY manager, environment, name").fetchall()
        return {(r["manager"], r["environment"], r["name"]): r["ts"] for r in rows}

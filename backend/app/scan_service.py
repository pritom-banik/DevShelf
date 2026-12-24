"""Background scanning, caching and turning raw scan results into API items."""
from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from typing import Callable

from . import scanners as scanners_mod
from .dates import resolve_install_date, resolve_last_used
from .db import Database
from .models import Item, item_key
from .validation import is_removable


def finalize(items: list[Item], db: Database) -> list[dict]:
    hist = db.install_times()
    out, seen = [], set()
    for it in items:
        if it.id in seen:
            continue
        seen.add(it.id)
        if it.status == "installed":
            it.installed_at, it.installed_confidence = resolve_install_date(
                hist.get(it.key), it.recorded_install_time, it.file_time)
        else:
            it.installed_at, it.installed_confidence = None, "unknown"
        it.last_used_at, it.last_used_confidence = resolve_last_used(None)
        it.removable = it.status == "installed" and is_removable(it.manager, it.name)
        out.append(it.to_dict())
    return out


class ScanService:
    def __init__(self, db: Database, scanner_factory: Callable | None = None, timeout: float = 180.0):
        self.db = db
        self.scanner_factory = scanner_factory or scanners_mod.default_scanners
        self.timeout = timeout
        self._lock = threading.Lock()
        self._running = False
        self._started_at: float | None = None
        self._last_error: str | None = None
        self._cache: dict | None = db.load_scan()

    @property
    def running(self) -> bool:
        return self._running

    def status(self) -> dict:
        return {
            "scanning": self._running,
            "started_at": self._started_at,
            "scanned_at": (self._cache or {}).get("scanned_at"),
            "has_results": self._cache is not None,
            "last_error": self._last_error,
        }

    def latest(self) -> dict | None:
        return self._cache

    def start(self) -> bool:
        with self._lock:
            if self._running:
                return False
            self._running = True
            self._started_at = time.time()
        threading.Thread(target=self._work, name="devshelf-scan", daemon=True).start()
        return True

    def run_sync(self) -> dict:
        with self._lock:
            if self._running:
                raise RuntimeError("scan already running")
            self._running = True
            self._started_at = time.time()
        self._work()
        return self._cache or {}

    def _work(self) -> None:
        try:
            items, reports = scanners_mod.run_all(self.scanner_factory(), timeout=self.timeout)
            payload = {
                "scanned_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "items": finalize(items, self.db),
                "scanners": [r.to_dict() for r in reports],
            }
            self.db.save_scan(payload)
            self._cache = payload
            self._last_error = None
        except Exception as e:  # noqa: BLE001
            self._last_error = f"{type(e).__name__}: {e}"
        finally:
            self._running = False

    def items_with_user_data(self) -> list[dict]:
        if not self._cache:
            return []
        notes = self.db.notes_map()
        cols = self.db.collections_map()
        out = []
        for it in self._cache.get("items", []):
            k = item_key(it["manager"], it["environment"], it["name"])
            mine = cols.get(k, [])
            out.append({**it, "note": notes.get(k), "collections": [c["name"] for c in mine],
                        "collection_ids": [c["id"] for c in mine]})
        return out

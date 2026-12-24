"""Item model and the stable key used for notes, collections and history."""
from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from typing import Any

KINDS = ("language", "compiler", "tool", "library", "extension")
CONFIDENCE = ("known", "estimated", "unknown")


def canonical_name(manager: str, name: str) -> str:
    n = (name or "").strip()
    if manager == "pip":
        # PEP 503 normalisation: Flask_SQLAlchemy == flask-sqlalchemy
        return re.sub(r"[-_.]+", "-", n).lower()
    return n.lower()


def normalize_env(env: str | None) -> str:
    # Windows paths are case-insensitive; store one spelling.
    return (env or "").strip().replace("/", "\\").lower()


def item_key(manager: str, env: str | None, name: str) -> tuple[str, str, str]:
    m = (manager or "").strip().lower()
    return (m, normalize_env(env), canonical_name(m, name))


def item_id(manager: str, env: str | None, name: str) -> str:
    raw = "|".join(item_key(manager, env, name))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


@dataclass
class Item:
    name: str
    kind: str
    manager: str
    environment: str = ""
    version: str | None = None
    location: str | None = None
    size: int | None = None
    description: str | None = None
    docs_url: str | None = None
    installed_at: str | None = None
    installed_confidence: str = "unknown"
    last_used_at: str | None = None
    last_used_confidence: str = "unknown"
    removable: bool = False
    status: str = "installed"  # installed | not_installed | error
    requires: list[str] = field(default_factory=list)
    required_by: list[str] = field(default_factory=list)
    is_dev: bool = True  # winget only: is it programming-related?
    extra: dict[str, Any] = field(default_factory=dict)
    # Internal raw timestamps (epoch seconds), turned into dates + confidence later.
    file_time: float | None = None
    recorded_install_time: float | None = None

    @property
    def key(self) -> tuple[str, str, str]:
        return item_key(self.manager, self.environment, self.name)

    @property
    def id(self) -> str:
        return item_id(self.manager, self.environment, self.name)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("file_time", None)
        d.pop("recorded_install_time", None)
        d["id"] = self.id
        return d

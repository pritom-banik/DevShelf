"""VS Code extensions, read from ~/.vscode/extensions/extensions.json (with install timestamps)."""
from __future__ import annotations

import json
import os

from .. import runner
from ..models import Item
from .base import NotAvailable, ScannerError, dir_size, file_ctime


def extensions_dir() -> str:
    return os.environ.get("VSCODE_EXTENSIONS") or os.path.join(os.path.expanduser("~"), ".vscode", "extensions")


def _read_json(path: str):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _localized(value, folder: str):
    if isinstance(value, str) and value.startswith("%") and value.endswith("%"):
        nls = _read_json(os.path.join(folder, "package.nls.json")) or {}
        v = nls.get(value.strip("%"))
        if isinstance(v, dict):
            v = v.get("message")
        return v if isinstance(v, str) else None
    return value if isinstance(value, str) else None


def parse_vscode_extensions(data: list, ext_dir: str, obsolete: dict | None = None,
                            with_size: bool = True) -> list[Item]:
    obsolete = obsolete or {}
    items = []
    for e in data or []:
        try:
            ext_id = e["identifier"]["id"]
        except (KeyError, TypeError):
            continue
        rel = e.get("relativeLocation")
        loc = (e.get("location") or {}).get("fsPath") if isinstance(e.get("location"), dict) else None
        folder = os.path.join(ext_dir, rel) if rel else loc
        if not folder or not os.path.isdir(folder) or (rel and obsolete.get(rel)):
            continue
        pkg = _read_json(os.path.join(folder, "package.json")) or {}
        meta = e.get("metadata") or {}
        ts = meta.get("installedTimestamp")
        items.append(Item(
            name=ext_id, kind="extension", manager="vscode", environment="user",
            version=e.get("version") or pkg.get("version"), location=folder,
            size=dir_size(folder) if with_size else None,
            description=_localized(pkg.get("description"), folder),
            docs_url=f"https://marketplace.visualstudio.com/items?itemName={ext_id}",
            recorded_install_time=(ts / 1000.0) if isinstance(ts, (int, float)) else None,
            file_time=file_ctime(folder),
            requires=list(pkg.get("extensionDependencies") or []),
            extra={"display_name": _localized(pkg.get("displayName"), folder)},
        ))
    lower = {i.name.lower(): i for i in items}
    for i in items:
        for dep in i.requires:
            if dep.lower() in lower:
                lower[dep.lower()].required_by.append(i.name)
    return items


def parse_list_extensions(text: str) -> list[Item]:
    items = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or "@" not in line:
            continue
        ext_id, _, ver = line.rpartition("@")
        items.append(Item(name=ext_id, kind="extension", manager="vscode", environment="user",
                          version=ver or None,
                          docs_url=f"https://marketplace.visualstudio.com/items?itemName={ext_id}"))
    return items


def scan_vscode() -> list[Item]:
    d = extensions_dir()
    data = _read_json(os.path.join(d, "extensions.json"))
    if isinstance(data, list):
        obsolete = _read_json(os.path.join(d, ".obsolete")) or {}
        return parse_vscode_extensions(data, d, obsolete if isinstance(obsolete, dict) else {})
    code = runner.resolve("code")
    if code is None:
        raise NotAvailable("VS Code is not installed")
    res = runner.run(code, ["--list-extensions", "--show-versions"], timeout=45)
    if not res.ok:
        raise ScannerError(res.error or "VS Code did not respond")
    return parse_list_extensions(res.stdout)

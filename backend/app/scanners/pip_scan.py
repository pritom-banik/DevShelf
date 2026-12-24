"""pip packages of one global Python, read from installed metadata (not pip's text)."""
from __future__ import annotations

import json
import re
from collections import defaultdict

from .. import runner
from ..models import Item, canonical_name
from .base import ScannerError

# Runs inside the target Python. Uses only the standard library.
PIP_SCRIPT = r'''
import json, os, sys
from importlib import metadata
out, seen = [], set()
for d in metadata.distributions():
    try:
        name = d.metadata.get("Name")
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        files = d.files
        size = 0 if files else None  # no RECORD file: size unknown, not zero
        for f in (files or []):
            try: size += os.path.getsize(d.locate_file(f))
            except OSError: pass
        p = getattr(d, "_path", None)
        info_dir = str(p) if p else None
        ctime = None
        if info_dir:
            try: ctime = os.stat(info_dir).st_ctime
            except OSError: pass
        out.append({"name": name, "version": d.version, "summary": d.metadata.get("Summary"),
            "home": d.metadata.get("Home-page"), "urls": d.metadata.get_all("Project-URL") or [],
            "requires": d.requires or [], "size": size, "ctime": ctime,
            "location": str(d.locate_file("")), "installer": (d.read_text("INSTALLER") or "").strip()})
    except Exception:
        pass
print(json.dumps({"executable": sys.executable, "version": sys.version.split()[0], "packages": out}))
'''

_REQ_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


def parse_requirement(req: str) -> tuple[str | None, bool]:
    """Return (name, optional). Requirements behind an `extra ==` marker are optional."""
    m = _REQ_NAME.match(req or "")
    if not m:
        return None, False
    marker = req.split(";", 1)[1] if ";" in req else ""
    return m.group(1), "extra" in marker


def pick_docs_url(urls: list[str], home: str | None, name: str) -> str:
    parsed = []
    for u in urls or []:
        label, _, link = u.partition(",")
        parsed.append((label.strip().lower(), link.strip()))
    for wants in (("documentation", "docs"), ("homepage", "home")):
        for label, link in parsed:
            if any(w in label for w in wants) and link.startswith("http"):
                return link
    if home and home.startswith("http"):
        return home
    for _, link in parsed:
        if link.startswith("http"):
            return link
    return f"https://pypi.org/project/{name}/"


def parse_pip_metadata(raw: str, env: str) -> list[Item]:
    try:
        line = [ln for ln in raw.splitlines() if ln.strip().startswith("{")][-1]
        data = json.loads(line)
    except (IndexError, ValueError) as e:
        raise ScannerError(f"could not read package metadata: {e}") from e
    pkgs = data.get("packages") or []
    required_by: dict[str, set[str]] = defaultdict(set)
    requires: dict[str, list[str]] = {}
    for p in pkgs:
        deps = []
        for r in p.get("requires") or []:
            dep, optional = parse_requirement(r)
            if dep and not optional:
                deps.append(dep)
                required_by[canonical_name("pip", dep)].add(p["name"])
        requires[p["name"]] = sorted(set(deps), key=str.lower)

    items = []
    for p in pkgs:
        name = p["name"]
        items.append(Item(
            name=name, kind="library", manager="pip", environment=env,
            version=p.get("version"), location=p.get("location"), size=p.get("size"),
            description=p.get("summary") or None,
            docs_url=pick_docs_url(p.get("urls") or [], p.get("home"), name),
            requires=requires.get(name, []),
            required_by=sorted(required_by.get(canonical_name("pip", name), set()), key=str.lower),
            file_time=p.get("ctime"),
            extra={"python_version": data.get("version"), "installer": p.get("installer") or None},
        ))
    return items


def scan_pip(python_exe: str) -> list[Item]:
    res = runner.run(runner.Launcher([python_exe, "-E", "-c", PIP_SCRIPT], path=python_exe), timeout=90)
    if not res.ok:
        raise ScannerError(res.error or "python did not respond")
    return parse_pip_metadata(res.stdout, python_exe)

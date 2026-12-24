"""Python interpreters (via the py launcher, plus other pythons on PATH)."""
from __future__ import annotations

import json
import os
import re

from .. import runner
from ..models import Item
from .base import file_ctime

PY_INFO = (
    "import json,sys;print(json.dumps({'executable':sys.executable,"
    "'version':sys.version.split()[0],'base_prefix':sys.base_prefix,'prefix':sys.prefix}))"
)

# New install manager:  -V:3.14[-64] *   C:\...\python.exe
# Older launcher:       -V:3.12 *        C:\...  or  -3.12-64 *  C:\...
_PY_LINE = re.compile(r"^\s*-(?:V:)?(?P<tag>\d[^\s*]*)\s+(?P<default>\*\s+)?(?P<path>\S.*?)\s*$")


def parse_py_launcher_list(text: str) -> list[dict]:
    out = []
    for line in (text or "").splitlines():
        m = _PY_LINE.match(line)
        if not m:
            continue
        path = m.group("path").strip()
        if not re.search(r"(^[A-Za-z]:\\|^\\\\|^/)", path):  # must look like a path
            continue
        tag = re.sub(r"\[.*?\]", "", m.group("tag"))
        out.append({"tag": tag, "path": path, "default": bool(m.group("default"))})
    return out


def _probe(exe: str) -> dict | None:
    res = runner.run(runner.Launcher([exe, "-E", "-c", PY_INFO], path=exe), timeout=15)
    if not res.ok:
        return None
    try:
        line = [ln for ln in res.stdout.splitlines() if ln.strip().startswith("{")][-1]
        return json.loads(line)
    except (IndexError, ValueError):
        return None


def scan_pythons() -> list[Item]:
    candidates: list[tuple[str, str, dict]] = []  # (path, source, launcher-info)
    py = runner.resolve("py")
    if py is not None:
        res = runner.run(py, ["-0p"], timeout=15)
        for entry in parse_py_launcher_list(res.output):
            candidates.append((entry["path"], "py launcher", entry))
    for exe in runner.find_all_on_path("python"):
        if "windowsapps" in exe.lower():  # Microsoft Store alias stubs
            continue
        candidates.append((exe, "PATH", {}))

    items: list[Item] = []
    seen: set[str] = set()
    for path, source, entry in candidates:
        if not os.path.isfile(path):
            continue
        info = _probe(path)
        if info is None:
            continue
        key = os.path.normcase(os.path.normpath(info.get("base_prefix") or path))
        if key in seen:
            continue
        seen.add(key)
        exe = info.get("executable") or path
        items.append(Item(
            name="Python", kind="language", manager="system", environment=exe,
            version=info.get("version"), location=exe, file_time=file_ctime(exe),
            docs_url="https://docs.python.org/3/", description="Python interpreter",
            extra={"tool_key": "python", "source": source, "launcher_tag": entry.get("tag"),
                   "default": entry.get("default", False), "base_prefix": info.get("base_prefix")},
        ))
    if not items:
        items.append(Item(name="Python", kind="language", manager="system", environment="system",
                          status="not_installed", docs_url="https://docs.python.org/3/",
                          description="Python interpreter", extra={"tool_key": "python"}))
    return items

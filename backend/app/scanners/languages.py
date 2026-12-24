"""Languages, compilers and Git (everything except Python)."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .. import runner
from ..models import Item
from .base import file_ctime


@dataclass(frozen=True)
class ToolSpec:
    key: str
    name: str
    program: str
    args: tuple[str, ...]
    kind: str
    regex: str | None
    docs: str
    description: str


SPECS: tuple[ToolSpec, ...] = (
    ToolSpec("node", "Node.js", "node", ("-v",), "language", r"v?(\d+\.\d+\.\d+)",
             "https://nodejs.org/docs/latest/api/", "JavaScript runtime"),
    ToolSpec("java", "Java", "java", ("-version",), "language", r'version "([^"]+)"',
             "https://docs.oracle.com/en/java/", "Java runtime / JDK"),
    ToolSpec("gcc", "GCC", "gcc", ("--version",), "compiler", None,
             "https://gcc.gnu.org/onlinedocs/", "GNU C compiler"),
    ToolSpec("gpp", "G++", "g++", ("--version",), "compiler", None,
             "https://gcc.gnu.org/onlinedocs/", "GNU C++ compiler"),
    ToolSpec("clang", "Clang", "clang", ("--version",), "compiler", r"clang version (\S+)",
             "https://clang.llvm.org/docs/", "LLVM C/C++ compiler"),
    ToolSpec("dotnet", ".NET SDK", "dotnet", ("--version",), "language", r"(\d+\.\d+\.\d+\S*)",
             "https://learn.microsoft.com/dotnet/", ".NET SDK (C#, F#)"),
    ToolSpec("go", "Go", "go", ("version",), "language", r"go(\d+\.\d+(?:\.\d+)?)",
             "https://go.dev/doc/", "Go programming language"),
    ToolSpec("rust", "Rust", "rustc", ("--version",), "language", r"rustc (\S+)",
             "https://doc.rust-lang.org/", "Rust compiler"),
    ToolSpec("php", "PHP", "php", ("-v",), "language", r"PHP (\d\S*)",
             "https://www.php.net/docs.php", "PHP interpreter"),
    ToolSpec("ruby", "Ruby", "ruby", ("-v",), "language", r"ruby (\d\S*)",
             "https://www.ruby-lang.org/en/documentation/", "Ruby interpreter"),
    ToolSpec("git", "Git", "git", ("--version",), "tool", r"git version (\S+)",
             "https://git-scm.com/doc", "Version control"),
)

_VERSIONISH = re.compile(r"\d+\.\d+(?:\.\d+)*")


def parse_version(text: str, regex: str | None) -> str | None:
    text = text or ""
    if regex:
        m = re.search(regex, text)
        if m:
            return m.group(1)
    first = next((ln for ln in text.splitlines() if ln.strip()), "")
    found = _VERSIONISH.findall(first)
    return found[-1] if found else None


def scan_tool(spec: ToolSpec) -> list[Item]:
    base = dict(name=spec.name, kind=spec.kind, manager="system", environment="system",
                docs_url=spec.docs, description=spec.description, extra={"tool_key": spec.key})
    launcher = runner.resolve(spec.program)
    if launcher is None:
        return [Item(status="not_installed", **base)]
    res = runner.run(launcher, list(spec.args), timeout=15)
    version = parse_version(res.output, spec.regex)
    item = Item(version=version, location=launcher.path, file_time=file_ctime(launcher.path), **base)
    if version is None:
        item.status = "error"
        item.extra["error"] = res.error or "could not read version"
    return [item]

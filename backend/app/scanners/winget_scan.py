"""winget packages. winget has no JSON list output, so its table is parsed carefully:
progress spinners (\r), ANSI codes, truncated cells (…), and wide characters."""
from __future__ import annotations

import re
import unicodedata

from .. import runner
from ..models import Item
from .base import NotAvailable, ScannerError

_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_SEP = re.compile(r"^-{10,}$")
KNOWN_SOURCES = {"winget", "msstore"}

DEV_WORDS = {
    "python", "node", "nodejs", "git", "github", "gitkraken", "jdk", "openjdk", "temurin", "java",
    "zulu", "corretto", "gcc", "mingw", "msys2", "llvm", "clang", "cmake", "golang", "rust",
    "rustup", "ruby", "php", "dotnet", "postman", "docker", "notepad++", "sublime", "anaconda",
    "miniconda", "conda", "arduino", "mysql", "postgresql", "sqlite", "mongodb", "xampp", "neovim",
    "vim", "eclipse", "netbeans", "codeblocks", "rstudio", "julia", "putty", "winscp", "filezilla",
    "powershell", "ninja", "nvm", "yarn", "pnpm", "bun", "deno", "flutter", "dart", "kotlin",
    "scala", "gradle", "maven", "godot", "terraform", "vagrant", "virtualbox", "matlab", "octave",
    "miktex", "pandoc", "insomnia", "dbeaver", "heidisql", "wireshark", "vscode", "vscodium",
    "jetbrains", "intellij", "pycharm", "webstorm", "clion", "rider", "goland", "phpstorm",
    "cursor", "zed", "windsurf", "wsl", "ubuntu", "make", "msvc", "buildtools", "vcredist",
    "nasm", "qt", "unity", "devcpp", "dev-c++", "gpg4win", "openssh", "curl", "jq", "ollama",
}
DEV_PHRASES = (
    "visual studio", "android studio", "windows terminal", "windows sdk", ".net sdk",
    "go programming", "code::blocks", "git for windows", "microsoft.dotnet", "golang.go",
    "microsoft.visualstudio", "build tools", "sql server", "dev home",
)


def is_dev_package(name: str, pkg_id: str) -> bool:
    text = f"{name} {pkg_id}".lower()
    if any(p in text for p in DEV_PHRASES):
        return True
    tokens = set(re.split(r"[^a-z0-9+#]+", text))
    tokens |= set(re.split(r"[\s]+", text))
    return bool(tokens & DEV_WORDS)


def _w(ch: str) -> int:
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def _word_starts(line: str) -> list[tuple[int, str]]:
    starts, col, prev_space, cur, cur_start = [], 0, True, "", 0
    for ch in line:
        if not ch.isspace() and prev_space:
            if cur:
                starts.append((cur_start, cur))
            cur, cur_start = "", col
        if not ch.isspace():
            cur += ch
        prev_space = ch.isspace()
        col += _w(ch)
    if cur:
        starts.append((cur_start, cur))
    return starts


def _slice(line: str, start: int, end: int | None) -> str:
    out, col = [], 0
    for ch in line:
        if col >= start and (end is None or col < end):
            out.append(ch)
        col += _w(ch)
    return "".join(out).strip()


def _clean_lines(text: str) -> list[str]:
    lines = []
    for raw in (text or "").split("\n"):
        line = _ANSI.sub("", raw.rstrip("\r").split("\r")[-1])  # keep what a spinner left last
        lines.append(line.rstrip())
    return lines


def parse_winget_list(text: str) -> list[dict]:
    lines = _clean_lines(text)
    sep_i = next((i for i, l in enumerate(lines) if i > 0 and _SEP.match(l.strip())), None)
    if sep_i is None:
        raise ScannerError("could not find the winget table header")
    header = lines[sep_i - 1]
    cols = _word_starts(header)
    if len(cols) < 3:
        raise ScannerError("unexpected winget table header")
    starts = [c for c, _ in cols]
    words = [w.lower() for _, w in cols]
    rows = []
    for line in lines[sep_i + 1:]:
        if not line.strip():
            continue
        cells = [_slice(line, s, starts[i + 1] if i + 1 < len(starts) else None)
                 for i, s in enumerate(starts)]
        if len(cells) < 3 or not cells[1] or not cells[0]:
            continue
        name, pkg_id, version = cells[0], cells[1], cells[2]
        available = source = None
        if len(cells) >= 5:
            available, source = cells[3] or None, cells[4] or None
        elif len(cells) == 4:
            if words[3] == "source" or cells[3].lower() in KNOWN_SOURCES:
                source = cells[3] or None
            else:
                available = cells[3] or None
        rows.append({
            "name": name, "id": pkg_id, "version": version or None, "available": available,
            "source": source, "truncated": any("…" in c for c in cells),
        })
    return rows


def scan_winget() -> list[Item]:
    launcher = runner.resolve("winget")
    if launcher is None:
        raise NotAvailable("winget is not installed")
    res = runner.run(launcher, ["list", "--disable-interactivity"], timeout=90)
    try:
        rows = parse_winget_list(res.stdout)
    except ScannerError:
        low = res.output.lower()
        if "agreement" in low:
            raise ScannerError("winget needs its source agreements accepted once before it can list "
                               "packages. DevShelf will not accept them for you.")
        raise ScannerError(res.error or "could not read winget output")
    items = []
    for r in rows:
        items.append(Item(
            name=r["name"].rstrip("…").strip() or r["id"], kind="tool", manager="winget",
            environment="system", version=r["version"], is_dev=is_dev_package(r["name"], r["id"]),
            extra={"winget_id": r["id"], "available": r["available"], "source": r["source"],
                   "truncated": r["truncated"]},
        ))
    return items

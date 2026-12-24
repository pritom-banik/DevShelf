"""Global npm packages, read from each package's package.json."""
from __future__ import annotations

import json
import os
import re
from collections import defaultdict

from .. import runner
from ..models import Item
from .base import NotAvailable, dir_size, file_ctime


def _repo_url(repo) -> str | None:
    url = repo.get("url") if isinstance(repo, dict) else repo
    if not isinstance(url, str):
        return None
    url = re.sub(r"^git\+", "", url.strip())
    url = re.sub(r"^git://", "https://", url)
    url = re.sub(r"^ssh://git@", "https://", url)
    url = re.sub(r"\.git$", "", url)
    if re.match(r"^github:", url):
        url = "https://github.com/" + url.split(":", 1)[1]
    return url if url.startswith("http") else None


def parse_npm_package(pkg: dict, folder: str, bundled: bool = False) -> Item:
    name = pkg.get("name") or os.path.basename(folder)
    home = pkg.get("homepage") if isinstance(pkg.get("homepage"), str) else None
    docs = home if home and home.startswith("http") else _repo_url(pkg.get("repository"))
    deps = pkg.get("dependencies") if isinstance(pkg.get("dependencies"), dict) else {}
    desc = pkg.get("description") if isinstance(pkg.get("description"), str) else None
    return Item(
        name=name, kind="library", manager="npm", environment="global",
        version=pkg.get("version"), location=folder, description=desc or None,
        docs_url=docs or f"https://www.npmjs.com/package/{name}",
        requires=sorted(deps.keys()), file_time=file_ctime(folder),
        extra={"bundled_with_node": bundled},
    )


def _package_dirs(root: str):
    try:
        entries = sorted(os.listdir(root))
    except OSError:
        return
    for e in entries:
        if e.startswith("."):
            continue
        full = os.path.join(root, e)
        if e.startswith("@") and os.path.isdir(full):
            for sub in sorted(os.listdir(full)):
                yield os.path.join(full, sub)
        elif os.path.isdir(full):
            yield full


def read_global_dir(root: str, bundled: bool = False, with_size: bool = True) -> list[Item]:
    items = []
    for folder in _package_dirs(root):
        pj = os.path.join(folder, "package.json")
        try:
            with open(pj, encoding="utf-8") as f:
                pkg = json.load(f)
        except (OSError, ValueError):
            continue
        item = parse_npm_package(pkg, folder, bundled)
        if with_size:
            item.size = dir_size(folder)
        items.append(item)
    return items


def link_required_by(items: list[Item]) -> None:
    names = {i.name for i in items}
    rb: dict[str, set[str]] = defaultdict(set)
    for i in items:
        for d in i.requires:
            if d in names:
                rb[d].add(i.name)
    for i in items:
        i.required_by = sorted(rb.get(i.name, set()))


def scan_npm() -> list[Item]:
    npm = runner.resolve("npm")
    node = runner.which("node")
    if npm is None and node is None:
        raise NotAvailable("npm is not installed")
    roots: list[tuple[str, bool]] = []
    if npm is not None:
        res = runner.run(npm, ["root", "-g"], timeout=30)
        root = res.stdout.strip().splitlines()[-1].strip() if res.ok and res.stdout.strip() else ""
        if root:
            roots.append((root, False))
    appdata = os.environ.get("APPDATA")
    if appdata:
        roots.append((os.path.join(appdata, "npm", "node_modules"), False))
    if node:  # npm and corepack ship inside the Node.js folder
        roots.append((os.path.join(os.path.dirname(node), "node_modules"), True))

    items: list[Item] = []
    seen_roots, seen_names = set(), set()
    for root, bundled in roots:
        key = os.path.normcase(os.path.abspath(root))
        if key in seen_roots or not os.path.isdir(root):
            continue
        seen_roots.add(key)
        for item in read_global_dir(root, bundled):
            if item.name in seen_names:
                continue
            seen_names.add(item.name)
            items.append(item)
    link_required_by(items)
    return items

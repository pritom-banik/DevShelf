"""Run all scanners in parallel. Each has its own timeout; one failure never breaks the others."""
from __future__ import annotations

import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import asdict, dataclass
from typing import Callable

from ..models import Item
from .base import NotAvailable
from .languages import SPECS, scan_tool
from .npm_scan import scan_npm
from .pip_scan import scan_pip
from .python import scan_pythons
from .vscode_scan import scan_vscode
from .winget_scan import scan_winget

ScanFn = Callable[[], list[Item]]


@dataclass
class ScannerReport:
    name: str
    status: str  # ok | not_installed | error | timeout
    message: str | None
    count: int
    seconds: float

    def to_dict(self):
        return asdict(self)


def default_scanners() -> list[tuple[str, ScanFn]]:
    out: list[tuple[str, ScanFn]] = [("Python", scan_pythons)]
    for spec in SPECS:
        out.append((spec.name, lambda s=spec: scan_tool(s)))
    out += [("npm (global)", scan_npm), ("winget", scan_winget), ("VS Code extensions", scan_vscode)]
    return out


def pip_scanners(python_items: list[Item]) -> list[tuple[str, ScanFn]]:
    out = []
    live = [p for p in python_items if p.status == "installed" and p.environment]
    versions = [p.version for p in live]
    for p in live:
        if p.version and versions.count(p.version) == 1:
            label = f"pip (Python {p.version})"
        else:
            label = f"pip (Python {p.version or '?'} at {p.environment})"
        out.append((label, lambda exe=p.environment: scan_pip(exe)))
    return out


def _run_one(name: str, fn: ScanFn) -> tuple[list[Item], ScannerReport]:
    t0 = time.monotonic()
    try:
        items = fn() or []
        return items, ScannerReport(name, "ok", None, len(items), round(time.monotonic() - t0, 2))
    except NotAvailable as e:
        return [], ScannerReport(name, "not_installed", str(e), 0, round(time.monotonic() - t0, 2))
    except Exception as e:  # noqa: BLE001 - isolate every scanner
        return [], ScannerReport(name, "error", f"{type(e).__name__}: {e}", 0,
                                 round(time.monotonic() - t0, 2))


def run_all(scanners: list[tuple[str, ScanFn]] | None = None,
            pip_factory: Callable[[list[Item]], list[tuple[str, ScanFn]]] = pip_scanners,
            timeout: float = 180.0) -> tuple[list[Item], list[ScannerReport]]:
    scanners = scanners if scanners is not None else default_scanners()
    deadline = time.monotonic() + timeout
    items: list[Item] = []
    reports: list[ScannerReport] = []
    pool = ThreadPoolExecutor(max_workers=12, thread_name_prefix="scan")
    pending = {pool.submit(_run_one, n, f): n for n, f in scanners}
    try:
        while pending:
            left = deadline - time.monotonic()
            if left <= 0:
                break
            done, _ = wait(pending, timeout=left, return_when=FIRST_COMPLETED)
            for fut in done:
                name = pending.pop(fut)
                found, rep = fut.result()
                items.extend(found)
                reports.append(rep)
                if name == "Python":  # pip depends on which Pythons exist
                    for pn, pf in pip_factory(found):
                        pending[pool.submit(_run_one, pn, pf)] = pn
        for fut, name in pending.items():
            fut.cancel()
            reports.append(ScannerReport(name, "timeout", f"did not finish within {timeout:.0f}s", 0,
                                         round(timeout, 2)))
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    order = {n: i for i, (n, _) in enumerate(scanners)}
    reports.sort(key=lambda r: (order.get(r.name, len(order)), r.name))
    return items, reports

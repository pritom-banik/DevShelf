"""Install / uninstall for pip and global npm only.

Fixed actions; the frontend never sends commands. Every value is validated, commands
are argument lists (shell=False), and only one action runs at a time.
"""
from __future__ import annotations

import os
import re
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Callable

from . import runner
from .db import Database
from .models import canonical_name, item_key
from .validation import is_protected, is_valid_package_name

VERSION_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z.+!_-]{0,63}$")
MAX_LOG = 3000
ACTION_TIMEOUT = 900.0


class ActionRefused(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


@dataclass
class Job:
    id: str
    action: str  # install | uninstall
    manager: str
    environment: str
    name: str
    version: str | None
    reason: str | None
    target_label: str
    status: str = "running"  # running | success | failed
    started_at: float = field(default_factory=time.time)
    finished_at: float | None = None
    summary: str | None = None
    command: list[str] = field(default_factory=list)
    log: list[str] = field(default_factory=list)
    returncode: int | None = None
    rescan: str = "pending"  # pending | running | done | skipped

    def public(self) -> dict:
        d = asdict(self)
        d["log"] = "\n".join(self.log)
        return d


# Plain-English explanations for common failures, checked in order.
FAILURE_HINTS: list[tuple[str, str]] = [
    (r"externally-managed-environment", "This Python is managed by another tool (for example MSYS2) and does not allow pip installs. Pick a different Python."),
    (r"No matching distribution found|Could not find a version that satisfies", "pip could not find a version of this package that works with this Python version."),
    (r"Failed to establish a new connection|getaddrinfo failed|ENOTFOUND|EAI_AGAIN|network|ETIMEDOUT|Read timed out", "Could not reach the internet. Check your connection and try again."),
    (r"Permission denied|EACCES|EPERM|Access is denied|WinError 5", "Windows blocked the change because a file is in use or needs admin rights. Close programs that may be using it and try again."),
    (r"Microsoft Visual C\+\+ .* is required|error: subprocess-exited-with-error|Failed building wheel", "The package needs to be compiled and the build failed. A version with ready-made files may not exist for this Python yet."),
    (r"E404|404 Not Found", "The package was not found on the registry."),
    (r"not installed|WARNING: Skipping", "The package was not installed there, so there was nothing to remove."),
]


def explain_failure(log: str, error: str | None) -> str:
    if error and "timed out" in error:
        return "This took too long and was stopped. Nothing else was changed by DevShelf."
    for pattern, text in FAILURE_HINTS:
        if re.search(pattern, log, re.IGNORECASE):
            return text
    return "Something went wrong. Open the technical details to see what the package manager said."


class ActionManager:
    def __init__(self, db: Database, service, lookup_fn: Callable[[str, str], dict], demo: bool = False):
        self.demo = demo
        self.db = db
        self.service = service
        self.lookup_fn = lookup_fn
        self._lock = threading.Lock()
        self._current: Job | None = None
        self._jobs: dict[str, Job] = {}

    # ---- state ----
    @property
    def busy(self) -> bool:
        return self._current is not None and self._current.status == "running"

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def latest(self) -> Job | None:
        return self._current

    # ---- validation helpers ----
    def _scan_items(self) -> list[dict]:
        return (self.service.latest() or {}).get("items", [])

    def _python(self, exe: str) -> dict:
        for it in self._scan_items():
            if (it["manager"] == "system" and it.get("extra", {}).get("tool_key") == "python"
                    and it["status"] == "installed" and item_key("x", it["environment"], "x") == item_key("x", exe, "x")):
                return it
        raise ActionRefused("Pick one of the Pythons that DevShelf found on this PC.", 422)

    def _find_item(self, manager: str, env: str, name: str) -> dict | None:
        k = item_key(manager, env, name)
        for it in self._scan_items():
            if item_key(it["manager"], it["environment"], it["name"]) == k:
                return it
        return None

    def _launcher(self, manager: str, python_exe: str | None) -> runner.Launcher:
        if self.demo:  # never look up or run real programs in demo mode
            return runner.Launcher([python_exe or "python", "-m", "pip"] if manager == "pip" else ["npm"], path="demo")
        if manager == "pip":
            assert python_exe
            return runner.Launcher([python_exe, "-m", "pip"], path=python_exe)
        npm = runner.resolve("npm")
        if npm is None:
            raise ActionRefused("npm was not found on this PC.", 409)
        return npm

    # ---- public actions ----
    def install(self, manager: str, name: str, version: str | None, reason: str, python_exe: str | None) -> Job:
        if manager not in ("pip", "npm"):
            raise ActionRefused("DevShelf can only install pip and global npm packages.")
        if not is_valid_package_name(manager, name):
            raise ActionRefused("That is not a valid package name.", 422)
        if version is not None and not VERSION_RE.fullmatch(version):
            raise ActionRefused("That is not a valid version.", 422)
        reason = (reason or "").strip()
        if not reason:
            raise ActionRefused("Please say why you need this package.", 422)
        if len(reason) > 2000:
            raise ActionRefused("The reason is too long (2000 characters at most).", 422)
        info = self.lookup_fn(manager, name)  # must exist on the registry, exactly
        if canonical_name(manager, info["name"]) != canonical_name(manager, name):
            raise ActionRefused("The registry returned a different package name.", 409)
        name = info["name"]
        version = version or info.get("version")
        if version is not None and not VERSION_RE.fullmatch(version):
            raise ActionRefused("The registry returned an unusual version.", 409)

        if manager == "pip":
            py = self._python(python_exe or "")
            env, label = py["environment"], f"Python {py.get('version') or ''}".strip()
            spec = f"{name}=={version}" if version else name
            args = ["install", "--disable-pip-version-check", "--no-input", spec]
            launcher = self._launcher("pip", env)
        else:
            env, label = "global", "global npm"
            spec = f"{name}@{version}" if version else name
            args = ["install", "-g", "--no-audit", "--no-fund", spec]
            launcher = self._launcher("npm", None)
        return self._start("install", manager, env, name, version, reason, label, launcher, args)

    def uninstall(self, manager: str, env: str, name: str) -> Job:
        if manager not in ("pip", "npm"):
            raise ActionRefused("DevShelf can only remove pip and global npm packages. "
                                "Other tools are view-only.")
        if not is_valid_package_name(manager, name):
            raise ActionRefused("That is not a valid package name.", 422)
        if is_protected(manager, name):
            raise ActionRefused(f"{name} is protected: {manager} needs it to work, so DevShelf will not remove it.", 403)
        it = self._find_item(manager, env, name)
        if it is None or it["status"] != "installed":
            raise ActionRefused("That package is not in the latest scan. Try Rescan first.", 404)
        if it.get("extra", {}).get("bundled_with_node"):
            raise ActionRefused("This package ships with Node.js and cannot be removed here.", 403)
        if manager == "pip":
            py = self._python(env)
            label = f"Python {py.get('version') or ''}".strip()
            launcher = self._launcher("pip", py["environment"])
            args = ["uninstall", "--disable-pip-version-check", "-y", it["name"]]
        else:
            label = "global npm"
            launcher = self._launcher("npm", None)
            args = ["uninstall", "-g", it["name"]]
        return self._start("uninstall", manager, it["environment"], it["name"], it.get("version"), None,
                           label, launcher, args)

    # ---- running ----
    def _start(self, action, manager, env, name, version, reason, label, launcher, args) -> Job:
        with self._lock:
            if self.busy:
                raise ActionRefused("Another install or uninstall is still running. Please wait for it to finish.", 409)
            if self.service.running:
                raise ActionRefused("A scan is running. Please wait a moment and try again.", 409)
            job = Job(id=uuid.uuid4().hex[:12], action=action, manager=manager, environment=env, name=name,
                      version=version, reason=reason, target_label=label,
                      command=[os.path.basename(launcher.argv[0])] + launcher.argv[1:] + list(args))
            self._current = job
            self._jobs[job.id] = job
        threading.Thread(target=self._run, args=(job, launcher, args), daemon=True, name="devshelf-action").start()
        return job

    def _run_demo(self, job: Job) -> None:
        for line in ("[Demo mode] This is a simulation.", "[Demo mode] DevShelf did not run any command and your PC was not changed."):
            time.sleep(0.6)
            job.log.append(line)
        job.returncode = 0
        job.status = "success"
        verb = "install" if job.action == "install" else "remove"
        job.summary = (f"Demo mode: nothing was changed. In normal mode DevShelf would {verb} "
                       f"{job.name} {'into' if verb == 'install' else 'from'} {job.target_label}.")
        job.finished_at = time.time()
        self.db.add_history(job.action, job.manager, job.environment, job.name, "success", version=job.version,
                            summary=job.summary, details="[Demo mode] No command was run.", reason=job.reason,
                            ts=job.finished_at)
        job.rescan = "done"

    def _run(self, job: Job, launcher: runner.Launcher, args: list[str]) -> None:
        if self.demo:
            return self._run_demo(job)

        def on_line(line: str) -> None:
            job.log.append(line)
            if len(job.log) > MAX_LOG:
                del job.log[: len(job.log) - MAX_LOG]

        try:
            rc, error = runner.stream(launcher, args, on_line, timeout=ACTION_TIMEOUT)
        except Exception as e:  # noqa: BLE001
            rc, error = None, f"{type(e).__name__}: {e}"
        job.returncode = rc
        log = "\n".join(job.log)
        # pip uninstall of a missing package exits 0 with a warning: treat as failure.
        ok = rc == 0 and error is None and not (job.action == "uninstall" and "WARNING: Skipping" in log)
        ver = f" {job.version}" if job.version and job.action == "install" else ""
        if ok:
            job.status = "success"
            job.summary = (f"{job.name}{ver} was installed into {job.target_label}." if job.action == "install"
                           else f"{job.name} was removed from {job.target_label}.")
        else:
            job.status = "failed"
            job.summary = (f"{job.name} could not be {'installed' if job.action == 'install' else 'removed'}. "
                           + explain_failure(log, error))
            if error:
                job.log.append(f"[DevShelf] {error}")
        job.finished_at = time.time()
        self.db.add_history(job.action, job.manager, job.environment, job.name, job.status,
                            version=job.version, summary=job.summary,
                            details=" ".join(job.command) + "\n\n" + "\n".join(job.log)[-20000:],
                            reason=job.reason, ts=job.finished_at)
        if ok and job.action == "install" and job.reason:
            self.db.set_note(job.manager, job.environment, job.name, job.reason)
        self._rescan(job)

    def _rescan(self, job: Job) -> None:
        job.rescan = "running"
        for _ in range(300):  # wait for any running scan, then start a fresh one
            if self.service.start():
                break
            time.sleep(1)
        while self.service.running:
            time.sleep(0.5)
        job.rescan = "done"

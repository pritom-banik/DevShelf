"""Safe command runner.

- Always shell=False with an argument list.
- Windows .cmd launchers are resolved to the real program when we know how
  (npm.cmd -> node npm-cli.js, code.cmd -> Code.exe cli.js), so cmd.exe is avoided.
- Unknown .cmd/.bat launchers go through cmd.exe only after every argument
  passes a strict allow-list.
"""
from __future__ import annotations

import glob
import locale
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field

IS_WINDOWS = os.name == "nt"

# Allowed characters for arguments that must pass through cmd.exe.
SAFE_CMD_ARG = re.compile(r"^[A-Za-z0-9@-][A-Za-z0-9._@/=:+-]*$")
_BAD_PATH_CHARS = set('"%^&|<>!\r\n')


class UnsafeArgument(ValueError):
    pass


@dataclass
class Launcher:
    argv: list[str]
    path: str = ""
    env: dict[str, str] = field(default_factory=dict)
    unset_env: list[str] = field(default_factory=list)
    via_cmd: bool = False


@dataclass
class CmdResult:
    ok: bool
    returncode: int | None
    stdout: str
    stderr: str
    error: str | None = None
    timed_out: bool = False

    @property
    def output(self) -> str:
        return (self.stdout or "") + ("\n" if self.stdout and self.stderr else "") + (self.stderr or "")


def _pathext() -> list[str]:
    if not IS_WINDOWS:
        return [""]
    exts = os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD").split(";")
    return [e.lower() for e in exts if e]


def find_all_on_path(name: str) -> list[str]:
    """Every match for `name` on PATH, in PATH order (like `where`)."""
    found: list[str] = []
    seen: set[str] = set()
    for d in os.environ.get("PATH", "").split(os.pathsep):
        d = d.strip().strip('"')
        if not d:
            continue
        for ext in _pathext():
            cand = os.path.join(d, name + ext)
            if os.path.isfile(cand):
                key = os.path.normcase(os.path.abspath(cand))
                if key not in seen:
                    seen.add(key)
                    found.append(cand)
    return found


def which(name: str) -> str | None:
    if IS_WINDOWS:
        hits = find_all_on_path(name)
        return hits[0] if hits else None
    return shutil.which(name)


def direct_launcher_for_cmd(path: str) -> Launcher | None:
    """Turn a known .cmd launcher into a direct, shell-free command."""
    base = os.path.basename(path).lower()
    folder = os.path.dirname(path)
    if base in ("npm.cmd", "npx.cmd"):
        script = "npm-cli.js" if base == "npm.cmd" else "npx-cli.js"
        cli = os.path.join(folder, "node_modules", "npm", "bin", script)
        node = os.path.join(folder, "node.exe")
        if not os.path.isfile(node):
            node = which("node") or ""
        if node and os.path.isfile(cli):
            return Launcher([node, cli], path=path)
    if base == "code.cmd":
        root = os.path.dirname(folder)  # ...\Microsoft VS Code
        exe = os.path.join(root, "Code.exe")
        clis = [os.path.join(root, "resources", "app", "out", "cli.js")]
        clis += sorted(glob.glob(os.path.join(root, "*", "resources", "app", "out", "cli.js")))
        if os.path.isfile(exe):
            for cli in clis:
                if os.path.isfile(cli):
                    return Launcher([exe, cli], path=path, env={"ELECTRON_RUN_AS_NODE": "1"},
                                    unset_env=["VSCODE_DEV"])
    return None


def resolve(program: str) -> Launcher | None:
    path = which(program)
    if not path:
        return None
    if path.lower().endswith((".cmd", ".bat")):
        direct = direct_launcher_for_cmd(path)
        if direct:
            return direct
        return Launcher([path], path=path, via_cmd=True)
    return Launcher([path], path=path)


def validate_cmd_args(path: str, args: list[str]) -> None:
    if any(c in _BAD_PATH_CHARS for c in path):
        raise UnsafeArgument(f"unsafe launcher path: {path!r}")
    for a in args:
        if not isinstance(a, str) or not SAFE_CMD_ARG.match(a):
            raise UnsafeArgument(f"unsafe argument for cmd.exe: {a!r}")


def build_cmd_line(path: str, args: list[str]) -> str:
    validate_cmd_args(path, args)
    comspec = os.environ.get("COMSPEC", r"C:\Windows\System32\cmd.exe")
    inner = " ".join([f'"{path}"', *args])
    # /s strips the outer quotes, leaving: "C:\path\x.cmd" arg1 arg2
    return f'"{comspec}" /d /s /c "{inner}"'


def decode(data: bytes | None) -> str:
    if not data:
        return ""
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode(locale.getpreferredencoding(False) or "cp1252", errors="replace")


def run(program: str | Launcher, args: list[str] | tuple[str, ...] = (), timeout: float = 20.0) -> CmdResult:
    launcher = program if isinstance(program, Launcher) else resolve(program)
    if launcher is None:
        return CmdResult(False, None, "", "", error="not_found")
    args = list(args)
    env = os.environ.copy()
    env.update(launcher.env)
    for k in launcher.unset_env:
        env.pop(k, None)
    env.setdefault("NO_COLOR", "1")
    env["PYTHONIOENCODING"] = "utf-8"

    try:
        if launcher.via_cmd:
            cmd: str | list[str] = build_cmd_line(launcher.path, args)
        else:
            cmd = launcher.argv + args
    except UnsafeArgument as e:
        return CmdResult(False, None, "", "", error=str(e))

    flags = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0  # type: ignore[attr-defined]
    try:
        cp = subprocess.run(
            cmd, shell=False, capture_output=True, stdin=subprocess.DEVNULL,
            timeout=timeout, env=env, cwd=tempfile.gettempdir(), creationflags=flags,
        )
    except subprocess.TimeoutExpired:
        return CmdResult(False, None, "", "", error=f"timed out after {timeout:.0f}s", timed_out=True)
    except OSError as e:
        return CmdResult(False, None, "", "", error=f"could not start: {e}")
    out, err = decode(cp.stdout), decode(cp.stderr)
    ok = cp.returncode == 0
    return CmdResult(ok, cp.returncode, out, err, None if ok else f"exit code {cp.returncode}")


def stream(launcher: Launcher, args: list[str], on_line, timeout: float = 600.0,
           should_stop=None) -> tuple[int | None, str | None]:
    """Run with live output (stdout+stderr merged). Returns (returncode, error)."""
    import threading
    import time

    args = list(args)
    env = os.environ.copy()
    env.update(launcher.env)
    for k in launcher.unset_env:
        env.pop(k, None)
    env.setdefault("NO_COLOR", "1")
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    try:
        cmd: str | list[str] = build_cmd_line(launcher.path, args) if launcher.via_cmd else launcher.argv + args
    except UnsafeArgument as e:
        return None, str(e)
    flags = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0  # type: ignore[attr-defined]
    try:
        proc = subprocess.Popen(cmd, shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, env=env, cwd=tempfile.gettempdir(),
                                creationflags=flags)
    except OSError as e:
        return None, f"could not start: {e}"

    def pump():
        assert proc.stdout is not None
        for raw in iter(proc.stdout.readline, b""):
            on_line(decode(raw).rstrip("\r\n"))

    t = threading.Thread(target=pump, daemon=True)
    t.start()
    deadline = time.monotonic() + timeout
    while proc.poll() is None:
        if time.monotonic() > deadline:
            proc.kill()
            t.join(2)
            return None, f"timed out after {timeout:.0f}s"
        time.sleep(0.2)
    t.join(5)
    return proc.returncode, None

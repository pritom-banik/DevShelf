import time

import pytest
from fastapi.testclient import TestClient

from app import runner, scanners
from app.db import Database
from app.main import create_app
from app.models import Item
from app.scan_service import ScanService
from app.scanners import languages, python as pyscan
from app.scanners.base import NotAvailable


def fake_scanners(pkg_name="Requests"):
    def pythons():
        return [Item(name="Python", kind="language", manager="system", environment="C:\\Py\\python.exe",
                     version="3.12.4", file_time=1600000000, extra={"tool_key": "python"})]

    def pip_for(_items):
        return [("pip (Python 3.12.4)", lambda: [
            Item(name=pkg_name, kind="library", manager="pip", environment="C:\\Py\\python.exe",
                 version="2.32", file_time=1600000000),
            Item(name="pip", kind="library", manager="pip", environment="C:\\Py\\python.exe", version="24")])]

    def broken():
        raise RuntimeError("boom")

    def missing():
        raise NotAvailable("not installed")

    def slow():
        time.sleep(3)
        return []

    return [("Python", pythons), ("Broken", broken), ("Missing", missing), ("Slow", slow)], pip_for


@pytest.fixture
def patched(monkeypatch):
    sc, pip_for = fake_scanners()
    monkeypatch.setattr(scanners, "pip_scanners", pip_for)
    orig = scanners.run_all
    monkeypatch.setattr(scanners, "run_all",
                        lambda s, timeout=180: orig(s, pip_factory=pip_for, timeout=1.0))
    return sc


def test_scanner_failure_is_isolated(patched):
    items, reports = scanners.run_all(patched)
    by = {r.name: r for r in reports}
    assert by["Python"].status == "ok"
    assert by["Broken"].status == "error" and "boom" in by["Broken"].message
    assert by["Missing"].status == "not_installed"
    assert by["Slow"].status == "timeout"
    assert by["pip (Python 3.12.4)"].status == "ok"
    assert {i.name for i in items} == {"Python", "Requests", "pip"}


def test_notes_survive_rescan(tmp_path, patched):
    db = Database(str(tmp_path / "t.db"))
    svc = ScanService(db, scanner_factory=lambda: patched)
    svc.run_sync()
    # note saved with a different spelling of name and path still matches
    db.set_note("pip", "c:/py/python.exe", "requests", "For my web scraping class")
    svc.run_sync()
    items = {i["name"]: i for i in svc.items_with_user_data()}
    assert items["Requests"]["note"] == "For my web scraping class"
    # survives a fresh process too (new service, same db file)
    svc2 = ScanService(Database(str(tmp_path / "t.db")), scanner_factory=lambda: patched)
    svc2.run_sync()
    assert {i["name"]: i for i in svc2.items_with_user_data()}["Requests"]["note"] == "For my web scraping class"


def test_dates_and_removable_after_finalize(tmp_path, patched):
    db = Database(str(tmp_path / "t.db"))
    db.add_history("install", "pip", "C:\\Py\\python.exe", "requests", "success", ts=1700000000)
    svc = ScanService(db, scanner_factory=lambda: patched)
    svc.run_sync()
    items = {i["name"]: i for i in svc.items_with_user_data()}
    assert items["Requests"]["installed_confidence"] == "known"  # from DevShelf history
    assert items["Python"]["installed_confidence"] == "estimated"  # file date only
    assert items["pip"]["installed_confidence"] == "unknown"
    assert items["Requests"]["last_used_confidence"] == "unknown"
    assert items["Requests"]["removable"] is True
    assert items["pip"]["removable"] is False  # blocked
    assert items["Python"]["removable"] is False


# ---------- runner / .cmd launchers ----------
def test_cmd_args_validated():
    with pytest.raises(runner.UnsafeArgument):
        runner.build_cmd_line("C:\\x\\tool.cmd", ["list", "a&calc"])
    with pytest.raises(runner.UnsafeArgument):
        runner.build_cmd_line("C:\\x\\to%PATH%ol.cmd", ["list"])
    line = runner.build_cmd_line("C:\\Program Files\\x\\tool.cmd", ["--list", "a@1.0"])
    assert line.endswith('/d /s /c ""C:\\Program Files\\x\\tool.cmd" --list a@1.0"')


def test_unsafe_cmd_run_refused():
    res = runner.run(runner.Launcher(["x.cmd"], path="C:\\x.cmd", via_cmd=True), ["a|b"])
    assert not res.ok and "unsafe" in res.error


def test_npm_cmd_resolves_to_node(tmp_path):
    (tmp_path / "node.exe").write_text("")
    cli = tmp_path / "node_modules" / "npm" / "bin"
    cli.mkdir(parents=True)
    (cli / "npm-cli.js").write_text("")
    l = runner.direct_launcher_for_cmd(str(tmp_path / "npm.cmd"))
    assert l and l.argv == [str(tmp_path / "node.exe"), str(cli / "npm-cli.js")] and not l.via_cmd


def test_code_cmd_resolves_to_electron(tmp_path):
    root = tmp_path / "Microsoft VS Code"
    (root / "bin").mkdir(parents=True)
    (root / "Code.exe").write_text("")
    out = root / "abc123" / "resources" / "app" / "out"
    out.mkdir(parents=True)
    (out / "cli.js").write_text("")
    l = runner.direct_launcher_for_cmd(str(root / "bin" / "code.cmd"))
    assert l and l.argv[1] == str(out / "cli.js") and l.env["ELECTRON_RUN_AS_NODE"] == "1"


def test_tool_not_installed(monkeypatch):
    monkeypatch.setattr(runner, "resolve", lambda p: None)
    [it] = languages.scan_tool(languages.SPECS[0])
    assert it.status == "not_installed" and it.version is None


def test_tool_version_mocked(monkeypatch):
    monkeypatch.setattr(runner, "resolve", lambda p: runner.Launcher(["C:\\msys64\\gcc.exe"], path="C:\\gcc.exe"))
    monkeypatch.setattr(runner, "run", lambda l, a, timeout=0: runner.CmdResult(
        True, 0, "gcc (Rev5, Built by MSYS2 project) 16.1.0\n", ""))
    spec = [s for s in languages.SPECS if s.key == "gcc"][0]
    [it] = languages.scan_tool(spec)
    assert it.status == "installed" and it.version == "16.1.0" and it.kind == "compiler"


def test_python_discovery_mocked(monkeypatch, tmp_path):
    exe1, exe2 = tmp_path / "p314.exe", tmp_path / "p312.exe"
    exe1.write_text(""); exe2.write_text("")
    monkeypatch.setattr(runner, "resolve", lambda p: runner.Launcher(["py.exe"], path="py.exe"))
    monkeypatch.setattr(runner, "find_all_on_path", lambda n: [str(exe1), "C:\\Users\\U\\AppData\\Local\\Microsoft\\WindowsApps\\python.exe"])

    def fake_run(l, args=(), timeout=0):
        if args == ["-0p"]:
            return runner.CmdResult(True, 0, f" -V:3.14[-64] *   {exe1}\n -V:3.12[-64]     {exe2}\n", "")
        exe = l.argv[0]
        v = "3.14.5" if exe == str(exe1) else "3.12.8"
        return runner.CmdResult(True, 0, '{"executable": "%s", "version": "%s", "base_prefix": "%s", "prefix": "x"}'
                                % (exe.replace("\\", "/"), v, v), "")
    monkeypatch.setattr(runner, "run", fake_run)
    items = pyscan.scan_pythons()
    assert [i.version for i in items] == ["3.14.5", "3.12.8"]  # PATH duplicate of 3.14 removed
    assert items[0].extra["default"] is True


# ---------- API security ----------
@pytest.fixture
def client(tmp_path, patched):
    app = create_app(db_path=str(tmp_path / "api.db"), port=8765, scan_on_start=False,
                     scanner_factory=lambda: patched)
    return TestClient(app, base_url="http://127.0.0.1:8765"), app


def test_api_requires_token_and_origin(client):
    c, app = client
    origin = {"Origin": "http://127.0.0.1:8765"}
    assert c.post("/api/rescan", headers=origin).status_code == 403  # no token
    tok = c.get("/api/session").json()["token"]
    assert c.post("/api/rescan", headers={"X-DevShelf-Token": tok}).status_code == 403  # no origin
    assert c.post("/api/rescan", headers={"X-DevShelf-Token": tok, "Origin": "http://evil.com"}).status_code == 403
    assert c.post("/api/rescan", headers={"X-DevShelf-Token": "wrong", **origin}).status_code == 403
    r = c.post("/api/rescan", headers={"X-DevShelf-Token": tok, **origin})
    assert r.status_code == 202 and r.json()["started"] is True


def test_api_rejects_foreign_host(client):
    c, _ = client
    assert c.get("/api/items", headers={"Host": "evil.com"}).status_code == 400


def test_api_items_after_scan(client):
    c, app = client
    app.state.service.run_sync()
    data = c.get("/api/items").json()
    names = {i["name"] for i in data["items"]}
    assert {"Python", "Requests", "pip"} <= names
    assert any(s["name"] == "Broken" and s["status"] == "error" for s in data["scanners"])
    s = c.get("/api/summary").json()
    assert s["by_manager"]["pip"] == 2


def test_api_empty_state(client):
    c, _ = client
    data = c.get("/api/items").json()
    assert data["items"] == [] and data["scanned_at"] is None


def test_api_note_roundtrip(client):
    c, app = client
    app.state.service.run_sync()
    tok = c.get("/api/session").json()["token"]
    h = {"X-DevShelf-Token": tok, "Origin": "http://127.0.0.1:8765"}
    body = {"manager": "pip", "environment": "C:\\Py\\python.exe", "name": "Requests", "note": "Class project"}
    assert c.put("/api/notes", json=body).status_code == 403  # no token
    assert c.put("/api/notes", json=body, headers=h).json()["note"] == "Class project"
    app.state.service.run_sync()  # rescan
    it = [i for i in c.get("/api/items").json()["items"] if i["name"] == "Requests"][0]
    assert it["note"] == "Class project"
    assert c.put("/api/notes", json={**body, "name": "not-scanned"}, headers=h).status_code == 404
    assert c.put("/api/notes", json={**body, "note": "x" * 2001}, headers=h).status_code == 422
    assert c.put("/api/notes", json={**body, "note": ""}, headers=h).json()["note"] is None
    assert c.get("/api/collections").json() == {"collections": []}

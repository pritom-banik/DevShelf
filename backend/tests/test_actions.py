import threading
import time

import pytest
from fastapi.testclient import TestClient

from app import runner, scanners
from app.actions import explain_failure
from app.lookup import LookupError_
from app.main import create_app
from app.models import Item
from tests.test_scan_and_api import fake_scanners

ENV = "C:\\Py\\python.exe"


def fake_lookup(manager, name):
    known = {("pip", "requests"): "2.32.3", ("pip", "colorama"): "0.4.6", ("npm", "typescript"): "5.6.2"}
    v = known.get((manager, name.lower()))
    if v is None:
        raise LookupError_("not_found", 404)
    return {"manager": manager, "name": name.lower(), "version": v, "description": "d", "url": "u", "docs_url": None}


class FakeStream:
    """Stands in for the real package manager. Records every command."""

    def __init__(self):
        self.calls = []
        self.rc = 0
        self.lines = ["Successfully installed"]
        self.gate = threading.Event()
        self.gate.set()

    def __call__(self, launcher, args, on_line, timeout=0, should_stop=None):
        self.calls.append(launcher.argv + list(args))
        self.gate.wait(5)
        for l in self.lines:
            on_line(l)
        return self.rc, None


@pytest.fixture
def env(tmp_path, monkeypatch):
    sc, pip_for = fake_scanners()
    npm_item = lambda: [Item(name="typescript", kind="library", manager="npm", environment="global", version="5.0"),
                        Item(name="npm", kind="library", manager="npm", environment="global", version="11",
                             extra={"bundled_with_node": True})]
    sc = sc[:1] + [("npm (global)", npm_item)]
    orig = scanners.run_all
    monkeypatch.setattr(scanners, "run_all", lambda s, timeout=180: orig(s, pip_factory=pip_for, timeout=5))
    fs = FakeStream()
    monkeypatch.setattr(runner, "stream", fs)
    monkeypatch.setattr(runner, "resolve", lambda p: runner.Launcher(["node.exe", "npm-cli.js"], path="npm.cmd") if p == "npm" else None)
    app = create_app(db_path=str(tmp_path / "a.db"), port=8765, scan_on_start=False,
                     scanner_factory=lambda: sc, lookup_fn=fake_lookup)
    c = TestClient(app, base_url="http://127.0.0.1:8765")
    app.state.service.run_sync()
    c.headers.update({"X-DevShelf-Token": c.get("/api/session").json()["token"], "Origin": "http://127.0.0.1:8765"})
    return c, app, fs


def wait_done(c, job_id):
    for _ in range(200):
        j = c.get(f"/api/actions/{job_id}").json()
        if j["status"] != "running" and j["rescan"] == "done":
            return j
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_pip_install_records_history_note_and_rescans(env):
    c, app, fs = env
    r = c.post("/api/actions/install", json={"manager": "pip", "name": "colorama", "reason": "Colors for my CLI", "python": ENV})
    assert r.status_code == 202, r.text
    j = wait_done(c, r.json()["id"])
    assert j["status"] == "success" and "colorama 0.4.6 was installed into Python 3.12.4" in j["summary"]
    assert fs.calls[-1] == [ENV, "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "colorama==0.4.6"]
    h = c.get("/api/history").json()["history"][0]
    assert h["action"] == "install" and h["status"] == "success" and h["reason"] == "Colors for my CLI"
    assert app.state.db.get_note("pip", ENV, "colorama") == "Colors for my CLI"


def test_npm_install_uses_direct_node_command(env):
    c, _, fs = env
    r = c.post("/api/actions/install", json={"manager": "npm", "name": "typescript", "reason": "Class"})
    wait_done(c, r.json()["id"])
    assert fs.calls[-1] == ["node.exe", "npm-cli.js", "install", "-g", "--no-audit", "--no-fund", "typescript@5.6.2"]


@pytest.mark.parametrize("name", ["--index-url", "-r", "http://evil/x", "../x", "a;calc", "a&b", "C:\\x"])
def test_install_rejects_bad_names(env, name):
    c, _, fs = env
    r = c.post("/api/actions/install", json={"manager": "pip", "name": name, "reason": "x", "python": ENV})
    assert r.status_code == 422 and not fs.calls


def test_install_rules(env):
    c, _, fs = env
    base = {"manager": "pip", "name": "colorama", "reason": "x", "python": ENV}
    assert c.post("/api/actions/install", json={**base, "reason": "  "}).status_code == 422
    assert c.post("/api/actions/install", json={**base, "python": "C:\\evil\\python.exe"}).status_code == 422
    assert c.post("/api/actions/install", json={**base, "manager": "winget"}).status_code == 400
    assert c.post("/api/actions/install", json={**base, "version": "1.0 --pre"}).status_code == 422
    assert c.post("/api/actions/install", json={**base, "name": "not-on-pypi"}).status_code == 404
    assert not fs.calls


def test_only_one_action_at_a_time(env):
    c, _, fs = env
    fs.gate.clear()  # hold the first job
    r1 = c.post("/api/actions/install", json={"manager": "pip", "name": "colorama", "reason": "x", "python": ENV})
    assert r1.status_code == 202
    r2 = c.post("/api/actions/install", json={"manager": "npm", "name": "typescript", "reason": "y"})
    assert r2.status_code == 409
    fs.gate.set()
    wait_done(c, r1.json()["id"])


def test_uninstall_and_blocked_removals(env):
    c, _, fs = env
    r = c.post("/api/actions/uninstall", json={"manager": "pip", "environment": ENV, "name": "pip"})
    assert r.status_code == 403 and "protected" in r.json()["detail"]
    r = c.post("/api/actions/uninstall", json={"manager": "npm", "environment": "global", "name": "npm"})
    assert r.status_code == 403
    r = c.post("/api/actions/uninstall", json={"manager": "winget", "environment": "system", "name": "Git"})
    assert r.status_code == 400
    r = c.post("/api/actions/uninstall", json={"manager": "pip", "environment": ENV, "name": "ghost"})
    assert r.status_code == 404
    assert not fs.calls
    fs.lines = ["Successfully uninstalled Requests-2.32"]
    r = c.post("/api/actions/uninstall", json={"manager": "pip", "environment": ENV, "name": "requests"})
    j = wait_done(c, r.json()["id"])
    assert j["status"] == "success"
    assert fs.calls[-1] == [ENV, "-m", "pip", "uninstall", "--disable-pip-version-check", "-y", "Requests"]
    assert c.get("/api/history").json()["history"][0]["action"] == "uninstall"


def test_failure_is_explained(env):
    c, _, fs = env
    fs.rc, fs.lines = 1, ["error: externally-managed-environment"]
    r = c.post("/api/actions/install", json={"manager": "pip", "name": "colorama", "reason": "x", "python": ENV})
    j = wait_done(c, r.json()["id"])
    assert j["status"] == "failed" and "managed by another tool" in j["summary"]
    assert "externally-managed" in j["log"]
    assert c.get("/api/history").json()["history"][0]["status"] == "failed"


def test_actions_need_token(env):
    c, _, _ = env
    bare = TestClient(c.app, base_url="http://127.0.0.1:8765")
    assert bare.post("/api/actions/install", json={"manager": "pip", "name": "colorama", "reason": "x", "python": ENV}).status_code == 403
    assert bare.post("/api/actions/uninstall", json={"manager": "pip", "environment": ENV, "name": "requests"}).status_code == 403


def test_installed_date_is_known_after_install(env):
    c, app, fs = env
    r = c.post("/api/actions/install", json={"manager": "pip", "name": "requests", "reason": "web", "python": ENV})
    wait_done(c, r.json()["id"])
    it = [i for i in c.get("/api/items").json()["items"] if i["name"] == "Requests"][0]
    assert it["installed_confidence"] == "known" and it["note"] == "web"


def test_explain_failure():
    assert "internet" in explain_failure("getaddrinfo failed", None)
    assert "too long" in explain_failure("", "timed out after 900s")
    assert "technical details" in explain_failure("weird", None)


def test_real_stream_runs_and_times_out():
    import sys
    lines = []
    rc, err = runner.stream(runner.Launcher([sys.executable, "-c", "print('hi')"], path=sys.executable), [], lines.append)
    assert rc == 0 and err is None and lines == ["hi"]
    rc, err = runner.stream(runner.Launcher([sys.executable, "-c", "import time;time.sleep(5)"], path=sys.executable),
                            [], lines.append, timeout=0.5)
    assert rc is None and "timed out" in err

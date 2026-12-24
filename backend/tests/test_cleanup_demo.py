import time

from fastapi.testclient import TestClient

from app import runner
from app.cleanup import LARGE_BYTES, build_suggestions
from app.main import create_app

MB = 1024 * 1024


def it(id_, name, manager="pip", env="C:\\py312\\python.exe", **kw):
    base = {"id": id_, "name": name, "manager": manager, "environment": env, "status": "installed",
            "version": "1.0", "size": 1000, "required_by": [], "note": None, "extra": {}, "location": None}
    base.update(kw)
    return base


def codes(sugs, item_id):
    for s in sugs:
        if s["item_id"] == item_id:
            return {r["code"] for r in s["reasons"]}
    return None


def test_reasons():
    items = [
        it("a", "numpy", size=LARGE_BYTES + 1, required_by=["pandas"]),
        it("b", "pandas", note="data lab"),
        it("c", "urllib3", required_by=["requests"]),
        it("d", "requests", env="C:\\py311\\python.exe", version="2.28", required_by=["x"]),
        it("e", "Requests", version="2.32", required_by=["y"]),
        it("f", "pip"),  # protected: never suggested
        it("g", "Git", manager="winget", env="system", size=None),  # no dependency data: no claim
        it("h", "old", status="not_installed"),
    ]
    s = build_suggestions(items, {"c:\\py312\\python.exe": "3.12", "c:\\py311\\python.exe": "3.11"})
    assert codes(s, "a") == {"large", "no_note"}  # something depends on it, so not "nothing_depends"
    assert codes(s, "b") == {"nothing_depends"}  # has a note
    assert codes(s, "c") is None  # needed by requests, small: nothing to review
    assert codes(s, "d") == {"duplicate", "no_note"} and codes(s, "e") == {"duplicate", "no_note"}
    dup = [r for x in s if x["item_id"] == "e" for r in x["reasons"] if r["code"] == "duplicate"][0]
    assert "2.28 in Python 3.11" in dup["text"]
    assert codes(s, "f") is None and codes(s, "g") is None and codes(s, "h") is None


def test_never_says_unused():
    items = [it(str(n), f"p{n}", size=n * 30 * MB) for n in range(5)]
    for s in build_suggestions(items):
        for r in s["reasons"]:
            assert "unused" not in r["text"].lower() and "not used" not in r["text"].lower()


def test_duplicate_pythons():
    items = [it("p1", "Python", manager="system", env="C:\\a\\python.exe", version="3.12", extra={"tool_key": "python"}),
             it("p2", "Python", manager="system", env="C:\\b\\python.exe", version="3.14", extra={"tool_key": "python"})]
    s = build_suggestions(items)
    assert codes(s, "p1") == {"duplicate", "no_note"}


def make_demo(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("demo mode must never run a command")
    monkeypatch.setattr(runner, "run", boom)
    monkeypatch.setattr(runner, "stream", boom)
    monkeypatch.setattr(runner, "resolve", boom)
    lookup = lambda m, n: {"manager": m, "name": n, "version": "1.0", "description": "", "url": "", "docs_url": None}
    app = create_app(db_path=str(tmp_path / "demo.db"), port=8765, scan_on_start=False, demo=True, lookup_fn=lookup)
    c = TestClient(app, base_url="http://127.0.0.1:8765")
    app.state.service.run_sync()
    c.headers.update({"X-DevShelf-Token": c.get("/api/session").json()["token"], "Origin": "http://127.0.0.1:8765"})
    return c, app


def test_demo_mode_is_labelled_and_runs_nothing(tmp_path, monkeypatch):
    c, app = make_demo(tmp_path, monkeypatch)
    assert c.get("/api/session").json()["demo"] is True
    items = c.get("/api/items").json()["items"]
    assert any(i["environment"].startswith("C:\\DevShelfDemo") for i in items)
    py = [i for i in items if i["manager"] == "system" and i["extra"].get("tool_key") == "python"][0]
    r = c.post("/api/actions/install", json={"manager": "pip", "name": "colorama", "reason": "demo", "python": py["environment"]})
    assert r.status_code == 202
    for _ in range(100):
        j = c.get(f"/api/actions/{r.json()['id']}").json()
        if j["rescan"] == "done":
            break
        time.sleep(0.05)
    assert j["status"] == "success" and j["summary"].startswith("Demo mode: nothing was changed")
    req = [i for i in items if i["name"] == "requests" and i["environment"] == py["environment"]][0]
    r = c.post("/api/actions/uninstall", json={"manager": "pip", "environment": req["environment"], "name": "requests"})
    assert r.status_code == 202
    # protected stays blocked even in demo
    assert c.post("/api/actions/uninstall", json={"manager": "pip", "environment": py["environment"], "name": "pip"}).status_code == 403


def test_cleanup_endpoint_in_demo(tmp_path, monkeypatch):
    c, _ = make_demo(tmp_path, monkeypatch)
    data = c.get("/api/cleanup").json()
    assert "never" in data["note"]
    ids = {i["id"]: i for i in c.get("/api/items").json()["items"]}
    names = {ids[s["item_id"]]["name"] for s in data["suggestions"]}
    assert {"pandas", "requests"} <= names and "pip" not in names

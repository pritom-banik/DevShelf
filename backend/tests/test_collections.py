import os

import pytest
from fastapi.testclient import TestClient

from app import scanners
from app.db import Database, DuplicateName, NotInCollection
from app.main import create_app
from tests.test_scan_and_api import fake_scanners

ENV = "C:\\Py\\python.exe"
REQ = {"manager": "pip", "environment": ENV, "name": "Requests"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    sc, pip_for = fake_scanners()
    orig = scanners.run_all
    monkeypatch.setattr(scanners, "run_all", lambda s, timeout=180: orig(s, pip_factory=pip_for, timeout=1.0))
    app = create_app(db_path=str(tmp_path / "c.db"), port=8765, scan_on_start=False, scanner_factory=lambda: sc)
    c = TestClient(app, base_url="http://127.0.0.1:8765")
    app.state.service.run_sync()
    tok = c.get("/api/session").json()["token"]
    c.headers.update({"X-DevShelf-Token": tok, "Origin": "http://127.0.0.1:8765"})
    return c, app


def item(c, name="Requests"):
    return [i for i in c.get("/api/items").json()["items"] if i["name"] == name][0]


def test_collection_crud(client):
    c, _ = client
    r = c.post("/api/collections", json={"name": "  Web   class  "})
    assert r.status_code == 201 and r.json()["name"] == "Web class"
    cid = r.json()["id"]
    assert c.post("/api/collections", json={"name": "web CLASS"}).status_code == 409  # case-insensitive
    assert c.post("/api/collections", json={"name": "   "}).status_code == 422
    assert c.post("/api/collections", json={"name": "x" * 61}).status_code == 422
    assert c.post("/api/collections", json={"name": "a\tb\x01"}).status_code == 422
    assert c.patch(f"/api/collections/{cid}", json={"name": "Web lab"}).json()["name"] == "Web lab"
    assert c.patch("/api/collections/999", json={"name": "Nope"}).status_code == 404
    c.post("/api/collections", json={"name": "AI"})
    assert c.patch(f"/api/collections/{cid}", json={"name": "ai"}).status_code == 409
    assert [x["name"] for x in c.get("/api/collections").json()["collections"]] == ["AI", "Web lab"]
    assert c.delete(f"/api/collections/{cid}").status_code == 200
    assert c.delete(f"/api/collections/{cid}").status_code == 404


def test_item_in_several_collections_and_survives_rescan(client):
    c, app = client
    a = c.post("/api/collections", json={"name": "Web"}).json()["id"]
    b = c.post("/api/collections", json={"name": "Thesis"}).json()["id"]
    r = c.put("/api/items/collections", json={**REQ, "collection_ids": [a, b, a]})
    assert r.json()["collection_ids"] == sorted([a, b])
    assert sorted(item(c)["collections"]) == ["Thesis", "Web"]
    app.state.service.run_sync()  # rescan
    assert sorted(item(c)["collections"]) == ["Thesis", "Web"]
    counts = {x["name"]: x["count"] for x in c.get("/api/collections").json()["collections"]}
    assert counts == {"Thesis": 1, "Web": 1}
    # unknown collection id rejected, nothing changed
    assert c.put("/api/items/collections", json={**REQ, "collection_ids": [a, 999]}).status_code == 404
    assert sorted(item(c)["collections"]) == ["Thesis", "Web"]
    # unknown item rejected
    assert c.put("/api/items/collections", json={**REQ, "name": "ghost", "collection_ids": [a]}).status_code == 404
    # clear
    assert c.put("/api/items/collections", json={**REQ, "collection_ids": []}).json()["collection_ids"] == []


def test_move_only_changes_collections(client, tmp_path):
    c, _ = client
    a = c.post("/api/collections", json={"name": "Old"}).json()["id"]
    b = c.post("/api/collections", json={"name": "New"}).json()["id"]
    c.put("/api/items/collections", json={**REQ, "collection_ids": [a]})
    before = item(c)
    r = c.post("/api/items/move", json={**REQ, "from_id": a, "to_id": b})
    assert r.status_code == 200 and r.json()["collection_ids"] == [b]
    after = item(c)
    assert after["collections"] == ["New"]
    # nothing about the installed item itself changed
    for f in ("location", "environment", "version", "size", "installed_at"):
        assert after[f] == before[f]
    assert c.post("/api/items/move", json={**REQ, "from_id": a, "to_id": b}).status_code == 409  # not in Old now
    assert c.post("/api/items/move", json={**REQ, "from_id": b, "to_id": b}).status_code == 422
    assert c.post("/api/items/move", json={**REQ, "from_id": b, "to_id": 999}).status_code == 404


def test_delete_collection_keeps_note_and_other_memberships(client):
    c, _ = client
    a = c.post("/api/collections", json={"name": "A"}).json()["id"]
    b = c.post("/api/collections", json={"name": "B"}).json()["id"]
    c.put("/api/items/collections", json={**REQ, "collection_ids": [a, b]})
    c.put("/api/notes", json={**REQ, "note": "keep me"})
    c.delete(f"/api/collections/{a}")
    it = item(c)
    assert it["collections"] == ["B"] and it["note"] == "keep me"


def test_note_edit_and_delete(client):
    c, _ = client
    c.put("/api/notes", json={**REQ, "note": "first"})
    c.put("/api/notes", json={**REQ, "note": "  edited  "})
    assert item(c)["note"] == "edited"
    assert c.request("DELETE", "/api/notes", json=REQ).json()["note"] is None
    assert item(c)["note"] is None


def test_collection_writes_need_token(client):
    c, _ = client
    bare = TestClient(c.app, base_url="http://127.0.0.1:8765")
    assert bare.post("/api/collections", json={"name": "X"}).status_code == 403
    assert bare.post("/api/items/move", json={**REQ, "from_id": 1, "to_id": 2}).status_code == 403


def test_db_level_rules(tmp_path):
    db = Database(str(tmp_path / "d.db"))
    a = db.create_collection("A")["id"]
    with pytest.raises(DuplicateName):
        db.create_collection("a")
    with pytest.raises(NotInCollection):
        db.move_item("pip", ENV, "x", a, db.create_collection("B")["id"])
    # membership key is normalised like notes
    db.set_item_collections("pip", "c:/py/python.exe", "Flask_SQLAlchemy", [a])
    assert db.item_collection_ids("pip", ENV, "flask-sqlalchemy") == [a]
    assert os.path.exists(tmp_path / "d.db")

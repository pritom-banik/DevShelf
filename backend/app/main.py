"""DevShelf API. Bound to 127.0.0.1 only (see run.py)."""
from __future__ import annotations

import os
import secrets
from collections import Counter
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from pydantic import BaseModel, Field

from . import lookup as lookup_mod
from .actions import ActionManager, ActionRefused
from .cleanup import build_suggestions
from .demo import demo_scanners
from .db import Database, DuplicateName, NotInCollection, UnknownCollection
from .scan_service import ScanService

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(os.path.dirname(HERE))
FRONTEND_DIST = os.path.join(PROJECT_ROOT, "frontend", "dist")
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
NOTE_MAX = 2000


COLLECTION_MAX = 60


class ItemRef(BaseModel):
    manager: str = Field(min_length=1, max_length=40)
    environment: str = Field(max_length=1024)
    name: str = Field(min_length=1, max_length=300)


class CollectionIn(BaseModel):
    name: str = Field(max_length=200)


class ItemCollectionsIn(ItemRef):
    collection_ids: list[int] = Field(max_length=200)


class MoveIn(ItemRef):
    from_id: int
    to_id: int


def clean_collection_name(raw: str) -> str:
    name = " ".join((raw or "").split())  # trim and collapse spaces
    if not name:
        raise HTTPException(422, "Give the collection a name")
    if len(name) > COLLECTION_MAX:
        raise HTTPException(422, f"Collection names can be at most {COLLECTION_MAX} characters")
    if any(ord(c) < 32 for c in name):
        raise HTTPException(422, "Collection names cannot contain control characters")
    return name


class NoteIn(BaseModel):
    manager: str = Field(min_length=1, max_length=40)
    environment: str = Field(max_length=1024)
    name: str = Field(min_length=1, max_length=300)
    note: str = Field(max_length=NOTE_MAX)


class InstallIn(BaseModel):
    manager: str = Field(max_length=10)
    name: str = Field(min_length=1, max_length=214)
    version: str | None = Field(default=None, max_length=64)
    reason: str = Field(max_length=2000)
    python: str | None = Field(default=None, max_length=1024)


def create_app(db_path: str | None = None, port: int | None = None, scan_on_start: bool = True,
               scanner_factory=None, lookup_fn=None, demo: bool | None = None) -> FastAPI:
    port = port or int(os.environ.get("DEVSHELF_PORT", "8765"))
    demo = bool(os.environ.get("DEVSHELF_DEMO")) if demo is None else demo
    if demo:
        scanner_factory = demo_scanners  # sample data only; no scanner commands run
        if db_path is None:
            from .db import default_db_path
            db_path = os.path.join(os.path.dirname(default_db_path()), "demo.db")
    db = Database(db_path)
    service = ScanService(db, scanner_factory=scanner_factory)
    lookup_fn = lookup_fn or lookup_mod.lookup
    actions = ActionManager(db, service, lookup_fn, demo=demo)
    token = secrets.token_urlsafe(32)
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    allowed_origins = {f"http://{h}" for h in allowed_hosts}

    @asynccontextmanager
    async def lifespan(_app):
        if scan_on_start and service.latest() is None:
            service.start()
        yield

    app = FastAPI(title="DevShelf", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.db, app.state.service, app.state.token, app.state.actions = db, service, token, actions

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.headers.get("host", "") not in allowed_hosts:
            return JSONResponse({"error": "Host not allowed"}, status_code=400)
        if request.method not in SAFE_METHODS:
            if request.headers.get("origin") not in allowed_origins:
                return JSONResponse({"error": "Origin not allowed"}, status_code=403)
            if not secrets.compare_digest(request.headers.get("x-devshelf-token", ""), token):
                return JSONResponse({"error": "Missing or wrong session token"}, status_code=403)
        resp = await call_next(request)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/api/session")
    def session():
        return {"token": token, "demo": demo}

    @app.get("/api/scan/status")
    def scan_status():
        return service.status()

    @app.post("/api/rescan", status_code=202)
    def rescan():
        started = service.start()
        return {"started": started, "message": "Scan started" if started else "A scan is already running"}

    @app.get("/api/items")
    def items(show_all: bool = False):
        all_items = service.items_with_user_data()
        hidden = 0
        shown = []
        for it in all_items:
            if it["manager"] == "winget" and not it.get("is_dev", True) and not show_all:
                hidden += 1
                continue
            shown.append(it)
        latest = service.latest() or {}
        return {"scanned_at": latest.get("scanned_at"), "scanning": service.running,
                "items": shown, "hidden_winget": hidden, "scanners": latest.get("scanners", [])}

    def _known(manager: str, env: str, name: str) -> bool:
        from .models import item_key
        k = item_key(manager, env, name)
        return any(item_key(i["manager"], i["environment"], i["name"]) == k
                   for i in (service.latest() or {}).get("items", []))

    @app.put("/api/notes")
    def put_note(body: NoteIn):
        if not _known(body.manager, body.environment, body.name):
            raise HTTPException(404, "That item is not in the latest scan")
        db.set_note(body.manager, body.environment, body.name, body.note)
        return {"ok": True, "note": db.get_note(body.manager, body.environment, body.name)}

    def _require_item(ref: ItemRef) -> None:
        if not _known(ref.manager, ref.environment, ref.name):
            raise HTTPException(404, "That item is not in the latest scan")

    @app.delete("/api/notes")
    def delete_note(body: ItemRef):
        db.set_note(body.manager, body.environment, body.name, "")
        return {"ok": True, "note": None}

    @app.get("/api/collections")
    def collections():
        return {"collections": db.list_collections()}

    @app.post("/api/collections", status_code=201)
    def create_collection(body: CollectionIn):
        name = clean_collection_name(body.name)
        try:
            return db.create_collection(name)
        except DuplicateName:
            raise HTTPException(409, f'A collection called "{name}" already exists')

    @app.patch("/api/collections/{cid}")
    def rename_collection(cid: int, body: CollectionIn):
        name = clean_collection_name(body.name)
        try:
            if not db.rename_collection(cid, name):
                raise HTTPException(404, "Collection not found")
        except DuplicateName:
            raise HTTPException(409, f'A collection called "{name}" already exists')
        return {"ok": True, "id": cid, "name": name}

    @app.delete("/api/collections/{cid}")
    def delete_collection(cid: int):
        if not db.delete_collection(cid):
            raise HTTPException(404, "Collection not found")
        return {"ok": True, "message": "Collection deleted. The items themselves were not touched."}

    @app.put("/api/items/collections")
    def set_item_collections(body: ItemCollectionsIn):
        _require_item(body)
        try:
            ids = db.set_item_collections(body.manager, body.environment, body.name, body.collection_ids)
        except UnknownCollection as e:
            raise HTTPException(404, f"Unknown collection id(s): {e.args[0]}")
        return {"ok": True, "collection_ids": ids}

    @app.post("/api/items/move")
    def move_item(body: MoveIn):
        """Moves an item between collections. Installed files never move."""
        _require_item(body)
        if body.from_id == body.to_id:
            raise HTTPException(422, "Pick a different collection to move to")
        try:
            ids = db.move_item(body.manager, body.environment, body.name, body.from_id, body.to_id)
        except UnknownCollection as e:
            raise HTTPException(404, f"Unknown collection id(s): {e.args[0]}")
        except NotInCollection:
            raise HTTPException(409, "The item is not in the collection you are moving it from")
        return {"ok": True, "collection_ids": ids}

    # ---- install / uninstall (pip and global npm only) ----
    @app.get("/api/lookup")
    def lookup(manager: str, name: str):
        try:
            return lookup_fn(manager, name.strip())
        except lookup_mod.LookupError_ as e:
            if str(e) == "not_found":
                raise HTTPException(404, f'No package called "{name.strip()}" exists on '
                                         f'{"PyPI" if manager == "pip" else "npm"}. Check the spelling.')
            raise HTTPException(e.status, str(e))

    def _refused(e: ActionRefused):
        return HTTPException(e.status, str(e))

    @app.post("/api/actions/install", status_code=202)
    def install(body: InstallIn):
        try:
            return actions.install(body.manager, body.name.strip(), body.version, body.reason, body.python).public()
        except ActionRefused as e:
            raise _refused(e)
        except lookup_mod.LookupError_ as e:
            raise HTTPException(404 if str(e) == "not_found" else e.status,
                                "That package does not exist on the registry." if str(e) == "not_found" else str(e))

    @app.post("/api/actions/uninstall", status_code=202)
    def uninstall(body: ItemRef):
        try:
            return actions.uninstall(body.manager, body.environment, body.name).public()
        except ActionRefused as e:
            raise _refused(e)

    @app.get("/api/actions/current")
    def current_action():
        job = actions.latest()
        return {"busy": actions.busy, "job": job.public() if job else None}

    @app.get("/api/actions/{job_id}")
    def get_action(job_id: str):
        job = actions.get(job_id)
        if not job:
            raise HTTPException(404, "No such action")
        return job.public()

    @app.get("/api/cleanup")
    def cleanup():
        items = (service.latest() or {}).get("items", [])
        notes = {i["id"]: i for i in service.items_with_user_data()}
        py = {i["environment"].lower(): i.get("version") or "?" for i in items
              if i["manager"] == "system" and (i.get("extra") or {}).get("tool_key") == "python"}
        return {"suggestions": build_suggestions(list(notes.values()), py),
                "note": "These are suggestions to review. DevShelf has no usage data, so it never says an item is unused, "
                        "and it never removes anything by itself."}

    @app.get("/api/history")
    def history(limit: int = 200):
        return {"history": db.list_history(max(1, min(limit, 1000)))}

    @app.get("/api/summary")
    def summary():
        all_items = service.items_with_user_data()
        installed = [i for i in all_items if i["status"] == "installed"]
        langs = [i for i in all_items if i["manager"] == "system"]
        return {
            "scanned_at": (service.latest() or {}).get("scanned_at"),
            "scanning": service.running,
            "total_installed": len(installed),
            "by_manager": dict(Counter(i["manager"] for i in installed)),
            "by_kind": dict(Counter(i["kind"] for i in installed)),
            "languages": langs,
        }

    # ---- frontend ----
    if os.path.isdir(FRONTEND_DIST):
        app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
    else:
        @app.get("/")
        def placeholder():
            return FileResponse(os.path.join(HERE, "static", "phase1.html"))

    return app

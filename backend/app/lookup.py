"""Exact-name lookups on PyPI and the npm registry (read only)."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from .validation import is_valid_package_name

TIMEOUT = 12


class LookupError_(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def _get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "DevShelf/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - fixed https hosts only
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise LookupError_("not_found", 404) from e
        raise LookupError_(f"The registry answered {e.code}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise LookupError_("Could not reach the package registry. Check your internet connection.") from e
    except ValueError as e:
        raise LookupError_("The registry sent an unreadable answer") from e


def _first_http(*vals) -> str | None:
    for v in vals:
        if isinstance(v, str) and v.startswith(("https://", "http://")):
            return v
    return None


def lookup(manager: str, name: str) -> dict:
    if manager not in ("pip", "npm"):
        raise LookupError_("Only pip and npm packages can be looked up", 400)
    if not is_valid_package_name(manager, name):
        raise LookupError_("That is not a valid package name", 422)
    if manager == "pip":
        data = _get_json(f"https://pypi.org/pypi/{urllib.parse.quote(name)}/json")
        info = data.get("info") or {}
        urls = info.get("project_urls") or {}
        docs = _first_http(*(v for k, v in urls.items() if "doc" in k.lower()), info.get("home_page"))
        return {
            "manager": "pip", "name": info.get("name") or name, "version": info.get("version"),
            "description": info.get("summary") or None,
            "url": f"https://pypi.org/project/{info.get('name') or name}/", "docs_url": docs,
            "requires_python": info.get("requires_python") or None,
        }
    data = _get_json(f"https://registry.npmjs.org/{urllib.parse.quote(name, safe='@')}/latest")
    return {
        "manager": "npm", "name": data.get("name") or name, "version": data.get("version"),
        "description": data.get("description") or None,
        "url": f"https://www.npmjs.com/package/{data.get('name') or name}",
        "docs_url": _first_http(data.get("homepage")), "requires_python": None,
    }

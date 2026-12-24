"""Clean-up suggestions: items worth *reviewing*, each with plain reasons.

Rules:
- Never claim an item is unused. DevShelf has no usage data, so it does not say so.
- Never delete anything. This only builds a list; removal goes through the normal confirmed uninstall.
- "Nothing depends on it" is only said where dependency data exists (pip, npm, VS Code).
"""
from __future__ import annotations

from collections import defaultdict

from .models import canonical_name
from .validation import is_protected

LARGE_BYTES = 50 * 1024 * 1024
DEP_AWARE = {"pip", "npm", "vscode"}

REASON_TEXT = {
    "no_note": "No note yet, so you may not remember why it is here.",
    "nothing_depends": "Nothing else installed in the same place needs it.",
    "large": "Takes a lot of disk space.",
    "duplicate": "Several versions or copies are installed.",
}


def _fmt_mb(n: int) -> str:
    return f"{n / (1024 * 1024):.0f} MB"


def build_suggestions(items: list[dict], py_versions: dict[str, str] | None = None) -> list[dict]:
    py_versions = py_versions or {}
    installed = [i for i in items if i.get("status") == "installed"]

    # same package in several places (e.g. requests in Python 3.12 and 3.14), or several Pythons
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for i in installed:
        if i["manager"] in ("pip", "npm", "vscode"):
            groups[(i["manager"], canonical_name(i["manager"], i["name"]))].append(i)
        elif i["manager"] == "system":
            groups[("system", (i.get("extra") or {}).get("tool_key") or i["name"].lower())].append(i)

    def where(i: dict) -> str:
        if i["manager"] == "pip":
            return f"Python {py_versions.get(i['environment'].lower(), '?')}"
        return i.get("location") or i["environment"]

    out = []
    for i in installed:
        if is_protected(i["manager"], i["name"]) or (i.get("extra") or {}).get("bundled_with_node"):
            continue  # the package manager needs these
        reasons: list[dict] = []
        if i["manager"] in DEP_AWARE and not i.get("required_by"):
            reasons.append({"code": "nothing_depends", "text": REASON_TEXT["nothing_depends"]})
        size = i.get("size")
        if isinstance(size, int) and size >= LARGE_BYTES:
            reasons.append({"code": "large", "text": f"Takes {_fmt_mb(size)} of disk space."})
        key = ((i["manager"], canonical_name(i["manager"], i["name"])) if i["manager"] != "system"
               else ("system", (i.get("extra") or {}).get("tool_key") or i["name"].lower()))
        others = [o for o in groups.get(key, []) if o["id"] != i["id"]]
        if others:
            desc = ", ".join(f"{o.get('version') or '?'} in {where(o)}" for o in others[:3])
            reasons.append({"code": "duplicate", "text": f"Also installed: {desc}."})
        if not reasons:
            continue  # "no note" alone is not enough to suggest a review
        if not i.get("note"):
            reasons.append({"code": "no_note", "text": REASON_TEXT["no_note"]})
        out.append({"item_id": i["id"], "reasons": reasons})

    order = {"duplicate": 0, "large": 1, "nothing_depends": 2, "no_note": 3}
    sizes = {i["id"]: i.get("size") or 0 for i in installed}
    out.sort(key=lambda s: (-len(s["reasons"]), min(order[r["code"]] for r in s["reasons"]), -sizes[s["item_id"]]))
    return out

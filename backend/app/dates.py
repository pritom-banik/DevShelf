"""Date confidence rules.

installed_at:
  known      DevShelf's own history, or a recorded install timestamp (e.g. VS Code metadata)
  estimated  file/folder dates only
  unknown    nothing reliable
last_used_at: never guessed. Unknown unless DevShelf has a real record.
"""
from __future__ import annotations

from datetime import datetime, timezone

MIN_PLAUSIBLE_TS = 631152000.0  # 1990-01-01


def to_iso(ts: float | None) -> str | None:
    if ts is None:
        return None
    try:
        if ts < MIN_PLAUSIBLE_TS:  # e.g. 1980 zip/wheel epoch dates are not real install dates
            return None
        return datetime.fromtimestamp(float(ts), tz=timezone.utc).isoformat(timespec="seconds")
    except (OverflowError, OSError, ValueError, TypeError):
        return None


def resolve_install_date(
    history_ts: float | None = None,
    recorded_ts: float | None = None,
    file_ts: float | None = None,
) -> tuple[str | None, str]:
    for ts, conf in ((history_ts, "known"), (recorded_ts, "known"), (file_ts, "estimated")):
        iso = to_iso(ts)
        if iso:
            return iso, conf
    return None, "unknown"


def resolve_last_used(history_ts: float | None = None) -> tuple[str | None, str]:
    iso = to_iso(history_ts)
    if iso:
        return iso, "known"
    return None, "unknown"

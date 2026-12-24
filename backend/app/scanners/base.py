from __future__ import annotations

import os


class NotAvailable(Exception):
    """The manager/tool is simply not installed. Not an error."""


class ScannerError(Exception):
    """A clear, user-facing scanner problem."""


def file_ctime(path: str | None) -> float | None:
    """Creation time on Windows (st_ctime). Only ever an *estimate* of install date."""
    if not path:
        return None
    try:
        return os.stat(path).st_ctime
    except OSError:
        return None


def dir_size(path: str, max_files: int = 300_000) -> int | None:
    total = 0
    count = 0
    stack = [path]
    try:
        while stack:
            d = stack.pop()
            try:
                with os.scandir(d) as it:
                    for e in it:
                        try:
                            if e.is_symlink():
                                continue
                            if e.is_dir(follow_symlinks=False):
                                stack.append(e.path)
                            else:
                                total += e.stat(follow_symlinks=False).st_size
                                count += 1
                                if count > max_files:
                                    return None
                        except OSError:
                            continue
            except OSError:
                continue
    except Exception:
        return None
    return total

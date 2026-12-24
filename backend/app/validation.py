"""Package-name validation and the protected (never removable) packages."""
from __future__ import annotations

import re

from .models import canonical_name

# PEP 508 project names: letters/digits, with . _ - only in the middle.
_PYPI_NAME = re.compile(r"^(?:[A-Za-z0-9]|[A-Za-z0-9][A-Za-z0-9._-]*[A-Za-z0-9])$")
# npm: lowercase, URL-safe, optional @scope/, cannot start with . _ or -.
_NPM_PART = r"[a-z0-9][a-z0-9._~-]*"
_NPM_NAME = re.compile(rf"^(?:@{_NPM_PART}/)?{_NPM_PART}$")

PROTECTED: dict[str, set[str]] = {
    "pip": {"pip", "setuptools", "wheel"},
    "npm": {"npm", "corepack"},
}
ACTION_MANAGERS = {"pip", "npm"}


def is_valid_pypi_name(name: str) -> bool:
    return isinstance(name, str) and len(name) <= 200 and bool(_PYPI_NAME.fullmatch(name))


def is_valid_npm_name(name: str) -> bool:
    if not isinstance(name, str) or not (1 <= len(name) <= 214):
        return False
    return bool(_NPM_NAME.fullmatch(name))


def is_valid_package_name(manager: str, name: str) -> bool:
    if manager == "pip":
        return is_valid_pypi_name(name)
    if manager == "npm":
        return is_valid_npm_name(name)
    return False


def is_protected(manager: str, name: str) -> bool:
    return canonical_name(manager, name) in PROTECTED.get(manager, set())


def is_removable(manager: str, name: str) -> bool:
    """Only pip/npm packages can be removed, and never the protected ones."""
    return manager in ACTION_MANAGERS and not is_protected(manager, name)

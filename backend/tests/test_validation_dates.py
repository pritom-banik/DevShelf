import pytest

from app.dates import resolve_install_date, resolve_last_used
from app.validation import (is_protected, is_removable, is_valid_npm_name, is_valid_package_name,
                            is_valid_pypi_name)

BAD = ["", "-r", "--index-url", "-e.", "http://evil.com/x", "https://x", "../x", "..\\x", "C:\\x",
       "/etc/passwd", "a;b", "a&b", "a|b", "a b", "a`b", "$(x)", "a>b", "a\"b", "pkg\n", "%PATH%", "^x"]


@pytest.mark.parametrize("name", ["requests", "Flask_SQLAlchemy", "zope.interface", "a", "py7zr"])
def test_good_pypi(name):
    assert is_valid_pypi_name(name)


@pytest.mark.parametrize("name", BAD + ["_x", "x-", ".x", "x/y"])
def test_bad_pypi(name):
    assert not is_valid_pypi_name(name)


@pytest.mark.parametrize("name", ["left-pad", "@types/node", "typescript", "lodash.merge", "7zip-bin"])
def test_good_npm(name):
    assert is_valid_npm_name(name)


@pytest.mark.parametrize("name", BAD + ["Left-Pad", ".hidden", "_x", "@scope", "@/x", "a/b/c", "x" * 215])
def test_bad_npm(name):
    assert not is_valid_npm_name(name)


def test_unknown_manager_never_valid():
    assert not is_valid_package_name("winget", "Git.Git")


@pytest.mark.parametrize("manager,name", [("pip", "pip"), ("pip", "SetupTools"), ("pip", "wheel"),
                                          ("npm", "npm"), ("npm", "corepack")])
def test_blocked_removals(manager, name):
    assert is_protected(manager, name)
    assert not is_removable(manager, name)


def test_removable_rules():
    assert is_removable("pip", "requests")
    assert is_removable("npm", "typescript")
    assert not is_removable("winget", "Git.Git")
    assert not is_removable("vscode", "ms-python.python")
    assert not is_removable("system", "Python")


def test_date_confidence():
    assert resolve_install_date(1700000000, 1600000000, 1500000000)[1] == "known"
    assert resolve_install_date(None, 1600000000, 1500000000) == ("2020-09-13T12:26:40+00:00", "known")
    assert resolve_install_date(None, None, 1500000000)[1] == "estimated"
    assert resolve_install_date(None, None, None) == (None, "unknown")
    assert resolve_install_date(None, None, 0) == (None, "unknown")
    assert resolve_install_date(None, None, 315619200) == (None, "unknown")  # Jan 1980 file date
    assert resolve_install_date(None, 315619200, 1500000000)[1] == "estimated"


def test_last_used_never_guessed():
    assert resolve_last_used() == (None, "unknown")

import json
import os

from app.scanners.languages import parse_version
from app.scanners.npm_scan import link_required_by, parse_npm_package, read_global_dir
from app.scanners.pip_scan import parse_pip_metadata, parse_requirement, pick_docs_url
from app.scanners.python import parse_py_launcher_list
from app.scanners.vscode_scan import parse_list_extensions, parse_vscode_extensions
from app.scanners.winget_scan import is_dev_package, parse_winget_list


# ---------- py launcher ----------
def test_py_launcher_new_format():
    text = (" -V:3.14[-64] *   C:\\Users\\User\\AppData\\Local\\Python\\pythoncore-3.14-64\\python.exe\n"
            " -V:3.12[-64]     C:\\Users\\User\\AppData\\Local\\Python\\pythoncore-3.12-64\\python.exe\n")
    out = parse_py_launcher_list(text)
    assert [o["tag"] for o in out] == ["3.14", "3.12"]
    assert out[0]["default"] and not out[1]["default"]
    assert out[1]["path"].endswith("pythoncore-3.12-64\\python.exe")


def test_py_launcher_old_format_and_junk():
    text = (" -V:3.11 *        C:\\Python311\\python.exe\n"
            " -3.10-64         C:\\Python310\\python.exe\n"
            "  *               Active venv\n"
            "Installed Pythons found by py Launcher for Windows\n")
    out = parse_py_launcher_list(text)
    assert [o["path"] for o in out] == ["C:\\Python311\\python.exe", "C:\\Python310\\python.exe"]


# ---------- versions ----------
def test_parse_versions():
    assert parse_version("gcc (Rev5, Built by MSYS2 project) 16.1.0\nCopyright (C) 2026", None) == "16.1.0"
    assert parse_version('openjdk version "21.0.2" 2024-01-16\nOpenJDK Runtime', r'version "([^"]+)"') == "21.0.2"
    assert parse_version("git version 2.55.0.windows.3", r"git version (\S+)") == "2.55.0.windows.3"
    assert parse_version("v24.19.0\n", r"v?(\d+\.\d+\.\d+)") == "24.19.0"
    assert parse_version("'go' is not recognized", r"go(\d+\.\d+(?:\.\d+)?)") is None


# ---------- winget ----------
WINGET = (
    "   - \r   \\ \r   | \r"
    "Name                                   Id                           Version        Available  Source\r\n"
    "-------------------------------------------------------------------------------------------------------\r\n"
    "Git                                    Git.Git                      2.55.0         2.56.0     winget\r\n"
    "Microsoft Visual Studio Code (User)    Microsoft.VisualStudioCode   1.151.1                   winget\r\n"
    "Google Chrome                          Google.Chrome                131.0                     winget\r\n"
    "Python Launcher                        Python.Launcher              < 3.14.5                  winget\r\n"
    "\u30e1\u30e2\u5e33                                 MSIX\\Notepad_11.2_x64__8we…   11.2\r\n"
    "Some very long application name that … ARP\\Machine\\X64\\LongApp      1.0\r\n"
    "\r\n"
    "2 upgrades available.\r\n"
)


def test_winget_parse_columns_and_spinner():
    rows = parse_winget_list(WINGET)
    by_id = {r["id"]: r for r in rows}
    assert rows[0]["name"] == "Git"  # spinner junk removed from header line
    assert by_id["Git.Git"]["available"] == "2.56.0" and by_id["Git.Git"]["source"] == "winget"
    assert by_id["Microsoft.VisualStudioCode"]["name"] == "Microsoft Visual Studio Code (User)"
    assert by_id["Microsoft.VisualStudioCode"]["available"] is None
    assert by_id["Python.Launcher"]["version"] == "< 3.14.5"
    assert len(rows) == 6  # footer line skipped


def test_winget_wide_chars_and_truncation():
    rows = parse_winget_list(WINGET)
    wide = [r for r in rows if r["name"].startswith("\u30e1")][0]
    assert wide["id"].startswith("MSIX\\Notepad") and wide["version"] == "11.2"
    assert wide["truncated"]
    long = [r for r in rows if r["id"].startswith("ARP")][0]
    assert long["truncated"] and long["version"] == "1.0"


def test_winget_no_table():
    import pytest
    from app.scanners.base import ScannerError
    with pytest.raises(ScannerError):
        parse_winget_list("Failed when searching source; results will not be included: msstore\n")


def test_winget_dev_filter():
    assert is_dev_package("Git", "Git.Git")
    assert is_dev_package("Microsoft Visual Studio Code", "Microsoft.VisualStudioCode")
    assert is_dev_package("Python 3.12.4 (64-bit)", "Python.Python.3.12")
    assert not is_dev_package("Google Chrome", "Google.Chrome")
    assert not is_dev_package("VLC media player", "VideoLAN.VLC")


# ---------- pip ----------
def test_pip_metadata_required_by_and_docs():
    raw = json.dumps({"executable": "C:\\Py\\python.exe", "version": "3.12.4", "packages": [
        {"name": "requests", "version": "2.32.3", "summary": "HTTP for Humans.",
         "urls": ["Documentation, https://requests.readthedocs.io", "Source, https://github.com/psf/requests"],
         "requires": ["charset_normalizer<4,>=2", "urllib3<3,>=1.21.1", 'PySocks!=1.5.7,>=1.5.6; extra == "socks"'],
         "size": 1000, "ctime": 1700000000.0, "location": "C:\\Py\\Lib\\site-packages", "installer": "pip"},
        {"name": "urllib3", "version": "2.2.2", "summary": None, "home": "https://urllib3.readthedocs.io",
         "urls": [], "requires": [], "size": 10, "ctime": None, "location": "x", "installer": "pip"},
        {"name": "Charset-Normalizer", "version": "3.3", "urls": [], "requires": [], "size": 5},
        {"name": "PySocks", "version": "1.7", "urls": [], "requires": [], "size": 5},
    ]})
    items = {i.name: i for i in parse_pip_metadata("noise line\n" + raw, "C:\\Py\\python.exe")}
    assert items["requests"].docs_url == "https://requests.readthedocs.io"
    assert items["requests"].requires == ["charset_normalizer", "urllib3"]
    assert items["urllib3"].required_by == ["requests"]
    assert items["Charset-Normalizer"].required_by == ["requests"]  # name normalisation
    assert items["PySocks"].required_by == []  # optional extra does not count
    assert items["urllib3"].docs_url == "https://urllib3.readthedocs.io"
    assert items["PySocks"].docs_url == "https://pypi.org/project/PySocks/"
    assert items["requests"].file_time == 1700000000.0


def test_parse_requirement():
    assert parse_requirement("numpy>=1.2") == ("numpy", False)
    assert parse_requirement('pytest; extra == "test"') == ("pytest", True)
    assert parse_requirement('colorama; sys_platform == "win32"') == ("colorama", False)


def test_pick_docs_url_homepage():
    assert pick_docs_url(["Homepage, https://x.org"], None, "x") == "https://x.org"


# ---------- npm ----------
def test_npm_package_parse(tmp_path):
    root = tmp_path / "node_modules"
    (root / "typescript").mkdir(parents=True)
    (root / "typescript" / "package.json").write_text(json.dumps({
        "name": "typescript", "version": "5.6.2", "description": "TypeScript language",
        "homepage": "https://www.typescriptlang.org/"}))
    (root / "@vue" / "cli").mkdir(parents=True)
    (root / "@vue" / "cli" / "package.json").write_text(json.dumps({
        "name": "@vue/cli", "version": "5.0.8", "repository": {"url": "git+https://github.com/vuejs/vue-cli.git"},
        "dependencies": {"typescript": "^5"}}))
    (root / "broken").mkdir()
    (root / "broken" / "package.json").write_text("{not json")
    items = read_global_dir(str(root))
    link_required_by(items)
    by = {i.name: i for i in items}
    assert set(by) == {"typescript", "@vue/cli"}
    assert by["@vue/cli"].docs_url == "https://github.com/vuejs/vue-cli"
    assert by["typescript"].required_by == ["@vue/cli"]
    assert by["typescript"].size and by["typescript"].size > 0


def test_npm_docs_fallback():
    it = parse_npm_package({"name": "left-pad", "version": "1.3.0"}, "/x/left-pad")
    assert it.docs_url == "https://www.npmjs.com/package/left-pad"


# ---------- VS Code ----------
def test_vscode_extensions_json(tmp_path):
    ext = tmp_path / "extensions"
    (ext / "ms-python.python-2024.1.0").mkdir(parents=True)
    (ext / "ms-python.python-2024.1.0" / "package.json").write_text(json.dumps(
        {"displayName": "%displayName%", "description": "Python support",
         "extensionDependencies": ["ms-python.debugpy"]}))
    (ext / "ms-python.python-2024.1.0" / "package.nls.json").write_text(json.dumps({"displayName": "Python"}))
    (ext / "ms-python.debugpy-1.0.0").mkdir()
    (ext / "old.removed-1.0.0").mkdir()
    data = [
        {"identifier": {"id": "ms-python.python"}, "version": "2024.1.0",
         "relativeLocation": "ms-python.python-2024.1.0", "metadata": {"installedTimestamp": 1700000000000}},
        {"identifier": {"id": "ms-python.debugpy"}, "version": "1.0.0", "relativeLocation": "ms-python.debugpy-1.0.0"},
        {"identifier": {"id": "old.removed"}, "version": "1.0.0", "relativeLocation": "old.removed-1.0.0"},
        {"identifier": {"id": "gone.missing"}, "version": "1.0.0", "relativeLocation": "gone.missing-1.0.0"},
    ]
    items = {i.name: i for i in parse_vscode_extensions(data, str(ext), {"old.removed-1.0.0": True})}
    assert set(items) == {"ms-python.python", "ms-python.debugpy"}
    py = items["ms-python.python"]
    assert py.recorded_install_time == 1700000000.0 and py.extra["display_name"] == "Python"
    assert items["ms-python.debugpy"].recorded_install_time is None
    assert items["ms-python.debugpy"].required_by == ["ms-python.python"]


def test_vscode_cli_fallback():
    items = parse_list_extensions("ms-python.python@2024.1.0\nesbenp.prettier-vscode@10.4.0\n\n")
    assert [(i.name, i.version) for i in items] == [("ms-python.python", "2024.1.0"),
                                                    ("esbenp.prettier-vscode", "10.4.0")]

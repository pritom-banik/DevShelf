"""Demo mode: clearly labelled sample data. No scanner or package-manager command ever runs."""
from __future__ import annotations

import time

from .models import Item

MB = 1024 * 1024
PY312 = "C:\\DevShelfDemo\\Python312\\python.exe"
PY311 = "C:\\DevShelfDemo\\Python311\\python.exe"
YEAR = 365 * 24 * 3600


def _ago(days: float) -> float:
    return time.time() - days * 24 * 3600


def demo_items() -> list[Item]:
    def lang(name, key, kind, version, path, desc, docs, default=False):
        return Item(name=name, kind=kind, manager="system", environment=path if key == "python" else "system",
                    version=version, location=path, description=desc, docs_url=docs, file_time=_ago(300),
                    extra={"tool_key": key, "default": default, "source": "py launcher" if key == "python" else None})

    def missing(name, key, kind, desc):
        return Item(name=name, kind=kind, manager="system", environment="system", status="not_installed",
                    description=desc, extra={"tool_key": key})

    def pip(name, version, env, size, desc, requires=(), required_by=(), days=120):
        return Item(name=name, kind="library", manager="pip", environment=env, version=version,
                    location=env.replace("python.exe", "Lib\\site-packages"), size=size, description=desc,
                    docs_url=f"https://pypi.org/project/{name}/", requires=list(requires),
                    required_by=list(required_by), file_time=_ago(days),
                    extra={"python_version": "3.12.8" if env == PY312 else "3.11.9"})

    def npm(name, version, size, desc, days=60):
        return Item(name=name, kind="library", manager="npm", environment="global", version=version,
                    location=f"C:\\DevShelfDemo\\npm\\node_modules\\{name}", size=size, description=desc,
                    docs_url=f"https://www.npmjs.com/package/{name}", file_time=_ago(days))

    def ext(ext_id, version, display, desc, days):
        return Item(name=ext_id, kind="extension", manager="vscode", environment="user", version=version,
                    location=f"C:\\DevShelfDemo\\.vscode\\extensions\\{ext_id}-{version}", size=12 * MB,
                    description=desc, docs_url=f"https://marketplace.visualstudio.com/items?itemName={ext_id}",
                    recorded_install_time=_ago(days), extra={"display_name": display})

    def win(name, wid, version, dev=True):
        return Item(name=name, kind="tool", manager="winget", environment="system", version=version,
                    is_dev=dev, extra={"winget_id": wid, "source": "winget"})

    return [
        lang("Python", "python", "language", "3.12.8", PY312, "Python interpreter", "https://docs.python.org/3/", True),
        lang("Python", "python", "language", "3.11.9", PY311, "Python interpreter", "https://docs.python.org/3/"),
        lang("Node.js", "node", "language", "20.18.0", "C:\\DevShelfDemo\\nodejs\\node.exe", "JavaScript runtime", "https://nodejs.org/docs/latest/api/"),
        lang("GCC", "gcc", "compiler", "13.2.0", "C:\\DevShelfDemo\\mingw64\\bin\\gcc.exe", "GNU C compiler", "https://gcc.gnu.org/onlinedocs/"),
        lang("G++", "gpp", "compiler", "13.2.0", "C:\\DevShelfDemo\\mingw64\\bin\\g++.exe", "GNU C++ compiler", "https://gcc.gnu.org/onlinedocs/"),
        lang("Git", "git", "tool", "2.47.0", "C:\\DevShelfDemo\\Git\\cmd\\git.exe", "Version control", "https://git-scm.com/doc"),
        missing("Java", "java", "language", "Java runtime / JDK"),
        missing("Clang", "clang", "compiler", "LLVM C/C++ compiler"),
        missing(".NET SDK", "dotnet", "language", ".NET SDK (C#, F#)"),
        missing("Go", "go", "language", "Go programming language"),
        missing("Rust", "rust", "language", "Rust compiler"),
        missing("PHP", "php", "language", "PHP interpreter"),
        missing("Ruby", "ruby", "language", "Ruby interpreter"),
        pip("pip", "24.3.1", PY312, 9 * MB, "The PyPA recommended tool for installing Python packages."),
        pip("setuptools", "75.6.0", PY312, 6 * MB, "Easily download, build, install, upgrade, and uninstall Python packages"),
        pip("requests", "2.32.3", PY312, 1 * MB, "Python HTTP for Humans.", ["urllib3", "idna", "certifi"]),
        pip("urllib3", "2.2.3", PY312, 1 * MB, "HTTP library with thread-safe connection pooling.", required_by=["requests"]),
        pip("idna", "3.10", PY312, MB // 2, "Internationalized Domain Names in Applications", required_by=["requests"]),
        pip("certifi", "2024.8.30", PY312, MB // 3, "Python package for providing Mozilla's CA Bundle.", required_by=["requests"]),
        pip("numpy", "2.1.3", PY312, 70 * MB, "Fundamental package for array computing in Python", required_by=["pandas", "matplotlib"], days=200),
        pip("pandas", "2.2.3", PY312, 120 * MB, "Powerful data structures for data analysis", ["numpy"], days=200),
        pip("matplotlib", "3.9.2", PY312, 38 * MB, "Python plotting package", ["numpy"], days=90),
        pip("pygame", "2.6.1", PY312, 30 * MB, "Python Game Development", days=400),
        pip("pip", "24.0", PY311, 9 * MB, "The PyPA recommended tool for installing Python packages."),
        pip("requests", "2.28.1", PY311, 1 * MB, "Python HTTP for Humans.", days=500),
        npm("npm", "10.8.2", 10 * MB, "a package manager for JavaScript"),
        npm("typescript", "5.6.3", 22 * MB, "TypeScript is a language for application scale JavaScript development"),
        npm("nodemon", "3.1.7", 3 * MB, "Simple monitor script for use during development of a Node.js app."),
        npm("live-server", "1.2.2", 8 * MB, "simple development http server with live reload capability", days=420),
        ext("ms-python.python", "2024.20.0", "Python", "Python language support", 250),
        ext("ms-vscode.cpptools", "1.22.11", "C/C++", "C/C++ IntelliSense, debugging, and code browsing.", 300),
        ext("esbenp.prettier-vscode", "11.0.0", "Prettier - Code formatter", "Code formatter using prettier", 80),
        win("Git", "Git.Git", "2.47.0"),
        win("Microsoft Visual Studio Code", "Microsoft.VisualStudioCode", "1.95.3"),
        win("Python 3.12.8 (64-bit)", "Python.Python.3.12", "3.12.8"),
        win("Google Chrome", "Google.Chrome", "131.0.6778.86", dev=False),
        win("VLC media player", "VideoLAN.VLC", "3.0.21", dev=False),
    ]


def demo_scanners():
    def scan():
        items = demo_items()
        npm_bundled = [i for i in items if i.manager == "npm" and i.name == "npm"]
        for i in npm_bundled:
            i.extra["bundled_with_node"] = True
        return items
    return [("Demo sample data", scan)]

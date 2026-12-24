<div align="center">

# DevShelf

**See every programming tool on your Windows PC, remember why you installed it, and manage it without a terminal.**

Made for students and beginner developers.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4-06B6D4?logo=tailwindcss&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Windows-0078D6?logo=windows&logoColor=white)

![DevShelf home screen](docs/screenshots/home.png)

</div>

> Screenshots use DevShelf's **Demo mode**, which shows sample data.

## Why DevShelf?

After a few semesters, most student PCs have three Pythons, dozens of pip packages and some npm tools
that nobody remembers installing. DevShelf lists them all in one place, keeps a short note on **why**
each one is there, and lets you install or remove pip and npm packages with a few clicks.

It runs only on your computer at `127.0.0.1`. There is no login, no cloud and no Docker.

## Features

| | |
|---|---|
| **Find everything** | Python (every version), Node.js, Java, GCC/G++, Clang, .NET, Go, Rust, PHP, Ruby, Git, plus pip, global npm, winget and VS Code extensions |
| **Search and filter** | Fast search with filters for kind, manager and collection, and sorting |
| **"Why do I have this?"** | A note on every item that stays after rescans |
| **Collections** | Group items, for example by course or project; one item can be in several collections |
| **Install and uninstall** | pip and global npm packages, each with an exact registry lookup, a reason and a confirmation |
| **Clean up** | Suggestions to review, with clear reasons; DevShelf never deletes anything by itself |
| **History** | Every install and uninstall, with its reason and full technical details |
| **Honest dates** | Every date is marked as *known*, *estimated* or *unknown*, and DevShelf never guesses |
| **Light and dark mode** | Plus loading, empty and error states throughout |

## Screenshots

<table>
  <tr>
    <td width="50%"><b>Library</b><br><img src="docs/screenshots/library.png" alt="Library with search, filters and collections"></td>
    <td width="50%"><b>Details and note</b><br><img src="docs/screenshots/details.png" alt="Details panel with the Why do I have this note"></td>
  </tr>
  <tr>
    <td><b>Install with a reason</b><br><img src="docs/screenshots/install.png" alt="Install page with package lookup"></td>
    <td><b>Plain-English result</b><br><img src="docs/screenshots/install-result.png" alt="Install result with technical details"></td>
  </tr>
  <tr>
    <td><b>Clean up suggestions</b><br><img src="docs/screenshots/cleanup.png" alt="Clean up page with reasons"></td>
    <td><b>History</b><br><img src="docs/screenshots/history.png" alt="History of installs"></td>
  </tr>
  <tr>
    <td colspan="2"><b>Dark mode</b><br><img src="docs/screenshots/dark-mode.png" alt="Home screen in dark mode"></td>
  </tr>
</table>

## Getting started

**You need:** Windows 10 or 11, and [Python 3.10+](https://www.python.org/downloads/) with the `py` launcher
(the standard python.org installer adds it).

1. Download or clone this repository.
2. Double-click **`start.bat`**.
3. Wait about a minute the first time, while DevShelf sets itself up. This needs internet.
4. Your browser opens DevShelf. Keep the black window open, because closing it stops DevShelf.

Node.js is not needed to run DevShelf, because the built interface is included in `frontend/dist`.

### Demo mode

Double-click **`demo.bat`** to explore DevShelf with sample data. In demo mode nothing is scanned or
changed: installs and uninstalls are only simulated, and a banner says so on every page.

### Run the tests

Run `start.bat` once, then double-click **`run_tests.bat`**. To run them from a terminal instead:

```bash
cd backend
python -m pytest -q
```

## How it works

```
Browser (React)  ──HTTP──>  FastAPI on 127.0.0.1  ──>  Scanners (parallel, with timeouts)
                                   │                    pip · npm · winget · VS Code · languages
                                   ├──>  SQLite: scan cache, notes, collections, history
                                   └──>  Actions: pip / npm install and uninstall (one at a time)
```

- Scanners read JSON or metadata files where they can, such as Python package metadata, each npm
  package's `package.json` and VS Code's `extensions.json`, and parse winget's text table carefully.
- If one scanner fails or times out, the others still finish.
- Notes and collections are keyed by *manager + environment + name*, so they survive rescans.

## Safety

- The backend only accepts a fixed list of actions. It never runs a raw command from the browser.
- Commands run without a shell (`shell=False`). `npm.cmd` and `code.cmd` are resolved to the real
  programs, so `cmd.exe` is not needed.
- Package names are checked against PyPI and npm naming rules and must exist on the registry.
  Flags, URLs, paths and shell characters are rejected.
- Every change needs a per-session token and a matching `Origin` and `Host`, so other websites cannot
  control DevShelf.
- Only one install or uninstall runs at a time. `pip`, `setuptools`, `wheel`, `npm` and `corepack`
  can never be removed.

## Tech stack

| Part | Tools |
|---|---|
| Backend | Python, FastAPI, SQLite |
| Frontend | React, Vite, TypeScript, Tailwind CSS, lucide-react |
| Tests | pytest, with all package-manager commands mocked |

To work on the interface:

```bash
cd frontend
npm install
npm run dev      # while DevShelf is running; API calls are forwarded to it
npm run build    # writes frontend/dist, which DevShelf serves
```

## Project structure

```
├── start.bat              start DevShelf
├── demo.bat               start Demo mode
├── run_tests.bat          run the tests
├── backend/
│   ├── run.py             starts the server and opens the browser
│   ├── app/
│   │   ├── main.py        API and security checks
│   │   ├── scanners/      one scanner per tool or package manager
│   │   ├── actions.py     install and uninstall
│   │   ├── cleanup.py     clean-up suggestions
│   │   ├── demo.py        demo sample data
│   │   └── db.py          SQLite storage
│   └── tests/
├── frontend/
│   ├── src/               React app
│   └── dist/              built interface
└── docs/screenshots/
```

## Limitations

- Windows only.
- Only pip and global npm packages can be installed or removed. winget apps, VS Code extensions and
  languages are view-only.
- Virtual environments, conda environments and project-level `node_modules` are not scanned.
- winget has no JSON list output, so very long names may be cut off.
- Install dates are only *known* for items installed through DevShelf and for VS Code extensions.
  Last-used dates are always *unknown*, because Windows keeps no reliable record of them.
- Some Pythons, such as the one inside MSYS2, block pip installs. DevShelf explains this when it
  happens.
- Uninstalling a pip package does not remove the packages it brought along.

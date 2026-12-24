"""Start DevShelf on 127.0.0.1 and open the browser."""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def pick_port(preferred: int) -> int:
    for p in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", p))
                return s.getsockname()[1]
            except OSError:
                continue
    raise RuntimeError("no free port")


def open_when_ready(url: str, port: int) -> None:
    for _ in range(100):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                webbrowser.open(url)
                return
        except OSError:
            time.sleep(0.2)


def main() -> None:
    import uvicorn

    from app.main import create_app

    port = pick_port(int(os.environ.get("DEVSHELF_PORT", "8765")))
    os.environ["DEVSHELF_PORT"] = str(port)
    app = create_app(port=port)
    url = f"http://127.0.0.1:{port}/"
    print(f"\n  DevShelf is running at {url}\n  Keep this window open. Close it to stop DevShelf.\n")
    if not os.environ.get("DEVSHELF_NO_BROWSER"):
        threading.Thread(target=open_when_ready, args=(url, port), daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()

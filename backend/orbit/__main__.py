"""Entry: python -m orbit [--dev | --headless] [--port N] [--home DIR]."""

from __future__ import annotations

import argparse
import logging
import logging.handlers
import os
import socket
import sys
import threading
import time

import uvicorn

from orbit.config import load_settings


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _setup_logging(logs_dir: os.PathLike[str] | str, verbose: bool) -> None:
    os.makedirs(logs_dir, exist_ok=True)
    handlers: list[logging.Handler] = [
        logging.handlers.RotatingFileHandler(
            os.path.join(logs_dir, "orbit.log"), maxBytes=2_000_000, backupCount=3, encoding="utf-8"
        )
    ]
    if sys.stderr is not None:  # exe --windowed không có stderr
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
        force=True,
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="orbit")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dev", action="store_true", help="cửa sổ trỏ vào Vite dev server (hot reload)")
    mode.add_argument("--headless", action="store_true", help="chỉ chạy backend + frontend build (cho e2e)")
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--home", default=None, help="ORBIT_HOME (db, log, cache)")
    ap.add_argument("--vite-url", default="http://localhost:5173")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    from orbit import desktop

    if not args.headless and not desktop.acquire_single_instance():
        return 0  # đã có cửa sổ Orbit: đã focus nó

    settings = load_settings(args.home)
    _setup_logging(settings.paths.logs_dir, args.verbose)
    log = logging.getLogger("orbit")
    log.info("ORBIT_HOME=%s", settings.paths.home)
    from orbit.config import STARTUP_WARNINGS

    for msg in STARTUP_WARNINGS:
        log.warning(msg)

    from orbit.app import create_app

    port = args.port or (8765 if args.dev else _free_port())
    app = create_app(settings, serve_frontend=not args.dev)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_config=None, ws="websockets")
    server = uvicorn.Server(config)

    if args.headless:
        print(f"Orbit headless: http://127.0.0.1:{port}", flush=True)
        server.run()
        return 0

    thread = threading.Thread(target=server.run, name="orbit-server", daemon=True)
    thread.start()
    deadline = time.time() + 20
    while not server.started and thread.is_alive() and time.time() < deadline:
        time.sleep(0.05)
    if not server.started:
        log.error("backend không khởi động được")
        return 1

    url = args.vite_url if args.dev else f"http://127.0.0.1:{port}/"
    icon = settings.paths.bundle / "assets" / "orbit.ico"

    def on_closed() -> None:
        server.should_exit = True

    desktop.run_window(url, settings.paths.home / "webview", on_closed, icon=icon)
    server.should_exit = True
    thread.join(timeout=5)
    return 0


if __name__ == "__main__":
    sys.exit(main())

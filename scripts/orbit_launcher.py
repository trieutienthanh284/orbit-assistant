"""Entry cho PyInstaller (Orbit.exe).

Bản --windowed không có console: mọi exception chưa bắt (luồng chính và luồng nền) được ghi vào
%LOCALAPPDATA%\\Orbit\\logs\\crash.log (hoặc $ORBIT_HOME\\logs\\crash.log).
"""

from __future__ import annotations

import os
import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path


def crash_log_path() -> Path:
    home = os.environ.get("ORBIT_HOME") or str(Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Orbit")
    return Path(home) / "logs" / "crash.log"


def write_crash(exc_type, exc, tb, where: str = "main") -> None:
    try:
        path = crash_log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"=== {datetime.now().isoformat(timespec='seconds')} [{where}] ===\n")
            f.write("".join(traceback.format_exception(exc_type, exc, tb)) + "\n")
    except Exception:  # noqa: BLE001 — ghi log lỗi không được gây lỗi mới
        pass


def _excepthook(exc_type, exc, tb) -> None:
    write_crash(exc_type, exc, tb)
    sys.__excepthook__(exc_type, exc, tb)


def _thread_excepthook(args: threading.ExceptHookArgs) -> None:
    write_crash(
        args.exc_type,
        args.exc_value,
        args.exc_traceback,
        where=f"thread {args.thread.name if args.thread else '?'}",
    )


def install_crash_hooks() -> None:
    sys.excepthook = _excepthook
    threading.excepthook = _thread_excepthook


if __name__ == "__main__":
    install_crash_hooks()
    from orbit.__main__ import main

    sys.exit(main())

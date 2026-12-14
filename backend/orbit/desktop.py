"""Cửa sổ pywebview + single-instance (Windows named mutex)."""

from __future__ import annotations

import ctypes
import logging
import sys
from collections.abc import Callable
from pathlib import Path

log = logging.getLogger(__name__)

WINDOW_TITLE = "Orbit"
MUTEX_NAME = "Local\\OrbitAssistant.SingleInstance"
ERROR_ALREADY_EXISTS = 183
SW_RESTORE = 9

_mutex_handle: int | None = None


def acquire_single_instance() -> bool:
    """True nếu đây là phiên đầu tiên. Phiên thứ hai: đưa cửa sổ cũ lên trước rồi trả False."""
    global _mutex_handle
    if sys.platform != "win32":
        return True
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        focus_existing_window()
        return False
    _mutex_handle = handle
    return True


def focus_existing_window() -> bool:
    if sys.platform != "win32":
        return False
    user32 = ctypes.windll.user32
    hwnd = user32.FindWindowW(None, WINDOW_TITLE)
    if not hwnd:
        return False
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    user32.SetForegroundWindow(hwnd)
    return True


def run_window(url: str, storage_dir: Path, on_closed: Callable[[], None], icon: Path | None = None) -> None:
    import webview  # import muộn: chế độ headless không cần pywebview

    window = webview.create_window(
        WINDOW_TITLE,
        url,
        width=1400,
        height=880,
        min_size=(1100, 700),
        background_color="#0B0D14",
        text_select=True,
    )
    window.events.closed += on_closed
    storage_dir.mkdir(parents=True, exist_ok=True)
    kwargs: dict[str, object] = {"private_mode": False, "storage_path": str(storage_dir)}
    if icon and icon.exists():
        kwargs["icon"] = str(icon)
    webview.start(**kwargs)  # type: ignore[arg-type]

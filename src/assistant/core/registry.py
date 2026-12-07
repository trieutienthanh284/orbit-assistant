"""Tự phát hiện module: mỗi package con của ``assistant.modules`` có file ``module.py``
được coi là một module. Thêm tính năng mới = thêm thư mục mới, không sửa code lõi.
"""

from __future__ import annotations

import importlib
import importlib.util
import pkgutil


def discover_modules(package: str) -> list[str]:
    """Trả về danh sách key module (tên thư mục) có ``module.py`` trong ``package``."""
    pkg = importlib.import_module(package)
    keys: list[str] = []
    for info in pkgutil.iter_modules(pkg.__path__):
        if not info.ispkg or info.name.startswith("_"):
            continue
        if importlib.util.find_spec(f"{package}.{info.name}.module") is not None:
            keys.append(info.name)
    return sorted(keys)


def extension_path(package: str, key: str) -> str:
    """Đường dẫn extension của discord.py cho module ``key``."""
    return f"{package}.{key}.module"

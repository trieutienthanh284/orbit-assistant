"""Cấu hình: đường dẫn, settings.yaml (+ example), .env, profile.local.yaml."""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import dotenv_values

FROZEN = getattr(sys, "frozen", False)


def _bundle_dir() -> Path:
    """Thư mục chứa tài nguyên đi kèm (frontend build, modules, migrations)."""
    if FROZEN:
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[2]  # repo root


# File do người dùng hoặc script PowerShell tạo có thể có BOM → luôn đọc bằng utf-8-sig.
TEXT_ENCODING = "utf-8-sig"

# Cảnh báo phát sinh trước khi logging được cấu hình; __main__ ghi lại sau khi setup log.
STARTUP_WARNINGS: list[str] = []


def _warn(msg: str) -> None:
    STARTUP_WARNINGS.append(msg)
    logging.getLogger(__name__).warning(msg)


def read_build_info(info: Path) -> Path | None:
    """repo_root trong build_info.json. File thiếu/hỏng hoặc thư mục không còn → None (không crash)."""
    if not info.exists():
        return None
    try:
        data = json.loads(info.read_text(encoding=TEXT_ENCODING))
        raw = data.get("repo_root")
    except (OSError, ValueError, AttributeError) as exc:
        _warn(f"build_info.json không đọc được ({exc}); dùng thư mục cấu hình mặc định")
        return None
    if not isinstance(raw, str) or not raw.strip():
        _warn("build_info.json thiếu repo_root; dùng thư mục cấu hình mặc định")
        return None
    root = Path(raw)
    if not root.is_absolute() or not root.is_dir():
        _warn(f"repo_root trong build_info.json không tồn tại: {root}")
        return None
    return root


def _repo_root() -> Path | None:
    """Repo root khi chạy từ mã nguồn; khi là exe thì lấy từ build_info (nếu thư mục còn tồn tại)."""
    if not FROZEN:
        return Path(__file__).resolve().parents[2]
    return read_build_info(_bundle_dir() / "build_info.json")


@dataclass
class Paths:
    bundle: Path
    config_root: Path  # nơi có .env, config/, secrets/
    home: Path  # ORBIT_HOME: db, log, cache

    @property
    def modules_dir(self) -> Path:
        override = os.environ.get("ORBIT_MODULES_DIR")
        return Path(override) if override else self.bundle / "backend" / "modules"

    @property
    def frontend_dist(self) -> Path:
        return self.bundle / "frontend" / "dist"

    @property
    def core_migrations(self) -> Path:
        return Path(__file__).resolve().parent / "migrations"

    @property
    def db_file(self) -> Path:
        return self.home / "orbit.db"

    @property
    def logs_dir(self) -> Path:
        return self.home / "logs"

    @property
    def secrets_dir(self) -> Path:
        return self.config_root / "secrets"


def resolve_paths(home: str | os.PathLike[str] | None = None) -> Paths:
    bundle = _bundle_dir()
    repo = _repo_root()
    config_root = Path(os.environ.get("ORBIT_CONFIG_DIR") or repo or Path.home() / "Orbit")
    if home is None:
        home = os.environ.get("ORBIT_HOME")
    if home is None:
        home = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Orbit" if FROZEN else bundle / ".orbit"
    home_path = Path(home)
    home_path.mkdir(parents=True, exist_ok=True)
    return Paths(bundle=bundle, config_root=config_root, home=home_path)


def _deep_merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding=TEXT_ENCODING))
    except (OSError, yaml.YAMLError) as exc:
        _warn(f"{path.name} không đọc được ({exc}); bỏ qua file này")
        return {}
    return data if isinstance(data, dict) else {}


def load_env_file(path: Path) -> dict[str, str]:
    """Đọc .env (bỏ BOM: BOM dính vào tên biến đầu tiên sẽ làm mất GEMINI_API_KEY mà không báo lỗi)."""
    if not path.exists():
        return {}
    return {k: v for k, v in dotenv_values(path, encoding=TEXT_ENCODING).items() if v}


@dataclass
class Settings:
    paths: Paths
    data: dict[str, Any] = field(default_factory=dict)
    env: dict[str, str] = field(default_factory=dict)
    profile_seed: dict[str, Any] = field(default_factory=dict)

    def get(self, dotted: str, default: Any = None) -> Any:
        cur: Any = self.data
        for part in dotted.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return default
            cur = cur[part]
        return cur

    def secret(self, name: str) -> str | None:
        value = os.environ.get(name) or self.env.get(name)
        return value or None


def load_settings(home: str | os.PathLike[str] | None = None) -> Settings:
    paths = resolve_paths(home)
    example = paths.bundle / "config" / "settings.example.yaml"
    if not example.exists():
        example = paths.config_root / "config" / "settings.example.yaml"
    data = _deep_merge(_load_yaml(example), _load_yaml(paths.config_root / "config" / "settings.yaml"))
    env_file = paths.config_root / ".env"
    env = load_env_file(env_file)
    profile_seed = _load_yaml(paths.config_root / "config" / "profile.local.yaml")
    return Settings(paths=paths, data=data, env=env, profile_seed=profile_seed)

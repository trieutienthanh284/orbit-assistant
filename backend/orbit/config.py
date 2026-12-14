"""Cấu hình: đường dẫn, settings.yaml (+ example), .env, profile.local.yaml."""

from __future__ import annotations

import json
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


def _repo_root() -> Path | None:
    """Repo root khi chạy từ mã nguồn; khi là exe thì lấy từ build_info (nếu thư mục còn tồn tại)."""
    if not FROZEN:
        return Path(__file__).resolve().parents[2]
    info = _bundle_dir() / "build_info.json"
    if info.exists():
        root = Path(json.loads(info.read_text(encoding="utf-8")).get("repo_root", ""))
        if root.is_dir():
            return root
    return None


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
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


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
    env = {k: v for k, v in dotenv_values(env_file).items() if v} if env_file.exists() else {}
    profile_seed = _load_yaml(paths.config_root / "config" / "profile.local.yaml")
    return Settings(paths=paths, data=data, env=env, profile_seed=profile_seed)

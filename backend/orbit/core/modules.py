"""Module runtime: manifest, hợp đồng BotModule, loader (spec mục 4.2, 4.3)."""

from __future__ import annotations

import importlib
import importlib.machinery
import importlib.util
import logging
import re
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

from orbit.core.blocks import Block

log = logging.getLogger(__name__)

PACKAGE_PREFIX = "orbit_modules"


class BotPersona(BaseModel):
    name: str
    handle: str
    role: str
    icon: str = "bot"
    color: str = "#8B5CF6"
    avatar: str = "generic"  # mercury|terra|saturn|venus|jupiter|generic
    intro: str = ""
    quick_actions: list[str] = Field(default_factory=list)
    has_room: bool = True


class Manifest(BaseModel):
    id: str
    version: str = "0.1.0"
    enabled: bool = True
    order: int = 100
    bot: BotPersona
    capabilities_provided: list[str] = Field(default_factory=list)
    capabilities_required: list[str] = Field(default_factory=list)
    sources: list[dict[str, Any]] = Field(default_factory=list)
    intents_hint: list[str] = Field(default_factory=list)


@dataclass
class IncomingMessage:
    id: int
    room_id: str
    text: str
    mentions: list[str] = field(default_factory=list)


@dataclass
class CardAction:
    message_id: int
    block_id: str
    action_id: str
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class TurnContext:
    room_id: str
    room_kind: str
    module_id: str
    notify: Callable[[str, dict[str, Any]], Awaitable[None]] | None = None


@dataclass
class ModuleContext:
    """Dịch vụ core cấp cho module. Giai đoạn 0.2 bổ sung bus, llm, sources, geo, profile."""

    module_id: str
    config: dict[str, Any]
    log: logging.Logger
    services: dict[str, Any] = field(default_factory=dict)

    def __getattr__(self, name: str) -> Any:
        services = self.__dict__.get("services", {})
        if name in services:
            return services[name]
        raise AttributeError(name)


class BotModule:
    """Lớp cơ sở cho bot. Module ghi đè on_message / on_action."""

    manifest: Manifest

    async def setup(self, ctx: ModuleContext) -> None:
        self.ctx = ctx

    async def on_message(self, msg: IncomingMessage, turn: TurnContext) -> list[Block]:
        return []

    async def on_action(self, action: CardAction, turn: TurnContext) -> list[Block]:
        return []


@dataclass
class LoadedModule:
    manifest: Manifest
    path: Path
    bot: BotModule

    @property
    def id(self) -> str:
        return self.manifest.id


def read_manifest(path: Path) -> Manifest:
    data = yaml.safe_load((path / "manifest.yaml").read_text(encoding="utf-8-sig")) or {}
    # id / name / handle bỏ trống → lấy theo tên thư mục (module mới copy từ _template chạy ngay)
    data.setdefault("id", path.name)
    bot = data.setdefault("bot", {})
    bot.setdefault("name", path.name.replace("_", " ").replace("-", " ").title())
    bot.setdefault("handle", re.sub(r"[^a-z0-9]", "", path.name.lower()) or path.name.lower())
    manifest = Manifest.model_validate(data)
    if manifest.id != path.name:
        raise ValueError(f"manifest id '{manifest.id}' khác tên thư mục '{path.name}'")
    return manifest


def _import_module_package(module_dir: Path) -> Any:
    """Import backend/modules/<id> thành package orbit_modules.<id> (cho phép import tương đối bên trong)."""
    if PACKAGE_PREFIX not in sys.modules:
        root_spec = importlib.machinery.ModuleSpec(PACKAGE_PREFIX, None, is_package=True)
        root_spec.submodule_search_locations = [str(module_dir.parent)]
        sys.modules[PACKAGE_PREFIX] = importlib.util.module_from_spec(root_spec)
    pkg_name = f"{PACKAGE_PREFIX}.{module_dir.name}"
    for key in [k for k in sys.modules if k == pkg_name or k.startswith(pkg_name + ".")]:
        del sys.modules[key]  # nạp lại sạch (đổi thư mục modules / khởi động lại trong cùng process)
    init = module_dir / "__init__.py"
    if init.exists():
        spec = importlib.util.spec_from_file_location(
            pkg_name, init, submodule_search_locations=[str(module_dir)]
        )
    else:
        spec = importlib.machinery.ModuleSpec(pkg_name, None, is_package=True)
        spec.submodule_search_locations = [str(module_dir)]
    if spec is None:
        raise ImportError(f"không tạo được spec cho {module_dir}")
    pkg = importlib.util.module_from_spec(spec)
    sys.modules[pkg_name] = pkg
    if spec.loader is not None:
        spec.loader.exec_module(pkg)
    return importlib.import_module(f"{pkg_name}.bot")


def discover(modules_dir: Path) -> list[Path]:
    if not modules_dir.is_dir():
        return []
    return sorted(
        p
        for p in modules_dir.iterdir()
        if p.is_dir() and not p.name.startswith(("_", ".")) and (p / "manifest.yaml").exists()
    )


def load_modules(modules_dir: Path) -> list[LoadedModule]:
    loaded: list[LoadedModule] = []
    handles: set[str] = set()
    for path in discover(modules_dir):
        try:
            manifest = read_manifest(path)
            if not manifest.enabled:
                log.info("module %s disabled", manifest.id)
                continue
            if manifest.bot.handle.lower() in handles:
                raise ValueError(f"handle @{manifest.bot.handle} bị trùng")
            bot_mod = _import_module_package(path)
            bot_cls = getattr(bot_mod, "Bot", None)
            if bot_cls is None:
                raise ImportError(f"{path.name}/bot.py thiếu class Bot")
            bot: BotModule = bot_cls()
            bot.manifest = manifest
            handles.add(manifest.bot.handle.lower())
            loaded.append(LoadedModule(manifest=manifest, path=path, bot=bot))
        except Exception:  # module lỗi không được làm sập app
            log.exception("không nạp được module %s", path.name)
    loaded.sort(key=lambda m: (m.manifest.order, m.id))
    return loaded

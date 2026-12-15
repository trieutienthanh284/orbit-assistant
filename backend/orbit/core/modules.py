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
from typing import Any, Protocol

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


class TurnRuntime(Protocol):
    """Phần runtime mà TurnContext gọi tới (do core cài đặt)."""

    async def post(self, turn: TurnContext, blocks: list[Block], text: str = "") -> dict[str, Any]: ...
    async def update_card(
        self,
        message_id: int,
        block_id: str,
        *,
        state: str | None = None,
        data: dict[str, Any] | None = None,
        actions: list[dict[str, Any]] | None = None,
    ) -> None: ...
    async def set_task_state(self, turn: TurnContext, state: dict[str, Any]) -> None: ...
    async def close_task(self, turn: TurnContext, summary: str | None, reason: str) -> None: ...


@dataclass
class TurnContext:
    """Một lượt xử lý (spec 4.2): phòng, task hiện tại (state + tin gần nhất), reply/update_card/ask."""

    room_id: str
    room_kind: str
    module_id: str
    task: dict[str, Any] | None = None
    history: list[dict[str, str]] = field(default_factory=list)  # ≤ N tin của task đang mở (đã rút gọn)
    runtime: TurnRuntime | None = None

    @property
    def task_id(self) -> str | None:
        return self.task["id"] if self.task else None

    @property
    def state(self) -> dict[str, Any]:
        return dict(self.task["state"]) if self.task else {}

    async def reply(self, *blocks: Block, text: str = "") -> dict[str, Any] | None:
        """Đăng ngay một tin (vd tiến trình) — ngoài danh sách block trả về cuối lượt."""
        if self.runtime is None:
            return None
        return await self.runtime.post(self, list(blocks), text)

    async def ask(self, question: str, options: list[str]) -> dict[str, Any] | None:
        """Hỏi lại khi thiếu tham số: câu hỏi + chip trả lời nhanh."""
        from orbit.core.blocks import Action

        block = Block(
            type="bot_chips",
            owner_module=self.module_id,
            data={"message": question, "mode": "reply"},
            actions=[Action(id="reply", label=o, payload={"text": o}) for o in options],
        )
        return await self.reply(block)

    async def update_card(self, message_id: int, block_id: str, **changes: Any) -> None:
        if self.runtime is not None:
            await self.runtime.update_card(message_id, block_id, **changes)

    async def set_state(self, state: dict[str, Any]) -> None:
        if self.task is not None:
            self.task["state"] = state
        if self.runtime is not None:
            await self.runtime.set_task_state(self, state)

    async def close_task(self, summary: str | None = None, reason: str = "done") -> None:
        if self.runtime is not None:
            await self.runtime.close_task(self, summary, reason)


_CORE_TABLES = (
    "rooms",
    "messages",
    "tasks",
    "pending_actions",
    "sources",
    "fetch_log",
    "cache",
    "geo_places",
    "geo_routes",
    "profile",
    "llm_usage",
    "schema_migrations",
)
_CORE_TABLE_RE = re.compile(
    r"\b(?:from|join|into|update|table)\s+[\"`]?(" + "|".join(_CORE_TABLES) + r")\b", re.I
)


class ModuleDB:
    """DB cho module: chỉ bảng của module (tiền tố riêng). Chạm bảng core → PermissionError."""

    def __init__(self, db: Any, module_id: str):
        self._db = db
        self.module_id = module_id

    def _check(self, sql: str) -> None:
        m = _CORE_TABLE_RE.search(sql)
        if m:
            raise PermissionError(f"module {self.module_id} không được truy cập bảng core '{m.group(1)}'")

    async def execute(self, sql: str, params: dict[str, Any] | None = None) -> Any:
        self._check(sql)
        return await self._db.execute(sql, params)

    async def execute_many(self, sql: str, rows: list[dict[str, Any]]) -> None:
        self._check(sql)
        await self._db.execute_many(sql, rows)

    async def fetch_all(self, sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        self._check(sql)
        return await self._db.fetch_all(sql, params)

    async def fetch_one(self, sql: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
        self._check(sql)
        return await self._db.fetch_one(sql, params)


@dataclass
class ModuleContext:
    """Dịch vụ core cấp cho module (spec 4.2): bus, llm, db, sources, geo, profile (chỉ đọc), config, log.

    `post(room_id, blocks)` đăng tin vào phòng (vd Terra gửi card duyệt nguồn).
    `directory()` trả danh sách bot (persona + intents_hint) — để Mercury phân loại mà không import module khác.
    `admin` chỉ có ở module `system` (Terra): ghi hồ sơ, thống kê token, dọn dẹp DB.
    """

    module_id: str
    config: dict[str, Any]
    log: logging.Logger
    bus: Any = None
    llm: Any = None
    db: ModuleDB | None = None
    sources: Any = None
    geo: Any = None
    google: Any = None
    config_dir: Path | None = None
    profile: Any = None
    post: Callable[..., Awaitable[dict[str, Any]]] | None = None
    directory: Callable[[], list[dict[str, Any]]] | None = None
    admin: Any = None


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

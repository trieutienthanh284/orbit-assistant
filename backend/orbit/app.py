"""FastAPI app factory: REST /api, WebSocket /ws, phục vụ frontend build."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from orbit import __version__
from orbit.config import Settings, load_settings
from orbit.core.admin import SystemAdmin
from orbit.core.blocks import Action, Block, notice_block
from orbit.core.bus import Bus, CapabilityError
from orbit.core.conversation import LOBBY_ID, ConversationService
from orbit.core.geo import LOCAL_TZ, Geo
from orbit.core.google_auth import GoogleAuth, GoogleFacade
from orbit.core.llm import LLM
from orbit.core.modules import (
    CardAction,
    IncomingMessage,
    LoadedModule,
    ModuleContext,
    ModuleDB,
    TurnContext,
    load_modules,
)
from orbit.core.profile import ProfileReader, ProfileStore
from orbit.core.router import parse_mentions, strip_mentions
from orbit.core.sources import SourceGateway, SourcesFacade
from orbit.core.storage import Database, utcnow
from orbit.core.tasks import TaskService, is_closing_phrase

log = logging.getLogger(__name__)

PREF_DEFAULTS: dict[str, Any] = {"theme": "dark", "right_panel": True}
ROUTE_CONFIDENCE = 0.7
SWEEP_SECONDS = 600


class Hub:
    """Danh sách kết nối WebSocket; phát sự kiện tới mọi client."""

    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()

    async def broadcast(self, event: str, data: dict[str, Any]) -> None:
        payload = json.dumps({"type": event, "data": data}, ensure_ascii=False)
        dead: list[WebSocket] = []
        for ws in list(self.clients):
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)


class Orbit:
    """Trạng thái runtime: DB, bus, dịch vụ core, module, hội thoại. Cài đặt TurnRuntime cho TurnContext."""

    def __init__(
        self,
        settings: Settings,
        *,
        http_transport: httpx.AsyncBaseTransport | None = None,
        llm_transport: httpx.AsyncBaseTransport | None = None,
        google_login: Any = None,
    ):
        self.settings = settings
        self.db = Database(settings.paths.db_file)
        self.conv = ConversationService(self.db)
        self.hub = Hub()
        self.bus = Bus()
        self.profile = ProfileStore(self.db)
        self.tasks = TaskService(
            self.db,
            idle_hours=float(settings.get("conversation.task_idle_hours", 2)),
            max_context_messages=int(settings.get("llm.max_context_messages", 10)),
        )
        self.gateway = SourceGateway(
            self.db,
            self.bus,
            rate_limit_seconds=float(settings.get("sources.rate_limit_seconds", 2)),
            timeout_seconds=float(settings.get("sources.timeout_seconds", 15)),
            approval_timeout_seconds=float(settings.get("sources.approval_timeout_seconds", 120)),
            transport=http_transport,
            contact=settings.secret("NOMINATIM_EMAIL"),
        )
        self.llm = LLM(
            self.db,
            settings.secret("GEMINI_API_KEY"),
            dict(settings.get("llm.models", {}) or {}),
            transport=llm_transport,
        )
        self.geo = Geo(self.db, self.gateway, ors_key=settings.secret("ORS_API_KEY"))
        self.google = GoogleAuth(
            settings.paths.secrets_dir, bus=self.bus, transport=http_transport, login_runner=google_login
        )
        self.admin = SystemAdmin(
            self.db, self.bus, self.profile, settings, self.llm, self.gateway, self.geo, self.google
        )
        self.admin.spawn = self.spawn  # type: ignore[attr-defined]
        self.modules: list[LoadedModule] = []
        self.by_id: dict[str, LoadedModule] = {}
        self.handles: dict[str, str] = {}
        self._bg: set[asyncio.Task[Any]] = set()
        self._sweeper: asyncio.Task[Any] | None = None

    # ---- vòng đời ----
    async def start(self) -> None:
        await self.db.migrate("core", self.settings.paths.core_migrations)
        await self.profile.seed(self.settings.profile_seed)
        await self.geo.register_sources()
        self._register_core_capabilities()
        self.modules = load_modules(self.settings.paths.modules_dir)
        self._index_modules()
        for mod in list(self.modules):
            try:
                await self.db.migrate(mod.id, mod.path / "migrations")
                await mod.bot.setup(self._module_context(mod))
            except Exception:
                log.exception("module %s lỗi khi setup → tắt", mod.id)
                self.bus.unregister_owner(mod.id)
                self.modules.remove(mod)
        self._index_modules()
        await self.conv.seed_rooms(self.modules)
        await self._seed_prefs()
        if self.llm.available and self.settings.get("llm.auto_select_models", True):
            self.spawn(self._select_models())
        self._sweeper = self.spawn(self._sweep_idle_tasks())
        await self.bus.publish("app.started", {"modules": [m.id for m in self.modules]})

    def _index_modules(self) -> None:
        self.by_id = {m.id: m for m in self.modules}
        self.handles = {m.manifest.bot.handle.lower(): m.id for m in self.modules}

    async def stop(self) -> None:
        for t in list(self._bg):
            t.cancel()
        for t in list(self._bg):
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await t
        await self.gateway.close()
        await self.llm.close()
        await self.google.close()
        await self.db.close()

    def spawn(self, coro: Any) -> asyncio.Task[Any]:
        task = asyncio.create_task(_safe(coro))
        self._bg.add(task)
        task.add_done_callback(self._bg.discard)
        return task

    async def idle(self) -> None:
        """Chờ mọi tác vụ nền (trừ vòng quét) xong — dùng trong test."""
        while True:
            pending = [t for t in self._bg if not t.done() and t is not self._sweeper]
            if not pending:
                return
            await asyncio.wait(pending, timeout=5)

    async def _select_models(self) -> None:
        chosen = await self.llm.select_models()
        log.info(
            "models.list → fast=%s smart=%s (đang dùng %s)", chosen["fast"], chosen["smart"], self.llm.models
        )
        await self.admin.set_internal("terra.models_available", chosen)

    async def _sweep_idle_tasks(self) -> None:
        while True:
            for task in await self.tasks.stale_open():
                await self.close_task_by_id(task["id"], "idle")
            await asyncio.sleep(SWEEP_SECONDS)

    def _register_core_capabilities(self) -> None:
        async def geocode(p: dict[str, Any]) -> list[dict[str, Any]]:
            return [pl.to_dict() for pl in await self.geo.geocode(str(p.get("query", "")))]

        async def route(p: dict[str, Any]) -> dict[str, Any]:
            depart = (
                datetime.fromisoformat(p["depart_at"].replace("Z", "+00:00")) if p.get("depart_at") else None
            )
            r = await self.geo.route(tuple(p["origin"]), tuple(p["dest"]), depart)  # type: ignore[arg-type]
            return r.to_dict()

        self.bus.register("geo.geocode", "core", geocode)
        self.bus.register("geo.route", "core", route)

    def _module_context(self, mod: LoadedModule) -> ModuleContext:
        async def post(
            room_id: str, blocks: list[Block], text: str = "", task_id: str | None = None
        ) -> dict[str, Any]:
            return await self.post_message(room_id, mod.id, blocks, text=text, task_id=task_id)

        return ModuleContext(
            module_id=mod.id,
            config=self.settings.get(f"modules.{mod.id}", {}) or {},
            log=logging.getLogger(f"orbit.module.{mod.id}"),
            bus=self.bus,
            llm=self.llm,
            db=ModuleDB(self.db, mod.id),
            sources=SourcesFacade(self.gateway, mod.id),
            geo=self.geo,
            google=GoogleFacade(self.google),
            config_dir=self.settings.paths.config_root / "config",
            profile=ProfileReader(self.profile),
            post=post,
            directory=self.directory,
            admin=self.admin if mod.id == "system" else None,
        )

    def directory(self) -> list[dict[str, Any]]:
        return [
            {
                "module_id": m.id,
                "name": m.manifest.bot.name,
                "handle": m.manifest.bot.handle.lower(),
                "role": m.manifest.bot.role,
                "intents_hint": m.manifest.intents_hint,
                "has_room": m.manifest.bot.has_room,
            }
            for m in self.modules
        ]

    # ---- prefs (lưu trong bảng profile, khóa ui.*) ----
    async def _seed_prefs(self) -> None:
        default_theme = self.settings.get("ui.theme", "dark")
        for key, val in {**PREF_DEFAULTS, "theme": default_theme}.items():
            await self.db.execute(
                "INSERT OR IGNORE INTO profile (key, value_json, updated_at) VALUES (:k, :v, :t)",
                {"k": f"ui.{key}", "v": json.dumps(val), "t": utcnow()},
            )

    async def get_prefs(self) -> dict[str, Any]:
        rows = await self.db.fetch_all("SELECT key, value_json FROM profile WHERE key LIKE 'ui.%'")
        prefs = dict(PREF_DEFAULTS)
        prefs.update({r["key"][3:]: json.loads(r["value_json"]) for r in rows})
        return prefs

    async def set_prefs(self, updates: dict[str, Any]) -> dict[str, Any]:
        for key, val in updates.items():
            if key not in PREF_DEFAULTS:
                continue
            await self.db.execute(
                "INSERT INTO profile (key, value_json, updated_at) VALUES (:k, :v, :t)"
                " ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at",
                {"k": f"ui.{key}", "v": json.dumps(val), "t": utcnow()},
            )
        return await self.get_prefs()

    def bots_payload(self) -> list[dict[str, Any]]:
        out = []
        for m in self.modules:
            b = m.manifest.bot
            out.append(
                {
                    "module_id": m.id,
                    "name": b.name,
                    "handle": b.handle.lower(),
                    "role": b.role,
                    "icon": b.icon,
                    "color": b.color,
                    "avatar": b.avatar,
                    "intro": b.intro,
                    "quick_actions": b.quick_actions,
                    "has_room": b.has_room,
                }
            )
        return out

    # ---- TurnRuntime ----
    async def post(self, turn: TurnContext, blocks: list[Block], text: str = "") -> dict[str, Any]:
        return await self.post_message(turn.room_id, turn.module_id, blocks, text=text, task_id=turn.task_id)

    async def post_message(
        self,
        room_id: str,
        module_id: str | None,
        blocks: list[Block],
        *,
        text: str = "",
        task_id: str | None = None,
    ) -> dict[str, Any]:
        kind = "bot" if module_id in self.by_id else "system"
        msg = await self.conv.add_message(
            room_id,
            kind,
            sender_module_id=module_id if kind == "bot" else None,
            blocks=blocks,
            text=text,
            task_id=task_id,
        )
        await self.hub.broadcast("message_created", msg)
        return msg

    async def update_card(
        self,
        message_id: int,
        block_id: str,
        *,
        state: str | None = None,
        data: dict[str, Any] | None = None,
        actions: list[dict[str, Any]] | None = None,
    ) -> None:
        msg = await self.conv.get_message(message_id)
        if msg is None:
            return
        blocks = msg["blocks"]
        for b in blocks:
            if b.get("id") == block_id:
                if state is not None:
                    b.setdefault("meta", {})["state"] = state
                if data:
                    b["data"] = {**(b.get("data") or {}), **data}
                if actions is not None:
                    b["actions"] = actions
        updated = await self.conv.update_blocks(message_id, blocks)
        if updated:
            await self.hub.broadcast("message_updated", updated)

    async def set_task_state(self, turn: TurnContext, state: dict[str, Any]) -> None:
        if turn.task_id:
            await self.tasks.set_state(turn.task_id, state)

    async def close_task(self, turn: TurnContext, summary: str | None, reason: str) -> None:
        if turn.task_id:
            task_id = turn.task_id
            turn.task = None
            await self.close_task_by_id(task_id, reason, summary)

    async def close_task_by_id(self, task_id: str, reason: str, summary: str | None = None) -> None:
        closed = await self.tasks.close(task_id, reason, summary)
        if closed is None:
            return
        await self.hub.broadcast(
            "task_closed",
            {
                "task_id": task_id,
                "room_id": closed["room_id"],
                "summary": closed["summary"],
                "message_ids": closed["message_ids"],
            },
        )
        await self.post_message(closed["room_id"], closed["module_id"], [self.tasks.summary_block(closed)])

    # ---- luồng tin nhắn (F1) ----
    async def handle_user_message(self, room_id: str, text: str, client_msg_id: str | None) -> None:
        room = await self.conv.get_room(room_id)
        if room is None:
            raise HTTPException(404, "room not found")
        text = text.strip()
        if not text:
            return
        user_msg = await self.conv.add_message(room_id, "user", text=text, client_msg_id=client_msg_id)
        await self.hub.broadcast("message_created", user_msg)

        mentions = parse_mentions(text, self.handles)
        targets, reason = await self._route(room, text, mentions)
        if not targets:
            await self._mercury_ask(room_id)
            return
        if reason == "classified":
            name = self.by_id[targets[0]].manifest.bot.name
            await self.post_message(room_id, None, [], text=f"↪ Mercury chuyển cho @{name}")

        # "xong / ok cảm ơn" → đóng task đang mở, không cần gọi bot
        if is_closing_phrase(strip_mentions(text, self.handles)):
            closed_any = False
            for module_id in targets:
                task = await self.tasks.get_open(room_id, module_id)
                if task:
                    await self.tasks.attach_message(user_msg["id"], task["id"])
                    await self.close_task_by_id(task["id"], "user_done")
                    closed_any = True
            if closed_any:
                return

        for idx, module_id in enumerate(targets):
            await self._dispatch(room, module_id, user_msg, text, mentions, attach=idx == 0)

    async def _route(self, room: dict[str, Any], text: str, mentions: list[str]) -> tuple[list[str], str]:
        if room["kind"] == "dm" and room["bot_module_id"] in self.by_id:
            return [room["bot_module_id"]], "dm"
        if mentions:
            return mentions, "mention"
        followup_min = float(self.settings.get("conversation.followup_minutes", 10))
        recent = await self.tasks.recent_open_module(room["id"], followup_min)
        if recent in self.by_id:
            return [str(recent)], "followup"
        if self.bus.has("router.classify"):
            try:
                res = await self.bus.request(
                    "router.classify", {"text": text, "room_id": room["id"]}, timeout=20
                )
            except CapabilityError as exc:
                log.warning("router.classify lỗi: %s", exc)
                res = None
            if (
                res
                and res.get("module_id") in self.by_id
                and float(res.get("confidence", 0)) >= ROUTE_CONFIDENCE
            ):
                return [res["module_id"]], "classified"
        return [], "ask"

    async def _dispatch(
        self,
        room: dict[str, Any],
        module_id: str,
        user_msg: dict[str, Any],
        text: str,
        mentions: list[str],
        *,
        attach: bool,
    ) -> None:
        mod = self.by_id.get(module_id)
        if mod is None:
            return
        room_id = room["id"]
        task = await self.tasks.get_open(room_id, module_id)
        if task is None:
            task = await self.tasks.open(room_id, module_id, strip_mentions(text, self.handles) or text)
        if attach:
            await self.tasks.attach_message(user_msg["id"], task["id"])
        await self.tasks.touch(task["id"])
        history = await self.tasks.context_messages(task["id"])
        turn = TurnContext(
            room_id=room_id,
            room_kind=room["kind"],
            module_id=module_id,
            task=task,
            history=history,
            runtime=self,
        )
        incoming = IncomingMessage(id=user_msg["id"], room_id=room_id, text=text, mentions=mentions)
        await self.hub.broadcast("bot_typing", {"room_id": room_id, "bot": module_id, "typing": True})
        try:
            blocks = await mod.bot.on_message(incoming, turn)
        except Exception:
            log.exception("bot %s lỗi khi xử lý tin", module_id)
            blocks = [notice_block(module_id, "Mình gặp lỗi khi xử lý yêu cầu này.", "error")]
        finally:
            await self.hub.broadcast("bot_typing", {"room_id": room_id, "bot": module_id, "typing": False})
        if blocks:
            await self.post_message(room_id, module_id, blocks, task_id=turn.task_id)
            if turn.task_id:
                await self.tasks.touch(turn.task_id)

    async def handle_card_action(
        self, message_id: int, block_id: str, action_id: str, payload: dict[str, Any] | None = None
    ) -> None:
        msg = await self.conv.get_message(message_id)
        if msg is None:
            return
        block = next((b for b in msg["blocks"] if b.get("id") == block_id), None)
        if block is None:
            return
        mod = self.by_id.get(block.get("owner_module") or "")
        if mod is None:
            await self.post_message(msg["room_id"], None, [], text="Tính năng này đang tắt.")
            return
        room = await self.conv.get_room(msg["room_id"])
        task = await self.tasks.get(msg["task_id"]) if msg.get("task_id") else None
        if task is None or task["status"] != "open":
            task = await self.tasks.get_open(msg["room_id"], mod.id)
        history = await self.tasks.context_messages(task["id"]) if task else []
        turn = TurnContext(
            room_id=msg["room_id"],
            room_kind=(room or {}).get("kind", "group"),
            module_id=mod.id,
            task=task,
            history=history,
            runtime=self,
        )
        action = CardAction(
            message_id=message_id, block_id=block_id, action_id=action_id, payload=payload or {}
        )
        try:
            blocks = await mod.bot.on_action(action, turn)
        except Exception:
            log.exception("bot %s lỗi khi xử lý nút %s", mod.id, action_id)
            blocks = [notice_block(mod.id, "Mình gặp lỗi khi xử lý thao tác này.", "error")]
        if blocks:
            await self.post_message(msg["room_id"], mod.id, blocks, task_id=turn.task_id)

    async def _mercury_ask(self, room_id: str) -> None:
        options = [
            Action(id="pick_bot", label=f"@{m.manifest.bot.name}", payload={"handle": m.manifest.bot.handle})
            for m in self.modules
            if m.manifest.bot.has_room
        ]
        block = Block(
            type="bot_chips",
            owner_module="router",
            data={
                "message": "Mình chưa rõ bạn muốn gửi cho bot nào. Chọn một bot, hoặc gõ @ để gọi đích danh."
            },
            actions=options,
        )
        await self.post_message(room_id, "router" if "router" in self.by_id else None, [block])

    # ---- panel phải ----
    async def _panel_events(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Hôm nay / Sắp tới (7 ngày) — lấy qua capability của Saturn, không import module."""
        if not (self.google.connected and self.bus.has("schedule.list_events")):
            return [], []
        now = datetime.now(LOCAL_TZ)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        try:
            res = await self.bus.request(
                "schedule.list_events",
                {
                    "start": start.isoformat(),
                    "end": (start + timedelta(days=8)).isoformat(),
                    "include_holidays": True,
                },
            )
        except Exception as e:
            log.info("panel: không đọc được lịch: %s", e)
            return [], []
        today, upcoming = [], []
        tomorrow = start + timedelta(days=1)
        for e in res.get("events", []):
            st = datetime.fromisoformat(e["start"])
            en = datetime.fromisoformat(e["end"])
            row = {
                "id": e["id"],
                "start": e["start"],
                "end": e["end"],
                "title": e["title"],
                "all_day": e.get("all_day", False),
                "color": e.get("color"),
            }
            if st < tomorrow and en > start:
                today.append(row)
            elif st >= tomorrow and len(upcoming) < 8 and not e.get("holiday"):
                upcoming.append(row)
        return today, upcoming

    async def panel_today(self) -> dict[str, Any]:
        sources = await self.gateway.list()
        pending_actions = await self.db.fetch_all(
            "SELECT id, module_id, kind, created_at FROM pending_actions WHERE status = 'pending' ORDER BY created_at"
        )
        pending = [
            {
                "kind": "source",
                "id": s["id"],
                "label": f"Duyệt nguồn {s['name']}",
                "module_id": s["module_id"],
            }
            for s in sources
            if s["status"] == "pending"
        ]
        pending += [
            {"kind": "action", "id": a["id"], "label": a["kind"], "module_id": a["module_id"]}
            for a in pending_actions
        ]
        today, upcoming = await self._panel_events()
        return {
            "today": today,
            "upcoming": upcoming,
            "calendar_connected": self.google.connected,
            "pending": pending,
            "sources": [
                {
                    "id": s["id"],
                    "name": s["name"],
                    "status": s["status"],
                    "health": s["health"],
                    "module_id": s["module_id"],
                    "last_error_kind": s["last_error_kind"],
                }
                for s in sources
            ],
        }


class SendMessageBody(BaseModel):
    text: str
    client_msg_id: str | None = None


class CardActionBody(BaseModel):
    message_id: int
    block_id: str
    action_id: str
    payload: dict[str, Any] = Field(default_factory=dict)


def create_app(
    settings: Settings | None = None,
    *,
    serve_frontend: bool = True,
    http_transport: httpx.AsyncBaseTransport | None = None,
    llm_transport: httpx.AsyncBaseTransport | None = None,
    google_login: Any = None,
) -> FastAPI:
    settings = settings or load_settings()
    orbit = Orbit(
        settings, http_transport=http_transport, llm_transport=llm_transport, google_login=google_login
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await orbit.start()
        yield
        await orbit.stop()

    app = FastAPI(title="Orbit", version=__version__, lifespan=lifespan)
    app.state.orbit = orbit

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {
            "ok": True,
            "version": __version__,
            "modules": [m.id for m in orbit.modules],
            "llm": orbit.llm.available,
        }

    @app.get("/api/bots")
    async def bots() -> list[dict[str, Any]]:
        return orbit.bots_payload()

    @app.get("/api/capabilities")
    async def capabilities() -> list[dict[str, Any]]:
        return orbit.bus.describe()

    @app.get("/api/rooms")
    async def rooms() -> list[dict[str, Any]]:
        return await orbit.conv.list_rooms(set(orbit.by_id))

    @app.get("/api/rooms/{room_id}/messages")
    async def messages(room_id: str, before: int | None = None, limit: int = 50) -> dict[str, Any]:
        if await orbit.conv.get_room(room_id) is None:
            raise HTTPException(404, "room not found")
        return await orbit.conv.list_messages(room_id, before=before, limit=limit)

    @app.post("/api/rooms/{room_id}/messages")
    async def post_message(room_id: str, body: SendMessageBody) -> dict[str, bool]:
        await orbit.handle_user_message(room_id, body.text, body.client_msg_id)
        return {"ok": True}

    @app.post("/api/rooms/{room_id}/read")
    async def mark_read(room_id: str) -> dict[str, bool]:
        await orbit.conv.mark_read(room_id)
        return {"ok": True}

    @app.post("/api/actions")
    async def card_action(body: CardActionBody) -> dict[str, bool]:
        await orbit.handle_card_action(body.message_id, body.block_id, body.action_id, body.payload)
        return {"ok": True}

    @app.get("/api/tasks/{task_id}/messages")
    async def task_messages(task_id: str) -> dict[str, Any]:
        task = await orbit.tasks.get(task_id)
        if task is None:
            raise HTTPException(404, "task not found")
        return {
            "task": {k: task[k] for k in ("id", "room_id", "module_id", "status", "title", "summary")},
            "messages": await orbit.tasks.task_messages(task_id),
        }

    @app.get("/api/profile")
    async def get_profile() -> dict[str, Any]:
        return await orbit.profile.get()

    @app.get("/api/sources")
    async def get_sources() -> list[dict[str, Any]]:
        return await orbit.gateway.list()

    @app.post("/api/sources/{source_id}/{verb}")
    async def source_verb(source_id: str, verb: str) -> dict[str, Any]:
        status = {"approve": "approved", "revoke": "revoked", "deny": "denied"}.get(verb)
        if status is None:
            raise HTTPException(404, "unknown action")
        if await orbit.gateway.get(source_id) is None:
            raise HTTPException(404, "source not found")
        return await orbit.gateway.set_status(source_id, status)

    @app.get("/api/prefs")
    async def get_prefs() -> dict[str, Any]:
        return await orbit.get_prefs()

    @app.put("/api/prefs")
    async def put_prefs(body: dict[str, Any]) -> dict[str, Any]:
        return await orbit.set_prefs(body)

    @app.get("/api/panel/today")
    async def panel_today() -> dict[str, Any]:
        return await orbit.panel_today()

    if os.environ.get("ORBIT_DEV_API") == "1":

        @app.post("/api/dev/seed")
        async def dev_seed(room_id: str = LOBBY_ID, count: int = 300) -> dict[str, int]:
            n = await orbit.conv.seed_demo_messages(room_id, count)
            return {"seeded": n}

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket) -> None:
        await ws.accept()
        orbit.hub.clients.add(ws)
        try:
            while True:
                raw = await ws.receive_text()
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                kind, data = msg.get("type"), msg.get("data") or {}
                if kind == "send_message":
                    orbit.spawn(
                        orbit.handle_user_message(
                            data.get("room_id", LOBBY_ID), data.get("text", ""), data.get("client_msg_id")
                        )
                    )
                elif kind == "card_action":
                    orbit.spawn(
                        orbit.handle_card_action(
                            int(data.get("message_id", 0)),
                            str(data.get("block_id", "")),
                            str(data.get("action_id", "")),
                            data.get("payload") or {},
                        )
                    )
                elif kind == "ping":
                    await ws.send_text(json.dumps({"type": "pong", "data": {}}))
        except WebSocketDisconnect:
            pass
        finally:
            orbit.hub.clients.discard(ws)

    if serve_frontend:
        _mount_frontend(app, settings.paths.frontend_dist)
    return app


async def _safe(coro: Any) -> None:
    try:
        await coro
    except asyncio.CancelledError:
        raise
    except Exception:
        log.exception("lỗi tác vụ nền")


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    index = dist / "index.html"
    if not index.exists():

        @app.get("/")
        async def no_build() -> JSONResponse:
            return JSONResponse(
                {"error": "Chưa có frontend build. Chạy: cd frontend; npm run build"}, status_code=503
            )

        return
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{full_path:path}")
    async def spa(full_path: str) -> FileResponse:
        candidate = (dist / full_path).resolve()
        if full_path and candidate.is_file() and dist.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(index)

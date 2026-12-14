"""FastAPI app factory: REST /api, WebSocket /ws, phục vụ frontend build."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from orbit import __version__
from orbit.config import Settings, load_settings
from orbit.core.blocks import Action, Block, notice_block
from orbit.core.conversation import LOBBY_ID, ConversationService
from orbit.core.modules import (
    IncomingMessage,
    LoadedModule,
    ModuleContext,
    TurnContext,
    load_modules,
)
from orbit.core.router import parse_mentions, route_basic
from orbit.core.storage import Database, utcnow

log = logging.getLogger(__name__)

PREF_DEFAULTS: dict[str, Any] = {"theme": "dark", "right_panel": True}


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
    """Trạng thái runtime của app (DB, module, hội thoại)."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.db = Database(settings.paths.db_file)
        self.conv = ConversationService(self.db)
        self.hub = Hub()
        self.modules: list[LoadedModule] = []
        self.by_id: dict[str, LoadedModule] = {}
        self.handles: dict[str, str] = {}

    async def start(self) -> None:
        await self.db.migrate("core", self.settings.paths.core_migrations)
        self.modules = load_modules(self.settings.paths.modules_dir)
        for mod in self.modules:
            await self.db.migrate(mod.id, mod.path / "migrations")
            ctx = ModuleContext(
                module_id=mod.id,
                config=self.settings.get(f"modules.{mod.id}", {}) or {},
                log=logging.getLogger(f"orbit.module.{mod.id}"),
            )
            await mod.bot.setup(ctx)
        self.by_id = {m.id: m for m in self.modules}
        self.handles = {m.manifest.bot.handle.lower(): m.id for m in self.modules}
        await self.conv.seed_rooms(self.modules)
        await self._seed_prefs()

    async def stop(self) -> None:
        await self.db.close()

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

        followup_min = int(self.settings.get("conversation.followup_minutes", 10))
        since = (datetime.now(UTC) - timedelta(minutes=followup_min)).isoformat(timespec="seconds")
        recent = None
        if room["kind"] == "group":
            recent = await self.conv.last_bot_in_room(room_id, since.replace("+00:00", "Z"))
            if recent not in self.by_id:
                recent = None
        decision = route_basic(
            text,
            room_kind=room["kind"],
            room_module=room["bot_module_id"],
            handles=self.handles,
            recent_bot=recent,
        )

        if not decision.targets:
            await self._mercury_ask(room_id)
            return

        mentions = parse_mentions(text, self.handles)
        for module_id in decision.targets:
            mod = self.by_id.get(module_id)
            if mod is None:
                continue
            if decision.reason == "classified":
                await self.hub.broadcast("routing_notice", {"room_id": room_id, "to_bot": module_id})
            await self.hub.broadcast("bot_typing", {"room_id": room_id, "bot": module_id, "typing": True})
            turn = TurnContext(room_id=room_id, room_kind=room["kind"], module_id=module_id)
            incoming = IncomingMessage(id=user_msg["id"], room_id=room_id, text=text, mentions=mentions)
            try:
                blocks = await mod.bot.on_message(incoming, turn)
            except Exception:
                log.exception("bot %s lỗi khi xử lý tin", module_id)
                blocks = [notice_block(module_id, "Mình gặp lỗi khi xử lý yêu cầu này.", "error")]
            finally:
                await self.hub.broadcast(
                    "bot_typing", {"room_id": room_id, "bot": module_id, "typing": False}
                )
            if blocks:
                bot_msg = await self.conv.add_message(
                    room_id, "bot", sender_module_id=module_id, blocks=blocks
                )
                await self.hub.broadcast("message_created", bot_msg)

    async def _mercury_ask(self, room_id: str) -> None:
        options = [
            Action(id="pick_bot", label=f"@{m.manifest.bot.name}", payload={"handle": m.manifest.bot.handle})
            for m in self.modules
            if m.manifest.bot.has_room
        ]
        block = Block(
            type="bot_chips",
            owner_module="router",
            data={"message": "Bạn muốn gửi cho bot nào? Gõ @ để gọi đích danh."},
            actions=options,
        )
        sender = "router" if "router" in self.by_id else None
        msg = await self.conv.add_message(
            room_id, "bot" if sender else "system", sender_module_id=sender, blocks=[block]
        )
        await self.hub.broadcast("message_created", msg)


class SendMessageBody(BaseModel):
    text: str
    client_msg_id: str | None = None


def create_app(settings: Settings | None = None, *, serve_frontend: bool = True) -> FastAPI:
    settings = settings or load_settings()
    orbit = Orbit(settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await orbit.start()
        yield
        await orbit.stop()

    app = FastAPI(title="Orbit", version=__version__, lifespan=lifespan)
    app.state.orbit = orbit

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {"ok": True, "version": __version__, "modules": [m.id for m in orbit.modules]}

    @app.get("/api/bots")
    async def bots() -> list[dict[str, Any]]:
        return orbit.bots_payload()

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

    @app.get("/api/prefs")
    async def get_prefs() -> dict[str, Any]:
        return await orbit.get_prefs()

    @app.put("/api/prefs")
    async def put_prefs(body: dict[str, Any]) -> dict[str, Any]:
        return await orbit.set_prefs(body)

    @app.get("/api/panel/today")
    async def panel_today() -> dict[str, Any]:
        # Giai đoạn 1 nối dữ liệu Google Calendar thật; 0.2 nối pending/sources.
        return {"today": [], "upcoming": [], "pending": [], "sources": [], "calendar_connected": False}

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
                    asyncio.create_task(
                        _safe(
                            orbit.handle_user_message(
                                data.get("room_id", LOBBY_ID), data.get("text", ""), data.get("client_msg_id")
                            )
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
    except Exception:
        log.exception("lỗi xử lý tin nhắn")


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

"""Conversation Service: phòng, tin nhắn, phân trang lịch sử (spec mục 4, 9)."""

from __future__ import annotations

import json
from typing import Any

from orbit.core.blocks import Block
from orbit.core.modules import LoadedModule
from orbit.core.storage import Database, utcnow

LOBBY_ID = "lobby"
LOBBY_NAME = "Sảnh Orbit"


def dm_room_id(module_id: str) -> str:
    return f"dm:{module_id}"


def _row_to_message(row: dict[str, Any]) -> dict[str, Any]:
    raw = row["blocks_json"] or "[]"
    if row.get("compressed"):
        from orbit.core.admin import decompress_text

        raw = decompress_text(raw)
    return {
        "id": row["id"],
        "room_id": row["room_id"],
        "sender_kind": row["sender_kind"],
        "sender_module_id": row["sender_module_id"],
        "text": row["text"],
        "blocks": json.loads(raw),
        "task_id": row["task_id"],
        "client_msg_id": row.get("client_msg_id"),
        "archived": bool(row["archived"]),
        "created_at": row["created_at"],
    }


class ConversationService:
    def __init__(self, db: Database):
        self.db = db

    async def seed_rooms(self, modules: list[LoadedModule]) -> None:
        now = utcnow()
        await self.db.execute(
            "INSERT OR IGNORE INTO rooms (id, kind, name, position, created_at)"
            " VALUES (:id, 'group', :name, 0, :t)",
            {"id": LOBBY_ID, "name": LOBBY_NAME, "t": now},
        )
        for pos, mod in enumerate(modules, start=1):
            if not mod.manifest.bot.has_room:
                continue
            await self.db.execute(
                "INSERT INTO rooms (id, kind, name, bot_module_id, position, created_at)"
                " VALUES (:id, 'dm', :name, :mid, :pos, :t)"
                " ON CONFLICT(id) DO UPDATE SET name = excluded.name, position = excluded.position",
                {
                    "id": dm_room_id(mod.id),
                    "name": mod.manifest.bot.name,
                    "mid": mod.id,
                    "pos": pos,
                    "t": now,
                },
            )

    async def list_rooms(self, active_modules: set[str]) -> list[dict[str, Any]]:
        rows = await self.db.fetch_all(
            "SELECT r.*, ("
            "  SELECT COUNT(*) FROM messages m WHERE m.room_id = r.id AND m.sender_kind != 'user'"
            "  AND (r.last_read_at IS NULL OR m.created_at > r.last_read_at)"
            ") AS unread FROM rooms r ORDER BY r.position, r.id"
        )
        return [
            {
                "id": r["id"],
                "kind": r["kind"],
                "name": r["name"],
                "bot_module_id": r["bot_module_id"],
                "unread": r["unread"],
            }
            for r in rows
            if r["kind"] == "group" or r["bot_module_id"] in active_modules
        ]

    async def get_room(self, room_id: str) -> dict[str, Any] | None:
        return await self.db.fetch_one("SELECT * FROM rooms WHERE id = :id", {"id": room_id})

    async def mark_read(self, room_id: str) -> None:
        await self.db.execute(
            "UPDATE rooms SET last_read_at = :t WHERE id = :id", {"t": utcnow(), "id": room_id}
        )

    async def add_message(
        self,
        room_id: str,
        sender_kind: str,
        *,
        text: str = "",
        sender_module_id: str | None = None,
        blocks: list[Block] | None = None,
        task_id: str | None = None,
        client_msg_id: str | None = None,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        blocks_json = json.dumps([b.model_dump(mode="json") for b in blocks or []], ensure_ascii=False)
        created = created_at or utcnow()
        msg_id = await self.db.execute(
            "INSERT INTO messages (room_id, sender_kind, sender_module_id, text, blocks_json, task_id,"
            " client_msg_id, created_at) VALUES (:room, :kind, :mod, :text, :blocks, :task, :cid, :t)",
            {
                "room": room_id,
                "kind": sender_kind,
                "mod": sender_module_id,
                "text": text,
                "blocks": blocks_json,
                "task": task_id,
                "cid": client_msg_id,
                "t": created,
            },
        )
        row = await self.db.fetch_one("SELECT * FROM messages WHERE id = :id", {"id": msg_id})
        assert row is not None
        return _row_to_message(row)

    async def list_messages(
        self, room_id: str, *, before: int | None = None, limit: int = 50
    ) -> dict[str, Any]:
        limit = max(1, min(limit, 200))
        params: dict[str, Any] = {"room": room_id, "limit": limit + 1}
        where = "room_id = :room AND archived = 0"
        if before is not None:
            where += " AND id < :before"
            params["before"] = before
        rows = await self.db.fetch_all(
            f"SELECT * FROM messages WHERE {where} ORDER BY id DESC LIMIT :limit", params
        )
        has_more = len(rows) > limit
        rows = rows[:limit]
        rows.reverse()
        return {"messages": [_row_to_message(r) for r in rows], "has_more": has_more}

    async def get_message(self, message_id: int) -> dict[str, Any] | None:
        row = await self.db.fetch_one("SELECT * FROM messages WHERE id = :id", {"id": message_id})
        return _row_to_message(row) if row else None

    async def update_blocks(self, message_id: int, blocks: list[dict[str, Any]]) -> dict[str, Any] | None:
        await self.db.execute(
            "UPDATE messages SET blocks_json = :b, compressed = 0 WHERE id = :id",
            {"b": json.dumps(blocks, ensure_ascii=False), "id": message_id},
        )
        return await self.get_message(message_id)

    async def last_bot_in_room(self, room_id: str, since_iso: str) -> str | None:
        row = await self.db.fetch_one(
            "SELECT sender_module_id FROM messages WHERE room_id = :room AND sender_kind = 'bot'"
            " AND created_at >= :since ORDER BY id DESC LIMIT 1",
            {"room": room_id, "since": since_iso},
        )
        return row["sender_module_id"] if row else None

    async def seed_demo_messages(self, room_id: str, count: int) -> int:
        """Sinh tin nhắn giả (dùng cho kiểm thử cuộn/tải thêm)."""
        now = utcnow()
        rows = [
            {
                "room": room_id,
                "kind": "user" if i % 2 == 0 else "system",
                "text": f"Tin nhắn mẫu số {i + 1}",
                "t": now,
            }
            for i in range(count)
        ]
        await self.db.execute_many(
            "INSERT INTO messages (room_id, sender_kind, text, created_at) VALUES (:room, :kind, :text, :t)",
            rows,
        )
        return count

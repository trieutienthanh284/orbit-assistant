"""Vòng đời task và ngữ cảnh LLM (spec F3 — tiết kiệm token).

- Mỗi bot tối đa một task mở trên mỗi phòng.
- Ngữ cảnh gửi LLM: persona + luật, hồ sơ rút gọn, task.state, ≤ N tin gần nhất CỦA TASK ĐANG MỞ; card cũ rút
  thành một dòng. Task đóng → tin nhắn archived, UI thu gọn thành `task_summary`; lần gọi sau không thấy nữa.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from orbit.core.blocks import Block
from orbit.core.storage import Database, utcnow
from orbit.core.text import fold

CLOSING_PHRASES = {
    "xong",
    "xong roi",
    "ok",
    "ok cam on",
    "oke cam on",
    "cam on",
    "cam on nhe",
    "cam on ban",
    "thanks",
    "thank you",
    "thoi",
    "thoi khoi",
    "huy",
    "khong can nua",
    "ok xong",
    "duoc roi",
    "on roi",
}
SUMMARY_MAX = 200


def is_closing_phrase(text: str) -> bool:
    t = fold(text).strip(" .!~")
    return t in CLOSING_PHRASES


def _iso_ago(hours: float = 0, minutes: float = 0) -> str:
    dt = datetime.now(UTC) - timedelta(hours=hours, minutes=minutes)
    return dt.isoformat(timespec="seconds").replace("+00:00", "Z")


def block_one_line(block: dict[str, Any]) -> str:
    """Rút card thành một dòng cho LLM (không bao giờ gửi dữ liệu thô / HTML)."""
    data = block.get("data") or {}
    if data.get("summary"):
        return f"[{data['summary']}]"
    btype = block.get("type")
    if btype == "text":
        md = str(data.get("markdown", "")).replace("\n", " ")
        return md[:240] + ("…" if len(md) > 240 else "")
    if btype == "notice":
        return f"[Thông báo: {str(data.get('message', ''))[:160]}]"
    items = data.get("items") or data.get("events") or data.get("options") or data.get("rows")
    count = f" {len(items)} mục" if isinstance(items, list) else ""
    state = (block.get("meta") or {}).get("state")
    return f"[Card {btype}{count}{f'; {state}' if state else ''}]"


def template_summary(title: str | None, state: dict[str, Any], reason: str) -> str:
    base = (title or "Yêu cầu").strip().replace("\n", " ")
    extra = state.get("result_summary") if isinstance(state, dict) else None
    text = f"{base} — {extra}" if extra else base
    if reason == "idle":
        text += " (tự đóng do không hoạt động)"
    return text[:SUMMARY_MAX]


class TaskService:
    def __init__(self, db: Database, *, idle_hours: float = 2, max_context_messages: int = 10):
        self.db = db
        self.idle_hours = idle_hours
        self.max_context = max_context_messages

    async def get(self, task_id: str) -> dict[str, Any] | None:
        row = await self.db.fetch_one("SELECT * FROM tasks WHERE id = :id", {"id": task_id})
        return _task(row) if row else None

    async def get_open(self, room_id: str, module_id: str) -> dict[str, Any] | None:
        row = await self.db.fetch_one(
            "SELECT * FROM tasks WHERE room_id = :r AND module_id = :m AND status = 'open' ORDER BY created_at DESC LIMIT 1",
            {"r": room_id, "m": module_id},
        )
        return _task(row) if row else None

    async def stale_open(self) -> list[dict[str, Any]]:
        rows = await self.db.fetch_all(
            "SELECT * FROM tasks WHERE status = 'open' AND updated_at < :c",
            {"c": _iso_ago(hours=self.idle_hours)},
        )
        return [_task(r) for r in rows]

    async def recent_open_module(self, room_id: str, within_minutes: float) -> str | None:
        row = await self.db.fetch_one(
            "SELECT module_id FROM tasks WHERE room_id = :r AND status = 'open' AND updated_at >= :c"
            " ORDER BY updated_at DESC LIMIT 1",
            {"r": room_id, "c": _iso_ago(minutes=within_minutes)},
        )
        return row["module_id"] if row else None

    async def open(self, room_id: str, module_id: str, title: str) -> dict[str, Any]:
        task_id = f"task_{uuid.uuid4().hex[:12]}"
        now = utcnow()
        await self.db.execute(
            "INSERT INTO tasks (id, room_id, module_id, status, title, state_json, created_at, updated_at)"
            " VALUES (:id, :r, :m, 'open', :title, '{}', :t, :t)",
            {"id": task_id, "r": room_id, "m": module_id, "title": title[:120], "t": now},
        )
        task = await self.get(task_id)
        assert task is not None
        return task

    async def touch(self, task_id: str) -> None:
        await self.db.execute(
            "UPDATE tasks SET updated_at = :t WHERE id = :id", {"t": utcnow(), "id": task_id}
        )

    async def set_state(self, task_id: str, state: dict[str, Any]) -> None:
        await self.db.execute(
            "UPDATE tasks SET state_json = :s, updated_at = :t WHERE id = :id",
            {"s": json.dumps(state, ensure_ascii=False), "t": utcnow(), "id": task_id},
        )

    async def attach_message(self, message_id: int, task_id: str) -> None:
        await self.db.execute(
            "UPDATE messages SET task_id = :t WHERE id = :id", {"t": task_id, "id": message_id}
        )

    async def close(self, task_id: str, reason: str, summary: str | None = None) -> dict[str, Any] | None:
        """Đóng task: archive tin nhắn, trả về block `task_summary` để đăng (hoặc None nếu đã đóng)."""
        task = await self.get(task_id)
        if task is None or task["status"] != "open":
            return None
        text = (summary or template_summary(task["title"], task["state"], reason))[:SUMMARY_MAX]
        status = "cancelled" if reason == "cancelled" else "closed"
        await self.db.execute(
            "UPDATE tasks SET status = :s, summary = :sum, closed_at = :t, close_reason = :r, updated_at = :t WHERE id = :id",
            {"s": status, "sum": text, "t": utcnow(), "r": reason, "id": task_id},
        )
        await self.db.execute("UPDATE messages SET archived = 1 WHERE task_id = :id", {"id": task_id})
        rows = await self.db.fetch_all(
            "SELECT id FROM messages WHERE task_id = :id ORDER BY id", {"id": task_id}
        )
        ids = [r["id"] for r in rows]
        return {
            **task,
            "status": status,
            "summary": text,
            "close_reason": reason,
            "message_count": len(ids),
            "message_ids": ids,
        }

    def summary_block(self, closed: dict[str, Any]) -> Block:
        return Block(
            type="task_summary",
            owner_module=closed["module_id"],
            data={
                "task_id": closed["id"],
                "summary": closed["summary"],
                "title": closed["title"],
                "message_count": closed.get("message_count", 0),
                "reason": closed["close_reason"],
            },
        )

    async def task_messages(self, task_id: str) -> list[dict[str, Any]]:
        from orbit.core.conversation import _row_to_message

        rows = await self.db.fetch_all(
            "SELECT * FROM messages WHERE task_id = :id ORDER BY id", {"id": task_id}
        )
        return [_row_to_message(r) for r in rows]

    async def context_messages(self, task_id: str) -> list[dict[str, str]]:
        """≤ N tin gần nhất của task (chưa archived), dạng {role, text} đã rút gọn."""
        rows = await self.db.fetch_all(
            "SELECT sender_kind, text, blocks_json FROM messages WHERE task_id = :id AND archived = 0"
            " ORDER BY id DESC LIMIT :n",
            {"id": task_id, "n": self.max_context},
        )
        out: list[dict[str, str]] = []
        for r in reversed(rows):
            if r["sender_kind"] == "user":
                out.append({"role": "user", "text": r["text"]})
            else:
                lines = [block_one_line(b) for b in json.loads(r["blocks_json"] or "[]")]
                text = " ".join(x for x in [r["text"], *lines] if x)
                if text:
                    out.append({"role": "model", "text": text})
        return out


def build_llm_context(
    *,
    persona: str,
    rules: str = "",
    profile: dict[str, Any] | None = None,
    state: dict[str, Any] | None = None,
    history: list[dict[str, str]],
    user_text: str | None = None,
) -> tuple[str, list[dict[str, str]]]:
    """system prompt + contents. Chỉ chứa dữ liệu của task đang mở (F3)."""
    parts = [persona.strip()]
    if rules:
        parts.append(rules.strip())
    if profile:
        parts.append("Hồ sơ (rút gọn): " + json.dumps(profile, ensure_ascii=False))
    if state:
        parts.append("Tham số task đã có: " + json.dumps(state, ensure_ascii=False))
    contents = list(history)
    if user_text is not None and (not contents or contents[-1] != {"role": "user", "text": user_text}):
        contents.append({"role": "user", "text": user_text})
    # Gemini yêu cầu lượt đầu là user
    while contents and contents[0]["role"] != "user":
        contents.pop(0)
    return "\n\n".join(parts), contents


def _task(row: dict[str, Any]) -> dict[str, Any]:
    return {**row, "state": json.loads(row.get("state_json") or "{}")}

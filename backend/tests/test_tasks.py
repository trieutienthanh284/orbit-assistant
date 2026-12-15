"""F3: prompt gửi Gemini chỉ chứa task đang mở; task đóng → archived + chip `task_summary` (nghiệm thu 0.2 #3)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx

from orbit.core.llm import LLM
from orbit.core.storage import Database
from orbit.core.tasks import TaskService, block_one_line, build_llm_context, is_closing_phrase
from tests.conftest import make_client, messages

MIGRATIONS = Path(__file__).resolve().parents[1] / "orbit" / "migrations"


def test_closing_phrases() -> None:
    for t in ("xong", "Ok cảm ơn!", "cảm ơn nhé", "thôi"):
        assert is_closing_phrase(t)
    for t in ("xong rồi thì đặt lịch giúp mình", "phim gì hay"):
        assert not is_closing_phrase(t)


def test_cards_are_condensed_to_one_line() -> None:
    assert (
        block_one_line({"type": "showtime_list", "data": {"items": [1, 2, 3]}})
        == "[Card showtime_list 3 mục]"
    )
    assert (
        block_one_line({"type": "x", "data": {"summary": "Đã hiện 12 suất phim A từ 20:00"}})
        == "[Đã hiện 12 suất phim A từ 20:00]"
    )
    assert "<" not in block_one_line({"type": "text", "data": {"markdown": "**đậm**"}})


async def test_prompt_contains_only_open_task(tmp_path: Path) -> None:
    db = Database(tmp_path / "t.db")
    await db.migrate("core", MIGRATIONS)
    await db.execute(
        "INSERT INTO rooms (id, kind, name, created_at) VALUES ('dm:cinema', 'dm', 'Venus', 'x')"
    )
    svc = TaskService(db, max_context_messages=10)

    async def say(task_id: str, kind: str, text: str, blocks: list | None = None) -> None:
        mid = await db.execute(
            "INSERT INTO messages (room_id, sender_kind, text, blocks_json, created_at) VALUES ('dm:cinema', :k, :t, :b, 'x')",
            {"k": kind, "t": text, "b": json.dumps(blocks or [])},
        )
        await svc.attach_message(mid, task_id)

    old = await svc.open("dm:cinema", "cinema", "phim hoạt hình sáng mai")
    await say(old["id"], "user", "SECRET_OLD phim hoạt hình sáng mai")
    await say(old["id"], "bot", "", [{"type": "showtime_list", "data": {"items": [1, 2]}}])
    closed = await svc.close(old["id"], "done")
    assert closed and closed["status"] == "closed" and closed["message_count"] == 2
    assert await svc.get_open("dm:cinema", "cinema") is None

    new = await svc.open("dm:cinema", "cinema", "phim tối nay")
    await say(new["id"], "user", "phim tối nay")
    await svc.set_state(new["id"], {"date": "2026-12-15", "after": "19:00"})
    history = await svc.context_messages(new["id"])
    system, contents = build_llm_context(
        persona="Bạn là Venus.",
        profile={"cinema.default_area": "Hà Nội"},
        state=(await svc.get(new["id"]))["state"],
        history=history,
        user_text="phim tối nay",
    )

    sent: list[dict] = []

    def handler(req: httpx.Request) -> httpx.Response:
        sent.append(json.loads(req.content))
        return httpx.Response(
            200, json={"candidates": [{"content": {"parts": [{"text": "ok"}]}}], "usageMetadata": {}}
        )

    llm = LLM(db, "fake", {"fast": "m"}, transport=httpx.MockTransport(handler))
    await llm.generate(
        module_id="cinema", purpose="extract", system=system, contents=contents, task_id=new["id"]
    )
    payload = json.dumps(sent[0], ensure_ascii=False)
    assert "SECRET_OLD" not in payload and "hoạt hình" not in payload  # task đã đóng không còn trong prompt
    system_text = sent[0]["systemInstruction"]["parts"][0]["text"]
    assert "phim tối nay" in payload and '"after": "19:00"' in system_text and "Hà Nội" in system_text
    assert [c["role"] for c in sent[0]["contents"]] == ["user"]  # không lặp tin người dùng
    await llm.close()
    await db.close()


def test_closing_task_collapses_to_summary_chip(home: Path, modules_dir: Path) -> None:
    with make_client(home) as c:
        c.post("/api/sources/moveek/approve")  # tránh card duyệt nguồn chen vào task
        c.post("/api/rooms/dm:cinema/messages", json={"text": "tìm phim hoạt hình"})
        c.post("/api/rooms/dm:cinema/messages", json={"text": "suất sáng thôi"})
        before = messages(c, "dm:cinema")
        task_id = before[0]["task_id"]
        assert task_id and all(m["task_id"] == task_id for m in before)  # cùng một task
        c.post("/api/rooms/dm:cinema/messages", json={"text": "ok cảm ơn"})
        after = messages(c, "dm:cinema")
        assert len(after) == 1  # mọi tin của task đã archived → chỉ còn chip tóm tắt
        chip = after[0]["blocks"][0]
        assert chip["type"] == "task_summary" and chip["data"]["task_id"] == task_id
        assert chip["data"]["summary"].startswith("tìm phim hoạt hình")
        detail = c.get(f"/api/tasks/{task_id}/messages").json()
        assert (
            detail["task"]["status"] == "closed" and len(detail["messages"]) == 5
        )  # 3 tin người dùng + 2 trả lời
        # tin tiếp theo mở task mới
        c.post("/api/rooms/dm:cinema/messages", json={"text": "phim tối nay"})
        latest = messages(c, "dm:cinema")
        assert latest[-1]["task_id"] not in (None, task_id)

"""Nghiệm thu 0.1 phía backend: bot, phòng, @mention, lịch sử, prefs, thêm module từ _template."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from orbit.core.router import parse_mentions, route_basic, strip_mentions

from .conftest import make_client

HANDLES = {"saturn": "schedule", "venus": "cinema", "jupiter": "room", "terra": "system", "mercury": "router"}


def test_health_and_bots(client: TestClient) -> None:
    assert client.get("/api/health").json()["ok"] is True
    bots = {b["handle"]: b for b in client.get("/api/bots").json()}
    assert set(HANDLES) <= set(bots)
    assert bots["saturn"]["color"] == "#EAB308"
    assert bots["mercury"]["has_room"] is False


def test_rooms_lobby_first_and_no_mercury_room(client: TestClient) -> None:
    rooms = client.get("/api/rooms").json()
    assert rooms[0]["id"] == "lobby" and rooms[0]["name"] == "Sảnh Orbit"
    ids = [r["id"] for r in rooms]
    assert "dm:router" not in ids
    assert {"dm:schedule", "dm:cinema", "dm:room", "dm:system"} <= set(ids)


def test_mention_routes_to_bot_in_lobby(client: TestClient) -> None:
    with client.websocket_connect("/ws") as ws:
        ws.send_json(
            {"type": "send_message", "data": {"room_id": "lobby", "text": "@Venus tối nay có phim gì"}}
        )
        events = _collect(
            ws,
            until=lambda e: e["type"] == "message_created" and e["data"]["sender_module_id"] == "cinema",
        )
    bot_msg = events[-1]["data"]
    assert bot_msg["sender_kind"] == "bot"
    # không có mạng/nguồn chưa duyệt trong test → Venus báo lỗi nguồn, nhưng tin vẫn được định tuyến đúng
    assert bot_msg["blocks"][0]["type"] in ("text", "notice", "showtime_list")
    assert any(e["type"] == "bot_typing" for e in events)


def test_dm_room_needs_no_mention(client: TestClient) -> None:
    client.post("/api/rooms/dm:schedule/messages", json={"text": "lịch hôm nay"})
    msgs = client.get("/api/rooms/dm:schedule/messages").json()["messages"]
    assert [m["sender_kind"] for m in msgs] == ["user", "bot"]
    assert msgs[1]["sender_module_id"] == "schedule"


def test_lobby_without_mention_asks_with_chips(client: TestClient) -> None:
    client.post("/api/rooms/lobby/messages", json={"text": "xin chào"})
    msgs = client.get("/api/rooms/lobby/messages").json()["messages"]
    assert msgs[-1]["blocks"][0]["type"] == "bot_chips"
    assert msgs[-1]["sender_module_id"] == "router"


def test_followup_without_mention_goes_to_recent_bot(client: TestClient) -> None:
    client.post("/api/rooms/lobby/messages", json={"text": "@jupiter tìm phòng"})
    client.post("/api/rooms/lobby/messages", json={"text": "rẻ hơn chút"})
    msgs = client.get("/api/rooms/lobby/messages").json()["messages"]
    assert msgs[-1]["sender_module_id"] == "room"


def test_history_pagination_and_persistence(home: Path, modules_dir: Path, monkeypatch) -> None:
    monkeypatch.setenv("ORBIT_DEV_API", "1")
    with make_client(home) as c:
        c.post("/api/dev/seed", params={"room_id": "lobby", "count": 300})
        page1 = c.get("/api/rooms/lobby/messages").json()
        assert len(page1["messages"]) == 50 and page1["has_more"]
        oldest = page1["messages"][0]["id"]
        page2 = c.get("/api/rooms/lobby/messages", params={"before": oldest}).json()
        assert len(page2["messages"]) == 50
        assert page2["messages"][-1]["id"] < oldest
    # "khởi động lại": app mới trên cùng ORBIT_HOME
    with make_client(home) as c2:
        ids: list[int] = []
        before = None
        while True:
            params = {"limit": 50} | ({"before": before} if before else {})
            page = c2.get("/api/rooms/lobby/messages", params=params).json()
            ids = [m["id"] for m in page["messages"]] + ids
            if not page["has_more"]:
                break
            before = page["messages"][0]["id"]
        assert len(ids) == 300 and ids == sorted(ids)


def test_prefs_persist_across_restart(home: Path, modules_dir: Path) -> None:
    with make_client(home) as c:
        assert c.get("/api/prefs").json()["theme"] == "dark"
        c.put("/api/prefs", json={"theme": "light", "bogus": 1})
    with make_client(home) as c2:
        prefs = c2.get("/api/prefs").json()
        assert prefs["theme"] == "light" and "bogus" not in prefs


def test_copy_template_adds_room_without_code_change(home: Path, modules_dir: Path) -> None:
    shutil.copytree(modules_dir / "_template", modules_dir / "demo")
    with make_client(home) as c:
        bots = {b["handle"]: b for b in c.get("/api/bots").json()}
        assert bots["demo"]["name"] == "Demo"
        assert "dm:demo" in [r["id"] for r in c.get("/api/rooms").json()]
        c.post("/api/rooms/lobby/messages", json={"text": "@demo chào"})
        msgs = c.get("/api/rooms/lobby/messages").json()["messages"]
        assert msgs[-1]["sender_module_id"] == "demo"
    sys.modules.pop("orbit_modules.demo", None)


def test_broken_module_does_not_crash_app(home: Path, modules_dir: Path) -> None:
    bad = modules_dir / "broken"
    shutil.copytree(modules_dir / "_template", bad)
    (bad / "bot.py").write_text("raise RuntimeError('boom')\n", encoding="utf-8")
    with make_client(home) as c:
        handles = [b["handle"] for b in c.get("/api/bots").json()]
        assert "broken" not in handles and "saturn" in handles


def test_parse_mentions_and_route() -> None:
    assert parse_mentions("@VENUS và @saturn, rồi @venus", HANDLES) == ["cinema", "schedule"]
    assert parse_mentions("email a@b.com @unknown", HANDLES) == []
    assert strip_mentions("@venus tối nay", HANDLES) == "tối nay"
    d = route_basic("hi", room_kind="dm", room_module="room", handles=HANDLES, recent_bot=None)
    assert d.targets == ["room"] and d.reason == "dm"
    d = route_basic("hi", room_kind="group", room_module=None, handles=HANDLES, recent_bot=None)
    assert d.reason == "ask"


def _collect(ws, until, limit: int = 20) -> list[dict]:
    events = []
    for _ in range(limit):
        e = ws.receive_json()
        events.append(e)
        if until(e):
            break
    return events

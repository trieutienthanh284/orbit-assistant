"""Mercury định tuyến (nghiệm thu 0.2 #2) và Terra F0 / F10 (nghiệm thu 0.2 #5). Dữ liệu giả."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from tests.conftest import blocks_of, make_client, messages, orbit_of, wait_idle

FAKE_ADDRESS = "12 Phố Giả Định, Phường Thử Nghiệm, Hà Nội"


def nominatim(found: bool = True):
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "nominatim.openstreetmap.org":
            if not found:
                return httpx.Response(200, json=[])
            return httpx.Response(
                200,
                json=[
                    {
                        "display_name": "12, Phố Giả Định, Phường Thử Nghiệm, Hà Nội, Việt Nam",
                        "lat": "21.0285",
                        "lon": "105.8542",
                        "class": "building",
                        "addresstype": "building",
                        "address": {"house_number": "12", "road": "Phố Giả Định"},
                    }
                ],
            )
        return httpx.Response(404)

    return httpx.MockTransport(handler)


def gemini(module_id: str | None, confidence: float):
    def handler(req: httpx.Request) -> httpx.Response:
        if "generateContent" in req.url.path:
            text = json.dumps({"module_id": module_id, "confidence": confidence})
            return httpx.Response(
                200,
                json={
                    "candidates": [{"content": {"parts": [{"text": text}]}}],
                    "usageMetadata": {"promptTokenCount": 50, "candidatesTokenCount": 5},
                },
            )
        return httpx.Response(200, json={"models": []})

    return httpx.MockTransport(handler)


# ---------------- Mercury ----------------
def test_lobby_keyword_routes_to_venus_with_routing_line(home: Path, modules_dir: Path) -> None:
    with make_client(home) as c:
        c.post("/api/sources/moveek/approve")  # tránh card duyệt nguồn chen vào giữa
        c.post("/api/rooms/lobby/messages", json={"text": "tối nay có phim gì hay"})
        msgs = messages(c, "lobby")
        i = next(k for k, m in enumerate(msgs) if m["text"] == "↪ Mercury chuyển cho @Venus")
        assert msgs[i]["sender_kind"] == "system"
        # sau dòng định tuyến: Venus trả lời (có thể kèm thông báo nguồn của Terra vì test không có mạng)
        assert {m["sender_module_id"] for m in msgs[i + 1 :]} <= {"cinema", "system"}
        assert msgs[-1]["sender_module_id"] == "cinema"


def test_lobby_ambiguous_without_key_shows_chips(home: Path, modules_dir: Path) -> None:
    with make_client(home) as c:
        c.post("/api/rooms/lobby/messages", json={"text": "chào bạn nhé"})
        last = messages(c, "lobby")[-1]
        assert last["sender_module_id"] == "router" and last["blocks"][0]["type"] == "bot_chips"
        # Terra báo thiếu key trong phòng riêng, app vẫn chạy
        notes = [b for _, b in blocks_of(c, "dm:system", "notice")]
        assert notes and notes[0]["data"]["title"].startswith("Cấu hình còn thiếu")
        assert any(i["label"].startswith("GEMINI_API_KEY") and not i["ok"] for i in notes[0]["data"]["items"])


@pytest.mark.parametrize(("confidence", "routed"), [(0.85, True), (0.4, False)])
def test_lobby_ambiguous_uses_gemini(
    home: Path, modules_dir: Path, monkeypatch: pytest.MonkeyPatch, confidence: float, routed: bool
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini")
    with make_client(home, llm_transport=gemini("room", confidence)) as c:
        c.post("/api/rooms/lobby/messages", json={"text": "cuối tuần này đi Đà Lạt ở đâu ổn"})
        last = messages(c, "lobby")[-1]
        if routed:
            assert last["sender_module_id"] == "room"
            assert messages(c, "lobby")[-2]["text"] == "↪ Mercury chuyển cho @Jupiter"
        else:
            assert last["blocks"][0]["type"] == "bot_chips"
        usage = c.get("/api/rooms/dm:system/messages")  # app vẫn chạy
        assert usage.status_code == 200
        rows = orbit_of(c).llm.calls
        assert rows and rows[-1]["purpose"] == "route" and rows[-1]["module_id"] == "router"


# ---------------- Terra ----------------
def write_profile(cfg: Path) -> None:
    (cfg / "config" / "profile.local.yaml").write_text(
        f'home:\n  address: "{FAKE_ADDRESS}"\n', encoding="utf-8"
    )


def test_first_run_geocodes_home_and_confirm_saves(
    home: Path, modules_dir: Path, isolated_config: Path
) -> None:
    write_profile(isolated_config)
    with make_client(home, http_transport=nominatim()) as c:
        wait_idle(c)
        cards = blocks_of(c, "dm:system", "profile_confirm")
        assert len(cards) == 1
        msg, card = cards[0]
        d = card["data"]
        assert d["place"]["lat"] == 21.0285 and d["place"]["precision"] == "house"
        assert "openstreetmap.org" in d["place"]["osm_url"]
        assert [a["id"] for a in card["actions"]] == ["confirm", "manual_coords", "cancel"]
        c.post(
            "/api/actions",
            json={
                "message_id": msg["id"],
                "block_id": card["id"],
                "action_id": "confirm",
                "payload": card["actions"][0]["payload"],
            },
        )
        prof = c.get("/api/profile").json()
        assert (
            prof["home.lat"] == 21.0285
            and prof["home.address"] == FAKE_ADDRESS
            and prof["home.precision"] == "house"
        )
        assert blocks_of(c, "dm:system", "profile_confirm")[0][1]["meta"]["state"] == "confirmed"
    # khởi động lại: đã có tọa độ → không hỏi lại
    with make_client(home, http_transport=nominatim()) as c:
        wait_idle(c)
        assert len(blocks_of(c, "dm:system", "profile_confirm")) == 1


def test_move_house_command_and_manual_coords(home: Path, modules_dir: Path) -> None:
    with make_client(home, http_transport=nominatim()) as c:
        orbit_of(c).gateway.rate_limit = 0
        c.post("/api/rooms/lobby/messages", json={"text": f"@terra tôi chuyển nhà đến {FAKE_ADDRESS}"})
        card = messages(c, "lobby")[-1]["blocks"][0]
        assert card["type"] == "profile_confirm" and card["owner_module"] == "system"
        new_addr = next(x for x in card["data"]["changes"] if x["key"] == "home.address")["new"]
        assert new_addr == FAKE_ADDRESS  # giữ nguyên dấu tiếng Việt
        assert c.get("/api/profile").json()["home.lat"] is None  # chưa xác nhận → chưa ghi
        msg = messages(c, "lobby")[-1]
        c.post(
            "/api/actions",
            json={
                "message_id": msg["id"],
                "block_id": card["id"],
                "action_id": "manual_coords",
                "payload": card["actions"][1]["payload"],
            },
        )
        c.post("/api/rooms/dm:system/messages", json={"text": "21.0301, 105.8402"})
        manual = messages(c, "dm:system")[-1]["blocks"][0]
        assert manual["type"] == "profile_confirm" and manual["data"]["place"]["precision"] == "manual"
        m2 = messages(c, "dm:system")[-1]
        c.post(
            "/api/actions",
            json={
                "message_id": m2["id"],
                "block_id": manual["id"],
                "action_id": "confirm",
                "payload": manual["actions"][0]["payload"],
            },
        )
        prof = c.get("/api/profile").json()
        assert (prof["home.lat"], prof["home.lon"], prof["home.address"]) == (21.0301, 105.8402, FAKE_ADDRESS)


def test_geocode_not_found_asks_for_coordinates(home: Path, modules_dir: Path) -> None:
    with make_client(home, http_transport=nominatim(found=False)) as c:
        c.post("/api/rooms/dm:system/messages", json={"text": "tôi chuyển nhà đến Ngõ Không Tồn Tại, Hà Nội"})
        note = messages(c, "dm:system")[-1]["blocks"][0]
        assert note["type"] == "notice" and "tọa độ" in note["data"]["message"]


def test_terra_commands(home: Path, modules_dir: Path) -> None:
    with make_client(home) as c:
        c.post("/api/rooms/dm:system/messages", json={"text": "đặt bán kính phim 3km"})
        card = messages(c, "dm:system")[-1]["blocks"][0]
        assert (
            card["type"] == "profile_confirm"
            and card["data"]["changes"][0]["key"] == "cinema.near_me_radius_km"
        )
        assert card["data"]["changes"][0]["new"] == "3" and card["data"]["changes"][0]["old"] == "2.5"
        assert c.get("/api/profile").json()["cinema.near_me_radius_km"] == 2.5  # chưa xác nhận
        c.post("/api/rooms/dm:system/messages", json={"text": "nguồn"})
        status = messages(c, "dm:system")[-1]["blocks"][0]
        assert status["type"] == "source_status" and {i["id"] for i in status["data"]["items"]} >= {
            "nominatim",
            "ors",
        }
        c.post("/api/rooms/dm:system/messages", json={"text": "thu hồi OpenRouteService"})
        assert "Đã thu hồi" in messages(c, "dm:system")[-1]["blocks"][0]["data"]["message"]
        assert next(s for s in c.get("/api/sources").json() if s["id"] == "ors")["status"] == "revoked"
        c.post("/api/rooms/dm:system/messages", json={"text": "token tháng này"})
        assert "chưa dùng token" in messages(c, "dm:system")[-1]["blocks"][0]["data"]["markdown"]
        c.post("/api/rooms/dm:system/messages", json={"text": "dọn dẹp lịch sử"})
        m = messages(c, "dm:system")[-1]
        b = m["blocks"][0]
        c.post(
            "/api/actions",
            json={"message_id": m["id"], "block_id": b["id"], "action_id": "cleanup_confirm", "payload": {}},
        )
        assert "VACUUM" in messages(c, "dm:system")[-1]["blocks"][0]["data"]["message"]
        c.post("/api/rooms/dm:system/messages", json={"text": "kiểm tra hệ thống"})
        last = messages(c, "dm:system")[-1]["blocks"]
        assert [x["type"] for x in last] == ["notice", "source_status"]


def test_profile_set_capability_requires_confirmation(home: Path, modules_dir: Path) -> None:
    from tests.conftest import run

    with make_client(home) as c:
        bus = orbit_of(c).bus
        res = run(
            c,
            bus.request,
            "profile.set",
            {"values": {"room.radius_km": 5}, "room_id": "lobby", "reason": "Jupiter đề nghị"},
        )
        assert res == {"status": "pending_confirmation"}
        assert c.get("/api/profile").json()["room.radius_km"] == 10
        assert blocks_of(c, "lobby", "profile_confirm")[0][1]["data"]["note"] == "Jupiter đề nghị"

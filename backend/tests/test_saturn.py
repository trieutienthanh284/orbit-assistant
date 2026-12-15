"""Saturn (Giai đoạn 1) trên Google Calendar giả: OAuth, xem lịch, thêm sự kiện, xếp lịch, capability."""

from __future__ import annotations

import sys
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from tests.conftest import MODULES, blocks_of, make_client, messages, orbit_of, run, wait_idle
from tests.fake_google import FakeGoogle, fake_token, write_secrets

sys.path.insert(0, str(MODULES))
from schedule.naming import Naming, load_rules  # noqa: E402
from schedule.slots import parse_opening_hours, pick_options  # noqa: E402

from orbit.core.vntime import parse_event, parse_range  # noqa: E402

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
NOW = datetime(2026, 12, 15, 9, 0, tzinfo=TZ)  # Thứ Ba
DM = "dm:schedule"


def at(day: int, hh: int, mm: int = 0) -> str:
    return datetime(2026, 12, day, hh, mm, tzinfo=TZ).isoformat()


@pytest.fixture
def fake() -> FakeGoogle:
    return FakeGoogle()


def _start(home: Path, fake: FakeGoogle, cfg: Path, *, token: bool = True, login: Any = None) -> TestClient:
    write_secrets(cfg, token=token)
    c = make_client(home, http_transport=fake.transport(), google_login=login or (lambda *_: fake_token()))
    return c


@pytest.fixture
def saturn(home: Path, modules_dir: Path, isolated_config: Path, fake: FakeGoogle) -> Iterator[TestClient]:
    with _start(home, fake, isolated_config) as c:
        o = orbit_of(c)
        o.gateway.rate_limit = 0
        o.by_id["schedule"].bot.now = lambda: NOW
        run(c, o.profile.set, {"home.address": "1 Phố Giả", "home.lat": 21.0, "home.lon": 105.8})
        wait_idle(c)
        yield c


def say(c: TestClient, text: str, room: str = DM) -> None:
    assert c.post(f"/api/rooms/{room}/messages", json={"text": text}).status_code == 200
    wait_idle(c)


def act(c: TestClient, msg: dict[str, Any], block: dict[str, Any], action_id: str, **payload: Any) -> None:
    base = next((a["payload"] for a in block["actions"] if a["id"] == action_id), {})
    r = c.post(
        "/api/actions",
        json={
            "message_id": msg["id"],
            "block_id": block["id"],
            "action_id": action_id,
            "payload": {**base, **payload},
        },
    )
    assert r.status_code == 200, r.text
    wait_idle(c)


def last(c: TestClient, btype: str, room: str = DM) -> tuple[dict[str, Any], dict[str, Any]]:
    found = blocks_of(c, room, btype)
    assert found, f"không có block {btype}: {[b['type'] for m in messages(c, room) for b in m['blocks']]}"
    return found[-1]


# ---------------- luật thuần ----------------
def test_parse_range_and_event() -> None:
    today = date(2026, 12, 15)
    assert parse_range("lịch thứ 7", today)[:2] == (date(2026, 12, 19), date(2026, 12, 19))
    assert parse_range("lịch tuần này", today)[:2] == (today, date(2026, 12, 20))
    assert parse_range("cuối tuần", today)[:2] == (date(2026, 12, 19), date(2026, 12, 20))
    ev = parse_event("họp đồ án lúc 8h30 sáng thứ 6 ở Thư viện Giả", today).to_dict()
    assert ev == {
        "title_raw": "Họp đồ án",
        "date": "2026-12-18",
        "start": "08:30",
        "end": None,
        "duration_min": None,
        "location": "Thư viện Giả",
    }
    ev = parse_event("nấu ăn lúc 6 giờ chiều mai 1 tiếng rưỡi", today).to_dict()
    assert (ev["title_raw"], ev["start"], ev["duration_min"]) == ("Nấu ăn", "18:00", 90)


def test_naming_general_and_local(tmp_path: Path) -> None:
    (tmp_path / "naming_rules.local.yaml").write_text(
        'subjects:\n  "Môn Giả": "🔢"\ngroups:\n  class: {location: "Trường Giả"}\n', encoding="utf-8"
    )
    n = Naming(load_rules(tmp_path))
    assert n.guess_category("tự học Môn Giả") == "self_study"
    r = n.apply("self_study", "Tự học Môn Giả")
    assert (r["title"], r["color_id"]) == ("📚🔢 Tự học: Môn Giả", "5")
    r = n.apply("class", "Môn Giả")
    assert (r["title"], r["color_id"], r["location"]) == ("🔢 Môn Giả", "9", "Trường Giả")
    assert n.apply("personal", "đi chợ")["title"] == "🛒 Đi chợ"
    assert n.apply("personal", "đi chợ")["color_id"] is None
    assert n.apply("movie", "Phim Giả")["title"] == "🎬 Xem phim: Phim Giả"
    assert n.apply("travel", "Nhà → Rạp Giả") == {
        **n.apply("travel", "Nhà → Rạp Giả"),
        "title": "🛵 Di chuyển: Nhà → Rạp Giả",
        "color_id": "8",
    }
    assert n.guess_category("tập đàn") is None


def test_opening_hours_and_pick() -> None:
    oh = parse_opening_hours("Mo-Fr 08:00-17:30; Sa 08:00-12:00; Su off")
    assert oh is not None and oh[6] == [] and oh[5][0][1].hour == 12
    assert parse_opening_hours("24/7") is not None
    assert parse_opening_hours("sunrise-sunset") is None
    d = [{"start": datetime(2026, 12, x, h, tzinfo=TZ)} for x, h in [(15, 9), (15, 14), (16, 9), (18, 9)]]
    assert [c["start"].day for c in pick_options(d)] == [15, 16, 18]


# ---------------- OAuth ----------------
def test_not_connected_saturn_says_so(client: TestClient) -> None:
    say(client, "lịch hôm nay")
    n = last(client, "notice")[1]
    assert "Chưa kết nối Google Calendar" in n["data"]["title"]


def test_first_login_and_test_calendar(
    home: Path, modules_dir: Path, isolated_config: Path, fake: FakeGoogle
) -> None:
    calls: list[int] = []

    def login(*_: Any) -> dict[str, Any]:
        calls.append(1)
        return fake_token()

    with _start(home, fake, isolated_config, token=False, login=login) as c:
        wait_idle(c)
        wait_idle(c)
        assert calls == [1]  # chưa có token → tự mở luồng đăng nhập một lần
        assert (isolated_config / "secrets" / "token.json").exists()
        titles = [b["data"].get("title") for _, b in blocks_of(c, "dm:system", "notice")]
        assert "Kết nối Google Calendar" in titles
        assert any(
            "Đã kết nối Google Calendar" in b["data"]["message"]
            for _, b in blocks_of(c, "dm:system", "notice")
        )
        names = [cal["summary"] for cal in fake.calendars.values()]
        assert names.count("Orbit Test") == 1
        assert c.get("/api/panel/today").json()["calendar_connected"] is True
    # khởi động lại: không tạo lịch phụ lần nữa, không mở đăng nhập lần nữa
    with make_client(home, http_transport=fake.transport(), google_login=login) as c:
        wait_idle(c)
        assert [cal["summary"] for cal in fake.calendars.values()].count("Orbit Test") == 1
        assert calls == [1]


def test_invalid_grant_terra_reopens_login(
    saturn: TestClient, fake: FakeGoogle, isolated_config: Path
) -> None:
    fake.revoked = True
    tok = isolated_config / "secrets" / "token.json"
    tok.write_text(
        tok.read_text(encoding="utf-8").replace('"expiry": "', '"expiry": "1999'), encoding="utf-8"
    )
    import json as _j

    t = _j.loads(tok.read_text(encoding="utf-8"))
    t["expiry"] = "2000-01-01T00:00:00Z"
    tok.write_text(_j.dumps(t), encoding="utf-8")
    say(saturn, "lịch hôm nay")
    wait_idle(saturn)
    notices = [b["data"].get("title") for _, b in blocks_of(saturn, "dm:system", "notice")]
    assert "Cần đăng nhập lại Google" in notices
    assert any(
        "đăng nhập lại Google" in b["data"]["message"] for _, b in blocks_of(saturn, "lobby", "notice")
    )


def test_token_refresh_on_expiry(saturn: TestClient, fake: FakeGoogle) -> None:
    say(saturn, "lịch hôm nay")
    assert fake.refreshes >= 1
    assert all(
        r.headers.get("Authorization", "").startswith("Bearer ya-fake")
        for r in fake.requests
        if r.url.host == "www.googleapis.com"
    )


# ---------------- F4 xem lịch ----------------
def test_view_today_with_holiday_free_and_conflict(saturn: TestClient, fake: FakeGoogle) -> None:
    fake.add_event(summary="📚 Tự học: Môn Giả", start=at(15, 8), end=at(15, 10, 30), colorId="5")
    fake.add_event(summary="📂 Họp Đồ án Giả", start=at(15, 10), end=at(15, 11), colorId="3")
    fake.add_event(summary="Có thể rảnh", start=at(15, 14), end=at(15, 15), transparency="transparent")
    fake.add_event(
        cal="vi.vietnamese#holiday@group.v.calendar.google.com",
        summary="Ngày lễ giả",
        start="2026-12-15",
        end="2026-12-16",
    )
    say(saturn, "@saturn lịch hôm nay")
    _, b = last(saturn, "event_list")
    assert b["data"]["title"] == "Lịch hôm nay"
    evs = b["data"]["days"][0]["events"]
    by = {e["title"]: e for e in evs}
    assert by["Ngày lễ giả"]["holiday"] and by["Ngày lễ giả"]["all_day"]
    assert by["Có thể rảnh"]["free"] and not by["Có thể rảnh"]["conflict"]
    assert by["📚 Tự học: Môn Giả"]["conflict"] and by["📂 Họp Đồ án Giả"]["conflict"]
    panel = saturn.get("/api/panel/today").json()
    # panel dùng giờ thật; chỉ kiểm tra cấu trúc + đã kết nối
    assert panel["calendar_connected"] is True and isinstance(panel["today"], list)


def test_view_week_and_saturday(saturn: TestClient, fake: FakeGoogle) -> None:
    fake.add_event(summary="⚽ Đá bóng", start=at(19, 7), end=at(19, 9), colorId="10")
    say(saturn, "lịch thứ 7")
    _, b = last(saturn, "event_list")
    assert b["data"]["title"].startswith("Lịch Thứ Bảy, 19/12")
    assert b["data"]["days"][0]["events"][0]["title"] == "⚽ Đá bóng"
    say(saturn, "lịch tuần này")
    _, b = last(saturn, "event_list")
    assert len(b["data"]["days"]) == 6  # Thứ Ba → Chủ Nhật


# ---------------- F5 thêm sự kiện ----------------
def test_add_existing_category_confirm_and_undo(saturn: TestClient, fake: FakeGoogle) -> None:
    say(saturn, "thêm lịch tự học Môn Giả 19h-21h ngày mai")
    m, d = last(saturn, "event_draft")
    assert d["data"]["title"] == "📚 Tự học: Môn Giả"
    assert d["data"]["reminder_minutes"] == 60 and d["data"]["calendar"] == "Lịch chính"
    assert fake.events() == []  # chưa xác nhận → chưa ghi
    act(saturn, m, d, "confirm")
    [ev] = fake.events()
    assert ev["summary"] == "📚 Tự học: Môn Giả" and ev["colorId"] == "5"
    assert ev["start"]["dateTime"].startswith("2026-12-16T19:00:00+07:00")
    assert ev["reminders"] == {"useDefault": False, "overrides": [{"method": "popup", "minutes": 60}]}
    assert ev["extendedProperties"]["private"]["orbit"] == "1"
    assert ev["extendedProperties"]["private"]["module"] == "schedule"
    log = run(saturn, orbit_of(saturn).db.fetch_all, "SELECT action, title FROM sch_event_log", None)
    assert [(r["action"], r["title"]) for r in log] == [("created", "📚 Tự học: Môn Giả")]
    assert [
        b["meta"].get("state") for _, b in blocks_of(saturn, DM, "event_draft")
    ] == []  # task đã đóng → chip
    assert blocks_of(saturn, DM, "task_summary")
    m2, created = last(saturn, "event_created")
    assert created["data"]["html_link"].startswith("https://calendar.google.com/")
    act(saturn, m2, created, "undo")
    assert fake.events() == []
    log = run(saturn, orbit_of(saturn).db.fetch_all, "SELECT action FROM sch_event_log ORDER BY id", None)
    assert [r["action"] for r in log] == ["created", "undone"]
    assert last(saturn, "event_created")[1]["meta"]["state"] == "undone"


def test_undo_expires_after_10_minutes(saturn: TestClient, fake: FakeGoogle) -> None:
    say(saturn, "thêm lịch đi chợ 17h hôm nay")
    m, d = last(saturn, "event_draft")
    assert d["data"]["title"] == "🛒 Đi chợ" and d["data"]["color_name"] == "Mặc định"
    act(saturn, m, d, "confirm")
    assert "colorId" not in fake.events()[0]
    orbit_of(saturn).by_id["schedule"].bot.now = lambda: NOW + timedelta(minutes=11)
    m2, created = last(saturn, "event_created")
    act(saturn, m2, created, "undo")
    assert len(fake.events()) == 1  # không xoá
    assert "quá 10 phút" in last(saturn, "notice")[1]["data"]["message"]


def test_edit_fields_on_draft(saturn: TestClient, fake: FakeGoogle) -> None:
    say(saturn, "thêm lịch đá bóng 7h tối thứ 5 ở Sân Giả trong 2 tiếng")
    m, d = last(saturn, "event_draft")
    assert d["data"]["title"] == "⚽ Đá bóng" and d["data"]["location"] == "Sân Giả"
    act(
        saturn,
        m,
        d,
        "confirm",
        fields={"title": "⚽ Đá bóng giao hữu", "start": at(17, 18), "end": at(17, 20)},
    )
    [ev] = fake.events()
    assert ev["summary"] == "⚽ Đá bóng giao hữu" and ev["start"]["dateTime"].startswith("2026-12-17T18:00")


def test_conflict_only_with_opaque(saturn: TestClient, fake: FakeGoogle) -> None:
    fake.add_event(summary="Rảnh thôi", start=at(16, 19), end=at(16, 20), transparency="transparent")
    say(saturn, "thêm lịch họp đồ án Đồ án Giả 19h ngày mai")
    assert not blocks_of(saturn, DM, "conflict_warning")
    m, d = last(saturn, "event_draft")
    assert d["data"]["title"] == "📂 Họp Đồ án Giả"
    act(saturn, m, d, "cancel")
    fake.add_event(summary="📚 Tự học", start=at(17, 19, 30), end=at(17, 21), colorId="5")
    say(saturn, "thêm lịch họp đồ án Đồ án Giả 19h thứ 5")
    m, w = last(saturn, "conflict_warning")
    assert w["data"]["conflicts"][0]["title"] == "📚 Tự học"
    act(saturn, m, w, "other_time")
    m, s = last(saturn, "slot_options")
    assert len(s["data"]["options"]) == 3
    opt = s["data"]["options"][0]
    act(saturn, m, s, "choose", option_id=opt["id"])
    m, d = last(saturn, "event_draft")
    assert d["data"]["start"] == opt["start"]
    act(saturn, m, d, "confirm")
    assert any(e["summary"] == "📂 Họp Đồ án Giả" for e in fake.events())


def test_force_after_conflict(saturn: TestClient, fake: FakeGoogle) -> None:
    fake.add_event(summary="Lớp giả", start=at(16, 19), end=at(16, 21), colorId="9")
    say(saturn, "thêm lịch nấu ăn 19h30 ngày mai")
    m, w = last(saturn, "conflict_warning")
    act(saturn, m, w, "force")
    m, d = last(saturn, "event_draft")
    act(saturn, m, d, "confirm")
    assert any(e["summary"] == "🍚 Nấu ăn" for e in fake.events())


def test_new_group_learned_from_history(saturn: TestClient, fake: FakeGoogle) -> None:
    fake.add_event(summary="🎸 Tập đàn", start=at(1, 20), end=at(1, 21), colorId="2")
    say(saturn, "thêm lịch tập đàn 20h ngày mai")
    _, d = last(saturn, "event_draft")
    assert d["data"]["title"] == "🎸 Tập đàn" and d["data"]["color"] == "#33B679"
    assert "category_options" not in d["data"]


def test_unknown_group_dropdown(saturn: TestClient, fake: FakeGoogle) -> None:
    say(saturn, "thêm lịch gặp bạn cũ 18h ngày mai")
    m, d = last(saturn, "event_draft")
    assert d["data"]["category"] == "other"
    ids = [o["id"] for o in d["data"]["category_options"]]
    assert "sport" in ids and "travel" not in ids
    act(saturn, m, d, "set_category", category="personal", draft_id=d["data"]["draft_id"])
    _, d = last(saturn, "event_draft")
    assert d["data"]["category"] == "personal" and not d["data"].get("category_options")


def test_ask_time_when_missing(saturn: TestClient, fake: FakeGoogle) -> None:
    say(saturn, "thêm lịch đi chợ ngày mai")
    _, chips = last(saturn, "bot_chips")
    assert "mấy giờ" in chips["data"]["message"]
    say(saturn, "7h tối")
    _, d = last(saturn, "event_draft")
    assert d["data"]["start"].startswith("2026-12-16T19:00")


def test_test_calendar_mode(saturn: TestClient, fake: FakeGoogle) -> None:
    say(saturn, "dùng lịch thử")
    test_id = next(c["id"] for c in fake.calendars.values() if c["summary"] == "Orbit Test")
    say(saturn, "thêm lịch đi chợ 17h hôm nay")
    m, d = last(saturn, "event_draft")
    assert d["data"]["calendar"] == "Orbit Test"
    act(saturn, m, d, "confirm")
    assert fake.events() == [] and len(fake.events(test_id)) == 1
    say(saturn, "dùng lịch chính")


# ---------------- F6 tự xếp lịch ----------------
def test_plan_with_travel_and_opening_hours(saturn: TestClient, fake: FakeGoogle) -> None:
    fake.add_place("Tiệm Xe Giả", 21.03, 105.85, "Mo-Sa 08:00-17:00; Su off")
    fake.add_place("Toà nhà A", 21.02, 105.80)
    # hôm nay (T3) bận 9:00-16:30 → không đủ; mai (T4) có lớp 14:10 ở Toà nhà A
    fake.add_event(summary="Bận cả ngày", start=at(15, 9), end=at(15, 16, 30), colorId="9")
    fake.add_event(
        summary="🔢 Lớp giả", start=at(16, 14, 10), end=at(16, 16, 40), colorId="9", location="Toà nhà A"
    )
    say(saturn, "xếp cho tôi lịch bảo dưỡng xe 2 tiếng ở Tiệm Xe Giả trong tuần này")
    m, s = last(saturn, "slot_options")
    opts = s["data"]["options"]
    assert len(opts) == 3
    days = [datetime.fromisoformat(o["start"]).date() for o in opts]
    assert (
        len(set(days)) == 3 and date(2026, 12, 15) not in days and date(2026, 12, 20) not in days
    )  # CN đóng cửa
    for o in opts:
        st, en = datetime.fromisoformat(o["start"]), datetime.fromisoformat(o["end"])
        assert (en - st) == timedelta(hours=2)
        assert st.hour >= 8 and (en.hour, en.minute) <= (17, 0)
        assert o["travel_before"] and o["travel_after"]
    first = opts[0]
    act(saturn, m, s, "choose", option_id=first["id"])
    m, d = last(saturn, "event_draft")
    titles = [e["title"] for e in d["data"]["events"]]
    assert titles[:2] == ["🛵 Di chuyển: Nhà → Tiệm Xe Giả", "🛵🔧 Bảo dưỡng xe"]
    # phương án đầu (T4) có lớp lúc 14:10 ở Toà nhà A → chặng về đi thẳng tới lớp
    assert titles[2] == "🛵 Di chuyển: Tiệm Xe Giả → Toà nhà A"
    act(saturn, m, d, "confirm")
    written = sorted(fake.events(), key=lambda e: e["start"]["dateTime"])
    assert [
        e["summary"] for e in written if e["summary"] != "Bận cả ngày" and "Lớp" not in e["summary"]
    ] == titles
    travel = [e for e in written if e["summary"].startswith("🛵 Di chuyển")]
    assert all(e["colorId"] == "8" for e in travel)
    _, created = last(saturn, "event_created")
    assert len(created["data"]["events"]) == 3


def test_plan_asks_duration(saturn: TestClient, fake: FakeGoogle) -> None:
    fake.add_place("Tiệm Xe Giả", 21.03, 105.85)
    say(saturn, "xếp lịch bảo dưỡng xe ở Tiệm Xe Giả")
    _, chips = last(saturn, "bot_chips")
    assert "bao lâu" in chips["data"]["message"]
    say(saturn, "2 tiếng")
    _, s = last(saturn, "slot_options")
    assert len(s["data"]["options"]) == 3
    assert all("chưa rõ giờ mở cửa" in (o["note"] or "") for o in s["data"]["options"])


# ---------------- capability (hợp đồng) ----------------
def test_free_windows_contract(saturn: TestClient, fake: FakeGoogle) -> None:
    fake.add_event(summary="A", start=at(16, 8), end=at(16, 10))
    fake.add_event(summary="rảnh", start=at(16, 12), end=at(16, 13), transparency="transparent")
    bus = orbit_of(saturn).bus
    caps = {c["name"]: c for c in saturn.get("/api/capabilities").json()}
    assert {"schedule.list_events", "schedule.free_windows", "schedule.create_event_draft"} <= set(caps)
    assert "min_minutes" in caps["schedule.free_windows"]["input"]["properties"]
    res = run(
        saturn,
        bus.request,
        "schedule.free_windows",
        {"start": at(16, 0), "end": at(17, 0), "min_minutes": 60, "allowed_window": "07:00-22:00"},
    )
    wins = [(w["start"][11:16], w["end"][11:16]) for w in res["windows"]]
    assert wins == [("07:00", "08:00"), ("10:00", "22:00")]
    assert res["windows"][1]["prev"]["title"] == "A"
    from orbit.core.bus import CapabilityError

    with pytest.raises(CapabilityError) as e:
        run(saturn, bus.request, "schedule.free_windows", {"start": at(16, 0)})
    assert e.value.code == "invalid"


def test_create_event_draft_contract(saturn: TestClient, fake: FakeGoogle) -> None:
    fake.add_place("Rạp Giả", 21.03, 105.85)
    bus = orbit_of(saturn).bus
    res = run(
        saturn,
        bus.request,
        "schedule.create_event_draft",
        {
            "room_id": "lobby",
            "category": "movie",
            "title": "Phim Giả",
            "start": at(15, 20, 15),
            "end": at(15, 22, 28),
            "location": "Rạp Giả",
            "source_link": "https://example.com/suat",
            "requester": "cinema",
        },
    )
    assert res["draft_id"].startswith("d_") and res["message_id"]
    m, d = last(saturn, "event_draft", room="lobby")
    assert m["sender_module_id"] == "schedule"
    titles = [e["title"] for e in d["data"]["events"]]
    assert titles == ["🛵 Di chuyển: Nhà → Rạp Giả", "🎬 Xem phim: Phim Giả", "🛵 Di chuyển: Rạp Giả → Nhà"]
    assert d["data"]["travel"]["minutes"] > 0
    act(saturn, m, d, "confirm")
    main = next(e for e in fake.events() if e["summary"].startswith("🎬"))
    assert main["colorId"] == "4" and "https://example.com/suat" in main["description"]

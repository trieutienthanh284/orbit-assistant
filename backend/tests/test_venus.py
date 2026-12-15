"""Venus (Giai đoạn 2): parser Moveek, F7 tra suất chiếu, nguồn dự phòng, F9 thêm vào lịch. Dữ liệu giả."""

from __future__ import annotations

import sys
from collections.abc import Iterator
from datetime import datetime, time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from tests.conftest import MODULES, blocks_of, make_client, messages, orbit_of, run, wait_idle
from tests.fake_google import FakeGoogle, fake_token, write_secrets
from tests.fake_moveek import FakeMoveek

sys.path.insert(0, str(MODULES))
from cinema.logic import dedupe, match_movie, parse_query, sort_items  # noqa: E402
from cinema.sources import moveek  # noqa: E402

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
NOW = datetime(2026, 12, 15, 18, 0, tzinfo=TZ)  # Thứ Ba, 18:00
DM = "dm:cinema"
FIXTURES = MODULES / "cinema" / "tests" / "fixtures" / "sources"
MOVIE = "Phim Giả Một: Hành Trình"


def at(day: int, hh: int, mm: int = 0) -> str:
    return datetime(2026, 12, day, hh, mm, tzinfo=TZ).isoformat()


# ---------------- luật thuần ----------------
def test_parse_query_rules() -> None:
    q = parse_query("tối nay từ 8 giờ tôi muốn xem phim X, tôi đang ở Toà nhà Giả", NOW)
    assert (q.day.isoformat(), q.time_from, q.time_to) == ("2026-12-15", time(20), time(23, 59))
    assert q.location_text == "Toà nhà Giả" and not q.near_me
    q = parse_query("phim tối nay quanh tôi", NOW)
    assert q.near_me and q.time_from == time(18) and q.location_text is None
    q = parse_query("mai có phim gì chiếu buổi chiều", NOW)
    assert q.day.isoformat() == "2026-12-16" and (q.time_from, q.time_to) == (time(12), time(18))
    q = parse_query("phim cuối tuần", NOW)
    assert q.day.isoformat() == "2026-12-19"
    assert parse_query("tối nay có phim gì hay", NOW).location_text is None  # "có" không phải "ở"
    q = parse_query("suất trước 10 giờ tối nay", NOW)
    assert q.time_to == time(22)


def test_match_movie_fuzzy() -> None:
    titles = [MOVIE, "Phim Khác", "Dune 3: Hành Tinh Cát"]
    assert match_movie("tối nay xem phim gia mot", titles) == MOVIE  # không dấu, chỉ phần trước dấu ':'
    assert match_movie("muốn xem Dune 3", titles) == "Dune 3: Hành Tinh Cát"
    assert match_movie("xem phim giả mộ tối nay", titles) == MOVIE  # gõ thiếu
    assert match_movie("tối nay có phim gì hay", titles) is None


def test_sort_and_dedupe() -> None:
    a = {"cinema_id": "x", "start": at(15, 20, 15), "movie": "A", "format": "2D", "distance_km": 3.0}
    b = {"cinema_id": "y", "start": at(15, 20, 15), "movie": "A", "format": "2D", "distance_km": 1.0}
    c = {"cinema_id": "z", "start": at(15, 20, 0), "movie": "A", "format": "2D", "distance_km": 9.0}
    d = {**a, "movie": "a", "price_vnd": 50000, "distance_km": 3.0}  # trùng a từ nguồn khác
    out = sort_items(dedupe([a, b, c, d]))
    assert [x["cinema_id"] for x in out] == ["z", "y", "x"]
    assert out[2]["price_vnd"] == 50000


def test_split_format() -> None:
    assert moveek.split_format("IMAX 2D Phụ Đề Việt", None) == ("IMAX 2D", "Phụ đề")
    assert moveek.split_format("2D Lồng Tiếng", None) == ("2D", "Lồng tiếng")
    assert moveek.split_format(None, "3d-sub-vi") == ("3D", "Phụ đề")


# ---------------- parser trên fixtures thật (không commit; thiếu thì bỏ qua) ----------------
def _fixture(name: str) -> str:
    p = FIXTURES / name
    if not p.exists():
        pytest.skip(f"thiếu fixture {name} (chỉ có trên máy dev)")
    return p.read_text(encoding="utf-8")


def test_real_region_page() -> None:
    rows = moveek.parse_region_page(_fixture("region_page.html"))
    assert len(rows) >= 10 and all(r["slug"] and r["lat"] for r in rows)


def test_real_cinema_page() -> None:
    page = moveek.parse_cinema_page(_fixture("cinema_page.html"))
    assert page["address"] and page["lat"]
    assert page["showtimes"] and all(s["start"][10] == "T" and s["movie"] for s in page["showtimes"])


def test_real_now_showing() -> None:
    assert len(moveek.parse_now_showing(_fixture("now_showing.html"))) >= 5


def test_layout_changed() -> None:
    from orbit.core.sources import LayoutChanged

    with pytest.raises(LayoutChanged):
        moveek.parse_region_page("<html>khác</html>")
    with pytest.raises(LayoutChanged):
        moveek.parse_cinema_page("<html>khác</html>")


# ---------------- F7 / F9 end-to-end trên nguồn giả ----------------
@pytest.fixture
def fake() -> FakeGoogle:
    return FakeGoogle()


@pytest.fixture
def mv(fake: FakeGoogle) -> FakeMoveek:
    m = FakeMoveek()
    fake.others[m.host] = m.handle
    m.add_movie(MOVIE, "phim-gia-mot", runtime=124, age="T16")
    m.add_movie("Phim Khác", "phim-khac", runtime=100)
    near = m.add_cinema("1", "Rạp Giả Gần", 21.005, 105.8, "2 Phố Giả, Hà Nội")  # ~0,6 km từ nhà
    mid = m.add_cinema("2", "Rạp Giả Trung", 21.015, 105.8)  # ~1,7 km
    far = m.add_cinema("3", "Rạp Giả Xa", 21.05, 105.8)  # ~5,6 km
    m.add_show(near, MOVIE, at(15, 17, 0), past=True)
    m.add_show(near, MOVIE, at(15, 19, 0))
    m.add_show(near, MOVIE, at(15, 20, 15), price=95000)
    m.add_show(near, MOVIE, at(15, 21, 30), fmt="imax-2d-sub-vi", label="IMAX 2D Phụ Đề Việt", price=160000)
    m.add_show(mid, MOVIE, at(15, 20, 15), sell="other")
    m.add_show(mid, MOVIE, at(15, 22, 0), fmt="2d-dub", label="2D Lồng Tiếng")
    m.add_show(far, MOVIE, at(15, 20, 0))
    m.add_show(far, MOVIE, at(15, 20, 15))
    m.add_show(far, "Phim Khác", at(15, 20, 30))
    m.add_show(near, MOVIE, at(16, 20, 30))
    return m


@pytest.fixture
def venus(
    home: Path, modules_dir: Path, isolated_config: Path, fake: FakeGoogle, mv: FakeMoveek
) -> Iterator[TestClient]:
    write_secrets(isolated_config, token=True)
    with make_client(home, http_transport=fake.transport(), google_login=lambda *_: fake_token()) as c:
        o = orbit_of(c)
        o.gateway.rate_limit = 0
        o.by_id["cinema"].bot.now = lambda: NOW
        o.by_id["schedule"].bot.now = lambda: NOW
        run(c, o.profile.set, {"home.address": "1 Phố Giả", "home.lat": 21.0, "home.lon": 105.8})
        assert c.post("/api/sources/moveek/approve").status_code == 200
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


def rows(block: dict[str, Any]) -> list[tuple[str, str]]:
    return [(i["start"][11:16], i["cinema"]) for i in block["data"]["items"]]


def test_f7_window_sort_and_fields(venus: TestClient, mv: FakeMoveek) -> None:
    say(venus, "tối nay từ 8 giờ tôi muốn xem phim giả một")
    _m, b = last(venus, "showtime_list")
    assert b["data"]["title"] == MOVIE
    assert rows(b) == [
        ("20:00", "Rạp Giả Xa"),
        ("20:15", "Rạp Giả Gần"),
        ("20:15", "Rạp Giả Trung"),
        ("20:15", "Rạp Giả Xa"),
        ("21:30", "Rạp Giả Gần"),
        ("22:00", "Rạp Giả Trung"),
    ]
    first_near = b["data"]["items"][1]
    assert first_near["end"][11:16] == "22:19"  # 20:15 + 124 phút
    assert (first_near["format"], first_near["language"], first_near["price_vnd"]) == ("2D", "Phụ đề", 95000)
    assert first_near["address"] == "2 Phố Giả, Hà Nội" and first_near["distance_km"] == 0.6
    assert first_near["booking_url"].endswith("/booking/00000000-0000-0000-0000-000000000003")
    other = b["data"]["items"][2]
    assert other["price_vnd"] is None and other["booking_url"].endswith("/rap/rap-gia-2")  # bán ngoài Moveek
    assert b["data"]["items"][5]["language"] == "Lồng tiếng"
    assert b["meta"]["sources"] and b["meta"]["sources"][0]["name"] == "Moveek"
    paths = [r.url.path for r in mv.requests]
    assert not any(p.startswith(("/booking", "/showtime", "/phim/")) for p in paths)


def test_f7_near_me_radius(venus: TestClient) -> None:
    say(venus, "phim giả một tối nay quanh tôi")
    _m, b = last(venus, "showtime_list")
    assert {c for _t, c in rows(b)} == {"Rạp Giả Gần", "Rạp Giả Trung"}  # Rạp Giả Xa > 2,5 km
    assert rows(b)[0] == ("19:00", "Rạp Giả Gần")  # 17:00 đã chiếu bị bỏ
    assert "2,5 km" in b["data"]["subtitle"]


def test_f7_origin_from_location(venus: TestClient, fake: FakeGoogle) -> None:
    fake.add_place("Toà nhà Giả", 21.05, 105.8)
    say(venus, "tối nay từ 8 giờ tôi muốn xem phim giả một, tôi đang ở Toà nhà Giả")
    _m, b = last(venus, "showtime_list")
    assert rows(b)[:4] == [
        ("20:00", "Rạp Giả Xa"),
        ("20:15", "Rạp Giả Xa"),
        ("20:15", "Rạp Giả Trung"),
        ("20:15", "Rạp Giả Gần"),
    ]
    assert b["data"]["items"][0]["distance_km"] == 0.0


def test_f7_all_movies_and_other_day(venus: TestClient) -> None:
    say(venus, "tối nay có phim gì hay từ 8 giờ")
    _m, b = last(venus, "showtime_list")
    assert any(i["movie"] == "Phim Khác" for i in b["data"]["items"])
    say(venus, "mai tối xem phim giả một")
    _m, b = last(venus, "showtime_list")
    assert rows(b) == [("20:30", "Rạp Giả Gần")]


def test_moveek_broken_falls_back_and_reports(venus: TestClient, mv: FakeMoveek) -> None:
    mv.broken = True
    say(venus, "tối nay xem phim giả một")
    _m, b = last(venus, "notice")
    assert "Moveek" in b["data"]["message"] and "dự phòng" in b["data"]["message"]
    o = orbit_of(venus)
    st = {s["id"]: s for s in run(venus, o.gateway.list)}
    assert st["moveek"]["health"] == "broken"
    assert st["momo"]["last_error_kind"] == "blocked"


def test_f9_add_to_calendar_creates_saturn_draft(venus: TestClient, fake: FakeGoogle) -> None:
    say(venus, "tối nay từ 8 giờ tôi muốn xem phim giả một")
    m, b = last(venus, "showtime_list")
    act(venus, m, b, "add_to_calendar", item_index=1)  # 20:15 Rạp Giả Gần
    dm, draft = last(venus, "event_draft")
    assert dm["sender_module_id"] == "schedule"  # Saturn đăng bản nháp dưới tên mình
    evs = draft["data"]["events"]
    assert len(evs) == 3  # đi + xem phim + về
    main = evs[1]
    assert MOVIE in main["title"] and main["start"].startswith("2026-12-15T20:15")
    assert main["end"].startswith("2026-12-15T22:19")
    assert "Rạp Giả Gần" in (main.get("location") or "")
    assert evs[0]["end"] == main["start"] and evs[2]["start"] == main["end"]
    assert not fake.events()  # chưa ghi gì khi chưa xác nhận


def test_more_pages(venus: TestClient, mv: FakeMoveek) -> None:
    c = mv.cinemas[0]
    for h in range(10, 23):
        mv.add_show(c, "Phim Khác", at(15, h, 45))
    say(venus, "tối nay có phim gì")
    m, b = last(venus, "showtime_list")
    assert b["data"]["total"] > len(b["data"]["items"])
    act(venus, m, b, "more")
    _m2, b2 = last(venus, "showtime_list")
    assert b2["data"]["offset"] == len(b["data"]["items"])

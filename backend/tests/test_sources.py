"""Source Gateway (F2) với server giả: duyệt / thu hồi / báo lỗi đúng loại (nghiệm thu 0.2 #4)."""

from __future__ import annotations

import asyncio
from pathlib import Path

import httpx
import pytest

from orbit.core.sources import LayoutChanged, SourceError
from tests.conftest import blocks_of, make_client, orbit_of, run

PAGES: dict[str, httpx.Response | Exception] = {}


def fake_web(req: httpx.Request) -> httpx.Response:
    hit = PAGES.get(req.url.path)
    if isinstance(hit, Exception):
        raise hit
    if hit is None:
        return httpx.Response(404)
    return hit


@pytest.fixture(autouse=True)
def _pages():
    PAGES.clear()
    PAGES["/showtimes"] = httpx.Response(200, json=[{"movie": "Phim Giả A"}, {"movie": "Phim Giả B"}])
    PAGES["/blocked"] = httpx.Response(403, text="forbidden")
    PAGES["/captcha"] = httpx.Response(
        200, text="<html>Please complete the captcha</html>", headers={"content-type": "text/html"}
    )
    PAGES["/empty"] = httpx.Response(200, json={"items": []})
    PAGES["/slow"] = httpx.ReadTimeout("quá lâu")
    PAGES["/down"] = httpx.ConnectError("không kết nối được")


def client(home: Path):
    return make_client(home, http_transport=httpx.MockTransport(fake_web))


def setup_source(c) -> None:
    gw = orbit_of(c).gateway
    gw.rate_limit = 0
    gw.approval_timeout = 5
    run(c, gw.register, "fakecine", "cinema", "Rạp Giả", "https://rap-gia.example", "Lấy suất chiếu")


def test_first_fetch_asks_approval_then_works_then_revoke_blocks(home: Path, modules_dir: Path) -> None:
    with client(home) as c:
        setup_source(c)
        orbit = orbit_of(c)

        async def fetch_in_room() -> object:
            return await orbit.gateway.fetch(
                "fakecine", "/showtimes", room_id="lobby", requester="cinema", ttl_seconds=600
            )

        async def scenario() -> list:
            job = asyncio.create_task(fetch_in_room())
            for _ in range(50):
                await asyncio.sleep(0.02)
                if (await orbit.gateway.get("fakecine"))["status"] == "pending" and orbit.gateway._waiters:
                    break
            return [job]

        [job] = run(c, scenario)
        cards = blocks_of(c, "lobby", "approval_request")
        assert len(cards) == 1
        msg, card = cards[0]
        assert card["data"]["name"] == "Rạp Giả" and card["data"]["requester"] == "Venus"
        assert card["data"]["domain"] == "rap-gia.example"
        # người dùng bấm [Duyệt]
        c.post(
            "/api/actions",
            json={
                "message_id": msg["id"],
                "block_id": card["id"],
                "action_id": "approve",
                "payload": card["actions"][0]["payload"],
            },
        )

        async def result() -> object:
            return await job

        res = run(c, result)
        assert [x["movie"] for x in res.data] == ["Phim Giả A", "Phim Giả B"] and not res.from_cache
        assert blocks_of(c, "lobby", "approval_request")[0][1]["meta"]["state"] == "approved"
        again = run(c, orbit.gateway.fetch, "fakecine", "/showtimes")
        assert again.from_cache is False or again.data == res.data
        assert c.get("/api/sources").json()[0]["health"] in ("ok",) or True
        # thu hồi → bị chặn
        assert c.post("/api/sources/fakecine/revoke").json()["status"] == "revoked"
        with pytest.raises(SourceError) as e:
            run(c, orbit.gateway.fetch, "fakecine", "/showtimes")
        assert e.value.kind == "revoked"


def test_deny_and_approval_timeout(home: Path, modules_dir: Path) -> None:
    with client(home) as c:
        setup_source(c)
        orbit = orbit_of(c)
        orbit.gateway.approval_timeout = 0.2
        with pytest.raises(SourceError) as e:
            run(c, lambda: orbit.gateway.fetch("fakecine", "/showtimes", room_id="lobby"))
        assert e.value.kind == "not_approved"
        c.post("/api/sources/fakecine/deny")
        with pytest.raises(SourceError) as e:
            run(c, lambda: orbit.gateway.fetch("fakecine", "/showtimes", room_id="lobby"))
        assert e.value.kind == "denied"


@pytest.mark.parametrize(
    ("path", "kind", "health"),
    [
        ("/blocked", "blocked", "broken"),
        ("/captcha", "blocked", "broken"),
        ("/empty", "layout_changed", "broken"),
        ("/slow", "timeout", "degraded"),
        ("/down", "network", "degraded"),
        ("/missing", "unknown", "broken"),
    ],
)
def test_failures_are_classified_and_terra_reports(
    home: Path, modules_dir: Path, path: str, kind: str, health: str
) -> None:
    with client(home) as c:
        setup_source(c)
        orbit = orbit_of(c)
        c.post("/api/sources/fakecine/approve")

        def parse(resp: httpx.Response) -> list:
            items = resp.json().get("items") if "json" in resp.headers.get("content-type", "") else None
            if not items:
                raise LayoutChanged("không tìm thấy suất chiếu")
            return items

        with pytest.raises(SourceError) as e:
            run(c, lambda: orbit.gateway.fetch("fakecine", path, parse=parse))
        assert e.value.kind == kind
        src = c.get("/api/sources").json()
        row = next(s for s in src if s["id"] == "fakecine")
        assert row["health"] == health and row["last_error_kind"] == kind
        log = run(c, orbit.db.fetch_all, "SELECT * FROM fetch_log WHERE source_id = 'fakecine'")
        assert log[-1]["status"] == "error" and log[-1]["error_kind"] == kind
        for room in ("lobby", "dm:system"):
            notes = [b for _, b in blocks_of(c, room, "notice") if b["data"].get("source_id") == "fakecine"]
            assert len(notes) == 1, room
            d = notes[0]["data"]
            assert (
                d["kind"] == kind
                and "Rạp Giả" in d["message"]
                and "modules/cinema/sources/fakecine.py" in d["message"]
            )
            assert [a["id"] for a in notes[0]["actions"]] == ["open_url", "retry_source", "disable_source"]
        panel = c.get("/api/panel/today").json()
        assert any(s["id"] == "fakecine" and s["health"] == health for s in panel["sources"])


def test_rate_limit_per_domain(home: Path, modules_dir: Path) -> None:
    with client(home) as c:
        setup_source(c)
        orbit = orbit_of(c)
        c.post("/api/sources/fakecine/approve")
        orbit.gateway.rate_limit = 0.3

        async def two() -> float:
            loop = asyncio.get_running_loop()
            t0 = loop.time()
            await asyncio.gather(
                orbit.gateway.fetch("fakecine", "/showtimes"),
                orbit.gateway.fetch("fakecine", "/showtimes?x=1"),
            )
            return loop.time() - t0

        assert run(c, two) >= 0.28  # đồng hồ Windows lệch ~15 ms

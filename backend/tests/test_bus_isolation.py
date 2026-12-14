"""Bus & capability (spec 4.4) + quy tắc "module không import module khác" (nghiệm thu 0.2 #1)."""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

import pytest
from pydantic import BaseModel

from orbit.core.bus import Bus, CapabilityError
from orbit.core.isolation import find_cross_imports
from orbit.core.modules import ModuleDB
from tests.conftest import MODULES, make_client, messages


class EchoIn(BaseModel):
    n: int


async def test_request_publish_and_structured_errors() -> None:
    bus = Bus(default_timeout=0.2)

    async def double(p: EchoIn) -> dict[str, int]:
        return {"n": p.n * 2}

    async def slow(_p: dict) -> None:
        await asyncio.sleep(1)

    bus.register("demo.double", "demo", double, input_model=EchoIn)
    bus.register("demo.slow", "demo", slow)
    assert await bus.request("demo.double", {"n": 21}) == {"n": 42}

    with pytest.raises(CapabilityError) as e:
        await bus.request("cinema.search", {})
    assert e.value.code == "unavailable"
    with pytest.raises(CapabilityError) as e:
        await bus.request("demo.double", {"n": "không phải số"})
    assert e.value.code == "invalid"
    with pytest.raises(CapabilityError) as e:
        await bus.request("demo.slow")
    assert e.value.code == "timeout"
    with pytest.raises(ValueError):
        bus.register("cinema.x", "demo", double)  # tên phải theo module sở hữu

    got: list[str] = []

    async def bad(_e: str, _d: dict) -> None:
        raise RuntimeError("subscriber lỗi không được lan ra")

    async def good(e: str, d: dict) -> None:
        got.append(f"{e}:{d['x']}")

    bus.subscribe("demo.happened", bad)
    bus.subscribe("demo.happened", good)
    await bus.publish("demo.happened", {"x": 1})
    assert got == ["demo.happened:1"]
    schema = {c["name"]: c for c in bus.describe()}["demo.double"]["input"]
    assert schema["properties"]["n"]["type"] == "integer"  # JSON Schema để module khác dùng không cần import


def test_real_modules_have_no_cross_imports() -> None:
    assert find_cross_imports(MODULES) == []


def test_cross_import_violations_are_detected(tmp_path: Path) -> None:
    dst = tmp_path / "modules"
    shutil.copytree(MODULES, dst, ignore=shutil.ignore_patterns("__pycache__"))
    bad = dst / "demo"
    shutil.copytree(dst / "_template", bad)
    (bad / "bot.py").write_text(
        "from orbit_modules.cinema import bot as venus\n"
        "import modules.schedule.bot\n"
        "from ..room import bot as jupiter\n"
        "from . import helpers  # hợp lệ: trong cùng module\n"
        "from orbit_modules.demo import helpers as h2  # hợp lệ: chính mình\n"
        "from orbit.core.blocks import Block  # hợp lệ: core\n",
        encoding="utf-8",
    )
    found = find_cross_imports(dst)
    assert {v.target for v in found} == {"orbit_modules.cinema", "modules.schedule.bot", "..room"}
    assert all(v.module == "demo" for v in found)


async def test_module_db_cannot_touch_core_tables() -> None:
    class FakeDB:
        async def fetch_all(self, sql: str, params: dict | None = None) -> list:
            return []

    db = ModuleDB(FakeDB(), "cinema")
    assert await db.fetch_all("SELECT * FROM cin_movies") == []
    for sql in (
        "SELECT * FROM messages",
        "UPDATE profile SET x=1",
        "INSERT INTO sources VALUES (1)",
        "select * from cin_x join tasks t",
    ):
        with pytest.raises(PermissionError):
            await db.fetch_all(sql)


def test_demo_module_calls_other_module_capability_via_bus(home: Path, modules_dir: Path) -> None:
    demo = modules_dir / "demo"
    shutil.copytree(modules_dir / "_template", demo)
    (demo / "bot.py").write_text(
        """from orbit.core.blocks import text_block
from orbit.core.bus import CapabilityError
from orbit.core.modules import BotModule


class Bot(BotModule):
    async def on_message(self, msg, turn):
        prof = await self.ctx.bus.request("profile.get", {"keys": ["cinema.default_area"]})
        try:
            await self.ctx.bus.request("weather.today", {})
        except CapabilityError as exc:
            missing = exc.code
        return [text_block(self.manifest.id, f"Khu vực: {prof['cinema.default_area']} · weather: {missing}")]
""",
        encoding="utf-8",
    )
    with make_client(home) as c:
        c.post("/api/rooms/dm:demo/messages", json={"text": "khu vực mặc định?"})
        reply = messages(c, "dm:demo")[-1]
        assert reply["sender_module_id"] == "demo"
        assert reply["blocks"][0]["data"]["markdown"] == "Khu vực: Hà Nội · weather: unavailable"
        caps = {x["name"]: x["owner"] for x in c.get("/api/capabilities").json()}
        assert (
            caps["profile.get"] == "system"
            and caps["router.classify"] == "router"
            and caps["geo.route"] == "core"
        )

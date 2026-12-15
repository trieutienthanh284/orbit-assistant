from __future__ import annotations

import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from orbit.app import create_app
from orbit.config import load_settings

BACKEND = Path(__file__).resolve().parents[1]
MODULES = BACKEND / "modules"


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Không bao giờ đọc .env / profile.local.yaml thật trong test (không key thật, không địa chỉ thật, không mạng)."""
    cfg = tmp_path / "config_root"
    (cfg / "config").mkdir(parents=True)
    monkeypatch.setenv("ORBIT_CONFIG_DIR", str(cfg))
    for key in ("GEMINI_API_KEY", "ORS_API_KEY", "NOMINATIM_EMAIL"):
        monkeypatch.delenv(key, raising=False)
    return cfg


@pytest.fixture
def home(tmp_path: Path) -> Path:
    h = tmp_path / "home"
    h.mkdir()
    return h


@pytest.fixture
def modules_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Bản sao thư mục modules để test thêm/xoá module mà không đụng repo."""
    dst = tmp_path / "modules"
    shutil.copytree(MODULES, dst, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setenv("ORBIT_MODULES_DIR", str(dst))
    return dst


def make_client(home: Path, **kwargs: Any) -> TestClient:
    """kwargs: http_transport / llm_transport (httpx.MockTransport) để giả lập web và Gemini.

    Không truyền http_transport → mọi request web trả 503 (test không bao giờ ra Internet thật).
    Chờ duyệt nguồn rút còn 1 giây để test không treo khi bot đụng nguồn chưa duyệt.
    """
    settings = load_settings(home)
    kwargs.setdefault("http_transport", httpx.MockTransport(lambda _req: httpx.Response(503)))
    client = TestClient(create_app(settings, serve_frontend=False, **kwargs))
    client.app.state.orbit.gateway.approval_timeout = 1.0  # type: ignore[attr-defined]
    return client


def orbit_of(client: TestClient) -> Any:
    return client.app.state.orbit  # type: ignore[attr-defined]


def run(client: TestClient, fn: Any, *args: Any) -> Any:
    """Gọi hàm async trong event loop của app (TestClient portal)."""
    assert client.portal is not None
    return client.portal.call(fn, *args)


def wait_idle(client: TestClient) -> None:
    run(client, orbit_of(client).idle)


def messages(client: TestClient, room: str) -> list[dict[str, Any]]:
    return client.get(f"/api/rooms/{room}/messages").json()["messages"]


def blocks_of(client: TestClient, room: str, btype: str) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """[(message, block)] có block type = btype trong phòng."""
    return [(m, b) for m in messages(client, room) for b in m["blocks"] if b["type"] == btype]


@pytest.fixture
def client(home: Path, modules_dir: Path) -> Iterator[TestClient]:
    with make_client(home) as c:
        yield c

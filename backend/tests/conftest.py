from __future__ import annotations

import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from orbit.app import create_app
from orbit.config import load_settings

BACKEND = Path(__file__).resolve().parents[1]
MODULES = BACKEND / "modules"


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


def make_client(home: Path) -> TestClient:
    settings = load_settings(home)
    return TestClient(create_app(settings, serve_frontend=False))


@pytest.fixture
def client(home: Path, modules_dir: Path) -> Iterator[TestClient]:
    with make_client(home) as c:
        yield c

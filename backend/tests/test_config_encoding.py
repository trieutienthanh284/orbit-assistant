"""File do PowerShell 5.1 / Notepad tạo thường có BOM UTF-8 → vẫn phải đọc đúng, file hỏng không làm crash."""

from __future__ import annotations

import importlib.util
import json
import sys
import threading
from pathlib import Path

import pytest

from orbit import config
from orbit.config import load_env_file, load_settings, read_build_info

BOM = "﻿"
SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def write_bom(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(BOM + text, encoding="utf-8")
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    return path


def test_build_info_with_bom(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    info = write_bom(tmp_path / "build_info.json", json.dumps({"repo_root": repo.as_posix()}))
    assert read_build_info(info) == repo


@pytest.mark.parametrize("content", ["{không phải json", "[1, 2]", '{"repo_root": null}', ""])
def test_build_info_broken_returns_none(tmp_path: Path, content: str) -> None:
    config.STARTUP_WARNINGS.clear()
    info = tmp_path / "build_info.json"
    info.write_text(content, encoding="utf-8")
    assert read_build_info(info) is None
    assert config.STARTUP_WARNINGS  # có cảnh báo để ghi vào log


def test_build_info_missing_dir_returns_none(tmp_path: Path) -> None:
    info = write_bom(tmp_path / "build_info.json", json.dumps({"repo_root": (tmp_path / "gone").as_posix()}))
    assert read_build_info(info) is None


def test_env_with_bom_keeps_first_key(tmp_path: Path) -> None:
    env = write_bom(
        tmp_path / ".env", "GEMINI_API_KEY=fake-key-123\nORS_API_KEY=\nNOMINATIM_EMAIL=user@example.com\n"
    )
    values = load_env_file(env)
    assert values["GEMINI_API_KEY"] == "fake-key-123"  # không thành "﻿GEMINI_API_KEY"
    assert "ORS_API_KEY" not in values  # rỗng thì bỏ
    assert values["NOMINATIM_EMAIL"] == "user@example.com"


def test_settings_and_local_yaml_with_bom(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = tmp_path / "cfg"
    write_bom(cfg / "config" / "settings.yaml", "ui:\n  theme: light\n")
    write_bom(cfg / "config" / "profile.local.yaml", 'home:\n  address: "1 Phố Giả, Hà Nội"\n')
    write_bom(cfg / ".env", "GEMINI_API_KEY=fake\n")
    monkeypatch.setenv("ORBIT_CONFIG_DIR", str(cfg))
    s = load_settings(tmp_path / "home")
    assert s.get("ui.theme") == "light"
    assert s.get("llm.max_context_messages") == 10  # vẫn gộp từ settings.example.yaml
    assert s.profile_seed["home"]["address"] == "1 Phố Giả, Hà Nội"
    assert s.secret("GEMINI_API_KEY") == "fake"


def test_broken_settings_yaml_does_not_crash(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = tmp_path / "cfg"
    write_bom(cfg / "config" / "settings.yaml", "ui: [chưa đóng\n")
    monkeypatch.setenv("ORBIT_CONFIG_DIR", str(cfg))
    s = load_settings(tmp_path / "home")
    assert s.get("ui.theme") == "dark"  # rơi về settings.example.yaml


def test_manifest_with_bom(tmp_path: Path) -> None:
    from orbit.core.modules import read_manifest

    mod = tmp_path / "bomdemo"
    write_bom(mod / "manifest.yaml", "bot:\n  role: Thử BOM\n")
    m = read_manifest(mod)
    assert m.id == "bomdemo" and m.bot.role == "Thử BOM"


def test_check_secrets_reads_forbidden_list_with_bom(tmp_path: Path) -> None:
    spec = importlib.util.spec_from_file_location("check_secrets_t", SCRIPTS / "check_secrets.py")
    cs = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["check_secrets_t"] = cs  # dataclass cần module có trong sys.modules
    try:
        spec.loader.exec_module(cs)
    finally:
        sys.modules.pop("check_secrets_t", None)
    ctx = write_bom(tmp_path / "ctx.md", "## Chuỗi cấm commit\n- Phố Giả Định\n")
    assert cs.load_forbidden_strings(ctx) == ["Phố Giả Định"]


def test_launcher_crash_hooks_write_crash_log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ORBIT_HOME", str(tmp_path / "h"))
    spec = importlib.util.spec_from_file_location("orbit_launcher_t", SCRIPTS / "orbit_launcher.py")
    launcher = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(launcher)
    old_hook, old_thread_hook = sys.excepthook, threading.excepthook
    try:
        launcher.install_crash_hooks()
        monkeypatch.setattr(sys, "__excepthook__", lambda *a: None)
        try:
            raise ValueError("lỗi giả ở luồng chính")
        except ValueError:
            sys.excepthook(*sys.exc_info())
        t = threading.Thread(
            target=lambda: (_ for _ in ()).throw(RuntimeError("lỗi giả ở luồng nền")), name="t-test"
        )
        t.start()
        t.join()
    finally:
        sys.excepthook, threading.excepthook = old_hook, old_thread_hook
    log = (tmp_path / "h" / "logs" / "crash.log").read_text(encoding="utf-8")
    assert "lỗi giả ở luồng chính" in log and "[main]" in log
    assert "lỗi giả ở luồng nền" in log and "[thread t-test]" in log

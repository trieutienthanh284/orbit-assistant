import importlib.util
import logging
from pathlib import Path

import pytest

from assistant.core.discord_utils import chunk_text
from assistant.core.logging_setup import REDACTED, RedactingFilter
from assistant.core.services import ServiceContainer, ServiceNotFoundError

ROOT = Path(__file__).resolve().parents[1]


def load_secret_scanner():
    path = ROOT / "scripts" / "check_secrets.py"
    spec = importlib.util.spec_from_file_location("check_secrets", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---- chunk_text ----------------------------------------------------------------------
def test_chunk_text_respects_limit_and_prefers_newlines():
    text = "dòng 1\n" + "a" * 30 + "\n" + "b" * 30
    chunks = chunk_text(text, limit=40)
    assert all(len(c) <= 40 for c in chunks)
    assert "".join(chunks).replace("\n", "") == text.replace("\n", "")


def test_chunk_text_hard_cut_and_empty():
    assert chunk_text("x" * 25, limit=10) == ["x" * 10, "x" * 10, "x" * 5]
    assert chunk_text("   ") == []


# ---- ServiceContainer -----------------------------------------------------------------
def test_service_container():
    services = ServiceContainer()
    services.register("llm", "fake")
    assert services.get("llm", str) == "fake"
    assert "llm" in services
    with pytest.raises(ValueError):
        services.register("llm", "other")
    with pytest.raises(ServiceNotFoundError):
        services.get("calendar")
    with pytest.raises(TypeError):
        services.get("llm", int)
    assert services.get_optional("calendar") is None


# ---- Che bí mật trong log ------------------------------------------------------------------
def test_redacting_filter_masks_secret_in_message_and_args():
    secret = "abcdefgh12345678"
    record = logging.LogRecord("t", logging.INFO, __file__, 1, "token=%s", (secret,), None)
    RedactingFilter([secret]).filter(record)
    assert secret not in record.getMessage()
    assert REDACTED in record.getMessage()


# ---- Bộ quét bí mật -----------------------------------------------------------------------
def test_secret_scanner_flags_forbidden_files():
    scanner = load_secret_scanner()
    for bad in [
        ".env",
        "sub/.env.local",
        "credentials.json",
        "client_secret_123.json",
        "token.json",
        "key.pem",
        "config/settings.yaml",
    ]:
        assert scanner.check_name(bad), bad
    for ok in [
        ".env.example",
        "config/settings.example.yaml",
        "src/a.py",
        "README.md",
        ".pre-commit-config.yaml",
    ]:
        assert scanner.check_name(ok) is None, ok


def test_secret_scanner_flags_secret_like_content():
    scanner = load_secret_scanner()
    google_key = "AIza" + "S" * 35
    private_key = "-----BEGIN " + "PRIVATE KEY-----"
    assignment = "api_key = '" + "x" * 24 + "'"
    assert scanner.check_content("a.py", f"KEY = '{google_key}'")
    assert scanner.check_content("a.py", private_key)
    assert scanner.check_content("a.py", assignment)
    assert scanner.check_content("a.py", f"{assignment}  # secret-scan: allow") == []
    assert scanner.check_content("a.py", "DISCORD_TOKEN=\nGEMINI_API_KEY=") == []

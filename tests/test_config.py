from pathlib import Path

import pytest
from pydantic import ValidationError

from assistant.core.config import AppConfig, ConfigError, ModuleSettings, load_config
from conftest import make_secrets

EXAMPLE = Path(__file__).resolve().parents[1] / "config" / "settings.example.yaml"


def test_example_config_loads_with_only_system_enabled():
    config = load_config(EXAMPLE)
    assert config.timezone == "Asia/Ho_Chi_Minh"
    assert config.llm.provider == "gemini"
    assert config.enabled_module_keys(core=("system",)) == ["system"]
    assert config.module_settings("cinema").channel == "cinema-booking"


def test_unknown_module_defaults_to_disabled():
    settings = AppConfig().module_settings("does-not-exist")
    assert settings.enabled is False
    assert settings.channel is None


def test_core_module_can_be_disabled_explicitly():
    config = AppConfig(modules={"system": ModuleSettings(enabled=False)})
    assert config.enabled_module_keys(core=("system",)) == []


def test_enabled_modules_follow_core_without_duplicates():
    config = AppConfig(
        modules={
            "system": ModuleSettings(enabled=True),
            "cinema": ModuleSettings(enabled=True),
            "room": ModuleSettings(enabled=False),
        }
    )
    assert config.enabled_module_keys(core=("system",)) == ["system", "cinema"]


def test_invalid_timezone_is_rejected():
    with pytest.raises(ValidationError):
        AppConfig(timezone="Mars/Olympus")


def test_missing_explicit_config_file_raises(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "nope.yaml")


def test_non_mapping_yaml_raises(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("- just\n- a list\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(bad)


def test_secrets_blank_optional_values_become_none():
    secrets = make_secrets(gemini_api_key="  ", owner_user_id="", discord_guild_id="")
    assert secrets.gemini_api_key is None
    assert secrets.owner_user_id is None
    assert secrets.discord_guild_id is None
    assert secrets.secret_values() == ["test-token-not-real"]


def test_secrets_are_masked_in_repr():
    secrets = make_secrets(gemini_api_key="super-secret-value-123")
    assert "super-secret-value-123" not in repr(secrets)

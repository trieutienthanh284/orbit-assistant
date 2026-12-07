"""Cấu hình ứng dụng.

Tách làm hai loại, không bao giờ trộn lẫn:

* ``Secrets``   — bí mật (token, API key), chỉ đọc từ biến môi trường / file ``.env``.
* ``AppConfig`` — cấu hình thường (múi giờ, model, module nào bật, kênh nào),
  đọc từ ``config/settings.yaml`` (hoặc file ``.example`` nếu chưa có).
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from pydantic import BaseModel, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

CONFIG_DIR = Path("config")
DEFAULT_CONFIG_CANDIDATES: tuple[Path, ...] = (
    CONFIG_DIR / "settings.yaml",
    CONFIG_DIR / "settings.example.yaml",
)


class ConfigError(RuntimeError):
    """Cấu hình không hợp lệ hoặc không đọc được."""


class Secrets(BaseSettings):
    """Bí mật — chỉ lấy từ môi trường hoặc ``.env``. Không log, không commit."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    discord_token: SecretStr
    gemini_api_key: SecretStr | None = None
    discord_guild_id: int | None = None
    owner_user_id: int | None = None

    @field_validator("gemini_api_key", mode="before")
    @classmethod
    def _blank_to_none(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("discord_guild_id", "owner_user_id", mode="before")
    @classmethod
    def _blank_id_to_none(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    def secret_values(self) -> list[str]:
        """Danh sách giá trị bí mật thật — dùng để che (redact) trong log."""
        values = [self.discord_token.get_secret_value()]
        if self.gemini_api_key is not None:
            values.append(self.gemini_api_key.get_secret_value())
        return [v for v in values if v]


class LLMSettings(BaseModel):
    provider: Literal["gemini"] = "gemini"
    model: str = "gemini-3.8-flash"
    temperature: float = Field(default=0.3, ge=0.0, le=2.0)


class ModuleSettings(BaseModel):
    """Cấu hình riêng của một module. ``options`` là chỗ module tự định nghĩa tham số."""

    enabled: bool = False
    channel: str | None = None
    options: dict[str, Any] = Field(default_factory=dict)


class AppConfig(BaseModel):
    timezone: str = "Asia/Ho_Chi_Minh"
    language: str = "vi"
    default_city: str = "Hà Nội"
    log_level: str = "INFO"
    llm: LLMSettings = Field(default_factory=LLMSettings)
    modules: dict[str, ModuleSettings] = Field(default_factory=dict)

    @field_validator("timezone")
    @classmethod
    def _valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"Múi giờ không hợp lệ: {value!r}") from exc
        return value

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    def module_settings(self, key: str) -> ModuleSettings:
        """Cấu hình của module ``key``; module chưa khai báo thì nhận mặc định (tắt)."""
        return self.modules.get(key, ModuleSettings())

    def enabled_module_keys(self, core: Iterable[str] = ()) -> list[str]:
        """Danh sách module cần nạp: module lõi (trừ khi bị tắt rõ ràng) + module bật."""
        keys: list[str] = []
        for key in core:
            explicit = self.modules.get(key)
            if explicit is None or explicit.enabled:
                keys.append(key)
        for key, settings in self.modules.items():
            if settings.enabled and key not in keys:
                keys.append(key)
        return keys


def load_config(path: Path | None = None) -> AppConfig:
    """Đọc ``AppConfig`` từ YAML.

    Không truyền ``path`` thì lần lượt thử ``config/settings.yaml`` rồi file ``.example``;
    không có file nào thì dùng giá trị mặc định.
    """
    if path is None:
        path = next((p for p in DEFAULT_CONFIG_CANDIDATES if p.is_file()), None)
        if path is None:
            return AppConfig()
    if not path.is_file():
        raise ConfigError(f"Không tìm thấy file cấu hình: {path}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"File cấu hình {path} không phải YAML hợp lệ: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"File cấu hình {path} phải là một mapping ở cấp ngoài cùng")
    return AppConfig.model_validate(raw)

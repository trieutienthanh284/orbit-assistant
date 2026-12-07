"""Hợp đồng (contract) mà MỌI module tính năng phải tuân theo.

Một module:
* nằm trong ``src/assistant/modules/<key>/`` và có ``module.py``;
* định nghĩa một lớp con của ``BaseModule`` với ``key`` trùng tên thư mục;
* ``module.py`` có ``async def setup(bot)`` gọi ``await bot.add_module(LopModule)``;
* chỉ dùng ``bot.services`` (dịch vụ dùng chung) và ``bot.events`` (event bus) —
  KHÔNG import module khác.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, ClassVar

import discord
from discord.ext import commands

from assistant.core.config import ModuleSettings

if TYPE_CHECKING:
    from assistant.core.bot import AssistantBot


class BaseModule(commands.Cog):
    key: ClassVar[str] = ""
    summary: ClassVar[str] = ""
    version: ClassVar[str] = "0.1.0"

    def __init__(self, bot: AssistantBot, settings: ModuleSettings) -> None:
        if not self.key:
            raise TypeError(f"{type(self).__name__} phải khai báo `key` không rỗng")
        self.bot = bot
        self.settings = settings
        self.log = logging.getLogger(f"assistant.modules.{self.key}")

    # ---- Kênh -------------------------------------------------------------------------
    @property
    def channel_name(self) -> str | None:
        return self.settings.channel

    @property
    def options(self) -> dict[str, Any]:
        return self.settings.options

    def owns_channel(self, channel: object) -> bool:
        """True nếu kênh thuộc phạm vi module (module không gán kênh thì nhận mọi kênh)."""
        if self.channel_name is None:
            return True
        return getattr(channel, "name", None) == self.channel_name

    def should_handle(self, message: discord.Message) -> bool:
        """Bộ lọc chuẩn cho listener ``on_message`` của module."""
        if message.author.bot:
            return False
        if not self.bot.is_allowed_user(message.author):
            return False
        return self.owns_channel(message.channel)

    # ---- Vòng đời & quyền ---------------------------------------------------------------
    async def interaction_check(self, interaction: discord.Interaction) -> bool:  # type: ignore[override]
        """Mọi slash command của module chỉ phục vụ chủ sở hữu (nếu đã cấu hình)."""
        return self.bot.is_allowed_user(interaction.user)

    async def cog_unload(self) -> None:
        self.bot.loaded_modules.pop(self.key, None)
        self.log.info("Đã gỡ module %s", self.key)

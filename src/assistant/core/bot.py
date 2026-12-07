"""Bot chính: nạp module theo cấu hình, cô lập lỗi từng module, đồng bộ slash command."""

from __future__ import annotations

import logging

import discord
from discord import app_commands
from discord.ext import commands

from assistant.core.config import AppConfig, Secrets
from assistant.core.events import EventBus
from assistant.core.module_base import BaseModule
from assistant.core.registry import discover_modules, extension_path
from assistant.core.services import ServiceContainer

log = logging.getLogger(__name__)

MODULES_PACKAGE = "assistant.modules"
CORE_MODULES: tuple[str, ...] = ("system",)


class AssistantBot(commands.Bot):
    def __init__(
        self,
        config: AppConfig,
        secrets: Secrets,
        services: ServiceContainer | None = None,
        *,
        modules_package: str = MODULES_PACKAGE,
        core_modules: tuple[str, ...] = CORE_MODULES,
    ) -> None:
        intents = discord.Intents.default()
        intents.message_content = True  # cần bật "Message Content Intent" trong Developer Portal
        super().__init__(
            command_prefix=commands.when_mentioned,
            intents=intents,
            help_command=None,
        )
        self.config = config
        self.secrets = secrets
        self.services = services or ServiceContainer()
        self.events = EventBus()
        self.tz = config.tz
        self.modules_package = modules_package
        self.core_modules = core_modules
        self.loaded_modules: dict[str, BaseModule] = {}
        self.failed_modules: dict[str, str] = {}
        self.tree.on_error = self._on_app_command_error

    # ---- Quyền --------------------------------------------------------------------------
    def is_allowed_user(self, user: discord.abc.User | discord.Object) -> bool:
        owner_id = self.secrets.owner_user_id
        return owner_id is None or user.id == owner_id

    # ---- Nạp module ---------------------------------------------------------------------
    async def add_module(self, module_cls: type[BaseModule]) -> BaseModule:
        """Được gọi từ ``setup(bot)`` trong ``module.py`` của từng module."""
        key = module_cls.key
        if key in self.loaded_modules:
            raise ValueError(f"Module {key!r} đã được nạp")
        instance = module_cls(self, self.config.module_settings(key))
        await self.add_cog(instance)
        self.loaded_modules[key] = instance
        return instance

    async def load_enabled_modules(self) -> None:
        """Nạp các module được bật. Module lỗi bị ghi nhận và bỏ qua, không kéo sập bot."""
        available = set(discover_modules(self.modules_package))
        for key in self.config.enabled_module_keys(core=self.core_modules):
            if key not in available:
                reason = "không tìm thấy package module (chưa xây hoặc sai tên)"
                self.failed_modules[key] = reason
                log.warning("Bỏ qua module %s: %s", key, reason)
                continue
            try:
                await self.load_extension(extension_path(self.modules_package, key))
            except Exception as exc:
                self.loaded_modules.pop(key, None)
                cause = exc.__cause__ or exc
                self.failed_modules[key] = f"{type(cause).__name__}: {cause}"
                log.exception("Không nạp được module %s", key)
            else:
                self.failed_modules.pop(key, None)
                log.info("Đã nạp module %s", key)

    def describe_modules(self) -> str:
        lines = ["**Module đang chạy**"]
        if not self.loaded_modules:
            lines.append("• (chưa có)")
        for key, module in sorted(self.loaded_modules.items()):
            channel = f"#{module.channel_name}" if module.channel_name else "mọi kênh"
            lines.append(f"• `{key}` v{module.version} — {channel} — {module.summary}")
        if self.failed_modules:
            lines.append("\n**Module lỗi / bỏ qua**")
            for key, reason in sorted(self.failed_modules.items()):
                lines.append(f"• `{key}` — {reason}")
        return "\n".join(lines)

    # ---- Vòng đời Discord -----------------------------------------------------------------
    async def setup_hook(self) -> None:
        await self.load_enabled_modules()
        await self._sync_app_commands()

    async def _sync_app_commands(self) -> None:
        guild_id = self.secrets.discord_guild_id
        if guild_id:
            guild = discord.Object(id=guild_id)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            log.info("Đã đồng bộ %d slash command vào server %s", len(synced), guild_id)
        else:
            synced = await self.tree.sync()
            log.info("Đã đồng bộ %d slash command toàn cục (có thể mất vài phút)", len(synced))

    async def on_ready(self) -> None:
        log.info("Bot online: %s — %d server", self.user, len(self.guilds))
        if self.secrets.owner_user_id is None:
            log.warning("Chưa đặt OWNER_USER_ID — bất kỳ ai trong server đều dùng được bot.")

    async def _on_app_command_error(
        self, interaction: discord.Interaction, error: app_commands.AppCommandError
    ) -> None:
        if isinstance(error, app_commands.CheckFailure):
            message = "⛔ Bot này chỉ phục vụ chủ sở hữu."
        else:
            log.error("Lỗi slash command", exc_info=error)
            message = "⚠️ Có lỗi khi xử lý lệnh. Chi tiết đã được ghi vào log."
        if interaction.response.is_done():
            await interaction.followup.send(message, ephemeral=True)
        else:
            await interaction.response.send_message(message, ephemeral=True)

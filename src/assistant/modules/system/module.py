"""Module hệ thống: kiểm tra sức khỏe bot, liệt kê module, hỏi nhanh Gemini.

Đây cũng là MẪU THAM KHẢO cho mọi module sau này.
"""

from __future__ import annotations

from datetime import datetime

import discord
from discord import app_commands

from assistant.core.bot import AssistantBot
from assistant.core.discord_utils import chunk_text
from assistant.core.module_base import BaseModule
from assistant.core.provenance import Provenance, SourceRef, format_provenance
from assistant.core.services import ServiceNames
from assistant.services.llm import LLMError

ASK_SYSTEM_PROMPT = (
    "Bạn là trợ lý cá nhân, trả lời bằng tiếng Việt, ngắn gọn, chính xác. "
    "Bạn KHÔNG truy cập internet trong chế độ này: nếu câu hỏi cần dữ liệu thời gian thực "
    "(giá, lịch chiếu, thời tiết, tin tức...), hãy nói rõ là bạn không có dữ liệu mới "
    "thay vì đoán."
)


def model_knowledge_source(model: str) -> SourceRef:
    return SourceRef(
        key="llm-knowledge",
        name=f"Kiến thức sẵn có của mô hình {model} (không truy cập web)",
    )


class SystemModule(BaseModule):
    key = "system"
    summary = "Kiểm tra trạng thái bot, liệt kê module, hỏi nhanh Gemini"
    version = "0.1.0"

    @app_commands.command(name="ping", description="Kiểm tra bot còn hoạt động và độ trễ")
    async def ping(self, interaction: discord.Interaction) -> None:
        latency_ms = round(self.bot.latency * 1000)
        await interaction.response.send_message(f"🏓 Pong! Độ trễ: {latency_ms} ms", ephemeral=True)

    @app_commands.command(name="modules", description="Liệt kê các module đang chạy")
    async def modules(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_message(self.bot.describe_modules(), ephemeral=True)

    @app_commands.command(name="ask", description="Hỏi nhanh Gemini (chỉ dùng kiến thức sẵn có)")
    @app_commands.describe(question="Câu hỏi của bạn")
    async def ask(self, interaction: discord.Interaction, question: str) -> None:
        llm = self.bot.services.get_optional(ServiceNames.LLM)
        if llm is None:
            await interaction.response.send_message(
                "⚠️ Chưa cấu hình GEMINI_API_KEY nên chưa hỏi được Gemini.", ephemeral=True
            )
            return
        await interaction.response.defer(thinking=True)
        try:
            result = await llm.generate(question, system=ASK_SYSTEM_PROMPT)
        except LLMError as exc:
            self.log.warning("ask thất bại: %s", exc)
            await interaction.followup.send("⚠️ Gemini đang lỗi, thử lại sau nhé.")
            return
        footer = format_provenance(
            [Provenance(model_knowledge_source(result.model), datetime.now(self.bot.tz))],
            self.bot.tz,
        )
        for chunk in chunk_text(f"{result.text}\n\n{footer}"):
            await interaction.followup.send(chunk)


async def setup(bot: AssistantBot) -> None:
    await bot.add_module(SystemModule)

"""Bot mẫu: trả lời giữ chỗ. Thay bằng logic của module mới."""

from __future__ import annotations

from orbit.core.blocks import Block, text_block
from orbit.core.modules import BotModule, IncomingMessage, TurnContext


class Bot(BotModule):
    async def on_message(self, msg: IncomingMessage, turn: TurnContext) -> list[Block]:
        persona = self.manifest.bot
        return [text_block(self.manifest.id, f"**{persona.name}** đã nhận: “{msg.text}”.")]

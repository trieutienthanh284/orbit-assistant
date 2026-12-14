"""Jupiter — Tìm phòng nghỉ (giai đoạn 0.1: trả lời giữ chỗ)."""

from __future__ import annotations

from orbit.core.blocks import Block, text_block
from orbit.core.modules import BotModule, IncomingMessage, TurnContext


class Bot(BotModule):
    async def on_message(self, msg: IncomingMessage, turn: TurnContext) -> list[Block]:
        persona = self.manifest.bot
        return [
            text_block(
                self.manifest.id,
                f"**{persona.name}** đã nhận: “{msg.text}”.\n\n"
                f"Tính năng *{persona.role.lower()}* đang được xây dựng — mình sẽ sớm làm được việc này.",
            )
        ]

"""Mercury — Điều phối (spec F1).

`router.classify`: luật từ khóa (từ `intents_hint` trong manifest các bot) trước; không chắc thì gọi Gemini
model nhanh (structured output). Độ tin cậy ≥ 0,7 → core chuyển tin; thấp hơn → chip chọn bot.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from orbit.core.blocks import Block, text_block
from orbit.core.llm import LLMError, LLMUnavailable
from orbit.core.modules import BotModule, IncomingMessage, ModuleContext, TurnContext
from orbit.core.text import contains_phrase, fold


class ClassifyIn(BaseModel):
    text: str
    room_id: str | None = None


class Classification(BaseModel):
    module_id: str | None = None
    confidence: float = 0.0
    method: str = "none"  # keyword | llm | none
    scores: dict[str, float] = Field(default_factory=dict)


class LLMChoice(BaseModel):
    module_id: str | None = Field(
        None, description="module_id của bot phù hợp nhất, null nếu không bot nào hợp"
    )
    confidence: float = Field(description="0..1 — mức chắc chắn")


def keyword_scores(text: str, bots: list[dict]) -> dict[str, float]:
    """Điểm = tổng số từ của các cụm khớp (cụm dài khớp được nhiều điểm hơn)."""
    t = fold(text)
    scores: dict[str, float] = {}
    for bot in bots:
        score = 0.0
        for hint in bot.get("intents_hint", []):
            for phrase in hint.split(","):
                p = fold(phrase)
                if p and contains_phrase(t, p):
                    score += len(p.split())
        if score:
            scores[bot["module_id"]] = score
    return scores


class Bot(BotModule):
    async def setup(self, ctx: ModuleContext) -> None:
        await super().setup(ctx)
        ctx.bus.register(
            "router.classify", "router", self.classify, input_model=ClassifyIn, output_model=Classification
        )

    def _candidates(self) -> list[dict]:
        assert self.ctx.directory is not None
        return [b for b in self.ctx.directory() if b["has_room"] and b["module_id"] != self.manifest.id]

    async def classify(self, p: ClassifyIn) -> Classification:
        bots = self._candidates()
        scores = keyword_scores(p.text, bots)
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        if ranked and (len(ranked) == 1 or ranked[0][1] > ranked[1][1]):
            gap = ranked[0][1] - (ranked[1][1] if len(ranked) > 1 else 0)
            return Classification(
                module_id=ranked[0][0], confidence=0.9 if gap >= 1 else 0.75, method="keyword", scores=scores
            )
        llm = self.ctx.llm
        if llm is None or not llm.available:
            return Classification(scores=scores)
        ids = [b["module_id"] for b in bots]
        catalog = "\n".join(
            f"- {b['module_id']}: {b['name']} ({b['role']}); chủ đề: {'; '.join(b['intents_hint'])}"
            for b in bots
        )
        system = (
            "Bạn là Mercury, bộ điều phối tin nhắn của trợ lý Orbit. Chọn đúng MỘT bot phù hợp nhất cho tin nhắn "
            "của người dùng, hoặc null nếu tin không thuộc bot nào (chào hỏi, mơ hồ). Chỉ trả JSON.\n"
            f"Các bot:\n{catalog}"
        )
        try:
            res = await llm.generate(
                module_id=self.manifest.id,
                purpose="route",
                system=system,
                contents=[{"role": "user", "text": p.text[:500]}],
                schema=LLMChoice,
                tier="fast",
            )
        except (LLMUnavailable, LLMError) as exc:
            self.ctx.log.warning("phân loại bằng LLM lỗi: %s", exc)
            return Classification(scores=scores)
        choice: LLMChoice = res.data
        if choice.module_id not in ids:
            return Classification(confidence=0.0, method="llm", scores=scores)
        return Classification(
            module_id=choice.module_id,
            confidence=max(0.0, min(1.0, choice.confidence)),
            method="llm",
            scores=scores,
        )

    async def on_message(self, msg: IncomingMessage, turn: TurnContext) -> list[Block]:
        names = ", ".join(f"@{b['handle']} ({b['role'].lower()})" for b in self._candidates())
        return [
            text_block(
                self.manifest.id,
                f"Mình là **Mercury**, mình chuyển tin cho đúng bot. Bạn có thể gọi: {names}.",
            )
        ]

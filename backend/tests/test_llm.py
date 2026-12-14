"""LLM wrapper: structured output, retry, llm_usage, chọn model qua models.list (Gemini giả)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from pydantic import BaseModel, Field

from orbit.core.llm import LLM, LLMError, LLMUnavailable, choose_models, to_gemini_schema
from orbit.core.storage import Database


class Pick(BaseModel):
    module_id: str | None = Field(None, description="bot")
    confidence: float
    tags: list[str] = []


def gemini_reply(obj: object, tin: int = 120, tout: int = 8) -> dict:
    return {
        "candidates": [{"content": {"parts": [{"text": json.dumps(obj)}]}}],
        "usageMetadata": {"promptTokenCount": tin, "candidatesTokenCount": tout},
    }


@pytest.fixture
async def db(tmp_path: Path):
    d = Database(tmp_path / "t.db")
    await d.migrate("core", Path(__file__).resolve().parents[1] / "orbit" / "migrations")
    yield d
    await d.close()


def test_schema_conversion_is_gemini_compatible() -> None:
    s = to_gemini_schema(Pick.model_json_schema())
    text = json.dumps(s)
    assert "$ref" not in text and "title" not in text and "default" not in text
    assert s["properties"]["module_id"] == {"type": "string", "nullable": True, "description": "bot"}
    assert s["properties"]["tags"] == {"type": "array", "items": {"type": "string"}}


async def test_generate_structured_retry_and_usage(db: Database) -> None:
    calls: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        if len(calls) == 1:
            return httpx.Response(503, text="overloaded")
        return httpx.Response(200, json=gemini_reply({"module_id": "cinema", "confidence": 0.92}))

    llm = LLM(db, "fake-key", {"fast": "gemini-fake-lite"}, transport=httpx.MockTransport(handler))
    import orbit.core.llm as mod

    async def no_sleep(_s: float) -> None:
        return None

    orig, mod.asyncio.sleep = mod.asyncio.sleep, no_sleep  # type: ignore[assignment]
    try:
        res = await llm.generate(
            module_id="router",
            purpose="route",
            system="sys",
            contents=[{"role": "user", "text": "tối nay xem phim"}],
            schema=Pick,
        )
    finally:
        mod.asyncio.sleep = orig  # type: ignore[assignment]
    assert isinstance(res.data, Pick) and res.data.module_id == "cinema"
    assert len(calls) == 2  # 503 → thử lại
    body = json.loads(calls[-1].content)
    assert calls[-1].url.path.endswith("/models/gemini-fake-lite:generateContent")
    assert calls[-1].headers["x-goog-api-key"] == "fake-key"
    assert "key=" not in str(calls[-1].url)  # key không nằm trong URL
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    rows = await db.fetch_all("SELECT * FROM llm_usage")
    assert len(rows) == 1 and rows[0]["input_tokens"] == 120 and rows[0]["output_tokens"] == 8
    assert rows[0]["module_id"] == "router" and rows[0]["purpose"] == "route"
    await llm.close()


async def test_bad_json_and_non_retry_errors(db: Database) -> None:
    llm = LLM(
        db,
        "k",
        {"fast": "m"},
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, json=gemini_reply({"confidence": "không phải số"}))
        ),
    )
    with pytest.raises(LLMError):
        await llm.generate(
            module_id="x", purpose="p", system="s", contents=[{"role": "user", "text": "a"}], schema=Pick
        )
    llm2 = LLM(
        db, "k", {"fast": "m"}, transport=httpx.MockTransport(lambda r: httpx.Response(400, text="bad"))
    )
    with pytest.raises(LLMError):
        await llm2.generate(module_id="x", purpose="p", system="s", contents=[{"role": "user", "text": "a"}])
    with pytest.raises(LLMUnavailable):
        await LLM(db, None, {"fast": "m"}).generate(module_id="x", purpose="p", system="s", contents=[])


def test_choose_models_prefers_stable_latest() -> None:
    gen = ["generateContent", "countTokens"]
    listed = [
        {"name": "models/gemini-2.0-flash-lite", "supportedGenerationMethods": gen},
        {"name": "models/gemini-2.5-flash-lite", "supportedGenerationMethods": gen},
        {"name": "models/gemini-2.5-flash", "supportedGenerationMethods": gen},
        {"name": "models/gemini-2.5-flash-preview-09-2025", "supportedGenerationMethods": gen},
        {"name": "models/gemini-3.0-flash-preview", "supportedGenerationMethods": gen},
        {"name": "models/gemini-2.5-flash-preview-tts", "supportedGenerationMethods": gen},
        {"name": "models/gemini-2.5-pro", "supportedGenerationMethods": gen},
        {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]},
    ]
    assert choose_models(listed) == {"fast": "gemini-2.5-flash-lite", "smart": "gemini-2.5-flash"}

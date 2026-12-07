from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from assistant.services.llm import LLMClient, LLMError
from assistant.services.llm.gemini import GeminiClient


class FakeModels:
    def __init__(self, response=None, error: Exception | None = None):
        self.response = response
        self.error = error
        self.calls: list[dict] = []

    async def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        if self.error:
            raise self.error
        return self.response


def fake_client(models: FakeModels):
    return SimpleNamespace(aio=SimpleNamespace(models=models))


class Showtime(BaseModel):
    movie: str
    time: str


async def test_generate_returns_text_and_passes_settings():
    models = FakeModels(SimpleNamespace(text="  Xin chào  "))
    client = GeminiClient("", "gemini-test", 0.5, client=fake_client(models))
    assert isinstance(client, LLMClient)

    result = await client.generate("hi", system="sys")
    assert result.text == "Xin chào"
    assert result.model == "gemini-test"
    call = models.calls[0]
    assert call["model"] == "gemini-test"
    assert call["config"].system_instruction == "sys"
    assert call["config"].temperature == 0.5


async def test_empty_response_raises():
    client = GeminiClient("", "m", client=fake_client(FakeModels(SimpleNamespace(text=""))))
    with pytest.raises(LLMError):
        await client.generate("hi")


async def test_sdk_error_is_wrapped():
    models = FakeModels(error=ConnectionError("mất mạng"))
    client = GeminiClient("", "m", client=fake_client(models))
    with pytest.raises(LLMError, match="ConnectionError"):
        await client.generate("hi")


async def test_generate_json_uses_parsed_or_falls_back_to_text():
    parsed = Showtime(movie="A", time="20:00")
    client = GeminiClient("", "m", client=fake_client(FakeModels(SimpleNamespace(parsed=parsed))))
    assert await client.generate_json("q", Showtime) == parsed

    raw = SimpleNamespace(parsed=None, text='{"movie": "B", "time": "21:15"}')
    client = GeminiClient("", "m", client=fake_client(FakeModels(raw)))
    result = await client.generate_json("q", Showtime)
    assert result == Showtime(movie="B", time="21:15")


async def test_generate_json_invalid_raises():
    raw = SimpleNamespace(parsed=None, text='{"movie": "B"}')
    client = GeminiClient("", "m", client=fake_client(FakeModels(raw)))
    with pytest.raises(LLMError, match="Showtime"):
        await client.generate_json("q", Showtime)


def test_missing_key_without_injected_client_raises():
    with pytest.raises(LLMError):
        GeminiClient("", "m")

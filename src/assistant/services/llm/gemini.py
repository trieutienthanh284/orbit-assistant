"""Adapter Gemini dùng SDK chính thức ``google-genai``."""

from __future__ import annotations

from typing import Any

from google import genai
from google.genai import types
from pydantic import ValidationError

from assistant.services.llm.base import LLMError, LLMResult, SchemaT


class GeminiClient:
    provider = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str,
        temperature: float = 0.3,
        *,
        client: Any | None = None,
    ) -> None:
        if client is None and not api_key:
            raise LLMError("Thiếu GEMINI_API_KEY")
        self.model = model
        self.temperature = temperature
        self._client = client if client is not None else genai.Client(api_key=api_key)

    async def _call(self, prompt: str, config: types.GenerateContentConfig) -> Any:
        try:
            return await self._client.aio.models.generate_content(
                model=self.model, contents=prompt, config=config
            )
        except Exception as exc:  # SDK có nhiều loại lỗi; gói lại thành một loại duy nhất
            raise LLMError(f"Gọi Gemini thất bại: {type(exc).__name__}: {exc}") from exc

    def _temperature(self, temperature: float | None) -> float:
        return self.temperature if temperature is None else temperature

    async def generate(
        self, prompt: str, *, system: str | None = None, temperature: float | None = None
    ) -> LLMResult:
        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=self._temperature(temperature),
        )
        response = await self._call(prompt, config)
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise LLMError("Gemini trả về phản hồi rỗng (có thể bị bộ lọc an toàn chặn)")
        return LLMResult(text=text, model=self.model)

    async def generate_json(
        self,
        prompt: str,
        schema: type[SchemaT],
        *,
        system: str | None = None,
        temperature: float | None = None,
    ) -> SchemaT:
        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=self._temperature(temperature),
            response_mime_type="application/json",
            response_schema=schema,
        )
        response = await self._call(prompt, config)
        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, schema):
            return parsed
        raw = getattr(response, "text", None) or ""
        try:
            return schema.model_validate_json(raw)
        except ValidationError as exc:
            raise LLMError(f"Gemini trả JSON không khớp schema {schema.__name__}: {exc}") from exc

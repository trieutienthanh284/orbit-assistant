"""Interface LLM trung lập nhà cung cấp. Module chỉ phụ thuộc vào interface này,
nên đổi model/nhà cung cấp không ảnh hưởng tới module."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, TypeVar, runtime_checkable

from pydantic import BaseModel

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class LLMError(RuntimeError):
    """Lỗi khi gọi LLM (mạng, quota, phản hồi rỗng, JSON sai schema...)."""


@dataclass(frozen=True, slots=True)
class LLMResult:
    text: str
    model: str


@runtime_checkable
class LLMClient(Protocol):
    provider: str
    model: str

    async def generate(
        self, prompt: str, *, system: str | None = None, temperature: float | None = None
    ) -> LLMResult: ...

    async def generate_json(
        self,
        prompt: str,
        schema: type[SchemaT],
        *,
        system: str | None = None,
        temperature: float | None = None,
    ) -> SchemaT:
        """Sinh output có cấu trúc, đã kiểm tra theo ``schema`` (pydantic)."""
        ...

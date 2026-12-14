"""Event Bus & Capability (spec mục 4.4).

- `request("<module>.<verb>", payload)`: gọi tới module sở hữu capability, có timeout.
- `publish("<module>.<event>", payload)`: phát sự kiện cho mọi subscriber (lỗi subscriber không lan ra).
Capability không tồn tại / module tắt → `CapabilityError(code="unavailable")`, không crash.
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

log = logging.getLogger(__name__)

Handler = Callable[[dict[str, Any]], Awaitable[Any]]
Subscriber = Callable[[str, dict[str, Any]], Awaitable[None]]


class CapabilityError(Exception):
    """Lỗi có cấu trúc: code ∈ unavailable | timeout | invalid | error."""

    def __init__(self, capability: str, code: str, message: str = ""):
        super().__init__(f"{capability}: {code} {message}".strip())
        self.capability = capability
        self.code = code
        self.message = message

    def to_dict(self) -> dict[str, str]:
        return {"capability": self.capability, "code": self.code, "message": self.message}


@dataclass
class Capability:
    name: str
    owner: str
    handler: Handler
    input_schema: dict[str, Any] | None = None
    output_schema: dict[str, Any] | None = None


class Bus:
    def __init__(self, default_timeout: float = 10.0):
        self.default_timeout = default_timeout
        self._caps: dict[str, Capability] = {}
        self._subs: dict[str, list[Subscriber]] = defaultdict(list)

    # ---- capability ----
    def register(
        self,
        name: str,
        owner: str,
        handler: Handler,
        *,
        input_model: type[BaseModel] | None = None,
        output_model: type[BaseModel] | None = None,
    ) -> None:
        if not name.startswith(f"{owner}.") and owner not in ("core", "system"):
            raise ValueError(f"capability '{name}' phải bắt đầu bằng '{owner}.'")
        if name in self._caps:
            raise ValueError(f"capability '{name}' đã được {self._caps[name].owner} đăng ký")

        async def wrapped(payload: dict[str, Any]) -> Any:
            data: Any = payload
            if input_model is not None:
                try:
                    data = input_model.model_validate(payload)
                except Exception as exc:  # pydantic.ValidationError
                    raise CapabilityError(name, "invalid", str(exc)) from exc
            result = await handler(data)
            if isinstance(result, BaseModel):
                return result.model_dump(mode="json")
            return result

        self._caps[name] = Capability(
            name,
            owner,
            wrapped,
            input_model.model_json_schema() if input_model else None,
            output_model.model_json_schema() if output_model else None,
        )

    def unregister_owner(self, owner: str) -> None:
        for name in [n for n, c in self._caps.items() if c.owner == owner]:
            del self._caps[name]

    def has(self, name: str) -> bool:
        return name in self._caps

    def describe(self) -> list[dict[str, Any]]:
        """Danh sách capability + JSON Schema (module khác dùng mà không cần import code)."""
        return [
            {"name": c.name, "owner": c.owner, "input": c.input_schema, "output": c.output_schema}
            for c in sorted(self._caps.values(), key=lambda c: c.name)
        ]

    async def request(
        self,
        name: str,
        payload: dict[str, Any] | None = None,
        timeout: float | None = None,  # noqa: ASYNC109 — spec 4.4
    ) -> Any:
        cap = self._caps.get(name)
        if cap is None:
            raise CapabilityError(name, "unavailable", "tính năng đang tắt hoặc chưa có")
        try:
            return await asyncio.wait_for(cap.handler(payload or {}), timeout or self.default_timeout)
        except CapabilityError:
            raise
        except TimeoutError as exc:
            raise CapabilityError(name, "timeout", f"quá {timeout or self.default_timeout}s") from exc
        except Exception as exc:
            log.exception("capability %s lỗi", name)
            raise CapabilityError(name, "error", str(exc)) from exc

    # ---- sự kiện ----
    def subscribe(self, event: str, handler: Subscriber) -> None:
        """event có thể là tên đầy đủ hoặc '*' (mọi sự kiện)."""
        self._subs[event].append(handler)

    async def publish(self, event: str, payload: dict[str, Any] | None = None) -> None:
        data = payload or {}
        for handler in [*self._subs.get(event, []), *self._subs.get("*", [])]:
            try:
                await handler(event, data)
            except Exception:
                log.exception("subscriber của %s lỗi", event)

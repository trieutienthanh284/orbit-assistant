"""Event bus nội bộ — cách DUY NHẤT để các module nói chuyện với nhau.

Module A không import module B. Thay vào đó A ``publish`` một sự kiện, B ``subscribe``.
Ví dụ (giai đoạn 2): module ``meter`` phát ``odometer.updated`` →
module ``maintenance`` nhận và đề xuất lịch bảo dưỡng.

Một handler lỗi KHÔNG làm hỏng các handler khác.
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Event:
    name: str
    payload: Mapping[str, Any] = field(default_factory=dict)
    source: str = "unknown"
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


Handler = Callable[[Event], Awaitable[None]]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)

    def subscribe(self, name: str, handler: Handler) -> Callable[[], None]:
        """Đăng ký ``handler`` cho sự kiện ``name``. Trả về hàm hủy đăng ký."""
        self._handlers[name].append(handler)

        def unsubscribe() -> None:
            handlers = self._handlers.get(name, [])
            if handler in handlers:
                handlers.remove(handler)

        return unsubscribe

    def subscribers(self, name: str) -> int:
        return len(self._handlers.get(name, []))

    async def publish(self, event: Event) -> int:
        """Gửi sự kiện tới mọi handler (chạy song song). Trả về số handler chạy thành công."""
        handlers = list(self._handlers.get(event.name, []))
        if not handlers:
            log.debug("Sự kiện %s không có ai đăng ký", event.name)
            return 0
        results = await asyncio.gather(*(h(event) for h in handlers), return_exceptions=True)
        ok = 0
        for handler, result in zip(handlers, results, strict=True):
            if isinstance(result, BaseException):
                log.error(
                    "Handler %r lỗi khi xử lý sự kiện %s",
                    getattr(handler, "__qualname__", handler),
                    event.name,
                    exc_info=result,
                )
            else:
                ok += 1
        return ok

"""Adapter dự phòng MoMo Cinema (docs/sources/momo.md).

Suất chiếu của MoMo chỉ tải sau một bước "bot-guard challenge" → theo quy tắc dự án không vượt cơ chế chặn,
adapter này không lấy suất chiếu mà báo nguồn `blocked` để Terra hiển thị đúng trạng thái.
"""

from __future__ import annotations

from typing import Any

SOURCE_ID = "momo"
NAME = "MoMo Cinema"
BASE = "https://www.momo.vn"
BLOCKED_REASON = "Lịch chiếu MoMo yêu cầu vượt cơ chế chống bot (bot-guard) — không được phép."


async def register(sources: Any) -> None:
    await sources.register(SOURCE_ID, NAME, BASE, "Nguồn dự phòng lịch chiếu (khi Moveek lỗi)")


async def showtimes(sources: Any, **_: Any) -> list[dict[str, Any]]:
    await sources.report_failure(SOURCE_ID, "blocked", BLOCKED_REASON)
    return []

"""Ghi nguồn dữ liệu — hiện thực nguyên tắc "luôn ghi rõ tên nguồn và thời điểm lấy dữ liệu".

Mọi câu trả lời có dữ liệu (kể cả trả lời từ kiến thức sẵn có của Gemini) phải kèm
ít nhất một ``Provenance``. ``format_provenance`` từ chối danh sách rỗng để lỗi
"quên ghi nguồn" lộ ra ngay khi phát triển.

(Cổng *duyệt nguồn trước khi truy cập* sẽ được xây ở task T02–T03, dựa trên ``SourceRef``.)
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo


@dataclass(frozen=True, slots=True)
class SourceRef:
    """Một nguồn dữ liệu. ``key`` là định danh ổn định dùng cho cơ chế duyệt nguồn."""

    key: str
    name: str
    url: str | None = None


@dataclass(frozen=True, slots=True)
class Provenance:
    source: SourceRef
    fetched_at: datetime
    note: str | None = None

    def __post_init__(self) -> None:
        if self.fetched_at.tzinfo is None or self.fetched_at.utcoffset() is None:
            raise ValueError("fetched_at phải có múi giờ (timezone-aware)")


def _format_offset(moment: datetime) -> str:
    offset = moment.utcoffset()
    if offset is None:
        return ""
    total_minutes = int(offset.total_seconds() // 60)
    sign = "+" if total_minutes >= 0 else "-"
    hours, minutes = divmod(abs(total_minutes), 60)
    return f"GMT{sign}{hours}" if minutes == 0 else f"GMT{sign}{hours}:{minutes:02d}"


def format_timestamp(moment: datetime, tz: ZoneInfo) -> str:
    local = moment.astimezone(tz)
    return f"{local:%H:%M, %d/%m/%Y} ({_format_offset(local)})"


def format_provenance(items: Sequence[Provenance], tz: ZoneInfo) -> str:
    """Khối chân trang "Nguồn dữ liệu" theo giờ địa phương, dùng cho mọi câu trả lời."""
    if not items:
        raise ValueError("Câu trả lời phải có ít nhất một nguồn dữ liệu")
    lines = ["📌 **Nguồn dữ liệu**"]
    for item in items:
        label = item.source.name
        if item.source.url:
            label += f" (<{item.source.url}>)"
        line = f"• {label} — lấy lúc {format_timestamp(item.fetched_at, tz)}"
        if item.note:
            line += f" — {item.note}"
        lines.append(line)
    return "\n".join(lines)

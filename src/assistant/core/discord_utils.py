"""Tiện ích nhỏ cho Discord, không phụ thuộc module nào."""

from __future__ import annotations

DISCORD_MESSAGE_LIMIT = 2000


def chunk_text(text: str, limit: int = 1900) -> list[str]:
    """Chia văn bản thành các đoạn ≤ ``limit`` ký tự, ưu tiên cắt ở xuống dòng rồi khoảng trắng."""
    if limit <= 0:
        raise ValueError("limit phải > 0")
    text = text.strip()
    if not text:
        return []
    chunks: list[str] = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit + 1)
        if cut <= 0:
            cut = text.rfind(" ", 0, limit + 1)
        if cut <= 0:
            cut = limit
        chunks.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    if text:
        chunks.append(text)
    return chunks

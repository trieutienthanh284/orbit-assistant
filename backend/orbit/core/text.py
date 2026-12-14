"""Tiện ích chuỗi tiếng Việt."""

from __future__ import annotations

import re
import unicodedata


def fold(text: str) -> str:
    """Bỏ dấu + chữ thường: 'Đặt Lịch' → 'dat lich' (so khớp từ khóa không phụ thuộc dấu)."""
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", text.casefold()).strip()


def contains_phrase(haystack_folded: str, phrase_folded: str) -> bool:
    """Khớp nguyên cụm từ (ranh giới từ) trên chuỗi đã fold."""
    if not phrase_folded:
        return False
    return re.search(rf"(?<!\w){re.escape(phrase_folded)}(?!\w)", haystack_folded) is not None

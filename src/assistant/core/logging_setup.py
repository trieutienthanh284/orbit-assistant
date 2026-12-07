"""Cấu hình logging, kèm bộ lọc che bí mật để token/API key không bao giờ lọt vào log."""

from __future__ import annotations

import logging
from collections.abc import Iterable

REDACTED = "***REDACTED***"
_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


class RedactingFilter(logging.Filter):
    """Thay mọi giá trị bí mật đã biết trong bản ghi log bằng ``***REDACTED***``."""

    def __init__(self, secrets: Iterable[str]) -> None:
        super().__init__()
        # Bỏ chuỗi quá ngắn để tránh che nhầm từ thông thường.
        self._secrets = sorted({s for s in secrets if s and len(s) >= 8}, key=len, reverse=True)

    def _scrub(self, text: str) -> str:
        for secret in self._secrets:
            text = text.replace(secret, REDACTED)
        return text

    def filter(self, record: logging.LogRecord) -> bool:
        if not self._secrets:
            return True
        message = record.getMessage()
        scrubbed = self._scrub(message)
        if scrubbed != message:
            record.msg = scrubbed
            record.args = None
        if record.exc_info and not record.exc_text:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        if record.exc_text:
            record.exc_text = self._scrub(record.exc_text)
        return True


def configure_logging(level: str = "INFO", secrets: Iterable[str] = ()) -> None:
    """Cấu hình root logger một lần cho toàn ứng dụng (kể cả log của discord.py)."""
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(_LOG_FORMAT))
    handler.addFilter(RedactingFilter(secrets))

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())
    # discord.py rất "ồn" ở mức DEBUG/INFO cho gateway.
    logging.getLogger("discord").setLevel(max(root.level, logging.INFO))

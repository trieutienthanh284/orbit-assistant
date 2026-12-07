"""Điểm chạy bot: ``python -m assistant`` (hoặc lệnh ``assistant`` sau khi pip install)."""

from __future__ import annotations

import sys

from pydantic import ValidationError

from assistant.bootstrap import build_services
from assistant.core.bot import AssistantBot
from assistant.core.config import ConfigError, Secrets, load_config
from assistant.core.logging_setup import configure_logging


def main() -> int:
    try:
        secrets = Secrets()
    except ValidationError:
        print(
            "❌ Thiếu DISCORD_TOKEN. Tạo file .env từ .env.example và điền token "
            "(xem docs/SETUP.md).",
            file=sys.stderr,
        )
        return 1
    try:
        config = load_config()
    except (ConfigError, ValidationError) as exc:
        print(f"❌ Cấu hình không hợp lệ: {exc}", file=sys.stderr)
        return 1

    configure_logging(config.log_level, secrets=secrets.secret_values())
    services = build_services(config, secrets)
    bot = AssistantBot(config, secrets, services)
    bot.run(secrets.discord_token.get_secret_value(), log_handler=None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Lắp ráp dịch vụ dùng chung từ cấu hình + bí mật. Thêm dịch vụ mới thì đăng ký ở đây."""

from __future__ import annotations

import logging

from assistant.core.config import AppConfig, Secrets
from assistant.core.services import ServiceContainer, ServiceNames

log = logging.getLogger(__name__)


def build_services(config: AppConfig, secrets: Secrets) -> ServiceContainer:
    services = ServiceContainer()

    if secrets.gemini_api_key is not None:
        from assistant.services.llm.gemini import GeminiClient

        services.register(
            ServiceNames.LLM,
            GeminiClient(
                api_key=secrets.gemini_api_key.get_secret_value(),
                model=config.llm.model,
                temperature=config.llm.temperature,
            ),
        )
        log.info("Đã cấu hình LLM: %s / %s", config.llm.provider, config.llm.model)
    else:
        log.warning("Chưa có GEMINI_API_KEY — các tính năng cần LLM sẽ tạm tắt.")

    return services

from __future__ import annotations

from collections.abc import Callable

import pytest

from assistant.core.bot import AssistantBot
from assistant.core.config import AppConfig, ModuleSettings, Secrets


def make_secrets(**overrides: object) -> Secrets:
    values: dict[str, object] = {"discord_token": "test-token-not-real", **overrides}
    return Secrets(_env_file=None, **values)  # type: ignore[call-arg]


@pytest.fixture
def secrets() -> Secrets:
    return make_secrets()


@pytest.fixture
def make_bot() -> Callable[..., AssistantBot]:
    def factory(
        modules: dict[str, ModuleSettings] | None = None,
        *,
        package: str = "assistant.modules",
        core: tuple[str, ...] = ("system",),
        owner_user_id: int | None = None,
    ) -> AssistantBot:
        config = AppConfig(modules=modules or {})
        return AssistantBot(
            config,
            make_secrets(owner_user_id=owner_user_id),
            modules_package=package,
            core_modules=core,
        )

    return factory

from types import SimpleNamespace

from assistant.core.config import ModuleSettings
from assistant.core.registry import discover_modules

FAKE = "fixtures.fake_modules"


def test_discover_only_packages_with_module_py():
    assert discover_modules(FAKE) == ["broken", "good"]
    assert "system" in discover_modules("assistant.modules")


async def test_broken_or_missing_module_does_not_stop_others(make_bot):
    bot = make_bot(
        {
            "good": ModuleSettings(enabled=True, channel="good-channel"),
            "broken": ModuleSettings(enabled=True),
            "ghost": ModuleSettings(enabled=True),
            "disabled_one": ModuleSettings(enabled=False),
        },
        package=FAKE,
        core=(),
    )
    await bot.load_enabled_modules()

    assert list(bot.loaded_modules) == ["good"]
    assert bot.loaded_modules["good"].channel_name == "good-channel"
    assert "RuntimeError" in bot.failed_modules["broken"]
    assert "ghost" in bot.failed_modules
    assert "disabled_one" not in bot.failed_modules
    # Module lỗi đã bị gỡ sạch khỏi bot
    assert bot.get_cog("BrokenModule") is None

    summary = bot.describe_modules()
    assert "`good`" in summary and "#good-channel" in summary
    assert "`broken`" in summary


async def test_real_system_module_loads_with_slash_commands(make_bot):
    bot = make_bot()
    await bot.load_enabled_modules()
    assert "system" in bot.loaded_modules
    names = {cmd.name for cmd in bot.tree.get_commands()}
    assert {"ping", "modules", "ask"} <= names


async def test_unloading_module_removes_it(make_bot):
    bot = make_bot()
    await bot.load_enabled_modules()
    await bot.unload_extension("assistant.modules.system.module")
    assert "system" not in bot.loaded_modules


async def test_owner_restriction_and_channel_routing(make_bot):
    bot = make_bot(
        {"good": ModuleSettings(enabled=True, channel="good-channel")},
        package=FAKE,
        core=(),
        owner_user_id=42,
    )
    await bot.load_enabled_modules()
    module = bot.loaded_modules["good"]

    owner = SimpleNamespace(id=42, bot=False)
    stranger = SimpleNamespace(id=7, bot=False)
    assert bot.is_allowed_user(owner)
    assert not bot.is_allowed_user(stranger)

    def msg(author, channel_name):
        return SimpleNamespace(author=author, channel=SimpleNamespace(name=channel_name))

    assert module.should_handle(msg(owner, "good-channel"))
    assert not module.should_handle(msg(owner, "other-channel"))
    assert not module.should_handle(msg(stranger, "good-channel"))
    assert not module.should_handle(msg(SimpleNamespace(id=42, bot=True), "good-channel"))


async def test_no_owner_configured_allows_everyone(make_bot):
    bot = make_bot()
    assert bot.is_allowed_user(SimpleNamespace(id=123))

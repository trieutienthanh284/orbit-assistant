from assistant.core.module_base import BaseModule


class GoodModule(BaseModule):
    key = "good"
    summary = "Module giả hoạt động bình thường"


async def setup(bot):
    await bot.add_module(GoodModule)

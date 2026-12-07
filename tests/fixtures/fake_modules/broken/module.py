from assistant.core.module_base import BaseModule


class BrokenModule(BaseModule):
    key = "broken"
    summary = "Module giả bị lỗi khi setup"


async def setup(bot):
    await bot.add_module(BrokenModule)
    raise RuntimeError("lỗi giả lập khi khởi tạo")

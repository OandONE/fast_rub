import unittest
from fast_rub import Client

class DryRunMiddlewareTests(unittest.IsolatedAsyncioTestCase):
    async def test_middleware_wraps_message_handlers(self):
        bot = Client("dry-middleware", dry_run=True)
        bot._middleware_manager = __import__("fast_rub.core.middleware", fromlist=["MiddlewareManager"]).MiddlewareManager()
        events = []
        async def middleware(update, next_handler):
            events.append("before")
            await next_handler(update)
            events.append("after")
        bot._middleware_manager.add(middleware)
        @bot.on_message()
        async def handler(_):
            events.append("handler")
        await bot.mock.receive_text(text="x")
        self.assertEqual(events, ["before", "handler", "after"])

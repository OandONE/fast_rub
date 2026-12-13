import unittest
from types import SimpleNamespace
from fast_rub.core.middleware import MiddlewareManager

class MiddlewareOrderTests(unittest.IsolatedAsyncioTestCase):
    async def test_nested_middleware_executes_in_registration_order(self):
        manager = MiddlewareManager()
        events = []
        async def first(update, next_handler):
            events.append("first-in")
            await next_handler(update)
            events.append("first-out")
        async def second(update, next_handler):
            events.append("second-in")
            await next_handler(update)
            events.append("second-out")
        async def handler(_):
            events.append("handler")
        manager.add(first)
        manager.add(second)
        await manager.execute(SimpleNamespace(), handler)
        self.assertEqual(events, ["first-in", "second-in", "handler", "second-out", "first-out"])

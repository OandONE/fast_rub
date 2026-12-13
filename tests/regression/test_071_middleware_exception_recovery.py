import unittest
from types import SimpleNamespace
from fast_rub.core.middleware import MiddlewareManager

class MiddlewareExceptionRecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_middleware_exception_continues_to_next_handler(self):
        manager = MiddlewareManager()
        events = []
        async def broken(_update, _next):
            raise RuntimeError("middleware")
        async def handler(_):
            events.append("handler")
        manager.add(broken)
        await manager.execute(SimpleNamespace(), handler)
        self.assertEqual(events, ["handler"])

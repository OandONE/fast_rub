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

    async def test_handler_exception_propagates_without_retry(self):
        manager = MiddlewareManager()
        calls = []
        error = RuntimeError("handler failed")

        async def middleware(update, next_handler):
            await next_handler(update)

        async def handler(_):
            calls.append("handler")
            raise error

        manager.add(middleware)
        with self.assertRaises(RuntimeError) as raised:
            await manager.execute(SimpleNamespace(), handler)

        self.assertIs(raised.exception, error)
        self.assertEqual(calls, ["handler"])

    async def test_middleware_exception_after_next_does_not_retry_handler(self):
        manager = MiddlewareManager()
        calls = []

        async def middleware(update, next_handler):
            await next_handler(update)
            raise RuntimeError("middleware after next")

        async def handler(_):
            calls.append("handler")

        manager.add(middleware)
        await manager.execute(SimpleNamespace(), handler)
        self.assertEqual(calls, ["handler"])

    async def test_handler_exception_is_not_retried_through_nested_middlewares(self):
        manager = MiddlewareManager()
        calls = []
        error = RuntimeError("handler failed")

        async def first(update, next_handler):
            await next_handler(update)

        async def second(update, next_handler):
            await next_handler(update)

        async def handler(_):
            calls.append("handler")
            raise error

        manager.add(first)
        manager.add(second)
        with self.assertRaises(RuntimeError) as raised:
            await manager.execute(SimpleNamespace(), handler)

        self.assertIs(raised.exception, error)
        self.assertEqual(calls, ["handler"])

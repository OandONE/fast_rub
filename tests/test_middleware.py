import unittest
from types import SimpleNamespace

from fast_rub.core.middleware import MiddlewareManager
from fast_rub.utils.filters import text


class MiddlewareManagerTests(unittest.IsolatedAsyncioTestCase):
    async def test_middleware_runs_in_registration_order(self):
        manager = MiddlewareManager()
        calls = []
        update = SimpleNamespace(
            new_message=SimpleNamespace(text="hello")
        )

        async def first(current, next_handler):
            calls.append("first:before")
            await next_handler(current)
            calls.append("first:after")

        async def second(current, next_handler):
            calls.append("second:before")
            await next_handler(current)
            calls.append("second:after")

        async def handler(current):
            calls.append("handler")

        manager.add(first)
        manager.add(second)
        await manager.execute(update, handler)

        self.assertEqual(calls, [
            "first:before",
            "second:before",
            "handler",
            "second:after",
            "first:after",
        ])

    async def test_filter_can_bypass_middleware(self):
        manager = MiddlewareManager()
        calls = []
        update = SimpleNamespace(
            new_message=SimpleNamespace(text="skip")
        )

        async def middleware(current, next_handler):
            calls.append("middleware")

        async def handler(current):
            calls.append("handler")

        manager.add(middleware, filters=text("match"))
        await manager.execute(update, handler)
        self.assertEqual(calls, ["handler"])

    async def test_remove_and_clear(self):
        manager = MiddlewareManager()

        async def middleware(current, next_handler):
            await next_handler(current)

        manager.add(middleware)
        self.assertEqual(manager.count, 1)
        manager.remove(middleware)
        self.assertEqual(manager.count, 0)
        manager.add(middleware)
        manager.clear()
        self.assertEqual(manager.count, 0)


if __name__ == "__main__":
    unittest.main()

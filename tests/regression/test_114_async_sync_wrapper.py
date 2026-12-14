import unittest
from fast_rub.core.async_sync import wrap_all_async_methods

class AsyncSyncWrapperTests(unittest.TestCase):
    def test_async_method_can_be_called_synchronously(self):
        class Example:
            async def add(self, value):
                return value + 1
        wrap_all_async_methods(Example)
        self.assertEqual(Example().add(4), 5)

    def test_async_method_remains_awaitable_inside_running_loop(self):
        import asyncio
        class Example:
            async def add(self, value):
                return value + 1
        wrap_all_async_methods(Example)
        async def run():
            self.assertEqual(await Example().add(4), 5)
        asyncio.run(run())

import unittest
from fast_rub.utils import Utils

class RunHandlerTests(unittest.IsolatedAsyncioTestCase):
    async def test_sync_and_async_handlers_return_values(self):
        self.assertEqual(await Utils.run_handler(lambda x: x + 1, 2), 3)
        async def handler(value, *, suffix):
            return f"{value}{suffix}"
        self.assertEqual(await Utils.run_handler(handler, "fast", suffix="rub"), "fastrub")

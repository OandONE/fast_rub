import unittest
from fast_rub.utils.wait_manager import WaitManager

class WaitManagerCallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_sync_and_async_sleep_callbacks_are_supported(self):
        calls = []
        def sync_callback(**values):
            calls.append(values["channel"])
            return 0.75
        manager = WaitManager(sleep_callback=sync_callback)
        self.assertEqual(await manager.get_time(), 0.75)
        async def async_callback(**values):
            return values["messages_count"] + 0.5
        manager.sleep_callback = async_callback
        manager.add_traffic(2)
        self.assertEqual(await manager.get_time(), 2.5)
        self.assertEqual(calls, ["sending"])

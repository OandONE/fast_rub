import unittest

from fast_rub.utils.wait_manager import WaitManager


class WaitManagerSendingFlagTests(unittest.IsolatedAsyncioTestCase):
    async def test_disabled_sending_returns_zero_without_running_callback(self):
        callback_calls = []

        def sleep_callback(**values):
            callback_calls.append(values["channel"])
            return 5.0

        manager = WaitManager(
            sending=False,
            low_traffic=0,
            medium_traffic=0,
            low_wait=0.1,
            medium_wait=0.2,
            high_wait=0.3,
            sleep_callback=sleep_callback,
        )
        manager.add_traffic()

        self.assertEqual(await manager.get_time(), 0.0)
        self.assertEqual(callback_calls, [])


if __name__ == "__main__":
    unittest.main()

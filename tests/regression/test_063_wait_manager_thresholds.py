import unittest
from fast_rub.utils.wait_manager import WaitManager

class WaitManagerThresholdTests(unittest.IsolatedAsyncioTestCase):
    async def test_low_medium_and_high_thresholds(self):
        manager = WaitManager(low_traffic=1, medium_traffic=2, low_wait=0, medium_wait=1, high_wait=3, time_window=100)
        self.assertEqual(await manager.get_time(), 0)
        manager.add_traffic(2)
        self.assertEqual(await manager.get_time(), 1)
        manager.add_traffic(1)
        self.assertEqual(await manager.get_time(), 3)

    async def test_disabled_non_sending_channels_return_zero(self):
        manager = WaitManager(banning=False, uploading=False)
        manager.add_traffic(channel="banning")
        self.assertEqual(await manager.get_time("banning"), 0)

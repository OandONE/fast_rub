import unittest
from unittest.mock import patch

from fast_rub.utils.cache import Cache
from fast_rub.utils.wait_manager import WaitManager


class CacheTests(unittest.IsolatedAsyncioTestCase):
    async def test_values_expire_after_ttl(self):
        cache = Cache(ttl=5)
        with patch("fast_rub.utils.cache.time.time", return_value=100.0):
            await cache.set("key", "value")
        with patch("fast_rub.utils.cache.time.time", return_value=106.0):
            self.assertIsNone(await cache.get("key"))

    async def test_cache_evicts_oldest_entry_at_capacity(self):
        cache = Cache(ttl=60, max_size=2)
        with patch(
            "fast_rub.utils.cache.time.time",
            side_effect=[100.0, 101.0, 102.0],
        ):
            await cache.set("first", 1)
            await cache.set("second", 2)
            await cache.set("third", 3)

        with patch("fast_rub.utils.cache.time.time", return_value=103.0):
            self.assertIsNone(await cache.get("first"))
            self.assertEqual(await cache.get("second"), 2)
            self.assertEqual(await cache.get("third"), 3)

    async def test_disable_enable_and_refresh(self):
        cache = Cache()
        await cache.set("key", "value")
        await cache.disable()
        self.assertFalse(await cache.is_enabled())
        self.assertIsNone(await cache.get("key"))

        await cache.enable()
        self.assertTrue(await cache.is_enabled())
        self.assertEqual(await cache.get("key"), "value")

        await cache.refresh("key")
        self.assertIsNone(await cache.get("key"))

    async def test_freezing_pauses_ttl_countdown(self):
        cache = Cache(ttl=5)
        with patch("fast_rub.utils.cache.time.time", return_value=100.0):
            await cache.set("key", "value")
        with patch("fast_rub.utils.cache.time.time", return_value=101.0):
            await cache.freeze()

        with patch("fast_rub.utils.cache.time.time", return_value=110.0):
            self.assertTrue(await cache.is_frozen())
            self.assertEqual(await cache.get("key"), "value")

        with patch("fast_rub.utils.cache.time.time", return_value=111.0):
            await cache.unfreeze()
        with patch("fast_rub.utils.cache.time.time", return_value=114.0):
            self.assertEqual(await cache.get("key"), "value")


class WaitManagerTests(unittest.IsolatedAsyncioTestCase):
    async def test_wait_levels_follow_channel_traffic(self):
        manager = WaitManager(
            low_traffic=1,
            medium_traffic=2,
            low_wait=0.1,
            medium_wait=0.2,
            high_wait=0.3,
            time_window=600,
        )

        manager.add_traffic(channel="sending", chat_id="chat-1")
        self.assertEqual(await manager.get_time("sending", "chat-1"), 0.1)

        manager.add_traffic(channel="sending", chat_id="chat-1")
        self.assertEqual(await manager.get_time("sending", "chat-1"), 0.2)

        manager.add_traffic(channel="sending", chat_id="chat-1")
        self.assertEqual(await manager.get_time("sending", "chat-1"), 0.3)

    async def test_traffic_is_isolated_per_chat_and_resettable(self):
        manager = WaitManager(
            low_traffic=0,
            medium_traffic=1,
            low_wait=0.0,
            medium_wait=0.25,
            high_wait=0.5,
            time_window=600,
        )
        manager.add_traffic(channel="sending", chat_id="chat-1")
        self.assertEqual(await manager.get_time("sending", "chat-2"), 0.0)
        self.assertEqual(await manager.get_time("sending", "chat-1"), 0.25)

        manager.reset(channel="sending", chat_id="chat-1")
        self.assertEqual(manager._get_channel_traffic("sending", "chat-1"), 0)

    async def test_disabled_channel_and_invalid_channel(self):
        manager = WaitManager()
        self.assertEqual(await manager.get_time("banning"), 0.0)
        with self.assertRaises(ValueError):
            manager.add_traffic(channel="unknown")


if __name__ == "__main__":
    unittest.main()

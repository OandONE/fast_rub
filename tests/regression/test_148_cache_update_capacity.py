import unittest
from unittest.mock import patch

from fast_rub.utils.cache import Cache


class CacheUpdateCapacityTests(unittest.IsolatedAsyncioTestCase):
    async def test_updating_existing_key_does_not_evict_another_key(self):
        cache = Cache(max_size=2)

        with patch(
            "fast_rub.utils.cache.time.time",
            side_effect=[10.0, 20.0, 30.0, 30.0, 30.0],
        ):
            await cache.set("a", "keep")
            await cache.set("b", "old")
            await cache.set("b", "updated")

            self.assertEqual(await cache.get("a"), "keep")
            self.assertEqual(await cache.get("b"), "updated")

        self.assertEqual(len(cache._cache), 2)

    async def test_new_key_still_evicts_the_oldest_entry(self):
        cache = Cache(max_size=2)

        with patch(
            "fast_rub.utils.cache.time.time",
            side_effect=[10.0, 20.0, 30.0, 30.0, 30.0],
        ):
            await cache.set("a", "oldest")
            await cache.set("b", "keep")
            await cache.set("c", "new")

            self.assertIsNone(await cache.get("a"))
            self.assertEqual(await cache.get("b"), "keep")
            self.assertEqual(await cache.get("c"), "new")

        self.assertEqual(len(cache._cache), 2)

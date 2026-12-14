import unittest
from unittest.mock import patch
from fast_rub.utils.cache import Cache

class CacheExpiryTests(unittest.IsolatedAsyncioTestCase):
    async def test_ttl_expiry_and_expired_key_cleanup(self):
        cache = Cache(ttl=3)
        with patch("fast_rub.utils.cache.time.time", return_value=10):
            await cache.set("key", "value")
        with patch("fast_rub.utils.cache.time.time", return_value=14):
            self.assertIsNone(await cache.get("key"))
            self.assertNotIn("key", cache._cache)

    async def test_refresh_removes_one_key_only(self):
        cache = Cache()
        await cache.set("a", 1)
        await cache.set("b", 2)
        await cache.refresh("a")
        self.assertIsNone(await cache.get("a"))
        self.assertEqual(await cache.get("b"), 2)

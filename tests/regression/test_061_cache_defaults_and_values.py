import unittest
from fast_rub.utils.cache import Cache

class CacheDefaultsTests(unittest.IsolatedAsyncioTestCase):
    async def test_default_limits_and_simple_values(self):
        cache = Cache()
        self.assertEqual(cache.ttl, 300.0)
        self.assertEqual(cache.max_size, 100)
        await cache.set("a", 0)
        self.assertEqual(await cache.get("a"), 0)
        await cache.clear()
        self.assertIsNone(await cache.get("a"))

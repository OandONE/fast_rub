import unittest
from fast_rub.utils import Utils
from fast_rub.utils.filters import check, text
from .support import bot_update

class RunFilterTests(unittest.IsolatedAsyncioTestCase):
    async def test_none_sync_and_async_filters(self):
        update = bot_update("hello")
        self.assertTrue(await Utils.run_filter(None, update))
        self.assertTrue(await Utils.run_filter(text("hello"), update))
        self.assertFalse(await Utils.run_filter(text("no"), update))
        async def predicate(_):
            return True
        self.assertTrue(await Utils.run_filter(check(predicate), update))

    async def test_filter_exceptions_fail_closed(self):
        def broken(_):
            raise RuntimeError("bad filter")
        self.assertFalse(await Utils.run_filter(check(broken), bot_update()))

import unittest
from fast_rub.utils import Utils

class WhenHelperTests(unittest.IsolatedAsyncioTestCase):
    async def test_runs_action_when_sync_or_async_condition_matches(self):
        calls = []
        self.assertTrue(await Utils.when(lambda: True, lambda: calls.append("sync"), sleep=0))
        async def condition():
            return True
        async def action():
            calls.append("async")
        self.assertTrue(await Utils.when(condition, action, sleep=0))
        self.assertEqual(calls, ["sync", "async"])

    async def test_returns_false_on_timeout(self):
        self.assertFalse(await Utils.when(lambda: False, sleep=0, timeout=0))

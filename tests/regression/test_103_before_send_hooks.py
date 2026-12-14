import unittest
from fast_rub import Client

class BeforeSendHooksTests(unittest.IsolatedAsyncioTestCase):
    async def test_hooks_run_in_order_and_false_cancels_send(self):
        bot = Client("before-send", dry_run=True)
        events = []
        @bot.before_send()
        async def first(**kwargs):
            events.append("first")
        @bot.before_send()
        def stop(**kwargs):
            events.append("stop")
            return False
        @bot.before_send()
        async def last(**kwargs):
            events.append("last")
        self.assertFalse(await bot._trigger_before_send(text="hello"))
        self.assertEqual(events, ["first", "stop"])

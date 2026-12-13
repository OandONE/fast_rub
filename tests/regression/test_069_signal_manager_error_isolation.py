import unittest
from fast_rub.core.signals import SignalManager

class SignalManagerErrorIsolationTests(unittest.IsolatedAsyncioTestCase):
    async def test_async_handler_failure_does_not_skip_next_handler(self):
        manager = SignalManager()
        events = []
        async def broken():
            raise ValueError("boom")
        manager.on("event")(broken)
        manager.on("event")(lambda: events.append("done"))
        await manager.emit("event")
        self.assertEqual(events, ["done"])

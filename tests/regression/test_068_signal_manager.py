import unittest
from fast_rub.core.signals import SignalManager

class SignalManagerTests(unittest.IsolatedAsyncioTestCase):
    async def test_emit_passes_positional_and_keyword_arguments(self):
        manager = SignalManager()
        received = []
        manager.on("saved")(lambda value, *, source: received.append((value, source)))
        await manager.emit("saved", 4, source="test")
        self.assertEqual(received, [(4, "test")])

    async def test_unknown_signal_is_a_noop(self):
        await SignalManager().emit("missing")

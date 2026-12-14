import unittest
from fast_rub import Client
from fast_rub.utils.inline_filters import button_id

class DryRunButtonHandlerTests(unittest.IsolatedAsyncioTestCase):
    async def test_receive_button_dispatches_matching_callback(self):
        bot = Client("dry-button", dry_run=True)
        seen = []
        @bot.on_button(button_id("confirm"))
        async def handler(update):
            seen.append((update.button_id, update.text))
        await bot.mock.receive_button(button_id="ignore")
        await bot.mock.receive_button(button_id="confirm", text="Yes")
        self.assertEqual(seen, [("confirm", "Yes")])

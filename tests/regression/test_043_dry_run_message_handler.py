import unittest
from fast_rub import Client, filters

class DryRunMessageHandlerTests(unittest.IsolatedAsyncioTestCase):
    async def test_receive_text_executes_matching_handler_synchronously(self):
        bot = Client("dry", dry_run=True)
        seen = []
        @bot.on_message(filters.text("hello"))
        async def handler(message):
            seen.append((message.new_message.text, message.chat_id))
        await bot.mock.receive_text(text="ignored")
        await bot.mock.receive_text(text="hello", chat_id="g" + "a" * 31)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0][0], "hello")
        self.assertEqual(seen[0][1], "g" + "a" * 31)

    async def test_update_is_returned_even_when_no_handler_matches(self):
        bot = Client("dry", dry_run=True)
        update = await bot.mock.receive_text(text="unhandled")
        self.assertEqual(update.new_message.text, "unhandled")

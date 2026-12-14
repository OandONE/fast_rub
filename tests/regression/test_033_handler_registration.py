import unittest
from fast_rub import Client, filters

class HandlerRegistrationTests(unittest.TestCase):
    def setUp(self):
        self.bot = Client("handlers", dry_run=True)

    def test_message_and_update_handlers_keep_options(self):
        @self.bot.on_message(filters.text("hi"), edited_messages="both", deleted_messages=True)
        async def handler(_):
            pass
        info = self.bot._message_handlers_polling[0]
        self.assertEqual(info["edited_messages"], "both")
        self.assertIs(info["filters"].__class__, filters.text)
        self.assertTrue(info["deleted_messages"])

    def test_button_and_webhook_aliases_register_consistently(self):
        @self.bot.on_button()
        async def clicked(_):
            pass
        self.assertEqual(len(self.bot._button_handlers), 1)
        self.assertIs(self.bot.on_inline.__func__, self.bot.on_button.__func__)

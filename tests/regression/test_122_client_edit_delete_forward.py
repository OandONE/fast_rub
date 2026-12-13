import unittest
from fast_rub import Client, LoggingConfig


class ClientEditDeleteForwardTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client("message-ops-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_edit_message_text_sends_parsed_content(self):
        await self.bot.edit_message_text(
            "g" + "1" * 31, "1" * 19, "**updated**", parse_mode="Markdown"
        )
        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "editMessageText")
        self.assertEqual(sent["data"]["text"], "updated")

    async def test_delete_message_and_forward_message(self):
        await self.bot.delete_message("g" + "1" * 31, "1" * 19)
        self.assertEqual(self.bot.mock.requests[-1]["method"], "deleteMessage")
        await self.bot.forward_message(
            "g" + "1" * 31, "1" * 19, "g" + "2" * 31
        )
        self.assertEqual(self.bot.mock.requests[-1]["method"], "forwardMessage")

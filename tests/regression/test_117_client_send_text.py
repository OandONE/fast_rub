import unittest
from fast_rub import Client, LoggingConfig


class ClientSendTextTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client("send-text-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_send_text_sends_parsed_markdown_and_reply_target(self):
        result = await self.bot.send_text(
            "g" + "1" * 31,
            "Hello **world**",
            reply_to_message_id="1" * 19,
            parse_mode="Markdown",
        )
        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "sendMessage")
        self.assertEqual(sent["data"]["text"], "Hello world")
        self.assertEqual(sent["data"]["reply_to_message_id"], "1" * 19)
        self.assertEqual(result.chat_id, "g" + "1" * 31)

    async def test_html_parse_mode_and_metadata_are_preserved(self):
        await self.bot.send_text("g" + "1" * 31, "<b>hello</b>", parse_mode="HTML")
        data = self.bot.mock.last_sent["data"]
        self.assertEqual(data["text"], "hello")
        self.assertEqual(data["metadata"]["meta_data_parts"][0]["type"], "Bold")

    async def test_parse_mode_none_leaves_markup_literal(self):
        await self.bot.send_text("g" + "1" * 31, "**hello**", parse_mode=None)
        data = self.bot.mock.last_sent["data"]
        self.assertEqual(data["text"], "**hello**")
        self.assertNotIn("metadata", data)

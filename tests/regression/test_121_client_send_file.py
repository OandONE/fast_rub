import unittest
from fast_rub import Client, LoggingConfig


class ClientSendFileTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client("send-file-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_send_file_by_existing_id(self):
        result = await self.bot.send_file_by_file_id(
            "g" + "1" * 31,
            "file-abc",
            text="caption",
        )
        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "sendFile")
        self.assertEqual(sent["data"]["file_id"], "file-abc")
        self.assertEqual(result.chat_id, "g" + "1" * 31)

    async def test_base_send_file_uploads_then_sends(self):
        result = await self.bot.base_send_file(
            chat_id="g" + "1" * 31,
            file=b"mock-payload",
            name_file="payload.bin",
            type_file="File",
        )
        self.assertEqual(result.file_id, self.bot.mock.last_sent["data"]["file_id"])
        self.assertEqual(self.bot.mock.last_sent["method"], "sendFile")
        self.assertEqual(result.size_file, len(b"mock-payload"))
        methods = [entry["method"] for entry in self.bot.mock.requests]
        self.assertIn("requestSendFile", methods)

import unittest
from fast_rub import Client, LoggingConfig


class ClientSendMessageRoutesTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client("send-routes-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_text_poll_location_and_contact_routes(self):
        chat_id = "g" + "1" * 31
        await self.bot.send_message(chat_id, text="hello", parse_mode=None)
        self.assertEqual(self.bot.mock.last_sent["method"], "sendMessage")

        await self.bot.send_message(chat_id, question="Q?", options=["A", "B"])
        self.assertEqual(self.bot.mock.last_sent["method"], "sendPoll")
        self.assertEqual(self.bot.mock.last_sent["data"]["options"], ["A", "B"])

        await self.bot.send_message(chat_id, latitude="35.7", longitude="51.4")
        self.assertEqual(self.bot.mock.last_sent["method"], "sendLocation")

        await self.bot.send_message(
            chat_id, first_name="Ada", last_name="Lovelace", phone_number="123"
        )
        self.assertEqual(self.bot.mock.last_sent["method"], "sendContact")

    async def test_missing_message_payload_raises_value_error(self):
        with self.assertRaises(ValueError):
            await self.bot.send_message("g" + "1" * 31)

"""Black-box contracts for documented outgoing Client and Message operations."""

import unittest

from fast_rub import Client, KeyPad, LoggingConfig


CHAT_ID = "g" + "1" * 31
OTHER_CHAT_ID = "g" + "2" * 31
MESSAGE_ID = "1" * 19


class PublicOutgoingContractsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client(
            "public-outgoing-contracts",
            dry_run=True,
            logging_config=LoggingConfig(save_logs=False, view_logs=False),
        )
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_send_poll_preserves_question_and_options(self):
        result = await self.bot.send_poll(
            CHAT_ID,
            "Which language?",
            ["Python", "C"],
            type_poll="Quiz",
            is_anonymous=False,
            correct_option_index=0,
            hint="Choose one",
        )

        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "sendPoll")
        self.assertEqual(sent["data"]["question"], "Which language?")
        self.assertEqual(sent["data"]["options"], ["Python", "C"])
        self.assertEqual(result.chat_id, CHAT_ID)

    async def test_send_location_preserves_coordinates(self):
        result = await self.bot.send_location(
            CHAT_ID,
            latitude="35.6892",
            longitude="51.3890",
        )

        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "sendLocation")
        self.assertEqual(sent["data"]["latitude"], "35.6892")
        self.assertEqual(sent["data"]["longitude"], "51.3890")
        self.assertEqual(result.chat_id, CHAT_ID)

    async def test_send_contact_preserves_all_contact_fields(self):
        result = await self.bot.send_contact(
            CHAT_ID,
            first_name="Ada",
            last_name="Lovelace",
            phone_number="+441234567890",
        )

        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "sendContact")
        self.assertEqual(sent["data"]["first_name"], "Ada")
        self.assertEqual(sent["data"]["last_name"], "Lovelace")
        self.assertEqual(sent["data"]["phone_number"], "+441234567890")
        self.assertEqual(result.chat_id, CHAT_ID)

    async def test_send_text_accepts_keypad_builder_for_inline_buttons(self):
        keypad = KeyPad()
        keypad.append(keypad.simple("confirm", "Confirm"))

        result = await self.bot.send_text(
            CHAT_ID,
            "Continue?",
            inline_keypad=keypad,
        )

        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "sendMessage")
        self.assertEqual(sent["data"]["text"], "Continue?")
        self.assertEqual(
            sent["data"]["inline_keypad"]["rows"][0]["buttons"][0]["id"],
            "confirm",
        )
        self.assertEqual(result.chat_id, CHAT_ID)

    async def test_forward_messages_preserves_message_order_and_destination(self):
        message_ids = ["1" * 19, "2" * 19, "3" * 19]

        result = await self.bot.forward_messages(
            CHAT_ID,
            message_ids,
            OTHER_CHAT_ID,
            disable_notification=True,
        )

        requests = [
            request
            for request in self.bot.mock.requests
            if request["method"] == "forwardMessage"
        ]
        self.assertEqual(len(requests), len(message_ids))
        self.assertEqual(
            [request["data"]["message_id"] for request in requests],
            message_ids,
        )
        self.assertTrue(all(request["data"]["from_chat_id"] == CHAT_ID for request in requests))
        self.assertTrue(all(request["data"]["to_chat_id"] == OTHER_CHAT_ID for request in requests))
        self.assertEqual(len(result), len(message_ids))

    async def test_message_reply_text_targets_original_chat_and_message(self):
        async def handler(message):
            await message.reply_text("Acknowledged")

        self.bot.on_message()(handler)
        await self.bot.mock.receive_text(
            chat_id=CHAT_ID,
            text="Hello",
            message_id=MESSAGE_ID,
        )

        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "sendMessage")
        self.assertEqual(sent["data"]["chat_id"], CHAT_ID)
        self.assertEqual(sent["data"]["text"], "Acknowledged")
        self.assertEqual(sent["data"]["reply_to_message_id"], MESSAGE_ID)

    async def test_message_reply_routes_poll_payload(self):
        async def handler(message):
            await message.reply(
                question="Choose",
                options=["A", "B"],
            )

        self.bot.on_message()(handler)
        await self.bot.mock.receive_text(
            chat_id=CHAT_ID,
            text="Poll please",
            message_id=MESSAGE_ID,
        )

        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "sendPoll")
        self.assertEqual(sent["data"]["question"], "Choose")
        self.assertEqual(sent["data"]["options"], ["A", "B"])
        self.assertEqual(sent["data"]["reply_to_message_id"], MESSAGE_ID)

    async def test_button_update_can_send_a_message_to_its_chat(self):
        async def handler(button):
            await button.send_text("Button received")

        self.bot.on_button()(handler)
        await self.bot.mock.receive_button(
            chat_id=CHAT_ID,
            button_id="confirm",
            message_id=MESSAGE_ID,
            text="Confirm",
        )

        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "sendMessage")
        self.assertEqual(sent["data"]["chat_id"], CHAT_ID)
        self.assertEqual(sent["data"]["text"], "Button received")

    async def test_message_can_reply_with_contact(self):
        async def handler(message):
            await message.reply_contact(
                first_name="Ada",
                phone_number="+441234567890",
                last_name="Lovelace",
            )

        self.bot.on_message()(handler)
        await self.bot.mock.receive_text(
            chat_id=CHAT_ID, text="contact", message_id=MESSAGE_ID
        )

        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "sendContact")
        self.assertEqual(sent["data"]["first_name"], "Ada")
        self.assertEqual(sent["data"]["phone_number"], "+441234567890")
        self.assertEqual(sent["data"]["reply_to_message_id"], MESSAGE_ID)

    async def test_message_can_reply_with_location(self):
        async def handler(message):
            await message.reply_location("35.6892", "51.3890")

        self.bot.on_message()(handler)
        await self.bot.mock.receive_text(
            chat_id=CHAT_ID, text="location", message_id=MESSAGE_ID
        )

        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "sendLocation")
        self.assertEqual(sent["data"]["latitude"], "35.6892")
        self.assertEqual(sent["data"]["longitude"], "51.3890")
        self.assertEqual(sent["data"]["reply_to_message_id"], MESSAGE_ID)

    async def test_message_can_forward_to_another_chat(self):
        async def handler(message):
            await message.forward(OTHER_CHAT_ID)

        self.bot.on_message()(handler)
        await self.bot.mock.receive_text(
            chat_id=CHAT_ID, text="forward me", message_id=MESSAGE_ID
        )

        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "forwardMessage")
        self.assertEqual(sent["data"]["from_chat_id"], CHAT_ID)
        self.assertEqual(sent["data"]["message_id"], MESSAGE_ID)
        self.assertEqual(sent["data"]["to_chat_id"], OTHER_CHAT_ID)

    async def test_message_can_delete_itself(self):
        async def handler(message):
            await message.delete()

        self.bot.on_message()(handler)
        await self.bot.mock.receive_text(
            chat_id=CHAT_ID, text="delete me", message_id=MESSAGE_ID
        )

        request = self.bot.mock.requests[-1]
        self.assertEqual(request["method"], "deleteMessage")
        self.assertEqual(request["data"]["chat_id"], CHAT_ID)
        self.assertEqual(request["data"]["message_id"], MESSAGE_ID)

    async def test_send_text_renders_public_context_placeholders(self):
        await self.bot.send_text(
            CHAT_ID,
            "Hello {{ name }}",
            context={"name": "Ada"},
            parse_mode=None,
        )

        sent = self.bot.mock.last_sent
        self.assertEqual(sent["data"]["text"], "Hello Ada")

    async def test_public_raw_request_method_returns_a_dictionary(self):
        result = await self.bot.send_requests("getMe")

        self.assertIsInstance(result, dict)
        self.assertTrue(result)


if __name__ == "__main__":
    unittest.main()

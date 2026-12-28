"""Black-box contracts for documented incoming updates and filter behavior."""

import inspect
import unittest

from fast_rub import Client, LoggingConfig, filters, inline_filters


CHAT_ID = "g" + "3" * 31
USER_ID = "b" + "4" * 31
MESSAGE_ID = "4" * 19


class PublicIncomingContractsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client(
            "public-incoming-contracts",
            dry_run=True,
            logging_config=LoggingConfig(save_logs=False, view_logs=False),
        )
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_on_edit_receives_the_edited_message(self):
        seen = []

        @self.bot.on_edit()
        async def edited(message):
            seen.append((message.chat_id, message.new_message.text))

        await self.bot.mock.receive_edit(
            CHAT_ID,
            MESSAGE_ID,
            "Updated text",
            sender_id=USER_ID,
        )

        self.assertEqual(seen, [(CHAT_ID, "Updated text")])

    async def test_on_delete_exposes_the_removed_message_identifier(self):
        seen = []

        @self.bot.on_delete()
        async def deleted(message):
            seen.append((message.chat_id, message.removed_message_id))

        await self.bot.mock.receive_deleted(CHAT_ID, MESSAGE_ID)

        self.assertEqual(seen, [(CHAT_ID, MESSAGE_ID)])

    async def test_composed_message_filters_gate_the_public_handler(self):
        seen = []
        condition = filters.text("hello") & filters.is_group

        @self.bot.on_message(condition)
        async def handler(message):
            seen.append(message.new_message.text)

        await self.bot.mock.receive_text(chat_id=CHAT_ID, text="hello")
        await self.bot.mock.receive_text(chat_id=CHAT_ID, text="not hello")
        await self.bot.mock.receive_text(chat_id=USER_ID, text="hello")

        self.assertEqual(seen, ["hello"])

    async def test_negated_filter_excludes_group_messages(self):
        seen = []

        @self.bot.on_message(~filters.is_group)
        async def private_only(message):
            seen.append(message.chat_id)

        await self.bot.mock.receive_text(chat_id=CHAT_ID, text="group")
        await self.bot.mock.receive_text(chat_id=USER_ID, text="private")

        self.assertEqual(seen, [USER_ID])

    async def test_or_composed_filter_accepts_either_documented_condition(self):
        seen = []

        @self.bot.on_message(filters.text("hello") | filters.text("hi"))
        async def handler(message):
            seen.append(message.new_message.text)

        await self.bot.mock.receive_text(chat_id=CHAT_ID, text="hello")
        await self.bot.mock.receive_text(chat_id=CHAT_ID, text="hi")
        await self.bot.mock.receive_text(chat_id=CHAT_ID, text="bye")

        self.assertEqual(seen, ["hello", "hi"])

    async def test_all_message_decorator_receives_new_and_edited_messages(self):
        seen = []

        @self.bot.on_all_message()
        async def handler(message):
            seen.append(message.new_message.text)

        await self.bot.mock.receive_text(
            chat_id=CHAT_ID, text="original", message_id=MESSAGE_ID
        )
        await self.bot.mock.receive_edit(
            CHAT_ID, MESSAGE_ID, "edited", sender_id=USER_ID
        )

        self.assertEqual(seen, ["original", "edited"])

    async def test_custom_public_filter_subclass_can_be_used_by_decorator(self):
        seen = []

        class ContainsCode(filters.Filter):
            def __call__(self, update):
                return "```" in (update.new_message.text or "")

        @self.bot.on_message(ContainsCode())
        async def handler(message):
            seen.append(message.new_message.text)

        await self.bot.mock.receive_text(chat_id=CHAT_ID, text="plain text")
        await self.bot.mock.receive_text(chat_id=CHAT_ID, text="```python")

        self.assertEqual(seen, ["```python"])

    async def test_message_regex_checks_the_received_text(self):
        seen = []

        @self.bot.on_message()
        async def handler(message):
            seen.append(message.regex(r"order-\d{4}"))

        await self.bot.mock.receive_text(chat_id=CHAT_ID, text="order-2026")
        await self.bot.mock.receive_text(chat_id=CHAT_ID, text="order-26")

        self.assertEqual(seen, [True, False])

    async def test_message_can_resolve_its_chat_information(self):
        self.bot.mock.add_chat(CHAT_ID, title="Public API Test Group")
        update = await self.bot.mock.receive_text(
            chat_id=CHAT_ID,
            text="lookup chat",
        )

        chat = update.get_chat_id_info()
        if inspect.isawaitable(chat):
            chat = await chat

        self.assertEqual(chat.chat_id, CHAT_ID)
        self.assertEqual(chat.title, "Public API Test Group")

    async def test_button_filter_matches_only_the_requested_button(self):
        seen = []

        @self.bot.on_button(inline_filters.button_id("settings:open"))
        async def open_settings(button):
            seen.append(button.button_id)

        await self.bot.mock.receive_button(chat_id=CHAT_ID, button_id="settings:close")
        await self.bot.mock.receive_button(chat_id=CHAT_ID, button_id="settings:open")

        self.assertEqual(seen, ["settings:open"])

    async def test_error_handler_receives_the_handler_failure(self):
        errors = []

        @self.bot.on_error(error_detail="message")
        async def capture_error(error, update=None):
            errors.append((str(error), update.new_message.text if update is not None else None))

        @self.bot.on_message()
        async def failing_handler(_message):
            raise ValueError("documented handler failure")

        await self.bot.mock.receive_text(chat_id=CHAT_ID, text="trigger error")

        self.assertEqual(errors, [("documented handler failure", "trigger error")])
        self.assertIsInstance(errors[0][0], str)

    async def test_start_and_ready_callbacks_are_invoked(self):
        events = []

        @self.bot.on_start()
        async def started():
            events.append("start")

        @self.bot.on_ready()
        async def ready():
            events.append("ready")

        # start() is idempotent and should not duplicate lifecycle callbacks.
        await self.bot.close()
        await self.bot.start()
        await self.bot.start()

        self.assertCountEqual(events, ["start", "ready"])


if __name__ == "__main__":
    unittest.main()

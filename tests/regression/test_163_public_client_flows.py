"""End-to-end tests for public Client management and conversation flows."""

import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from fast_rub import Client, Conversation, LoggingConfig


CHAT_ID = "g" + "5" * 31
USER_ID = "b" + "6" * 31
MESSAGE_ID = "5" * 19


class PublicClientFlowsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client(
            "public-client-flows",
            dry_run=True,
            logging_config=LoggingConfig(save_logs=False, view_logs=False),
        )
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_get_updates_returns_enqueued_messages(self):
        self.bot.mock.enqueue_text(
            chat_id=CHAT_ID,
            text="from queue",
            message_id=MESSAGE_ID,
        )

        result = await self.bot.get_updates(limit=10)

        updates = result.get("updates") if hasattr(result, "get") else result.updates
        self.assertTrue(updates)
        first = updates[0]
        new_message = first.get("new_message") if hasattr(first, "get") else first.new_message
        text = new_message.get("text") if hasattr(new_message, "get") else new_message.text
        self.assertEqual(text, "from queue")

    async def test_auto_delete_waits_then_uses_delete_message_api(self):
        await self.bot.auto_delete(CHAT_ID, MESSAGE_ID, time_sleep=0)

        request = self.bot.mock.requests[-1]
        self.assertEqual(request["method"], "deleteMessage")
        self.assertEqual(request["data"]["chat_id"], CHAT_ID)
        self.assertEqual(request["data"]["message_id"], MESSAGE_ID)

    async def test_ban_and_unban_use_the_requested_chat_and_user(self):
        await self.bot.ban_chat_member(CHAT_ID, USER_ID)
        ban_request = self.bot.mock.requests[-1]
        await self.bot.unban_chat_member(CHAT_ID, USER_ID)
        unban_request = self.bot.mock.requests[-1]

        self.assertEqual(ban_request["method"], "banChatMember")
        self.assertEqual(ban_request["data"]["chat_id"], CHAT_ID)
        self.assertEqual(ban_request["data"]["user_id"], USER_ID)
        self.assertEqual(unban_request["method"], "unbanChatMember")
        self.assertEqual(unban_request["data"]["chat_id"], CHAT_ID)
        self.assertEqual(unban_request["data"]["user_id"], USER_ID)

    async def test_delete_commands_clears_the_public_command_list(self):
        await self.bot.add_commands("/help", "Help")
        await self.bot.set_commands()
        await self.bot.delete_commands()

        self.assertEqual(self.bot.list_commands, [])
        self.assertEqual(self.bot.mock.requests[-1]["method"], "setCommands")
        self.assertEqual(self.bot.mock.requests[-1]["data"]["bot_commands"], [])

    async def test_client_can_create_a_conversation_through_its_public_api(self):
        events = []
        conversation = Conversation(name="public-registration")

        @conversation.entry(commands=["/register"])
        async def ask_for_name(message, data):
            await message.reply_text("What is your name?")
            return "waiting_for_name"

        @conversation.state("waiting_for_name")
        async def save_name(message, data):
            data["name"] = message.new_message.text
            events.append(data["name"])
            await message.reply_text(f"Hello {data['name']}!")
            return Conversation.END

        self.bot.add_conversation(conversation)
        await self.bot.mock.receive_text(
            chat_id=CHAT_ID,
            sender_id=USER_ID,
            text="/register",
        )
        first_reply = self.bot.mock.last_sent
        await self.bot.mock.receive_text(
            chat_id=CHAT_ID,
            sender_id=USER_ID,
            text="Ada",
        )
        second_reply = self.bot.mock.last_sent

        self.assertEqual(first_reply["data"]["text"], "What is your name?")
        self.assertEqual(second_reply["data"]["text"], "Hello Ada!")
        self.assertEqual(events, ["Ada"])

    async def test_client_background_task_runs_with_arguments(self):
        finished = asyncio.Event()
        received = []

        async def work(value, *, suffix):
            received.append(value + suffix)
            finished.set()

        task = self.bot.add_background_task(work, "fast", suffix="rub")
        await asyncio.wait_for(finished.wait(), timeout=1)
        await task

        self.assertTrue(task.done())
        self.assertEqual(received, ["fastrub"])

    async def test_get_message_finds_a_message_received_through_dry_run(self):
        await self.bot.mock.receive_text(
            chat_id=CHAT_ID,
            sender_id=USER_ID,
            text="find this message",
            message_id=MESSAGE_ID,
        )

        message = await self.bot.get_message(
            chat_id=CHAT_ID,
            message_id=MESSAGE_ID,
            search_by="messages",
        )

        self.assertIsNotNone(message)
        self.assertEqual(message.new_message.text, "find this message")

    async def test_get_messages_returns_requested_previous_messages(self):
        first_id = "1" * 19
        second_id = "2" * 19
        target_id = "3" * 19
        await self.bot.mock.receive_text(
            chat_id=CHAT_ID, sender_id=USER_ID, text="first", message_id=first_id
        )
        await self.bot.mock.receive_text(
            chat_id=CHAT_ID, sender_id=USER_ID, text="second", message_id=second_id
        )
        await self.bot.mock.receive_text(
            chat_id="g" + "9" * 31,
            sender_id=USER_ID,
            text="another chat",
            message_id="9" * 19,
        )
        await self.bot.mock.receive_text(
            chat_id=CHAT_ID, sender_id=USER_ID, text="target", message_id=target_id
        )

        messages = await self.bot.get_messages(
            CHAT_ID,
            target_id,
            get_before=2,
            search_by="messages",
        )

        self.assertIsNotNone(messages)
        self.assertEqual(len(messages), 2)
        texts = {
            message.new_message.text
            if hasattr(message, "new_message")
            else message["new_message"]["text"]
            for message in messages
        }
        self.assertEqual(texts, {"first", "second"})

    async def test_get_messages_returns_previous_messages_from_updates_response(self):
        first_id = "6" * 19
        second_id = "7" * 19
        target_id = "8" * 19
        self.bot.mock.enqueue_text(
            chat_id=CHAT_ID, sender_id=USER_ID, text="first update", message_id=first_id
        )
        self.bot.mock.enqueue_text(
            chat_id=CHAT_ID, sender_id=USER_ID, text="second update", message_id=second_id
        )
        self.bot.mock.enqueue_text(
            chat_id="g" + "8" * 31,
            sender_id=USER_ID,
            text="another chat update",
            message_id="8" * 19,
        )
        self.bot.mock.enqueue_text(
            chat_id=CHAT_ID, sender_id=USER_ID, text="target update", message_id=target_id
        )

        messages = await self.bot.get_messages(
            CHAT_ID,
            target_id,
            get_before=2,
            search_by="get_updates",
        )

        self.assertIsNotNone(messages)
        self.assertEqual(
            [message.new_message.text for message in messages],
            ["first update", "second update"],
        )

    async def test_public_run_processes_queued_update_and_runs_lifecycle_hooks(self):
        events = []
        seen_messages = []

        @self.bot.before_run()
        async def before_run():
            events.append("before")

        @self.bot.on_run()
        async def on_run():
            events.append("run")

        @self.bot.after_run()
        async def after_run():
            events.append("after")

        @self.bot.on_message()
        async def stop_after_message(message):
            seen_messages.append(message.new_message.text)
            await self.bot.stop()

        @self.bot.on_run()
        async def enqueue_after_startup_offset():
            self.bot.mock.enqueue_text(
                chat_id=CHAT_ID, text="queued run message", message_id=MESSAGE_ID
            )

        await asyncio.wait_for(self.bot.run(), timeout=2)

        self.assertEqual(seen_messages, ["queued run message"])
        self.assertIn("before", events)
        self.assertIn("run", events)
        self.assertIn("after", events)

    async def test_run_starts_polling_for_conversation_only_clients(self):
        events = []
        conversation = Conversation(name="conversation-only-registration")

        @conversation.entry(commands=["/register"])
        async def start(message, data):
            events.append(message.new_message.text)
            await self.bot.stop()
            return Conversation.END

        self.bot.add_conversation(conversation)

        @self.bot.on_run()
        async def enqueue_registration():
            self.bot.mock.enqueue_text(
                chat_id=CHAT_ID,
                sender_id=USER_ID,
                text="/register",
                message_id=MESSAGE_ID,
            )

        await asyncio.wait_for(self.bot.run(), timeout=2)

        self.assertEqual(events, ["/register"])

    async def test_resend_message_copies_a_stored_text_message_to_another_chat(self):
        await self.bot.mock.receive_text(
            chat_id=CHAT_ID,
            sender_id=USER_ID,
            text="copy this message",
            message_id=MESSAGE_ID,
        )

        await self.bot.resend_message(
            MESSAGE_ID,
            CHAT_ID,
            "g" + "7" * 31,
        )

        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "sendMessage")
        self.assertEqual(sent["data"]["chat_id"], "g" + "7" * 31)
        self.assertEqual(sent["data"]["text"], "copy this message")

    async def test_version_botapi_returns_a_string(self):
        version = await self.bot.version_botapi()

        self.assertIsInstance(version, str)
        self.assertTrue(version)

    async def test_update_endpoint_sends_the_requested_public_endpoint(self):
        endpoint = "https://example.test/rubika-updates"
        await self.bot.update_endpoint(endpoint, "ReceiveUpdate")

        request = self.bot.mock.requests[-1]
        self.assertEqual(request["data"]["url"], endpoint)
        self.assertEqual(request["data"]["type"], "ReceiveUpdate")

    async def test_from_config_accepts_a_json_file(self):
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "client.json"
            config_path.write_text(
                json.dumps(
                    {
                        "name_session": "config-file-client",
                        "token": "test-token",
                        "dry_run": True,
                    }
                ),
                encoding="utf-8",
            )

            configured = await Client.from_config(str(config_path))

        self.assertIsInstance(configured, Client)
        self.assertEqual(configured.name_session, "config-file-client")
        self.assertEqual(configured.token, "test-token")
        self.assertEqual(configured.token, "test-token")

    async def test_main_parse_mode_applies_to_subsequent_default_sends(self):
        await self.bot.set_main_parse_mode("HTML")
        await self.bot.send_text(CHAT_ID, "<b>HTML text</b>")

        sent = self.bot.mock.last_sent
        self.assertEqual(sent["method"], "sendMessage")
        self.assertEqual(sent["data"]["text"], "HTML text")
        self.assertEqual(sent["data"]["metadata"]["meta_data_parts"][0]["type"], "Bold")


if __name__ == "__main__":
    unittest.main()

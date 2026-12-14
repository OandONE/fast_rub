import unittest
from fast_rub import Client, LoggingConfig


class ClientChatsApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client("chats-api-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_get_me_and_get_chat_use_mock_responses(self):
        me = await self.bot.get_me()
        self.assertTrue(me.bot_id)
        chat_id = "g" + "2" * 31
        self.bot.mock.add_chat(chat_id, title="Team")
        chat = await self.bot.get_chat(chat_id)
        self.assertEqual(chat.chat_id, chat_id)
        self.assertEqual(chat.title, "Team")

    async def test_get_chat_rejects_malformed_identifier(self):
        with self.assertRaises(ValueError):
            await self.bot.get_chat("not-a-chat-id")

    async def test_command_list_set_and_delete(self):
        await self.bot.add_commands("/start", "Start bot")
        self.assertEqual(self.bot.list_commands, [{"command": "start", "description": "Start bot"}])
        await self.bot.set_commands()
        self.assertEqual(self.bot.mock.requests[-1]["method"], "setCommands")
        await self.bot.delete_commands()
        self.assertEqual(self.bot.list_commands, [])
        self.assertEqual(self.bot.mock.requests[-1]["data"]["bot_commands"], [])

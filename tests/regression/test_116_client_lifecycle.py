import unittest
from fast_rub import Client, filters


class ClientLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_start_initializes_mock_transport_and_preserves_handlers(self):
        bot = Client("lifecycle-test", dry_run=True)
        @bot.on_message(filters.text("hi"))
        async def handler(_):
            pass

        await bot.start()
        try:
            self.assertTrue(bot._is_started)
            self.assertIs(bot.network, bot.mock)
            self.assertTrue(bot._fetch_messages_polling)
            self.assertEqual(bot.session.token, bot.token)
        finally:
            await bot.close()

    async def test_async_context_manager_closes_mock_network(self):
        bot = Client("context-test", dry_run=True)
        async with bot as active:
            self.assertIs(active, bot)
            self.assertFalse(bot.mock._closed)
        self.assertTrue(bot.mock._closed)

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from fast_rub import Client, filters, LoggingConfig


class ClientLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_start_initializes_mock_transport_and_preserves_handlers(self):
        bot = Client("lifecycle-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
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

    async def test_close_stops_configured_webhook_server(self):
        bot = Client("webhook-close-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
        await bot.start()
        webhook_server = SimpleNamespace(stop=AsyncMock())
        bot._webhook_server = webhook_server

        await bot.close()

        webhook_server.stop.assert_awaited_once_with()

    async def test_async_context_manager_closes_mock_network(self):
        bot = Client("context-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
        async with bot as active:
            self.assertIs(active, bot)
            self.assertFalse(bot.mock._closed)
        self.assertTrue(bot.mock._closed)

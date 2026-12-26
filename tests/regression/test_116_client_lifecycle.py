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

    async def test_shutdown_and_closed_hooks_run_on_opposite_sides_of_cleanup(self):
        bot = Client("lifecycle-hooks-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
        await bot.start()

        events = []
        shutdown_state = []
        closed_state = []
        stats = SimpleNamespace(close=AsyncMock(side_effect=lambda: events.append("stats")))
        bot.stats = stats
        original_network_close = bot.network.close
        original_session_close = bot.session.close

        async def close_network():
            events.append("network")
            await original_network_close()

        async def close_session():
            events.append("session")
            await original_session_close()

        bot.network.close = close_network
        bot.session.close = close_session

        @bot.on_shutdown()
        async def before_cleanup():
            events.append("shutdown")
            shutdown_state.append((
                hasattr(bot, "network"),
                hasattr(bot, "session"),
                bot.stats is stats,
            ))

        @bot.on_closed()
        async def after_cleanup():
            events.append("closed")
            closed_state.append((
                hasattr(bot, "network"),
                hasattr(bot, "session"),
                hasattr(bot, "logger"),
                bot.stats,
            ))

        @bot.on_close()
        async def legacy_after_cleanup():
            events.append("legacy-on-close")

        await bot.close()

        self.assertEqual(events, ["shutdown", "stats", "network", "session", "closed", "legacy-on-close"])
        self.assertEqual(shutdown_state, [(True, True, True)])
        self.assertEqual(closed_state, [(False, False, True, None)])

    async def test_stop_does_not_run_full_shutdown_hooks(self):
        bot = Client("lifecycle-stop-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
        await bot.start()
        events = []

        @bot.on_shutdown()
        async def shutdown():
            events.append("shutdown")

        @bot.on_closed()
        async def closed():
            events.append("closed")

        await bot.stop()

        self.assertEqual(events, [])
        self.assertFalse(bot.mock._closed)
        self.assertTrue(hasattr(bot, "session"))

        await bot.close()

    async def test_lifecycle_hook_errors_do_not_stop_later_hooks(self):
        bot = Client("lifecycle-hook-errors-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
        await bot.start()
        events = []

        @bot.on_shutdown()
        async def failing_shutdown():
            events.append("shutdown-error")
            raise RuntimeError("shutdown callback failed")

        @bot.on_shutdown()
        async def next_shutdown():
            events.append("shutdown-next")

        @bot.on_closed()
        async def failing_closed():
            events.append("closed-error")
            raise RuntimeError("closed callback failed")

        @bot.on_closed()
        async def next_closed():
            events.append("closed-next")

        with self.assertLogs(bot.logger, level="ERROR") as captured:
            await bot.close()

        self.assertEqual(events, ["shutdown-error", "shutdown-next", "closed-error", "closed-next"])
        self.assertTrue(any("on_shutdown error" in record.message for record in captured.records))
        self.assertTrue(any("on_closed error" in record.message for record in captured.records))

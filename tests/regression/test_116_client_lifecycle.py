import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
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
        bot.scheduler = SimpleNamespace(_tasks=[], cancel_all=lambda: events.append("scheduler"))
        bot._background = SimpleNamespace(_tasks=[], cancel_all=lambda: events.append("background"))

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

        self.assertEqual(
            events,
            ["scheduler", "background", "shutdown", "stats", "network", "session", "closed", "legacy-on-close"],
        )
        self.assertEqual(shutdown_state, [(True, True, True)])
        self.assertEqual(closed_state, [(False, False, True, None)])

    async def test_stop_from_handler_does_not_cancel_the_current_handler(self):
        bot = Client(
            "lifecycle-stop-from-handler",
            dry_run=True,
            logging_config=LoggingConfig(save_logs=False, view_logs=False),
        )
        await bot.start()

        other_handler_started = asyncio.Event()
        other_handler_cancelled = asyncio.Event()
        current_handler_continued = asyncio.Event()
        current_handler_was_tracked = []

        async def blocking_handler(_update):
            other_handler_started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                other_handler_cancelled.set()
                raise

        async def stopping_handler(_update):
            await other_handler_started.wait()
            current_task = asyncio.current_task()

            await bot.stop()

            # The caller is still registered until its own task finishes.
            current_handler_was_tracked.append(current_task in bot._pending_tasks)
            current_handler_continued.set()

        try:
            bot._schedule_handler(blocking_handler, object())
            bot._schedule_handler(stopping_handler, object())
            scheduled_tasks = tuple(bot._pending_tasks)

            await asyncio.wait_for(
                asyncio.gather(*scheduled_tasks, return_exceptions=True),
                timeout=2,
            )

            self.assertTrue(current_handler_continued.is_set())
            self.assertTrue(other_handler_cancelled.is_set())
            self.assertEqual(current_handler_was_tracked, [True])
            self.assertFalse(bot._pending_tasks)
        finally:
            await bot.close()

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
        self.assertTrue(bot._is_started)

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

    async def test_close_then_start_reinitializes_the_same_client(self):
        bot = Client("lifecycle-restart-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))

        await bot.start()
        first_session = bot.session
        first_network = bot.network
        logger = bot.logger

        @bot.middleware()
        async def middleware(_update, next_handler):
            await next_handler(_update)

        middleware_manager = bot._middleware_manager
        self.assertEqual(middleware_manager.count, 1)

        # start() is idempotent while the Client is already initialized
        await bot.start()
        self.assertIs(bot.session, first_session)
        self.assertIs(bot.network, first_network)

        await bot.close()

        self.assertFalse(bot._is_started)
        self.assertIs(bot.logger, logger)
        self.assertTrue(hasattr(bot, "token"))
        self.assertTrue(hasattr(bot, "name_session"))
        self.assertTrue(hasattr(bot, "base_urls"))
        self.assertFalse(hasattr(bot, "network"))
        self.assertFalse(hasattr(bot, "session"))

        await bot.start()
        try:
            self.assertTrue(bot._is_started)
            self.assertIs(bot.network, bot.mock)
            self.assertFalse(bot.mock._closed)
            self.assertIsNot(bot.session, first_session)
            self.assertIs(bot.logger, logger)
            self.assertIs(bot._middleware_manager, middleware_manager)
            self.assertEqual(bot._middleware_manager.count, 1)
        finally:
            await bot.close()

    async def test_real_client_recreates_session_and_network_after_close(self):
        bot = Client(
            "lifecycle-real-restart-test",
            logging_config=LoggingConfig(save_logs=False, view_logs=False),
        )
        sessions = []
        networks = []

        def make_session(index):
            session = SimpleNamespace(
                token=f"token-{index}",
                time_out=60.0,
                user_agent="FastRub-Test",
                save_logs=False,
                view_logs=False,
                offset_id="",
                save_offset_id=True,
                close=AsyncMock(),
            )
            sessions.append(session)
            return session

        def make_network(**_kwargs):
            network = SimpleNamespace(start=AsyncMock(), close=AsyncMock())
            networks.append(network)
            return network

        open_session = AsyncMock(side_effect=lambda **_kwargs: make_session(len(sessions) + 1))
        with (
            patch("fast_rub.core.client.lifecycle.Session.open", new=open_session),
            patch("fast_rub.core.client.lifecycle.Network", side_effect=make_network),
        ):
            await bot.start()
            first_session = bot.session
            first_network = bot.network
            self.assertIs(first_session, sessions[0])
            self.assertIs(first_network, networks[0])
            await bot.close()

            await bot.start()
            try:
                self.assertIs(bot.session, sessions[1])
                self.assertIs(bot.network, networks[1])
                self.assertIsNot(bot.session, first_session)
                self.assertIsNot(bot.network, first_network)
                self.assertEqual(open_session.await_count, 2)
                self.assertEqual(len(networks), 2)
            finally:
                await bot.close()

    async def test_session_open_failure_keeps_client_unstarted_and_skips_shutdown_hooks(self):
        bot = Client("lifecycle-session-open-failure", logging_config=LoggingConfig(save_logs=False, view_logs=False))
        events = []

        @bot.on_shutdown()
        async def shutdown():
            events.append("shutdown")

        @bot.on_closed()
        async def closed():
            events.append("closed")

        logger = bot.logger
        bot._process_after_run = AsyncMock()
        with patch(
            "fast_rub.core.client.lifecycle.Session.open",
            new_callable=AsyncMock,
            side_effect=RuntimeError("session open failed"),
        ):
            with self.assertRaisesRegex(RuntimeError, "session open failed"):
                await bot.run()

        bot._process_after_run.assert_not_awaited()
        self.assertFalse(bot._is_started)
        self.assertFalse(bot._is_starting)
        self.assertFalse(bot._running)
        self.assertFalse(hasattr(bot, "network"))
        self.assertFalse(hasattr(bot, "session"))
        self.assertIs(bot.logger, logger)
        self.assertEqual(events, [])

    async def test_startup_error_is_not_replaced_by_partial_cleanup_error(self):
        bot = Client("lifecycle-startup-cleanup-error", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
        bot._process_on_ready = AsyncMock(side_effect=RuntimeError("ready hook failed"))
        bot.mock.close = AsyncMock(side_effect=RuntimeError("mock cleanup failed"))

        with self.assertRaisesRegex(RuntimeError, "ready hook failed"):
            await bot.start()

        self.assertFalse(bot._is_started)
        self.assertFalse(bot._is_starting)
        self.assertFalse(hasattr(bot, "network"))
        self.assertFalse(hasattr(bot, "session"))
        bot.mock.close.assert_awaited_once_with()

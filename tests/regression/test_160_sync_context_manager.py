import unittest

from fast_rub import Client, LoggingConfig


def make_client(name: str) -> Client:
    return Client(
        name,
        dry_run=True,
        logging_config=LoggingConfig(save_logs=False, view_logs=False),
    )


class SyncClientContextManagerTests(unittest.TestCase):
    def test_sync_context_manager_waits_for_start_and_close(self):
        bot = make_client("sync-context-manager-test")

        with bot as active:
            self.assertIs(active, bot)
            self.assertTrue(bot._is_started)
            self.assertFalse(bot.mock._closed)

        self.assertFalse(bot._is_started)
        self.assertTrue(bot.mock._closed)


class SyncClientContextManagerInAsyncLoopTests(unittest.IsolatedAsyncioTestCase):
    async def test_sync_enter_rejects_running_event_loop_before_starting(self):
        bot = make_client("sync-context-manager-enter-in-async-test")

        with self.assertRaisesRegex(RuntimeError, "use 'async with' instead"):
            bot.__enter__()

        self.assertFalse(bot._is_started)
        self.assertFalse(bot.mock._closed)

    async def test_sync_exit_rejects_running_event_loop_before_closing(self):
        bot = make_client("sync-context-manager-exit-in-async-test")
        await bot.start()

        try:
            with self.assertRaisesRegex(RuntimeError, "use 'async with' instead"):
                bot.__exit__(None, None, None)

            self.assertTrue(bot._is_started)
            self.assertFalse(bot.mock._closed)
        finally:
            await bot.close()

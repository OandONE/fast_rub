import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from fast_rub import Client, LoggingConfig


class StatsLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_stop_keeps_stats_available_until_full_close(self):
        with tempfile.TemporaryDirectory() as directory:
            bot = Client(
                "stats-lifecycle-test",
                dry_run=True,
                enable_stats=True,
                stats_db_path=str(Path(directory) / "stats.db"),
                logging_config=LoggingConfig(save_logs=False, view_logs=False),
            )

            await bot.start()
            stats = bot.stats
            self.assertIsNotNone(stats)

            try:
                await bot.stop()

                # stop() pauses receivers without destroying shared runtime resources.
                self.assertIs(bot.stats, stats)
                self.assertIsNotNone(stats._db)

                # start() is idempotent while the Client remains initialized.
                await bot.start()
                self.assertIs(bot.stats, stats)

                await stats.track(SimpleNamespace(chat_id="g" + "1" * 31))
                summary = await stats.get_summary()
                self.assertEqual(summary["total_chats"], 1)
                self.assertEqual(summary["total_messages"], 1)
            finally:
                await bot.close()

            self.assertIsNone(bot.stats)
            self.assertIsNone(stats._db)


if __name__ == "__main__":
    unittest.main()

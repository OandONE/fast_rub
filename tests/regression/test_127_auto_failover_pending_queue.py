import asyncio
import unittest
from unittest.mock import patch

from fast_rub import Client, LoggingConfig
from fast_rub.types.auto_failover import AutoFailoverConfig


class AutoFailoverPendingQueueTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client(
            "failover-pending",
            dry_run=True,
            logging_config=LoggingConfig(save_logs=False, view_logs=False),
        )
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_pending_timer_is_not_reset_and_falls_back_to_polling(self):
        seen = []

        @self.bot.on_message()
        async def normal_handler(_):
            pass

        @self.bot.failover_on_message(
            config=AutoFailoverConfig(
                check_interval=1,
                failure_timeout=2,
                recovery_successes=2,
            )
        )
        async def failover_handler(update):
            seen.append(update.new_message.text)

        info = self.bot._message_handlers_failover[0]
        raw = self.bot.mock.build_text_update(text="pending")
        key = self.bot._auto_failover_update_key(raw)

        with patch("fast_rub.core.client.updates.time.monotonic", return_value=100):
            await self.bot._queue_or_dispatch_polling_update(raw)
        created_at = info["_auto_failover_pending"][key][0]

        with patch("fast_rub.core.client.updates.time.monotonic", return_value=101):
            await self.bot._queue_or_dispatch_polling_update(raw)
        self.assertEqual(info["_auto_failover_pending"][key][0], created_at)
        self.assertEqual(info["active_source"], "webhook")

        with patch("fast_rub.core.client.updates.time.monotonic", return_value=102):
            await self.bot._flush_auto_failover_pending()
        await asyncio.gather(*self.bot._pending_tasks)

        self.assertEqual(info["active_source"], "polling")
        self.assertEqual(info["_auto_failover_pending"], {})
        self.assertEqual(seen, ["pending"])

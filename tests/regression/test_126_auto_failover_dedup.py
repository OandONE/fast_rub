import asyncio
import unittest

from fast_rub import Client, LoggingConfig
from fast_rub.types.auto_failover import AutoFailoverConfig


class AutoFailoverDedupTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client(
            "failover-dedup",
            dry_run=True,
            logging_config=LoggingConfig(save_logs=False, view_logs=False),
        )
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_same_update_is_dispatched_once(self):
        seen = []

        @self.bot.failover_on_message(
            config=AutoFailoverConfig(
                check_interval=1,
                failure_timeout=5,
                recovery_successes=2,
            )
        )
        async def handler(update):
            seen.append(update.new_message.text)

        info = self.bot._message_handlers_failover[0]
        self.assertEqual(info["active_source"], "webhook")
        raw = self.bot.mock.build_text_update(text="once")

        await self.bot._dispatch_auto_failover_update(
            raw, [info], "webhook", normal_pipeline_ran=True
        )
        await self.bot._dispatch_auto_failover_update(
            raw, [info], "polling", normal_pipeline_ran=True
        )
        await asyncio.gather(*self.bot._pending_tasks)

        self.assertEqual(seen, ["once"])
        self.assertEqual(len(info["_auto_failover_seen"]), 1)

    async def test_conversation_consumed_update_is_not_dispatched(self):
        seen = []

        @self.bot.failover_on_message()
        async def handler(update):
            seen.append(update.new_message.text)

        info = self.bot._message_handlers_failover[0]
        raw = self.bot.mock.build_text_update(text="conversation")
        key = self.bot._auto_failover_update_key(raw)
        self.bot._remember_conversation_consumed(key)

        await self.bot._dispatch_auto_failover_update(
            raw, [info], "webhook", normal_pipeline_ran=True
        )
        self.assertEqual(seen, [])

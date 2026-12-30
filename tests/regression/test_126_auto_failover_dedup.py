import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from fast_rub import Client, Conversation, LoggingConfig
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

    async def _poll_once(self, raw):
        # Use get_updates itself: Polling wraps nested fields in props, Webhook doesn't.
        self.bot.mock.enqueue_raw(raw)

        def stop_after_batch():
            self.bot._running = False
            return 0

        with (
            patch.object(self.bot, "_webhook_server"),
            patch.object(self.bot, "_auto_failover_check_interval", side_effect=stop_after_batch),
        ):
            self.bot._running = True
            await self.bot._process_messages_polling()

    async def test_polling_and_failover_share_storage_in_both_orders(self):
        seen = []
        self.bot.enable_stats = True
        self.bot.stats = AsyncMock()
        self.bot.keeper_messages_db = 10
        self.bot.messages_db.append = AsyncMock()

        @self.bot.on_message()
        async def polling(update):
            seen.append(("polling", update.new_message.text))

        @self.bot.failover_on_message()
        async def failover(update):
            seen.append(("failover", update.new_message.text))

        for first in ("polling", "webhook"):
            raw = self.bot.mock.build_text_update(text=first)
            if first == "polling":
                await self._poll_once(raw)
            await self.bot._process_webhook_push(raw, "message")
            if first == "webhook":
                await self._poll_once(raw)

        await asyncio.gather(*self.bot._pending_tasks)
        self.assertCountEqual(seen, [
            (handler, first)
            for handler in ("polling", "failover")
            for first in ("polling", "webhook")
        ])
        self.assertEqual([u.new_message.text for u in self.bot.messages], ["polling", "webhook"])
        self.assertEqual(self.bot.stats.track.await_count, 2)
        self.assertEqual(self.bot.messages_db.append.await_count, 2)

    async def test_webhook_then_polling_does_not_advance_conversation_twice(self):
        steps = []
        conversation = Conversation("register")

        @conversation.entry(commands=["/register"])
        async def start(update, data):
            steps.append("start")
            return "name"

        @conversation.state("name")
        async def name(update, data):
            steps.append(update.new_message.text)
            return Conversation.END

        self.bot.add_conversation(conversation)
        self.bot.on_message()(AsyncMock())
        self.bot.failover_on_message()(AsyncMock())
        raw = self.bot.mock.build_text_update(text="/register")
        await self.bot._process_webhook_push(raw, "message")
        await self._poll_once(raw)
        self.assertEqual(steps, ["start"])
        reply = self.bot.mock.build_text_update(chat_id=raw["chat_id"], text="Ali")
        await self._poll_once(reply)
        self.assertEqual(steps, ["start", "Ali"])

    async def test_concurrent_delivery_waits_for_conversation_decision(self):
        entered = asyncio.Event()
        release = asyncio.Event()

        async def consume(update, client):
            entered.set()
            await release.wait()
            return True

        self.bot._conversation_manager.handle = AsyncMock(side_effect=consume)
        handler = AsyncMock()
        self.bot.on_message()(handler)
        self.bot.failover_on_message()(handler)
        raw = self.bot.mock.build_text_update(text="concurrent")
        polling = asyncio.create_task(self._poll_once(raw))
        await asyncio.wait_for(entered.wait(), timeout=1)
        webhook = asyncio.create_task(self.bot._process_webhook_push(raw, "message"))
        await asyncio.sleep(0)
        release.set()
        await asyncio.wait_for(asyncio.gather(polling, webhook), timeout=1)
        await asyncio.gather(*self.bot._pending_tasks)
        self.bot._conversation_manager.handle.assert_awaited_once()
        handler.assert_not_awaited()
        self.assertFalse(self.bot._message_handlers_failover[0]["_auto_failover_pending"])

    async def test_webhook_handler_and_polling_fallback_each_receive_one_copy(self):
        normal = AsyncMock()
        failover = AsyncMock()
        self.bot.on_message_updates()(normal)
        self.bot.failover_on_message()(failover)
        self.bot._message_handlers_failover[0]["active_source"] = "polling"
        raw = self.bot.mock.build_text_update(text="fallback")
        await self._poll_once(raw)
        await self.bot._process_webhook_push(raw, "message")
        await self.bot._process_webhook_push(raw, "message")
        await asyncio.gather(*self.bot._pending_tasks)
        normal.assert_awaited_once()
        failover.assert_awaited_once()
        self.assertEqual(len(self.bot.messages), 1)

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

"""Polling startup, delayed deliveries and offset persistence."""

import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, call, patch

import httpx2

from fast_rub import Client, LoggingConfig, PollingConfig


def client(**options):
    return Client(
        "polling-delivery", dry_run=True,
        logging_config=LoggingConfig(save_logs=False, view_logs=False), **options,
    )


class PollingDeliveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_opt_in_keeps_first_page_and_delayed_updates(self):
        bot = client(offset_id="100", drop_pending_updates=False)
        self.assertFalse(bot.drop_pending_updates)
        self.assertIsNone(bot.max_update_age)
        bot.mock.enqueue_text(text="delayed", time="1")
        del bot.mock.enqueue_text(text="no timestamp")["new_message"]["time"]
        seen = []

        @bot.on_message()
        async def receive(update):
            seen.append(update.new_message.text)
            if len(seen) == 2:
                await bot.stop()

        await asyncio.wait_for(bot.run(), 2)
        self.assertCountEqual(seen, ["delayed", "no timestamp"])
        self.assertEqual(bot.mock.requests[0]["data"]["offset_id"], "100")
        self.assertIsNone(bot.next_offset_id_get_message)

    async def test_opt_in_age_limit_and_unknown_timestamps(self):
        bot = client(max_update_age=5, drop_pending_updates=False)
        bot.mock.enqueue_text(text="expired", time=94)
        bot.mock.enqueue_text(text="boundary", time="95")
        bot.mock.enqueue_text(text="invalid", time="unknown")
        bot.mock.enqueue_text(text="fresh", time=96)
        deleted = bot.mock.enqueue_deleted("chat", "123")
        deleted.pop("new_message")
        deleted["update_time"] = 99
        seen = []

        @bot.on_all_message()
        async def receive(update):
            seen.append(update.removed_message_id or update.new_message.text)
            if len(seen) == 3:
                await bot.stop()

        with patch("fast_rub.core.client.updates.time.time", return_value=100):
            await asyncio.wait_for(bot.run(), 2)
        self.assertCountEqual(seen, ["invalid", "fresh", "123"])
        self.assertEqual([u.new_message.text for u in bot.messages], ["invalid", "fresh"])

    async def test_startup_paginates_and_keeps_live_part_of_boundary_page(self):
        bot = client(polling_config=PollingConfig(offset_id="a"))
        self.assertTrue(bot.drop_pending_updates)
        old = bot.mock.build_text_update(text="pending", time=50)
        live = bot.mock.build_text_update(text="during startup", time=100)
        late = bot.mock.build_text_update(text="after reconnect", time=40)
        bot.get_updates = AsyncMock(side_effect=[
            {"updates": [old] * 100, "next_offset_id": "b"},
            {"updates": [old, live], "next_offset_id": "c"},
            httpx2.ReadError("disconnected"),
            {"updates": [late], "next_offset_id": "d"},
        ])
        seen = []
        offsets = []

        @bot.on_run()
        async def ready():
            offsets.append(bot.session.offset_id)

        @bot.on_message()
        async def receive(update):
            seen.append(update.new_message.text)
            if update.new_message.text == "after reconnect":
                await bot.stop()

        @bot.after_run()
        async def stopped():
            offsets.append(bot.session.offset_id)

        sleep = asyncio.sleep
        with (
            patch("fast_rub.core.client.lifecycle.time.time", return_value=100.5),
            patch("fast_rub.core.client.updates.asyncio.sleep", new=lambda _: sleep(0)),
        ):
            await asyncio.wait_for(bot.run(), 2)
        self.assertEqual(seen, ["during startup", "after reconnect"])
        self.assertEqual(offsets, ["b", "d"])
        self.assertEqual(bot.get_updates.await_args_list, [
            call(limit=100, offset_id=k) for k in ("a", "b", "c", "c")
        ])

    async def test_startup_stops_at_empty_page_and_does_not_drop_on_run(self):
        bot = client(save_offset_id=False)
        bot.mock.enqueue_text(text="pending", time=1)
        seen = []

        @bot.on_run()
        async def enqueue():
            bot.mock.enqueue_text(text="delayed", time=1)

        @bot.on_message()
        async def receive(update):
            seen.append((update.new_message.text, bot.session.offset_id))
            await bot.stop()

        await asyncio.wait_for(bot.run(), 2)
        self.assertEqual(seen, [("delayed", "")])
        self.assertNotEqual(bot.next_offset_id, "")

    async def test_webhook_only_does_not_consume_polling_queue(self):
        async with client(drop_pending_updates=True) as bot:
            bot.on_message_updates()(AsyncMock())
            server = SimpleNamespace(start=AsyncMock(), stop=AsyncMock())
            bot.get_updates = AsyncMock()
            bot._running = False
            with patch.object(bot, "_webhook_server", server):
                await bot._run_all()
            bot.get_updates.assert_not_awaited()

    async def test_resume_from_saved_offset_delivers_six_second_old_message(self):
        with tempfile.TemporaryDirectory() as directory, patch(
            "fast_rub.core.client.lifecycle.Network", return_value=AsyncMock()
        ):
            name = str(Path(directory) / "session")
            async with Client(name, token="test-token") as original:
                await original._advance_polling_offset("101")

            bot = Client(name, drop_pending_updates=False)
            delayed = bot.mock.build_text_update(text="delayed", time="94")
            bot.get_updates = AsyncMock(return_value={"updates": [delayed], "next_offset_id": "102"})
            seen = []

            @bot.on_message()
            async def receive(update):
                seen.append(update.new_message.text)
                await bot.stop()

            with patch("fast_rub.core.client.updates.time.time", return_value=100):
                await asyncio.wait_for(bot.run(), 2)
            self.assertEqual(seen, ["delayed"])
            bot.get_updates.assert_awaited_once_with(limit=100, offset_id="101")
            async with Client(name) as reopened:
                self.assertEqual(reopened.next_offset_id, "102")

    async def test_failed_save_preserves_both_offsets(self):
        async with client(offset_id="before") as bot:
            bot.session.save = AsyncMock(side_effect=OSError("disk full"))
            with self.assertRaises(OSError):
                await bot._advance_polling_offset("after")
            self.assertEqual(bot.next_offset_id, "before")
            self.assertEqual(bot.session.offset_id, "before")

    async def test_config_validation_and_precedence(self):
        for age in (0, -1, float("inf"), float("nan")):
            with self.subTest(age=age), self.assertRaises(ValueError):
                client(max_update_age=age)
        with self.assertRaises(TypeError):
            PollingConfig(max_update_age=True)
        with self.assertRaises(TypeError):
            client(drop_pending_updates="false")
        bot = await Client.from_config({
            "name_session": "polling-json", "dry_run": True, "max_update_age": 0,
            "polling_config": {"max_update_age": 2.5, "drop_pending_updates": False},
        })
        self.assertEqual(bot.max_update_age, 2.5)
        self.assertFalse(bot.drop_pending_updates)

    async def test_default_without_session_skips_history_including_undated_events(self):
        bot = client()
        self.assertTrue(bot.drop_pending_updates)
        self.assertIsNone(bot.max_update_age)
        old = bot.mock.build_text_update(text="/old", time=1)
        undated = bot.mock.build_text_update(text="unknown")
        del undated["new_message"]["time"]
        delayed = bot.mock.build_text_update(text="live", time=94)
        bot.get_updates = AsyncMock(side_effect=[
            {"updates": [undated] + [old] * 99, "next_offset_id": "100"},
            {"updates": [old] * 100, "next_offset_id": "200"},
            {"updates": [], "next_offset_id": "200"},
            {"updates": [delayed], "next_offset_id": "201"},
        ])
        seen = []

        @bot.on_message()
        async def receive(update):
            seen.append(update.new_message.text)
            if update.new_message.text == "live":
                await bot.stop()

        with patch("fast_rub.core.client.lifecycle.time.time", return_value=100):
            await asyncio.wait_for(bot.run(), 2)
        self.assertEqual(seen, ["live"])
        self.assertEqual([m.new_message.text for m in bot.messages], ["live"])
        self.assertEqual(bot.get_updates.await_args_list, [
            call(limit=100, offset_id=k) for k in ("", "100", "200", "200")
        ])
        self.assertEqual(bot.next_offset_id, "201")

    async def test_stalled_offset_does_not_replay_history(self):
        bot = client(offset_id="stuck")
        old = bot.mock.build_text_update(text="old", time=1)
        bot.get_updates = AsyncMock(return_value={"updates": [old], "next_offset_id": "stuck"})
        handler = AsyncMock()
        bot.on_message()(handler)
        with self.assertRaisesRegex(RuntimeError, "offset did not advance"):
            await asyncio.wait_for(bot.run(), 2)
        handler.assert_not_awaited()
        bot.get_updates.assert_awaited_once()

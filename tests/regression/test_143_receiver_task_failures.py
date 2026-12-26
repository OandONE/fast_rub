import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fast_rub import Client, LoggingConfig


class ReceiverTaskFailureTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client(
            "receiver-task-failures",
            dry_run=True,
            logging_config=LoggingConfig(save_logs=False, view_logs=False),
        )
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_run_all_propagates_receiver_failure_and_cancels_peer(self):
        self.bot._running = True
        polling_started = asyncio.Event()
        polling_cancelled = asyncio.Event()

        async def webhook_receiver():
            await polling_started.wait()
            raise RuntimeError("webhook receiver failed")

        async def polling_receiver():
            polling_started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                polling_cancelled.set()
                raise

        self.bot._webhook_server = SimpleNamespace(
            start=webhook_receiver,
            stop=AsyncMock(),
        )
        self.bot._message_handlers_webhook = [{}]
        self.bot._message_handlers_polling = [{}]
        self.bot._fetch_messages_polling = True
        self.bot.get_updates = AsyncMock(return_value={"next_offset_id": ""})
        self.bot._process_on_run = AsyncMock()
        self.bot._process_messages_polling = polling_receiver

        with self.assertRaisesRegex(RuntimeError, "webhook receiver failed"):
            await asyncio.wait_for(self.bot._run_all(), timeout=1)

        self.assertTrue(polling_cancelled.is_set())

    async def test_webhook_failure_keeps_polling_alive_with_auto_failover(self):
        self.bot._running = True
        polling_started = asyncio.Event()
        allow_polling_to_stop = asyncio.Event()

        async def webhook_receiver():
            raise RuntimeError("webhook receiver failed")

        async def polling_receiver():
            polling_started.set()
            await allow_polling_to_stop.wait()

        supervisor = asyncio.create_task(
            self.bot._run_receiver_tasks(
                [
                    ("webhook", webhook_receiver),
                    ("polling", polling_receiver),
                ],
                auto_failover_enabled=True,
            )
        )

        await asyncio.wait_for(polling_started.wait(), timeout=1)
        await asyncio.sleep(0)
        self.assertFalse(supervisor.done())

        self.bot._running = False
        allow_polling_to_stop.set()
        await asyncio.wait_for(supervisor, timeout=1)

    async def test_polling_failure_switches_failover_handlers_to_webhook(self):
        self.bot._running = True
        pending_message = {"type": "NewMessage", "id": "pending"}
        info = {
            "active_source": "polling",
            "_auto_failover_recovery_streak": 3,
            "_auto_failover_pending": {
                "pending-key": (1, pending_message, False),
            },
        }
        self.bot._message_handlers_failover.append(info)
        dispatch_pending = AsyncMock()
        webhook_started = asyncio.Event()
        allow_webhook_to_stop = asyncio.Event()

        async def polling_receiver():
            raise RuntimeError("polling receiver failed")

        async def webhook_receiver():
            webhook_started.set()
            await allow_webhook_to_stop.wait()

        with patch.object(
            self.bot,
            "_dispatch_auto_failover_update",
            new=dispatch_pending,
        ):
            supervisor = asyncio.create_task(
                self.bot._run_receiver_tasks(
                    [
                        ("polling", polling_receiver),
                        ("webhook", webhook_receiver),
                    ],
                    auto_failover_enabled=True,
                )
            )

            await asyncio.wait_for(webhook_started.wait(), timeout=1)
            await asyncio.sleep(0)
            await asyncio.sleep(0)

            self.assertEqual(info["active_source"], "webhook")
            self.assertEqual(info["_auto_failover_recovery_streak"], 0)
            self.assertEqual(info["_auto_failover_pending"], {})
            dispatch_pending.assert_awaited_once_with(
                pending_message,
                [info],
                "polling",
                normal_pipeline_ran=False,
            )

            self.bot._running = False
            allow_webhook_to_stop.set()
            await asyncio.wait_for(supervisor, timeout=1)

    async def test_auto_failover_raises_when_both_receivers_fail(self):
        self.bot._running = True

        async def webhook_receiver():
            await asyncio.sleep(0)
            raise RuntimeError("webhook receiver failed")

        async def polling_receiver():
            await asyncio.sleep(0)
            raise RuntimeError("polling receiver failed")

        with self.assertRaisesRegex(RuntimeError, "receiver failed"):
            await asyncio.wait_for(
                self.bot._run_receiver_tasks(
                    [
                        ("webhook", webhook_receiver),
                        ("polling", polling_receiver),
                    ],
                    auto_failover_enabled=True,
                ),
                timeout=1,
            )

    async def test_unexpected_normal_return_is_treated_as_receiver_failure(self):
        self.bot._running = True
        polling_started = asyncio.Event()
        polling_cancelled = asyncio.Event()

        async def webhook_receiver():
            await polling_started.wait()

        async def polling_receiver():
            polling_started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                polling_cancelled.set()
                raise

        with self.assertRaisesRegex(
            RuntimeError,
            "webhook receiver task stopped unexpectedly",
        ):
            await asyncio.wait_for(
                self.bot._run_receiver_tasks(
                    [
                        ("webhook", webhook_receiver),
                        ("polling", polling_receiver),
                    ],
                    auto_failover_enabled=False,
                ),
                timeout=1,
            )

        self.assertTrue(polling_cancelled.is_set())

    async def test_cancelling_supervisor_cancels_all_receiver_tasks(self):
        self.bot._running = True
        receivers_started = 0
        all_started = asyncio.Event()
        cancelled = []

        async def receiver(name):
            nonlocal receivers_started
            receivers_started += 1
            if receivers_started == 2:
                all_started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled.append(name)
                raise

        supervisor = asyncio.create_task(
            self.bot._run_receiver_tasks(
                [
                    ("webhook", lambda: receiver("webhook")),
                    ("polling", lambda: receiver("polling")),
                ],
                auto_failover_enabled=False,
            )
        )
        await asyncio.wait_for(all_started.wait(), timeout=1)

        supervisor.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await asyncio.wait_for(supervisor, timeout=1)

        self.assertCountEqual(cancelled, ["webhook", "polling"])

    async def test_receivers_can_stop_normally_after_client_is_stopping(self):
        self.bot._running = True
        allow_stop = asyncio.Event()

        async def receiver():
            await allow_stop.wait()

        supervisor = asyncio.create_task(
            self.bot._run_receiver_tasks(
                [("webhook", receiver), ("polling", receiver)],
                auto_failover_enabled=False,
            )
        )
        await asyncio.sleep(0)
        self.bot._running = False
        allow_stop.set()

        await asyncio.wait_for(supervisor, timeout=1)


if __name__ == "__main__":
    unittest.main()

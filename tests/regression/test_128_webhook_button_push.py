import asyncio
import unittest

from fast_rub import Client, LoggingConfig
from fast_rub.utils.inline_filters import button_id


class WebhookButtonPushTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client(
            "button-webhook",
            dry_run=True,
            logging_config=LoggingConfig(save_logs=False, view_logs=False),
        )
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_webhook_button_push_runs_only_matching_handler(self):
        seen = []

        @self.bot.on_button(button_id("confirm"))
        async def handler(update):
            seen.append((update.button_id, update.text))

        ignored = self.bot.mock.build_button_update(button_id="cancel")
        accepted = self.bot.mock.build_button_update(
            button_id="confirm", text="Yes"
        )
        await self.bot._process_button_push(ignored)
        await self.bot._process_button_push(accepted)
        await asyncio.gather(*self.bot._pending_tasks)

        self.assertEqual(seen, [("confirm", "Yes")])

    async def test_button_push_accepts_batches(self):
        seen = []

        @self.bot.on_button()
        async def handler(update):
            seen.append(update.button_id)

        batch = [
            self.bot.mock.build_button_update(button_id="one"),
            self.bot.mock.build_button_update(button_id="two"),
        ]
        await self.bot._process_button_push(batch)
        await asyncio.gather(*self.bot._pending_tasks)
        self.assertEqual(seen, ["one", "two"])

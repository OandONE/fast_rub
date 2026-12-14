import asyncio
import unittest
from fast_rub import Client, LoggingConfig


class WebhookPushPipelineTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client("webhook-pipeline-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_webhook_push_dispatches_registered_handler(self):
        seen = []
        async def handler(update):
            seen.append(update.new_message.text)
        info = {
            "handler": handler,
            "filters": None,
            "edited_messages": None,
            "deleted_messages": None,
        }
        self.bot._message_handlers_webhook.append(info)
        raw = self.bot.mock.build_text_update(text="webhook")
        await self.bot._process_webhook_push(raw, "message")
        await asyncio.gather(*self.bot._pending_tasks)
        self.assertEqual(seen, ["webhook"])

    async def test_unsupported_webhook_payload_does_not_dispatch(self):
        seen = []
        async def handler(update):
            seen.append(update.new_message.text)
        self.bot._message_handlers_webhook.append({
            "handler": handler, "filters": None,
            "edited_messages": None, "deleted_messages": None,
        })
        await self.bot._process_webhook_push({"type": "Unknown"}, "message")
        self.assertEqual(seen, [])

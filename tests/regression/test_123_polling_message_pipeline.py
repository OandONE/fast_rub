import asyncio
import unittest
from fast_rub import Client, LoggingConfig


class PollingMessagePipelineTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client("poll-pipeline-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_polling_pipeline_runs_matching_registered_handler(self):
        seen = []
        async def handler(update):
            seen.append(update.new_message.text)
        info = {
            "handler": handler,
            "filters": None,
            "edited_messages": None,
            "deleted_messages": None,
        }
        raw = self.bot.mock.build_text_update(text="pipeline")
        await self.bot._process_message_update(
            message=raw,
            handler_infos=[info],
            deleted_message_type="RemoveMessage",
        )
        await asyncio.gather(*self.bot._pending_tasks)
        self.assertEqual(seen, ["pipeline"])

    async def test_edited_and_deleted_updates_obey_handler_options(self):
        seen = []
        async def all_updates(update):
            seen.append(update.raw_data["type"])
        async def normal_only(update):
            seen.append("normal:" + update.raw_data["type"])
        handlers = [
            {"handler": all_updates, "filters": None, "edited_messages": None, "deleted_messages": None},
            {"handler": normal_only, "filters": None, "edited_messages": False, "deleted_messages": False},
        ]
        edited = self.bot.mock.build_text_update(text="edited", message_type="UpdatedMessage")
        await self.bot._process_message_update(edited, handlers, "RemoveMessage", store_message=False)
        deleted = self.bot.mock.build_deleted_update("g" + "1" * 31, "1" * 19)
        await self.bot._process_message_update(deleted, handlers, "RemoveMessage", store_message=False)
        await asyncio.gather(*self.bot._pending_tasks)
        self.assertIn("UpdatedMessage", seen)
        self.assertIn("RemoveMessage", seen)
        self.assertNotIn("normal:UpdatedMessage", seen)
        self.assertNotIn("normal:RemoveMessage", seen)

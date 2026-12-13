import asyncio
import unittest

from fast_rub import Client, LoggingConfig
from fast_rub.core.forms.data_form_runtime import DataFormRunTime
from fast_rub.core.forms.fields import Number, Text


class DataFormRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client(
            "runtime-form",
            dry_run=True,
            logging_config=LoggingConfig(save_logs=False, view_logs=False),
        )
        await self.bot.start()
        self.chat_id = "g" + "1" * 31
        self.initial_update = await self.bot.mock.receive_text(
            chat_id=self.chat_id, text="/start"
        )

    async def asyncTearDown(self):
        await self.bot.close()

    async def _wait_for_pending(self, form, previous=None):
        for _ in range(100):
            pending = form._pending_update
            if pending is not None and pending is not previous and not pending.done():
                return pending
            await asyncio.sleep(0)
        self.fail("DataFormRunTime did not start waiting for an answer")

    async def test_runtime_form_accepts_answers_and_nested_output(self):
        form = DataFormRunTime(self.initial_update)
        await form.start()
        ask_task = asyncio.create_task(
            form.ask("name", Text("Your name?", min_len=2), into="user.name")
        )
        await self._wait_for_pending(form)
        await self.bot.mock.receive_text(chat_id=self.chat_id, text="Ada")
        self.assertEqual(await ask_task, "Ada")
        self.assertEqual(form.get("user.name"), "Ada")
        result = await form.finish()
        self.assertEqual(result["user"]["name"], "Ada")
        self.assertTrue(form._closed)

    async def test_invalid_answer_retries_then_returns_valid_number(self):
        form = DataFormRunTime(self.initial_update)
        await form.start()
        field = Number("Age?", min=1, max=99, retry=1)
        ask_task = asyncio.create_task(form.ask("age", field))
        first_pending = await self._wait_for_pending(form)
        await self.bot.mock.receive_text(chat_id=self.chat_id, text="zero")
        await self._wait_for_pending(form, previous=first_pending)
        await self.bot.mock.receive_text(chat_id=self.chat_id, text="37")
        self.assertEqual(await ask_task, 37)
        self.assertEqual(form.get("age"), 37)
        await form.finish()

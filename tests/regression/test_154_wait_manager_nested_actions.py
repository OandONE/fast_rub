import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fast_rub import Client, LoggingConfig
from fast_rub.utils.wait_manager import WaitManager


class RecordingWaitManager(WaitManager):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.get_time_calls = []

    async def get_time(self, channel="sending", chat_id=None):
        self.get_time_calls.append((channel, chat_id))
        return await super().get_time(channel=channel, chat_id=chat_id)


class WaitManagerNestedActionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client(
            "wait-manager-nested-test",
            dry_run=True,
            logging_config=LoggingConfig(save_logs=False, view_logs=False),
        )
        await self.bot.start()
        self.bot.wait_manager = RecordingWaitManager(
            low_traffic=0,
            medium_traffic=0,
            low_wait=0.1,
            medium_wait=0.2,
            high_wait=0.25,
            sending=True,
            uploading=True,
            track_after_send=True,
            per_chat=True,
        )

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_base_send_file_manages_wait_once(self):
        chat_id = "g" + "1" * 31
        with patch(
            "fast_rub.core.client._common.asyncio.sleep",
            new_callable=AsyncMock,
        ) as sleep:
            await self.bot.base_send_file(
                chat_id=chat_id,
                file=b"payload",
                name_file="payload.bin",
            )

        self.assertEqual(self.bot.wait_manager.get_time_calls, [("sending", chat_id)])
        self.assertEqual(len(self.bot.wait_manager._traffic["sending"][chat_id]), 1)
        sleep.assert_awaited_once_with(0.25)

    async def test_resend_text_manages_wait_once(self):
        source_chat_id = "g" + "2" * 31
        target_chat_id = "g" + "3" * 31
        message = SimpleNamespace(
            new_message=SimpleNamespace(
                text="message to resend",
                file=SimpleNamespace(file_id=None, file_name=None),
            )
        )
        self.bot.get_message_by_id = AsyncMock(return_value=message)

        with patch(
            "fast_rub.core.client._common.asyncio.sleep",
            new_callable=AsyncMock,
        ) as sleep:
            await self.bot.resend_message(
                message_id="message-id",
                from_chat_id=source_chat_id,
                to_chat_id=target_chat_id,
            )

        self.assertEqual(
            self.bot.wait_manager.get_time_calls,
            [("sending", target_chat_id)],
        )
        self.assertEqual(
            len(self.bot.wait_manager._traffic["sending"][target_chat_id]),
            1,
        )
        sleep.assert_awaited_once_with(0.25)

    async def test_download_file_manages_wait_once(self):
        with patch(
            "fast_rub.core.client.files.asyncio.sleep",
            new_callable=AsyncMock,
        ) as sleep:
            await self.bot.download_file("file-123", "download.bin")

        self.assertEqual(
            self.bot.wait_manager.get_time_calls,
            [("uploading", None)],
        )
        self.assertEqual(len(self.bot.wait_manager._traffic["uploading"]["_global"]), 1)
        sleep.assert_awaited_once_with(0.25)

    async def test_resend_file_manages_download_and_send_once_each(self):
        source_chat_id = "g" + "4" * 31
        target_chat_id = "g" + "5" * 31
        message = SimpleNamespace(
            new_message=SimpleNamespace(
                text=None,
                file=SimpleNamespace(file_id="file-123", file_name="source.bin"),
            )
        )
        self.bot.get_message_by_id = AsyncMock(return_value=message)

        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "source.bin"
            with patch(
                "fast_rub.core.client._common.asyncio.sleep",
                new_callable=AsyncMock,
            ) as sleep:
                await self.bot.resend_message(
                    message_id="message-id",
                    from_chat_id=source_chat_id,
                    to_chat_id=target_chat_id,
                    name_save_file=str(target),
                )

        self.assertEqual(
            self.bot.wait_manager.get_time_calls,
            [("uploading", None), ("sending", target_chat_id)],
        )
        self.assertEqual(len(self.bot.wait_manager._traffic["uploading"]["_global"]), 1)
        self.assertEqual(
            len(self.bot.wait_manager._traffic["sending"][target_chat_id]),
            1,
        )
        self.assertEqual(
            [entry.args for entry in sleep.await_args_list],
            [(0.25,), (0.25,)],
        )

    async def test_download_url_respects_explicit_zero_wait(self):
        with patch(
            "fast_rub.core.client.files.asyncio.sleep",
            new_callable=AsyncMock,
        ) as sleep:
            url = await self.bot.get_download_file_url("file-123", wait_send=0)

        self.assertEqual(url, "mock://download/file-123")
        self.assertEqual(self.bot.wait_manager.get_time_calls, [])
        self.assertEqual(len(self.bot.wait_manager._traffic["uploading"]["_global"]), 1)
        sleep.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()

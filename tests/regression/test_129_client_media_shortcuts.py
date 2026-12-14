import unittest

from fast_rub import Client, LoggingConfig


class ClientMediaShortcutsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client(
            "media-shortcuts",
            dry_run=True,
            logging_config=LoggingConfig(save_logs=False, view_logs=False),
        )
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_media_helpers_use_the_correct_upload_category(self):
        chat_id = "g" + "1" * 31
        cases = [
            ("send_image", "Image", "image.bin"),
            ("send_video", "Video", "video.bin"),
            ("send_voice", "Voice", "voice.bin"),
            ("send_music", "Music", "music.bin"),
            ("send_gif", "Gif", "animation.bin"),
        ]
        for method_name, expected_type, file_name in cases:
            with self.subTest(method=method_name):
                method = getattr(self.bot, method_name)
                result = await method(
                    chat_id=chat_id,
                    **{method_name.removeprefix("send_"): b"media"},
                    name_file=file_name,
                )
                request = next(
                    item for item in reversed(self.bot.mock.requests)
                    if item["method"] == "requestSendFile"
                )
                self.assertEqual(request["data"]["type"], expected_type)
                self.assertEqual(result.type_file, expected_type)
                self.assertEqual(result.size_file, len(b"media"))

    async def test_send_sticker_uses_sticker_api(self):
        result = await self.bot.send_sticker(
            "g" + "1" * 31,
            "sticker-id",
        )
        self.assertEqual(self.bot.mock.last_sent["method"], "sendSticker")
        self.assertEqual(
            self.bot.mock.last_sent["data"]["sticker_id"], "sticker-id"
        )
        self.assertEqual(result.chat_id, "g" + "1" * 31)

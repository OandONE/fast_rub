import unittest
from fast_rub.types.models import Bot

class BotModelTests(unittest.TestCase):
    def setUp(self):
        self.bot = Bot({"bot_id": "b1", "bot_title": "Test", "description": "d", "username": "test", "start_message": "hi", "share_url": "https://rubika.ir/test", "avatar": {"file_id": "f1", "file_name": "a.png", "size": 12}})

    def test_bot_properties_and_avatar_metadata(self):
        self.assertEqual(self.bot.bot_id, "b1")
        self.assertEqual(self.bot.bot_title, "Test")
        self.assertEqual(self.bot.avatar_file_id, "f1")
        self.assertEqual(self.bot.avatar_file_name, "a.png")
        self.assertEqual(self.bot.avatar_size, 12)

    def test_missing_avatar_metadata_is_none(self):
        bot = Bot({"bot_id": "b2", "bot_title": "Empty", "description": "", "username": "", "start_message": "", "share_url": "", "avatar": None})
        self.assertIsNone(bot.avatar_file_id)
        self.assertIsNone(bot.avatar_file_name)
        self.assertIsNone(bot.avatar_size)

import unittest
from fast_rub.types.models import Chat

class ChatModelTests(unittest.TestCase):
    def test_user_and_group_fields(self):
        chat = Chat({"chat_id": "b123", "first_name": "Ada", "last_name": "Lovelace", "username": "ada"})
        self.assertEqual(chat.chat_id, "b123")
        self.assertEqual(chat.first_name, "Ada")
        self.assertEqual(chat.last_name, "Lovelace")
        self.assertEqual(chat.username, "ada")

    def test_missing_optional_fields_are_none(self):
        chat = Chat({"chat_id": "g123", "title": "Group"})
        self.assertEqual(chat.title, "Group")
        self.assertIsNone(chat.user_id)
        self.assertIsNone(chat.username)

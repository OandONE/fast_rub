import unittest
from fast_rub.pyrubi.types.socket.message import Message

class PyrubiMessageModelTests(unittest.TestCase):
    def setUp(self):
        self.raw = {
            "chat_updates": [{"object_guid": "u0-user", "type": "User", "chat": {"count_unseen": 2, "last_message": {"is_mine": True, "time": "123", "author_title": "Ada"}}}],
            "message_updates": [{"action": "NewMessage", "message_id": "m1", "message": {"text": "hello", "type": "Text", "author_type": "User", "author_object_guid": "u0-user"}}],
            "show_notifications": [],
        }
        self.message = Message(self.raw, client=None)

    def test_chat_and_message_properties(self):
        self.assertEqual(self.message.object_guid, "u0-user")
        self.assertEqual(self.message.chat_type, "User")
        self.assertTrue(self.message.is_user)
        self.assertEqual(self.message.count_unseen, 2)
        self.assertTrue(self.message.is_mine)
        self.assertEqual(self.message.message_id, "m1")
        self.assertEqual(self.message.text, "hello")
        self.assertEqual(self.message.message_type, "Text")

    def test_dotted_lookup_and_defaults(self):
        self.assertEqual(self.message["message_updates.0.message.text"], "hello")
        self.assertEqual(self.message.get("missing", "fallback"), "fallback")

import unittest
from types import SimpleNamespace
from fast_rub.utils import Utils

class ConversationKeyTests(unittest.TestCase):
    def test_bot_and_userbot_updates_use_destination_identity(self):
        self.assertEqual(Utils.get_conversation_key(SimpleNamespace(chat_id="g1")), "g1")
        self.assertEqual(Utils.get_conversation_key(SimpleNamespace(object_guid="u1", sender_id="u2")), "u1")

    def test_missing_chat_identity_raises(self):
        with self.assertRaises(AttributeError):
            Utils.get_conversation_key(SimpleNamespace(sender_id="u1"))

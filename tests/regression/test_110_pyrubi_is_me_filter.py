import unittest
from fast_rub.pyrubi.filters import is_me
from fast_rub.pyrubi.types.socket.message import Message

class PyrubiIsMeFilterTests(unittest.TestCase):
    def test_is_me_checks_last_message_flag(self):
        raw = {"chat_updates": [{"chat": {"last_message": {"is_mine": True}}}], "message_updates": [{"message": {}}], "show_notifications": []}
        self.assertTrue(is_me()(Message(raw, None)))

    def test_missing_chat_payload_returns_false(self):
        raw = {"chat_updates": [], "message_updates": [{"message": {}}], "show_notifications": []}
        self.assertFalse(is_me()(Message(raw, None)))

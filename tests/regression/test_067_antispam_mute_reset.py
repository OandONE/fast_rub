import unittest
from unittest.mock import patch
from fast_rub.utils.antispam import AntiSpam

class AntiSpamMuteResetTests(unittest.TestCase):
    def test_unmute_and_reset_clear_state(self):
        guard = AntiSpam(max_message_length=1, mute_duration=20)
        guard.check("g1", "u1", "long")
        self.assertTrue(guard.is_muted("g1", "u1"))
        guard.unmute("g1", "u1")
        self.assertFalse(guard.is_muted("g1", "u1"))
        guard.check("g1", "u1", "long")
        guard.reset("g1", "u1")
        self.assertFalse(guard.is_muted("g1", "u1"))

    def test_private_messages_use_chat_scoped_identity(self):
        guard = AntiSpam(max_message_length=1, mute_duration=20)
        guard.check("b1", "ignored", "long", is_private=True)
        self.assertTrue(guard.is_muted("b1"))

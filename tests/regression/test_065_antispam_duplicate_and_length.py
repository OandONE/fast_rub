import unittest
from unittest.mock import patch
from fast_rub.utils.antispam import AntiSpam, SpamViolation

class AntiSpamDuplicateTests(unittest.TestCase):
    def test_duplicate_message_is_flagged_within_window(self):
        guard = AntiSpam(flood_max=99, rate_max=99, duplicate_window=10)
        with patch("fast_rub.utils.antispam.time.time", return_value=100):
            self.assertEqual(guard.check("g1", "u1", "hello"), (False, None, None))
            result = guard.check("g1", "u1", "hello")
        self.assertTrue(result[0])
        self.assertEqual(result[2], SpamViolation.DUPLICATE)

    def test_overlong_message_mutes_user(self):
        guard = AntiSpam(max_message_length=3, mute_duration=30)
        result = guard.check("g1", "u1", "long")
        self.assertEqual(result[2], SpamViolation.LONG_MESSAGE)
        self.assertTrue(guard.is_muted("g1", "u1"))

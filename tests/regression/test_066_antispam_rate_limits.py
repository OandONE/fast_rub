import unittest
from unittest.mock import patch
from fast_rub.utils.antispam import AntiSpam, SpamViolation

class AntiSpamRateTests(unittest.TestCase):
    def test_flood_and_rate_limits_are_separate_rules(self):
        guard = AntiSpam(flood_max=2, flood_window=10, rate_max=20, mute_duration=5)
        with patch("fast_rub.utils.antispam.time.time", return_value=100):
            guard.check("g1", "u1", "one")
            result = guard.check("g1", "u1", "two")
        self.assertEqual(result[2], SpamViolation.FLOOD)

    def test_user_histories_are_scoped_by_chat_and_user(self):
        guard = AntiSpam(flood_max=2, rate_max=20, duplicate_window=0)
        with patch("fast_rub.utils.antispam.time.time", return_value=100):
            guard.check("g1", "u1", "a")
            result = guard.check("g1", "u2", "b")
        self.assertFalse(result[0])

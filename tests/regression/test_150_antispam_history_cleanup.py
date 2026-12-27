import asyncio
import unittest
from unittest.mock import patch

from fast_rub.utils.antispam import AntiSpam, SpamViolation


class AntiSpamHistoryTests(unittest.TestCase):
    def test_flood_history_capacity_includes_flood_max(self):
        guard = AntiSpam(
            flood_max=5,
            flood_window=10,
            rate_max=2,
            rate_window=10,
            link_max=2,
            mention_max=2,
            duplicate_window=0,
            mute_duration=0,
        )
        guard.remove_rule(SpamViolation.RATE_LIMIT)
        guard.remove_rule(SpamViolation.LINK_SPAM)
        guard.remove_rule(SpamViolation.MENTION_SPAM)

        with patch("fast_rub.utils.antispam.time.time", return_value=100):
            for index in range(4):
                self.assertFalse(guard.check("g1", "u1", f"message {index}")[0])
            result = guard.check("g1", "u1", "message 4")

        self.assertTrue(result[0])
        self.assertEqual(result[2], SpamViolation.FLOOD)

    def test_last_message_is_kept_until_duplicate_window_expires(self):
        guard = AntiSpam(duplicate_window=10)
        key = "g1:u1"
        with patch("fast_rub.utils.antispam.time.time", return_value=100):
            guard.check("g1", "u1", "hello")

        guard._clear_expired(110)
        self.assertIn(key, guard._last_messages)

        guard._clear_expired(111)
        self.assertNotIn(key, guard._last_messages)


class AntiSpamAutoClearTests(unittest.IsolatedAsyncioTestCase):
    async def test_auto_clear_loop_removes_expired_histories_and_last_message(self):
        guard = AntiSpam(duplicate_window=10)
        key = "g1:u1"
        with patch("fast_rub.utils.antispam.time.time", return_value=100):
            guard.check("g1", "u1", "hello")

        sleep_calls = 0

        async def cancel_after_one_clear(_interval):
            nonlocal sleep_calls
            if sleep_calls:
                raise asyncio.CancelledError
            sleep_calls += 1

        with patch(
            "fast_rub.utils.antispam.asyncio.sleep",
            side_effect=cancel_after_one_clear,
        ):
            with patch("fast_rub.utils.antispam.time.time", return_value=161):
                with self.assertRaises(asyncio.CancelledError):
                    await guard._auto_clear_loop()

        self.assertNotIn(key, guard._messages)
        self.assertNotIn(key, guard._texts)
        self.assertNotIn(key, guard._last_messages)


if __name__ == "__main__":
    unittest.main()

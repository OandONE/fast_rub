import unittest
from fast_rub.utils.validation import is_valid_message_id

class MessageIdValidationTests(unittest.TestCase):
    def test_only_19_digit_strings_are_valid(self):
        for value in ("0" * 19, "1234567890123456789"):
            self.assertTrue(is_valid_message_id(value))
        for value in ("", "123", "1" * 18, "1" * 20, "1" * 18 + "x", 123):
            self.assertFalse(is_valid_message_id(value))

import unittest
from fast_rub.utils import Utils
from fast_rub.exceptions import InvalidID

class IdentifierValidationTests(unittest.TestCase):
    def test_id_prefixes_and_ascii_constraints(self):
        for prefix in "bugc":
            self.assertTrue(Utils.check_id(prefix + "a" * 31))
        self.assertFalse(Utils.check_id("x" + "a" * 31))
        self.assertFalse(Utils.check_id("b" + "a" * 30 + "é"))
        self.assertFalse(Utils.check_id("b" + "a" * 30))

    def test_raise_helpers_distinguish_types_and_invalid_values(self):
        with self.assertRaises(InvalidID):
            Utils.check_id_raise("invalid")
        with self.assertRaises(TypeError):
            Utils.check_id_raise(123)
        with self.assertRaises(TypeError):
            Utils.check_message_id_raise(123)

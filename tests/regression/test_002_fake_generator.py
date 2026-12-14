import unittest
from fast_rub.utils.fake_generator import FakeGenerator

class FakeGeneratorTests(unittest.TestCase):
    def test_generated_message_ids_are_19_digits(self):
        for _ in range(25):
            self.assertRegex(FakeGenerator.message_id(), r"^\d{19}$")

    def test_id_aliases_and_guid_prefixes(self):
        self.assertRegex(FakeGenerator.id("b"), r"^b[a-z]{31}$")
        self.assertRegex(FakeGenerator.chat_id("g"), r"^g[a-z]{31}$")
        self.assertRegex(FakeGenerator.sender_id("u"), r"^u[a-z]{31}$")
        for prefix in ("b", "u", "g", "c", "s"):
            self.assertRegex(FakeGenerator.guid(prefix), "^" + prefix + r"[a-z]{31}$")

import unittest
from fast_rub import Client

class MockIdentifierTests(unittest.TestCase):
    def setUp(self):
        self.mock = Client("mock", dry_run=True).mock

    def test_message_ids_and_guids_match_expected_shapes(self):
        self.assertRegex(self.mock.new_message_id(), r"^\d{19}$")
        for prefix in ("b", "g", "c"):
            self.assertRegex(self.mock.new_guid(prefix), "^" + prefix + r"[0-9a-f]{31}$")

    def test_chat_type_is_inferred_from_prefix_and_custom_title_is_kept(self):
        group = self.mock.add_chat("g" + "1" * 31, title="Team")
        self.assertEqual(group["title"], "Team")
        self.assertIsNone(group["user_id"])
        user = self.mock.add_chat("b" + "2" * 31)
        self.assertIsNone(user["first_name"])
        self.assertTrue(user["title"].startswith("Mock User "))

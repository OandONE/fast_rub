import unittest
from fast_rub import Client

class MockDeletedUpdateTests(unittest.TestCase):
    def test_delete_update_contains_compatibility_message_time(self):
        mock = Client("mock", dry_run=True).mock
        raw = mock.build_deleted_update("g" + "1" * 31, "1" * 19)
        self.assertEqual(raw["type"], "RemoveMessage")
        self.assertEqual(raw["removed_message_id"], "1" * 19)
        self.assertIn("time", raw["new_message"])
        self.assertEqual(raw["new_message"]["message_id"], "1" * 19)

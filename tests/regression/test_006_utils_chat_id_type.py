import unittest
from fast_rub.utils import Utils

class ChatIdTypeTests(unittest.TestCase):
    def test_prefix_maps_to_chat_category(self):
        self.assertEqual(Utils.get_chat_id_type("b" + "1" * 31), "User")
        self.assertEqual(Utils.get_chat_id_type("g" + "1" * 31), "Group")
        self.assertEqual(Utils.get_chat_id_type("c" + "1" * 31), "Channel")

    def test_unknown_prefix_is_rejected(self):
        with self.assertRaises(ValueError):
            Utils.get_chat_id_type("x" + "1" * 31)

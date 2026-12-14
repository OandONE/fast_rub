import unittest
from fast_rub import Client

class MockTextUpdateBuilderTests(unittest.TestCase):
    def setUp(self):
        self.mock = Client("mock", dry_run=True).mock

    def test_new_and_edited_updates_have_consistent_shapes(self):
        fresh = self.mock.build_text_update(chat_id="g" + "1" * 31, text="hello")
        edited = self.mock.build_text_update(chat_id="g" + "1" * 31, text="changed", message_type="UpdatedMessage")
        self.assertEqual(fresh["type"], "NewMessage")
        self.assertFalse(fresh["new_message"]["is_edited"])
        self.assertEqual(edited["type"], "UpdatedMessage")
        self.assertTrue(edited["new_message"]["is_edited"])
        self.assertEqual(edited["new_message"]["text"], "changed")

    def test_reply_id_and_explicit_message_id_are_preserved(self):
        raw = self.mock.build_text_update(message_id="1" * 19, reply_to_message_id="2" * 19)
        self.assertEqual(raw["new_message"]["message_id"], "1" * 19)
        self.assertEqual(raw["new_message"]["reply_to_message_id"], "2" * 19)

import unittest
from fast_rub import KeyPad
from fast_rub.utils import Utils

class DataFormatTests(unittest.TestCase):
    def test_metadata_and_inline_keypad_are_added(self):
        keypad = KeyPad()
        keypad.row.simple("go", "Go").done()
        payload = Utils.data_format({"text": "hello"}, inline_keypad=keypad, metadata=[{"type": "Bold"}])
        self.assertEqual(payload["inline_keypad"]["rows"], keypad.build())
        self.assertEqual(payload["metadata"]["meta_data_parts"], [{"type": "Bold"}])

    def test_empty_optional_values_do_not_create_empty_fields(self):
        payload = Utils.data_format({"text": "hello"}, inline_keypad=[], keypad=[], metadata=[])
        self.assertNotIn("inline_keypad", payload)
        self.assertNotIn("chat_keypad", payload)
        self.assertNotIn("metadata", payload)

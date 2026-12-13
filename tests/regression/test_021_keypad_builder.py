import unittest
from fast_rub.button import KeyPad

class KeyPadBuilderTests(unittest.TestCase):
    def test_row_builder_chains_and_preserves_button_order(self):
        keypad = KeyPad()
        result = keypad.row.simple("yes", "Yes").simple("no", "No").done()
        self.assertIs(result, keypad)
        self.assertEqual([b["id"] for b in keypad.get_all_buttons()], ["yes", "no"])

    def test_append_add_alias_and_build(self):
        keypad = KeyPad()
        keypad.add(keypad.simple("ok", "OK"))
        self.assertEqual(keypad.build(), [{"buttons": [{"id": "ok", "type": "Simple", "button_text": "OK"}]}])
        self.assertEqual(len(keypad), 1)

import unittest
from fast_rub.button import KeyPad

class KeyPadMutationTests(unittest.TestCase):
    def test_find_and_remove_single_or_multiple_ids(self):
        keypad = KeyPad()
        keypad.append(keypad.simple("x", "X"), keypad.simple("x", "Again"), keypad.simple("y", "Y"))
        self.assertEqual(len(keypad.get_all_by_id("x")), 2)
        self.assertEqual(keypad.get_data_by_id("y")["button_text"], "Y")
        self.assertEqual(len(keypad.remove_all_by_id("x")), 2)
        self.assertEqual(keypad.get_all_buttons()[0]["id"], "y")

    def test_missing_ids_and_empty_append_raise(self):
        keypad = KeyPad()
        with self.assertRaises(ValueError):
            keypad.append()
        with self.assertRaises(KeyError):
            keypad.remove_by_id("missing")

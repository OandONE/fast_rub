import unittest
from types import SimpleNamespace
from fast_rub.types.update_button import UpdateButton

class UpdateButtonTests(unittest.TestCase):
    def test_button_event_fields_and_raw_payload(self):
        data = {"inline_message": {"aux_data": {"button_id": "go"}, "chat_id": "g1", "message_id": "m1", "sender_id": "b1", "text": "Go"}}
        button = UpdateButton(data, SimpleNamespace())
        self.assertEqual(button.button_id, "go")
        self.assertEqual(button.chat_id, "g1")
        self.assertEqual(button.message_id, "m1")
        self.assertEqual(button.sender_id, "b1")
        self.assertEqual(button.text, "Go")
        self.assertEqual(button.to_dict(), data)

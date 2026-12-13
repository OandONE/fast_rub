import unittest
from fast_rub import Client

class MockButtonUpdateBuilderTests(unittest.TestCase):
    def test_button_payload_has_aux_data_button_id(self):
        mock = Client("mock", dry_run=True).mock
        raw = mock.build_button_update(button_id="open-settings", text="Open")
        item = raw["inline_message"]
        self.assertEqual(item["aux_data"]["button_id"], "open-settings")
        self.assertEqual(item["text"], "Open")
        self.assertTrue(item["chat_id"].startswith("b"))

    def test_extra_aux_data_does_not_remove_button_identifier(self):
        mock = Client("mock", dry_run=True).mock
        raw = mock.build_button_update(button_id="go", aux_data={"payload": "x"})
        self.assertEqual(raw["inline_message"]["aux_data"], {"button_id": "go", "payload": "x"})

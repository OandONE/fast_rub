import unittest
from fast_rub.types.update import Button, Contact, File, Forward, NewMessage, Sticker

class UpdateMessageComponentTests(unittest.TestCase):
    def test_button_and_file_properties(self):
        button = Button({"aux_data": {"button_id": "click"}})
        self.assertEqual(button.button_id, "click")
        file = File({"file": {"file_id": "f1", "file_name": "photo.png", "size": 10}})
        self.assertEqual(file.file_id, "f1")
        self.assertEqual(file.type_file, "Image")

    def test_forward_contact_and_sticker_properties(self):
        forward = Forward({"forwarded_from": {"type_from": "User", "message_id": "m1", "from_sender_id": "b1"}})
        self.assertTrue(forward.is_forward)
        self.assertEqual(forward.forward_message_id, "m1")
        contact = Contact({"contact_message": {"phone_number": "123", "first_name": "Ada", "last_name": "L"}})
        self.assertEqual(contact.first_name, "Ada")
        sticker = Sticker({"sticker": {"emoji_character": "🙂", "sticker_id": "s1", "file": {"file_id": "f2", "file_name": "s.webp", "size": 1}}})
        self.assertTrue(sticker.is_sticker)
        self.assertEqual(sticker.sticker_id, "s1")
        self.assertEqual(sticker.file.file_id, "f2")

    def test_new_message_defaults_and_fields(self):
        message = NewMessage({"message_id": "1" * 19, "time": "123", "sender_id": "b1", "text": "hi"})
        self.assertEqual(message.text, "hi")
        self.assertEqual(message.time, 123)
        self.assertEqual(message.message_id, "1" * 19)
        self.assertFalse(message.is_edited)

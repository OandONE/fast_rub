import unittest
from types import SimpleNamespace
from fast_rub.core.forms.data_form import DataForm
from fast_rub.core.forms.fields import Choice, Number, Text
from fast_rub.core.forms.config import EntryFormConfig
from fast_rub.core.forms.manager import FormManager


class DummyUpdate:
    def __init__(self):
        self.chat_id = "g" + "1" * 31
        self._client = SimpleNamespace(wait_manager=None)
        self.sent = []

    async def reply(self, text, **kwargs):
        self.sent.append((text, kwargs))


class FormManagerValidationTests(unittest.IsolatedAsyncioTestCase):
    async def test_text_number_and_choice_validation(self):
        class Form(DataForm):
            name = Text("Name", min_len=2, max_len=5, valid_inputs=["Ada", "Grace"])
            age = Number("Age", min=1, max=99)
            role = Choice("Role", ["dev", "user"])

        update = DummyUpdate()
        manager = FormManager(Form(), update, EntryFormConfig())
        self.assertFalse(await manager._validate(Form.get_fields()["name"], "A"))
        self.assertTrue(await manager._validate(Form.get_fields()["name"], "Ada"))
        self.assertFalse(await manager._validate(Form.get_fields()["age"], "0"))
        self.assertTrue(await manager._validate(Form.get_fields()["age"], "37"))
        self.assertFalse(await manager._validate(Form.get_fields()["role"], "admin"))
        self.assertTrue(await manager._validate(Form.get_fields()["role"], "dev"))

    async def test_number_and_choice_keypads_are_built(self):
        class Form(DataForm):
            age = Number("Age", min=1, max=3, max_btn_row=2)
            role = Choice("Role", ["a", "b", "c"], max_btn_row=2)

        update = DummyUpdate()
        manager = FormManager(Form(), update, EntryFormConfig())
        number_rows = manager._build_number_keypad(Form.get_fields()["age"])
        choice_rows = manager._build_choice_keypad(["a", "b", "c"], 2)
        self.assertEqual(len(number_rows), 2)
        self.assertEqual(len(choice_rows), 2)
        self.assertEqual(number_rows[0]["buttons"][0]["id"], "1")

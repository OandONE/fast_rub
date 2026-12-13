import unittest
from fast_rub.core.forms.data_form_runtime import _FormData

class FormDottedDataTests(unittest.TestCase):
    def test_dotted_paths_nested_assign_and_read(self):
        data = _FormData()
        data["account.profile.name"] = "Ada"
        self.assertEqual(data["account"]["profile"]["name"], "Ada")
        self.assertEqual(data.get("account.profile.name"), "Ada")
        self.assertIn("account.profile.name", data)

    def test_dotted_pop_and_setdefault(self):
        data = _FormData()
        self.assertEqual(data.setdefault("user.name", "A"), "A")
        self.assertEqual(data.pop("user.name"), "A")
        self.assertEqual(data.pop("user.missing", "fallback"), "fallback")

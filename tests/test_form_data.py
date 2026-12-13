import unittest

from fast_rub.core.forms.data_form_runtime import _FormData


class FormDataTests(unittest.TestCase):
    def test_dotted_path_writes_nested_dictionaries(self):
        data = _FormData()
        data["user.profile.name"] = "Ada"
        data["user.age"] = 30

        self.assertEqual(data["user.profile.name"], "Ada")
        self.assertEqual(data["user"]["profile"]["name"], "Ada")
        self.assertEqual(data["user.age"], 30)

    def test_dotted_path_get_and_contains(self):
        data = _FormData({"user": {"name": "Ada"}})
        self.assertEqual(data.get("user.name"), "Ada")
        self.assertTrue("user.name" in data)
        self.assertFalse("user.email" in data)
        self.assertEqual(data.get("user.email", "missing"), "missing")

    def test_update_and_pop_support_dotted_paths(self):
        data = _FormData()
        data.update({"user.name": "Ada", "user.city": "London"})
        self.assertEqual(data.pop("user.name"), "Ada")
        self.assertEqual(data["user.city"], "London")
        self.assertEqual(data.pop("user.missing", None), None)


if __name__ == "__main__":
    unittest.main()

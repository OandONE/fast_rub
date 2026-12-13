import unittest
from fast_rub.utils import Utils

class DataHelperTests(unittest.TestCase):
    def test_clean_dict_removes_empty_values_recursively(self):
        self.assertEqual(Utils.clean_dict({"a": 1, "b": None, "c": [], "d": {}, "e": {"x": None}, "f": {"ok": 2}}), {"a": 1, "f": {"ok": 2}})

    def test_check_data_and_prefer_first(self):
        self.assertTrue(Utils.check_data({"status": "OK"}))
        self.assertFalse(Utils.check_data({"status": "ERROR"}))
        self.assertEqual(Utils.prefer_first("first", "second"), "first")
        self.assertEqual(Utils.prefer_first(None, "second"), "second")

    def test_format_url_adds_exactly_one_trailing_slash(self):
        self.assertEqual(Utils.format_url(["https://a.test", "https://b.test/"]), ["https://a.test/", "https://b.test/"])

import unittest
from fast_rub.types.update import BaseModels

class UpdateBaseModelsFalseyTests(unittest.TestCase):
    def test_falsey_values_remain_accessible(self):
        model = BaseModels({"zero": 0, "false": False, "empty": "", "none": None})
        self.assertEqual(model["zero"], 0)
        self.assertIs(model["false"], False)
        self.assertEqual(model["empty"], "")
        self.assertIsNone(model["none"])

    def test_missing_key_still_raises(self):
        with self.assertRaises(KeyError):
            _ = BaseModels({})["missing"]

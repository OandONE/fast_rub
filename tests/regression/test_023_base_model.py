import unittest
from fast_rub.types.models.base_model import _BaseModels

class BaseModelTests(unittest.TestCase):
    def test_mapping_access_preserves_falsey_values(self):
        model = _BaseModels({"zero": 0, "false": False, "empty": ""})
        self.assertEqual(model["zero"], 0)
        self.assertIs(model["false"], False)
        self.assertEqual(model["empty"], "")

    def test_get_set_and_to_dict(self):
        model = _BaseModels({"name": "Ada"})
        model["age"] = 37
        self.assertEqual(model.get("missing", "default"), "default")
        self.assertEqual(model.to_dict(), {"name": "Ada", "age": 37})

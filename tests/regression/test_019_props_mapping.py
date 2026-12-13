import unittest
from fast_rub.types.props import props

class PropsMappingTests(unittest.TestCase):
    def test_nested_dicts_support_attribute_and_mapping_access(self):
        value = props({"user": {"name": "Ada", "active": True}})
        self.assertEqual(value.user.name, "Ada")
        self.assertTrue(value["user"]["active"])
        value.user.name = "Grace"
        self.assertEqual(value.to_dict()["user"]["name"], "Grace")

    def test_mutable_mapping_contract(self):
        value = props({"a": 1})
        value["b"] = 2
        del value["a"]
        self.assertEqual(dict(value), {"b": 2})
        with self.assertRaises(AttributeError):
            _ = value.missing

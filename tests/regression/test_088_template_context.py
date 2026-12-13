import unittest
from fast_rub.utils.template.context import Context

class TemplateContextTests(unittest.TestCase):
    def test_child_scope_overrides_without_mutating_parent(self):
        parent = Context({"name": "Ada", "role": "dev"})
        child = parent.child({"name": "Grace"})
        self.assertEqual(child["name"], "Grace")
        self.assertEqual(child["role"], "dev")
        self.assertEqual(parent["name"], "Ada")

    def test_flatten_and_missing_lookup(self):
        context = Context({"a": 1}).child({"b": 2})
        self.assertEqual(context.flatten(), {"a": 1, "b": 2})
        with self.assertRaises(KeyError):
            _ = context["missing"]

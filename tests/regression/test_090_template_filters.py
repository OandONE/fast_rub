import unittest
from fast_rub.utils.template.filters import DEFAULT_FILTERS, split_arguments, split_filter_chain
from fast_rub.utils.template.expressions import evaluate
from fast_rub.utils.template.context import Context

class TemplateFiltersTests(unittest.TestCase):
    def test_default_filters_transform_values(self):
        self.assertEqual(evaluate("name | upper", Context({"name": "fast"})), "FAST")
        self.assertEqual(evaluate("value | default('fallback')", Context()), "fallback")
        self.assertEqual(evaluate("items | join(',')", Context({"items": ["a", "b"]})), "a,b")
        self.assertEqual(evaluate("value | escape", Context({"value": "<x>"})), "&lt;x&gt;")

    def test_splitters_respect_nested_commas_and_pipes(self):
        self.assertEqual(split_filter_chain("name | replace('|', ',') | upper"), ["name", "replace('|', ',')", "upper"])
        self.assertEqual(split_arguments("'a,b', [1, 2], {'x': 1}"), ["'a,b'", "[1, 2]", "{'x': 1}"])

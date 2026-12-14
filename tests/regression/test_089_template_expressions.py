import unittest
from fast_rub.utils.template.expressions import evaluate, Undefined
from fast_rub.utils.template.context import Context
from fast_rub.exceptions import TemplateUndefinedError, TemplateExpressionError

class TemplateExpressionTests(unittest.TestCase):
    def test_safe_arithmetic_comparison_and_collection_access(self):
        context = Context({"user": {"age": 20}, "items": [2, 4, 6]})
        self.assertEqual(evaluate("user.age + 2", context), 22)
        self.assertTrue(evaluate("user.age >= 18 and 2 in items", context))
        self.assertEqual(evaluate("items[1]", context), 4)

    def test_undefined_values_are_empty_by_default_and_raise_in_strict_mode(self):
        context = Context()
        self.assertEqual(str(evaluate("missing.name", context)), "")
        with self.assertRaises(TemplateUndefinedError):
            evaluate("missing.name", context, strict=True)
        with self.assertRaises(TemplateExpressionError):
            evaluate("open('/tmp/file')", context)

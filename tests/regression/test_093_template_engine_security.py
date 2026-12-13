import unittest
from fast_rub.utils.template import TemplateEngine
from fast_rub.exceptions import TemplateUndefinedError

class TemplateEngineSecurityTests(unittest.TestCase):
    def test_private_attributes_are_not_exposed(self):
        text, _ = TemplateEngine().render("{{ value.__class__ }}", value="abc", strict=False)
        self.assertEqual(text, "")

    def test_strict_mode_reports_missing_variables(self):
        with self.assertRaises(TemplateUndefinedError):
            TemplateEngine().render("{{ user.name }}", strict=True)

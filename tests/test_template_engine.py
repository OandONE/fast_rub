import tempfile
import unittest
from pathlib import Path

from fast_rub.utils.template import TemplateEngine, TemplateExpressionError


class TemplateEngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = TemplateEngine()

    def test_string_template_substitutes_context_values(self):
        text, metadata = self.engine.render(
            "Hello {{ name }}!",
            name="Fast Rub",
        )
        self.assertEqual(text, "Hello Fast Rub!")
        self.assertEqual(metadata, [])

    def test_custom_filter_can_be_registered_and_used(self):
        self.engine.register_filter("shout", lambda value: str(value).upper())
        text, _ = self.engine.render("{{ name | shout }}", name="fast rub")
        self.assertEqual(text, "FAST RUB")

    def test_duplicate_filter_can_be_protected(self):
        self.engine.register_filter("custom", lambda value: value)
        with self.assertRaises(ValueError):
            self.engine.register_filter(
                "custom", lambda value: value, replace=False
            )

    def test_invalid_filter_registration_is_rejected(self):
        with self.assertRaises(ValueError):
            self.engine.register_filter("not-valid", str)
        with self.assertRaises(TypeError):
            self.engine.register_filter("not_callable", object())

    def test_render_file_reads_template_from_disk(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "message.txt"
            path.write_text("Welcome {{ name }}", encoding="utf-8")
            text, metadata = self.engine.render_file(path, name="Ada")

        self.assertEqual(text, "Welcome Ada")
        self.assertEqual(metadata, [])

    def test_loop_iteration_limit_is_enforced(self):
        engine = TemplateEngine(max_loop_iterations=2)
        with self.assertRaises(TemplateExpressionError):
            engine.render(
                "{% for item in items %}{{ item }}{% endfor %}",
                items=[1, 2, 3],
            )


if __name__ == "__main__":
    unittest.main()

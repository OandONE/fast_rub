import unittest
from fast_rub.utils.template import TemplateEngine

class TemplateEngineParseModesTests(unittest.TestCase):
    def test_markdown_mode_produces_style_metadata(self):
        text, metadata = TemplateEngine().render("**hello**", parse_mode="Markdown")
        self.assertEqual(text, "hello")
        self.assertEqual(metadata[0]["type"], "Bold")

    def test_null_mode_leaves_markup_untouched(self):
        text, metadata = TemplateEngine().render("**hello**", parse_mode=None)
        self.assertEqual(metadata, [])
        self.assertEqual(text, "**hello**")

import unittest
from fast_rub.utils.metadata import MetaData, ParseMode

class HtmlMetadataTests(unittest.TestCase):
    def test_html_templates_are_used_for_each_style(self):
        md = MetaData(ParseMode.HTML)
        self.assertEqual(md.bold("x"), "<b>x</b>")
        self.assertEqual(md.spoil("x"), '<span class="tg-spoiler">x</span>')
        self.assertEqual(md.underline("x"), "<u>x</u>")
        self.assertEqual(md.strike("x"), "<s>x</s>")
        self.assertEqual(md.copy("x"), "<code>x</code>")

    def test_unsupported_style_is_reported(self):
        with self.assertRaises(ValueError):
            MetaData().format_text("x", "missing")

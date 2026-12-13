import tempfile
import unittest
from pathlib import Path
from fast_rub.utils.template import TemplateEngine

class TemplateEngineFileModesTests(unittest.TestCase):
    def test_html_extension_infers_html_parser(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "message.html"
            path.write_text("<b>hello</b>", encoding="utf-8")
            text, metadata = TemplateEngine().render(path)
            self.assertEqual(text, "hello")
            self.assertEqual(metadata[0]["type"], "Bold")

    def test_text_extension_disables_markup_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "message.txt"
            path.write_text("**hello**", encoding="utf-8")
            text, metadata = TemplateEngine().render(path)
            self.assertEqual(metadata, [])
            self.assertEqual(text, "**hello**")

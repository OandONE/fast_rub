import tempfile
import unittest
from pathlib import Path
from fast_rub.utils.template import TemplateEngine

class TemplateEngineIncludeTests(unittest.TestCase):
    def test_include_renders_relative_template(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.tpl").write_text("A{% include 'part.tpl' %}Z", encoding="utf-8")
            (root / "part.tpl").write_text("B", encoding="utf-8")
            text, _ = TemplateEngine(template_dir=root).render(root / "main.tpl")
            self.assertEqual(text, "ABZ")

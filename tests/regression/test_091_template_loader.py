import tempfile
import unittest
from pathlib import Path
from fast_rub.utils.template.loader import FileOpen, TemplateLoader
from fast_rub.exceptions import TemplateNotFound

class TemplateLoaderTests(unittest.TestCase):
    def test_load_relative_files_and_fileopen(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "hi.tpl").write_text("Hello", encoding="utf-8")
            loader = TemplateLoader(root)
            self.assertEqual(loader.load_file("hi.tpl")[0], "Hello")
            self.assertEqual(loader.load(FileOpen(root / "hi.tpl"))[0], "Hello")

    def test_loader_blocks_directory_escape_and_binary_fileopen(self):
        with tempfile.TemporaryDirectory() as directory:
            loader = TemplateLoader(directory)
            with self.assertRaises(TemplateNotFound):
                loader.load_file("../outside.tpl")
        with self.assertRaises(ValueError):
            FileOpen("x", "rb").read()

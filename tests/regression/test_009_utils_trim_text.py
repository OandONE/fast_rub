import unittest
from fast_rub.utils import Utils

class TrimTextTests(unittest.TestCase):
    def test_single_line_is_stripped(self):
        self.assertEqual(Utils.trim_text("  hello  "), "hello")
        self.assertEqual(Utils.trim_text(""), "")

    def test_multiline_trims_line_edges_and_trailing_empty_lines(self):
        self.assertEqual(Utils.trim_text("  one  \n two \n\n  "), "one\n two")
        self.assertEqual(Utils.trim_trailing_newlines(" a \n b \n"), "a\n b")

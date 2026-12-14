import unittest
from fast_rub.utils.metadata import MetaData, ParseMode

class MarkdownMetadataTests(unittest.TestCase):
    def test_common_styles_have_stable_syntax(self):
        md = MetaData(ParseMode.MARKDOWN)
        self.assertEqual(md.bold("x"), "**x**")
        self.assertEqual(md.underline("x"), "__x__")
        self.assertEqual(md.strike("x"), "~~x~~")
        self.assertEqual(md.copy("x"), "`x`")
        self.assertEqual(md.code("x"), "```x```")

    def test_link_and_mention_preserve_identifiers(self):
        md = MetaData()
        self.assertEqual(md.link("site", "https://example.test"), "[site](https://example.test)")
        self.assertEqual(md.mention("user", "u123"), "[user](u123)")

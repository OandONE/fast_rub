import unittest

from fast_rub.utils.text_parser import TextParser


class MarkdownParserTests(unittest.TestCase):
    def test_plain_text_is_returned_unchanged(self):
        metadata, text = TextParser.markdown("plain message")
        self.assertEqual(metadata, [])
        self.assertEqual(text, "plain message")

    def test_bold_markup_is_converted_to_metadata(self):
        metadata, text = TextParser.markdown("Hello **world**!")
        self.assertEqual(text, "Hello world!")
        self.assertEqual(metadata, [
            {"type": "Bold", "from_index": 6, "length": 5}
        ])

    def test_link_markup_preserves_target_url(self):
        metadata, text = TextParser.markdown(
            "Visit [the site](https://example.com)"
        )
        self.assertEqual(text, "Visit the site")
        self.assertEqual(metadata[0]["type"], "Link")
        self.assertEqual(metadata[0]["link_url"], "https://example.com")
        self.assertEqual(metadata[0]["from_index"], 6)
        self.assertEqual(metadata[0]["length"], 8)

    def test_unicode_offsets_use_utf16_code_units(self):
        metadata, text = TextParser.markdown("😀 **fast**")
        self.assertEqual(text, "😀 fast")
        self.assertEqual(metadata[0]["from_index"], 3)
        self.assertEqual(metadata[0]["length"], 4)


class HTMLParserTests(unittest.TestCase):
    def test_bold_html_is_converted_to_metadata(self):
        metadata, text = TextParser.html("<b>Fast Rub</b>")
        self.assertEqual(text, "Fast Rub")
        self.assertEqual(metadata, [
            {"type": "Bold", "from_index": 0, "length": 8}
        ])

    def test_html_link_preserves_target_url(self):
        metadata, text = TextParser.html(
            '<a href="https://example.com">Open</a>'
        )
        self.assertEqual(text, "Open")
        self.assertEqual(metadata[0]["type"], "Link")
        self.assertEqual(metadata[0]["link_url"], "https://example.com")

    def test_plain_html_input_is_returned_unchanged(self):
        metadata, text = TextParser.html("plain message")
        self.assertEqual(metadata, [])
        self.assertEqual(text, "plain message")


if __name__ == "__main__":
    unittest.main()

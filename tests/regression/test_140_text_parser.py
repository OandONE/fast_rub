import unittest

from fast_rub.utils.text_parser import (
    TextParser,
    _MaxEndTree,
    _MatchOverlapIndex,
    _allow_match,
    _build_utf16_prefix_lengths,
    _collect_matches,
    _pick_matches_allowing_nested,
)


class TextParserTests(unittest.TestCase):
    def test_empty_plain_text_and_compatibility_aliases(self):
        self.assertEqual(TextParser.markdown(""), ([], ""))
        self.assertEqual(TextParser.markdown("plain text"), ([], "plain text"))
        self.assertEqual(TextParser.html(None), ([], ""))
        self.assertEqual(TextParser.html("plain text"), ([], "plain text"))
        self.assertEqual(TextParser.checkMarkdown("**x**"), TextParser.markdown("**x**"))
        self.assertEqual(TextParser.checkHTML("<b>x</b>"), TextParser.html("<b>x</b>"))

    def test_markdown_links_mentions_and_inline_styles(self):
        source = "Hi **bold**, *italic*, `code`, ||secret||, ~~old~~, __line__, [site](https://example.com), [Alice](u123)"
        metadata, result = TextParser.markdown(source)

        self.assertEqual(
            result,
            "Hi bold, italic, code, secret, old, line, site, Alice",
        )
        self.assertEqual(
            [item["type"] for item in metadata],
            ["Bold", "Italic", "Mono", "Spoiler", "Strike", "Underline", "Link", "MentionText"],
        )
        self.assertEqual(metadata[6]["link_url"], "https://example.com")
        self.assertEqual(metadata[7]["mention_text_object_guid"], "u123")
        self.assertTrue(all(item["length"] > 0 for item in metadata))
        self.assertTrue(all(item["from_index"] >= 0 for item in metadata))

    def test_markdown_preformatted_blocks_and_quotes(self):
        metadata, result = TextParser.markdown(
            "before\n```python\nprint(1)\n```\n> first\n> second\nafter"
        )
        self.assertIn("print(1)", result)
        self.assertIn("first\nsecond", result)
        self.assertEqual(result, "before\nprint(1)\nfirst\nsecond\nafter")
        self.assertEqual([item["type"] for item in metadata], ["Pre", "Quote"])
        self.assertEqual(metadata[0]["length"], len("print(1)"))
        self.assertEqual(metadata[1]["length"], len("first\nsecond"))

    def test_html_links_mentions_code_spoiler_and_styles(self):
        source = (
            '<b>bold</b> <strong>strong</strong> <i>italic</i> '
            '<em>em</em> <s>strike</s> <del>deleted</del> <u>under</u> '
            '<code>mono</code> <span class="tg-spoiler">hidden</span> '
            '<a href="https://example.com">site</a> '
            '<a href="rubika://u123">Alice</a> '
            '<mention objectId="g123">group</mention>'
        )
        metadata, result = TextParser.html(source)
        self.assertEqual(
            result,
            "bold strong italic em strike deleted under mono hidden site Alice group",
        )
        types = [item["type"] for item in metadata]
        self.assertEqual(
            types,
            ["Bold", "Bold", "Italic", "Italic", "Strike", "Strike", "Underline",
             "Mono", "Spoiler", "Link", "MentionText", "MentionText"],
        )
        self.assertEqual(metadata[9]["link_url"], "https://example.com")
        self.assertEqual(metadata[10]["mention_text_object_guid"], "u123")
        self.assertEqual(metadata[11]["mention_text_object_type"], "group")

    def test_html_pre_and_quote(self):
        metadata, result = TextParser.html(
            "start<pre>\nline one\nline two\n</pre><blockquote>quoted\ntext</blockquote>end"
        )
        self.assertEqual(result, "startline one\nline twoquoted\ntextend")
        self.assertEqual([item["type"] for item in metadata], ["Pre", "Quote"])

    def test_utf16_offsets_account_for_non_bmp_characters(self):
        self.assertEqual(_build_utf16_prefix_lengths("A😀B"), [0, 1, 3, 4])
        metadata, result = TextParser.markdown("😀 **bold**")
        self.assertEqual(result, "😀 bold")
        self.assertEqual(metadata[0]["from_index"], 3)
        self.assertEqual(metadata[0]["length"], 4)

        html_meta, html_result = TextParser.html("😀 <b>x</b>")
        self.assertEqual(html_result, "😀 x")
        self.assertEqual(html_meta[0]["from_index"], 3)
        self.assertEqual(html_meta[0]["length"], 1)

    def test_internal_match_helpers_cover_overlap_and_priority(self):
        patterns = {"Bold": [r"\*\*([^*]+)\*\*"], "CodeInline": [r"`([^`]+)`"]}
        matches = _collect_matches("**bold** and `code`", patterns, {"Bold": 1, "CodeInline": 2})
        self.assertEqual(len(matches), 2)
        self.assertEqual(matches[0]["content"], "bold")
        self.assertTrue(_allow_match([matches[0]], {
            "start": matches[0]["start"] + 1,
            "end": matches[0]["end"] - 1,
        }))
        self.assertFalse(_allow_match([matches[0]], {
            "start": matches[0]["start"] + 2,
            "end": matches[0]["end"] + 2,
        }))
        chosen = _pick_matches_allowing_nested(matches)
        self.assertEqual([item["style"] for item in chosen], ["Bold", "CodeInline"])
        self.assertEqual(_pick_matches_allowing_nested([]), [])

    def test_segment_tree_and_overlap_index_queries(self):
        tree = _MaxEndTree(4)
        self.assertEqual(tree.range_max(0, 4), -1)
        self.assertEqual(tree.rightmost_gt(4, 0), -1)
        tree.update_max(0, 3)
        tree.update_max(2, 8)
        tree.update_max(2, 4)
        self.assertEqual(tree.range_max(0, 3), 8)
        self.assertEqual(tree.range_max(3, 3), -1)
        self.assertEqual(tree.rightmost_gt(3, 2), 2)
        self.assertEqual(tree.rightmost_gt(1, 3), -1)

        matches = [{"start": start, "end": start + 2} for start in (0, 4, 8, 12)]
        index = _MatchOverlapIndex(matches, chosen=[matches[0], matches[2]])
        self.assertTrue(index.accepts(4, 6))
        self.assertFalse(index.accepts(1, 5))
        index.add(4, 6)
        self.assertFalse(index.accepts(5, 9))

    def test_large_markdown_input_uses_indexed_overlap_path(self):
        source = " ".join(f"**item{i}**" for i in range(60))
        metadata, result = TextParser.markdown(source)
        self.assertEqual(len(metadata), 60)
        self.assertEqual(result, " ".join(f"item{i}" for i in range(60)))
        self.assertTrue(all(item["type"] == "Bold" for item in metadata))


if __name__ == "__main__":
    unittest.main()

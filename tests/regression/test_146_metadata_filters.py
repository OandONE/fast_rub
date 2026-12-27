import unittest

from fast_rub.types.update import Update
from fast_rub.utils.filters import (
    HasBold,
    HasItalic,
    HasLink,
    HasMono,
    HasSpoiler,
    HasStrike,
    HasUnderline,
    IsBold,
    IsItalic,
    IsLink,
    IsMono,
    IsSpoiler,
    IsStrike,
    IsUnderline,
)


HAS_FILTERS = (
    (HasBold, "Bold"),
    (HasItalic, "Italic"),
    (HasUnderline, "Underline"),
    (HasStrike, "Strike"),
    (HasMono, "Mono"),
    (HasSpoiler, "Spoiler"),
    (HasLink, "Link"),
)

IS_FILTERS = (
    (IsBold, "Bold"),
    (IsItalic, "Italic"),
    (IsUnderline, "Underline"),
    (IsStrike, "Strike"),
    (IsMono, "Mono"),
    (IsSpoiler, "Spoiler"),
    (IsLink, "Link"),
)


def make_update(text, metadata=None):
    message = {"text": text}
    if metadata is not None:
        message["metadata"] = {"meta_data_parts": metadata}
    return Update({"new_message": message}, client=None)


def metadata_part(kind, start, length):
    return {"type": kind, "from_index": start, "length": length}


class MetadataFilterTests(unittest.TestCase):
    def test_has_filters_find_matching_metadata_anywhere(self):
        for filter_class, metadata_type in HAS_FILTERS:
            with self.subTest(filter=filter_class.__name__):
                update = make_update(
                    "plain styled",
                    [
                        metadata_part("Other", 0, 5),
                        metadata_part(metadata_type, 6, 6),
                    ],
                )
                self.assertTrue(filter_class()(update))

    def test_has_filters_return_false_when_type_is_absent(self):
        update = make_update("plain", [metadata_part("Italic", 0, 5)])
        for filter_class, _ in HAS_FILTERS:
            with self.subTest(filter=filter_class.__name__):
                if filter_class is HasItalic:
                    continue
                self.assertFalse(filter_class()(update))

    def test_is_filters_match_when_their_ranges_cover_the_whole_text(self):
        text = "سلام"
        for filter_class, metadata_type in IS_FILTERS:
            with self.subTest(filter=filter_class.__name__):
                update = make_update(
                    text,
                    [metadata_part(metadata_type, 0, len(text))],
                )
                self.assertTrue(filter_class()(update))

    def test_is_filters_accept_multiple_adjacent_ranges(self):
        text = "abcd"
        for filter_class, metadata_type in IS_FILTERS:
            with self.subTest(filter=filter_class.__name__):
                update = make_update(
                    text,
                    [
                        metadata_part(metadata_type, 2, 2),
                        metadata_part(metadata_type, 0, 2),
                    ],
                )
                self.assertTrue(filter_class()(update))

    def test_is_filters_reject_other_styles_even_when_target_covers_text(self):
        text = "abcd"
        for filter_class, metadata_type in IS_FILTERS:
            other_type = "Italic" if metadata_type != "Italic" else "Bold"
            with self.subTest(filter=filter_class.__name__):
                update = make_update(
                    text,
                    [
                        metadata_part(metadata_type, 0, 4),
                        metadata_part(other_type, 1, 2),
                    ],
                )
                self.assertFalse(filter_class()(update))

    def test_is_filters_reject_partial_or_gapped_coverage(self):
        cases = (
            [metadata_part("Bold", 0, 2)],
            [metadata_part("Bold", 0, 1), metadata_part("Bold", 2, 2)],
            [metadata_part("Italic", 0, 4)],
        )
        for metadata in cases:
            with self.subTest(metadata=metadata):
                self.assertFalse(IsBold()(make_update("abcd", metadata)))

    def test_is_filters_use_utf16_offsets_for_non_bmp_characters(self):
        text = "A😀B"  # Four UTF-16 code units, but three Python characters.
        self.assertTrue(
            IsBold()(make_update(text, [metadata_part("Bold", 0, 4)]))
        )
        self.assertFalse(
            IsBold()(make_update(text, [metadata_part("Bold", 0, 3)]))
        )

    def test_is_filters_return_false_for_empty_text_or_missing_metadata(self):
        self.assertFalse(IsBold()(make_update("", [metadata_part("Bold", 0, 1)])))
        self.assertFalse(IsBold()(make_update("text")))


if __name__ == "__main__":
    unittest.main()

import unittest
from fast_rub.types.get_type import get_file_category

class FileCategoryTests(unittest.TestCase):
    def test_file_name_extensions_are_recognized(self):
        self.assertEqual(get_file_category("photo.png"), "Image")
        self.assertEqual(get_file_category("clip.mp4"), "Video")
        self.assertEqual(get_file_category("song.mp3"), "Music")

    def test_extension_only_and_unknown_names(self):
        self.assertEqual(get_file_category("png"), "Image")
        self.assertEqual(get_file_category("unknown.bin"), "other")
        self.assertIsNone(get_file_category(None))
        self.assertIsNone(get_file_category(""))

import unittest
from fast_rub.utils import Utils

class FileHelperTests(unittest.TestCase):
    def test_file_suffix_and_categories_are_case_insensitive(self):
        self.assertEqual(Utils.suffix_file("archive.tar.gz"), "gz")
        self.assertEqual(Utils.type_file("image.PNG"), "Image")
        self.assertEqual(Utils.type_file("movie.mp4"), "Video")
        self.assertEqual(Utils.type_file("document.pdf"), "File")

    def test_format_file_uses_expected_extensions(self):
        self.assertEqual(Utils.format_file("Image"), "Image.png")
        self.assertEqual(Utils.format_file("Video"), "Video.mp4")
        self.assertEqual(Utils.format_file("File"), "File")
        self.assertIsNone(Utils.format_file("unknown"))

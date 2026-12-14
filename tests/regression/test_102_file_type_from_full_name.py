import unittest
from fast_rub.types.update import File

class FileTypeFromFullNameTests(unittest.TestCase):
    def test_file_category_is_derived_from_full_filename(self):
        self.assertEqual(File({"file": {"file_name": "photo.PNG"}}).type_file, "Image")
        self.assertEqual(File({"file": {"file_name": "video.MP4"}}).type_file, "Video")
        self.assertEqual(File({"file": {"file_name": "track.MP3"}}).type_file, "Music")

    def test_unknown_extension_falls_back_to_file(self):
        self.assertEqual(File({"file": {"file_name": "archive.unknown"}}).type_file, "other")

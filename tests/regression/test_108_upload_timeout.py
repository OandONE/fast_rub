import unittest
from fast_rub.utils import Utils

class UploadTimeoutTests(unittest.TestCase):
    def test_small_uploads_keep_minimum_timeout(self):
        self.assertEqual(Utils.calculate_upload_timeout(0), 30)
        self.assertEqual(Utils.calculate_upload_timeout(1000), 30)

    def test_large_uploads_scale_timeout_with_size(self):
        self.assertEqual(Utils.calculate_upload_timeout(10_000_000, upload_speed_bps=1_000_000), 30)
        self.assertGreater(Utils.calculate_upload_timeout(100_000_000, upload_speed_bps=1_000_000), 100)

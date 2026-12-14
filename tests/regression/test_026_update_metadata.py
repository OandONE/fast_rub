import unittest
from fast_rub.types.update import MetaData

class UpdateMetadataTests(unittest.TestCase):
    def test_metadata_parts_are_wrapped(self):
        value = MetaData({"metadata": {"meta_data_parts": [{"type": "Bold", "from_index": 0, "length": 2}]}})
        self.assertEqual(value.metadata["meta_data_parts"][0]["type"], "Bold")
        self.assertEqual(value.meta_data_parts.type(0), "Bold")
        self.assertEqual(value.meta_data_parts.from_index(0), 0)

    def test_missing_metadata_returns_none(self):
        self.assertIsNone(MetaData({}).meta_data_parts)

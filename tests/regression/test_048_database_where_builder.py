import unittest
from fast_rub.db import DataBase

class DatabaseWhereBuilderTests(unittest.TestCase):
    def test_where_uses_parameters_and_is_null_for_none(self):
        clause, values = DataBase._where({"name": "Ada", "deleted": None, "active": True})
        self.assertIn('"name" = ?', clause)
        self.assertIn('"deleted" IS NULL', clause)
        self.assertIn('"active" = ?', clause)
        self.assertEqual(values, ["Ada", True])

    def test_where_and_order_fragments_reject_malicious_input(self):
        with self.assertRaises(TypeError):
            DataBase._where([("id", 1)])
        with self.assertRaises(ValueError):
            DataBase._where({"id; DROP": 1})
        with self.assertRaises(ValueError):
            DataBase._order_by("id DESC; DROP TABLE users")

import unittest
from fast_rub.db import DataBase

class DatabaseIdentifierTests(unittest.TestCase):
    def test_valid_identifiers_are_quoted(self):
        self.assertEqual(DataBase._identifier("users"), '"users"')
        self.assertEqual(DataBase._identifier("_private2"), '"_private2"')

    def test_invalid_identifiers_are_rejected(self):
        for value in ("", "user-name", "users; DROP TABLE users", "1table", "name space", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                DataBase._identifier(value)

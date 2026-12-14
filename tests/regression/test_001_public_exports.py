import unittest
import fast_rub
from fast_rub import Client, filters

class PublicExportsTests(unittest.TestCase):
    def test_primary_symbols_are_exported(self):
        self.assertIs(fast_rub.Client, Client)
        self.assertTrue(callable(filters.text))
        self.assertTrue(hasattr(fast_rub, "WaitManager"))
        self.assertTrue(hasattr(fast_rub, "SessionConfig"))

    def test_version_is_a_nonempty_string(self):
        self.assertIsInstance(fast_rub.__version__, str)
        self.assertTrue(fast_rub.__version__)

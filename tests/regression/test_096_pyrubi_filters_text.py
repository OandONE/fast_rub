import unittest
from types import SimpleNamespace
from fast_rub.pyrubi.filters import text, regex, commands, starts_with, ends_with

class PyrubiTextFilterTests(unittest.TestCase):
    def setUp(self):
        self.message = SimpleNamespace(text="/start now")

    def test_text_regex_and_commands(self):
        self.assertFalse(text("/start")(self.message))
        self.assertTrue(regex(r"^/start")(self.message))
        self.assertTrue(commands(["/start"])(self.message))
        self.assertFalse(commands(["/stop"])(self.message))

    def test_prefix_and_suffix_filters(self):
        self.assertTrue(starts_with("/start")(self.message))
        self.assertTrue(ends_with("now")(self.message))

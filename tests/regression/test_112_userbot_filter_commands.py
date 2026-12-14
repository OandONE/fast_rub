import unittest
from types import SimpleNamespace
from fast_rub.pyrubi.filters import commands, command, in_text, text_length

class UserbotCommandFilterTests(unittest.TestCase):
    def test_commands_are_case_insensitive_and_require_boundary(self):
        self.assertTrue(commands(["/start"])(SimpleNamespace(text="/START now")))
        self.assertFalse(commands(["/start"])(SimpleNamespace(text="/starter")))

    def test_single_command_substring_and_length(self):
        message = SimpleNamespace(text="/help about")
        self.assertTrue(in_text("about")(message))
        self.assertTrue(text_length(3, 20)(message))
        self.assertFalse(command("help")(message))

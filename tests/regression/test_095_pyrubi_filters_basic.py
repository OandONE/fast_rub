import unittest
from types import SimpleNamespace
from fast_rub.pyrubi import filters

class PyrubiBasicFiltersTests(unittest.TestCase):
    def test_chat_and_message_type_filters(self):
        message = SimpleNamespace(chat_type="User", message_type="Text")
        self.assertTrue(filters.is_user()(message) if callable(filters.is_user) else filters.is_user(message))

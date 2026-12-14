import unittest
from fast_rub import Client, SessionConfig

class ClientConstructorTests(unittest.TestCase):
    def test_string_and_config_session_inputs(self):
        legacy = Client("legacy", token="t", dry_run=True)
        configured = SessionConfig("configured", token="secret")
        modern = Client(configured, dry_run=True)
        self.assertEqual(legacy.name_session, "legacy")
        self.assertEqual(legacy.token, "t")
        self.assertIs(modern.session_config, configured)

    def test_invalid_session_inputs_are_rejected(self):
        with self.assertRaises(TypeError):
            Client(object(), dry_run=True)
        with self.assertRaises(TypeError):
            Client(SessionConfig("x", token="one"), token="two", dry_run=True)

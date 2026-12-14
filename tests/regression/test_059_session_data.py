import unittest
from fast_rub.db.session import SessionData, Session

class SessionDataTests(unittest.TestCase):
    def test_defaults_and_path_suffix(self):
        data = SessionData(token="secret")
        self.assertFalse(data.display_welcome)
        self.assertTrue(data.save_offset_id)
        self.assertEqual(Session._make_path("bot"), "bot.faru")

    def test_session_property_setters_update_backing_data(self):
        data = SessionData(token="old")
        session = Session("name", data, db=None)
        session.token = "new"
        session.offset_id = "offset"
        session.save_logs = True
        self.assertEqual(data.token, "new")
        self.assertEqual(data.offset_id, "offset")
        self.assertTrue(data.save_logs)

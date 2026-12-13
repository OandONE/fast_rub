import unittest
from fast_rub.db.message_keeper import MessageKeeper

class MessageKeeperLimitTests(unittest.TestCase):
    def test_path_suffix_and_limit_validation(self):
        keeper = MessageKeeper("session", 5)
        self.assertEqual(keeper.db_path, "session.db.faru")
        self.assertEqual(keeper.number_keeper, 5)
        with self.assertRaises(ValueError):
            MessageKeeper("bad", -1)

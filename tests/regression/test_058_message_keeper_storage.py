import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from fast_rub.db.message_keeper import MessageKeeper

class MessageKeeperStorageTests(unittest.IsolatedAsyncioTestCase):
    async def test_append_find_limit_clear_and_close(self):
        with tempfile.TemporaryDirectory() as directory:
            keeper = MessageKeeper(str(Path(directory) / "messages"), 2)
            try:
                def message(mid, text):
                    return SimpleNamespace(chat_id="g1", new_message=SimpleNamespace(message_id=mid), raw_data={"id": mid, "text": text})
                await keeper.append(message("1", "one"))
                await keeper.append(message("2", "two"))
                await keeper.append(message("3", "three"))
                self.assertEqual(await keeper.count_messages(), 2)
                self.assertIsNone(await keeper.find_message("g1", "1"))
                self.assertEqual((await keeper.find_message("g1", "3"))["text"], "three")
                self.assertEqual(len(await keeper.find_recent_messages("g1", 1)), 1)
                self.assertEqual(await keeper.clear_chat("g1"), 2)
            finally:
                await keeper.close()

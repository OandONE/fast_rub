import unittest
from fast_rub.core.conversation import Conversation
from fast_rub.utils.filters import text
from .support import bot_update

class ConversationFilterTests(unittest.IsolatedAsyncioTestCase):
    async def test_entry_filter_is_respected(self):
        conversation = Conversation()
        conversation.entry(filters=text("go"))(lambda *_: Conversation.END)
        self.assertFalse(await conversation.handle(bot_update("stop"), object()))
        self.assertFalse(await conversation.handle(bot_update("go"), object()))

import unittest
from fast_rub.core.conversation import Conversation
from .support import bot_update

class ConversationEntryTests(unittest.IsolatedAsyncioTestCase):
    async def test_entry_command_starts_state_machine(self):
        conversation = Conversation("wizard")
        events = []
        @conversation.entry(commands=["start"])
        async def enter(update, data):
            events.append(("entry", update.new_message.text))
            return "next"
        @conversation.state("next")
        async def next_state(update, data):
            events.append(("next", update.new_message.text))
            return Conversation.END
        client = object()
        self.assertTrue(await conversation.handle(bot_update("/start"), client))
        self.assertFalse(await conversation.handle(bot_update("done"), client))
        self.assertEqual(events, [("entry", "/start"), ("next", "done")])

    async def test_unmatched_message_does_not_start_conversation(self):
        conversation = Conversation()
        conversation.entry(commands=["go"])(lambda *_: "state")
        self.assertFalse(await conversation.handle(bot_update("nope"), object()))

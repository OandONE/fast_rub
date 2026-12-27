import asyncio
import unittest

from fast_rub.core.conversation import Conversation, ConversationManager

from .support import bot_update


class CountingFilter:
    def __init__(self):
        self.calls = 0

    def __call__(self, _update):
        self.calls += 1
        return True


class ConversationLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_manager_evaluates_entry_filter_only_once(self):
        conversation = Conversation(timeout=60)
        entry_filter = CountingFilter()

        @conversation.entry(filters=entry_filter)
        async def start(_update, _data):
            return "waiting"

        manager = ConversationManager()
        manager.add(conversation)

        self.assertTrue(await manager.handle(bot_update("go"), object()))
        self.assertEqual(entry_filter.calls, 1)

        for key in list(conversation._user_states):
            conversation._cleanup(key)

    async def test_manager_uses_snapshot_when_registry_changes_during_filter(self):
        manager = ConversationManager()
        first = Conversation(name="first")
        second = Conversation(name="second")
        manager.add(first)
        manager.add(second)

        async def mutate_registry(_update):
            await asyncio.sleep(0)
            manager.add(Conversation(name="added-during-iteration"))
            return False

        first._is_entry = mutate_registry

        self.assertFalse(await manager.handle(bot_update("hello"), object()))

    async def test_cleanup_removes_and_cancels_active_timeout(self):
        conversation = Conversation(timeout=60)
        conversation._user_states["chat"] = "waiting"
        conversation._user_data["chat"] = {}
        conversation._set_timeout("chat")
        timeout_task = conversation._user_timers["chat"]

        conversation._cleanup("chat")

        self.assertNotIn("chat", conversation._user_states)
        self.assertNotIn("chat", conversation._user_data)
        self.assertNotIn("chat", conversation._user_timers)

        await asyncio.sleep(0)
        self.assertTrue(timeout_task.cancelled())

    async def test_expired_timeout_removes_its_task_reference(self):
        conversation = Conversation(timeout=0)
        conversation._user_states["chat"] = "waiting"
        conversation._user_data["chat"] = {}
        conversation._set_timeout("chat")
        timeout_task = conversation._user_timers["chat"]

        await timeout_task

        self.assertNotIn("chat", conversation._user_states)
        self.assertNotIn("chat", conversation._user_data)
        self.assertNotIn("chat", conversation._user_timers)


    async def test_replacing_timeout_keeps_new_task_registered(self):
        conversation = Conversation(timeout=60)
        conversation._user_states["chat"] = "waiting"
        conversation._user_data["chat"] = {}

        conversation._set_timeout("chat")
        previous_task = conversation._user_timers["chat"]
        await asyncio.sleep(0)

        conversation._set_timeout("chat")
        replacement_task = conversation._user_timers["chat"]
        await asyncio.sleep(0)

        self.assertTrue(previous_task.cancelled())
        self.assertIs(
            conversation._user_timers.get("chat"),
            replacement_task,
        )

        conversation._cleanup("chat")
        await asyncio.sleep(0)


if __name__ == "__main__":
    unittest.main()

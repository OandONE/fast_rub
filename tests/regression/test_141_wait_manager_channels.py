import unittest
from types import MethodType, SimpleNamespace
from unittest.mock import AsyncMock, patch

from fast_rub.core.client._common import _managed_action
from fast_rub.core.client.internal import InternalMethods
from fast_rub.utils.wait_manager import WaitManager


class RecordingWaitManager(WaitManager):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.get_time_calls = []

    async def get_time(self, channel="sending", chat_id=None):
        self.get_time_calls.append((channel, chat_id))
        return await super().get_time(channel=channel, chat_id=chat_id)


class DummyClient:
    def __init__(self, wait_manager, defult_wait=None):
        self.config = SimpleNamespace(validate_chat_id=False)
        self.wait_manager = wait_manager
        self.defult_wait = defult_wait
        self._wait = MethodType(InternalMethods._wait, self)


@_managed_action(
    channel="banning",
    tracked={"chat_id": "chat_id"},
    hooks={},
)
async def _ban_action(self, chat_id, wait_send=None):
    return chat_id


@_managed_action(
    channel="forwarding",
    tracked={"chat_id": "from_chat_id", "to_chat_id": "to_chat_id"},
    hooks={},
)
async def _forward_action(self, from_chat_id, to_chat_id, wait_send=None):
    return from_chat_id, to_chat_id


@_managed_action(
    channel="sending",
    tracked={"chat_id": "chat_id"},
    hooks={},
)
async def _send_action(self, chat_id, wait_send=None):
    return chat_id


class ManagedActionWaitManagerTests(unittest.IsolatedAsyncioTestCase):
    def make_manager(self, **overrides):
        settings = {
            "low_traffic": 0,
            "medium_traffic": 0,
            "low_wait": 0.1,
            "medium_wait": 0.2,
            "high_wait": 0.3,
            "time_window": 100,
            "sending": True,
            "banning": True,
            "forwarding": True,
            "per_chat": True,
            "track_after_send": True,
        }
        settings.update(overrides)
        return RecordingWaitManager(**settings)

    async def test_ban_uses_banning_channel_and_chat_bucket(self):
        manager = self.make_manager()
        client = DummyClient(manager)
        chat_id = "g" + "1" * 32

        with patch(
            "fast_rub.core.client._common.asyncio.sleep",
            new_callable=AsyncMock,
        ) as sleep:
            await _ban_action(client, chat_id=chat_id)

        self.assertEqual(manager.get_time_calls, [("banning", chat_id)])
        self.assertEqual(len(manager._traffic["banning"][chat_id]), 1)
        self.assertEqual(manager._traffic["sending"], {})
        sleep.assert_awaited_once_with(0.3)

    async def test_forwarding_uses_destination_chat_bucket(self):
        manager = self.make_manager()
        client = DummyClient(manager)
        source_chat_id = "g" + "2" * 32
        destination_chat_id = "g" + "3" * 32

        with patch(
            "fast_rub.core.client._common.asyncio.sleep",
            new_callable=AsyncMock,
        ) as sleep:
            await _forward_action(
                client,
                from_chat_id=source_chat_id,
                to_chat_id=destination_chat_id,
            )

        self.assertEqual(
            manager.get_time_calls,
            [("forwarding", destination_chat_id)],
        )
        self.assertIn(destination_chat_id, manager._traffic["forwarding"])
        self.assertNotIn(source_chat_id, manager._traffic["forwarding"])
        sleep.assert_awaited_once_with(0.3)

    async def test_send_uses_sending_channel(self):
        manager = self.make_manager()
        client = DummyClient(manager)
        chat_id = "g" + "4" * 32

        with patch(
            "fast_rub.core.client._common.asyncio.sleep",
            new_callable=AsyncMock,
        ) as sleep:
            await _send_action(client, chat_id=chat_id)

        self.assertEqual(manager.get_time_calls, [("sending", chat_id)])
        self.assertEqual(len(manager._traffic["sending"][chat_id]), 1)
        sleep.assert_awaited_once_with(0.3)

    async def test_per_chat_lookup_works_without_track_after_send(self):
        manager = self.make_manager(track_after_send=False)
        client = DummyClient(manager)
        chat_id = "g" + "6" * 32
        manager.add_traffic(channel="banning", chat_id=chat_id)

        with patch(
            "fast_rub.core.client._common.asyncio.sleep",
            new_callable=AsyncMock,
        ) as sleep:
            await _ban_action(client, chat_id=chat_id)

        self.assertEqual(manager.get_time_calls, [("banning", chat_id)])
        sleep.assert_awaited_once_with(0.3)

    async def test_non_per_chat_mode_uses_global_bucket(self):
        manager = self.make_manager(per_chat=False)
        client = DummyClient(manager)
        chat_id = "g" + "7" * 32

        with patch(
            "fast_rub.core.client._common.asyncio.sleep",
            new_callable=AsyncMock,
        ) as sleep:
            await _ban_action(client, chat_id=chat_id)

        self.assertEqual(manager.get_time_calls, [("banning", None)])
        self.assertEqual(len(manager._traffic["banning"]["_global"]), 1)
        sleep.assert_awaited_once_with(0.3)

    async def test_explicit_zero_wait_is_not_replaced_by_manager_or_default(self):
        manager = self.make_manager()
        client = DummyClient(manager, defult_wait=5.0)
        chat_id = "g" + "5" * 32

        with patch(
            "fast_rub.core.client._common.asyncio.sleep",
            new_callable=AsyncMock,
        ) as sleep:
            await _send_action(client, chat_id=chat_id, wait_send=0)

        self.assertEqual(manager.get_time_calls, [])
        sleep.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()

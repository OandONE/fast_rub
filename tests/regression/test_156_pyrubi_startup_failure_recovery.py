import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from fast_rub.pyrubi.client.client import Client


class FakeNetwork:
    def __init__(self, **_kwargs):
        self.close = AsyncMock()


class FakeSocket:
    def __init__(self, **_kwargs):
        pass


class PyrubiStartupFailureRecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_run_retries_authentication_after_startup_failure(self):
        client = Client(session="startup-retry-test")
        networks = []
        sockets = []

        def make_network(**kwargs):
            network = FakeNetwork(**kwargs)
            networks.append(network)
            return network

        def make_socket(**kwargs):
            socket = FakeSocket(**kwargs)
            sockets.append(socket)
            return socket

        session_data = {
            "auth": "authenticated-session",
            "private_key": "private-key",
            "user": {"user_guid": "u-test"},
        }
        create_session = AsyncMock(
            side_effect=[RuntimeError("authentication failed"), session_data]
        )
        client.register_device = AsyncMock(return_value={"status": "OK"})
        client._api_run = AsyncMock()

        with (
            patch("fast_rub.pyrubi.client.client.Network", side_effect=make_network),
            patch("fast_rub.pyrubi.client.client.Socket", side_effect=make_socket),
            patch("fast_rub.pyrubi.client.client.Cryption", return_value=object()),
            patch(
                "fast_rub.pyrubi.sessions.sessions.Sessions.check_session_exists",
                return_value=False,
            ),
            patch(
                "fast_rub.pyrubi.sessions.sessions.Sessions.create_session",
                new=create_session,
            ),
            patch(
                "fast_rub.core.hotreload.run_hot_reload_if_enabled",
                new=AsyncMock(return_value=False),
            ),
        ):
            with self.assertRaisesRegex(RuntimeError, "authentication failed"):
                await client.run()

            self.assertFalse(client._is_started)
            self.assertFalse(client._is_starting)
            self.assertFalse(hasattr(client, "network"))
            self.assertFalse(hasattr(client, "socket"))
            self.assertFalse(hasattr(client, "crypto"))
            self.assertEqual(len(networks), 1)
            networks[0].close.assert_awaited_once_with()
            client._api_run.assert_not_awaited()

            await client.run()

        self.assertTrue(client._is_started)
        self.assertEqual(create_session.await_count, 2)
        self.assertEqual(len(networks), 3)
        self.assertEqual(len(sockets), 3)
        networks[1].close.assert_awaited_once_with()
        networks[2].close.assert_not_awaited()
        self.assertIs(client.network, networks[2])
        self.assertIs(client.socket, sockets[2])
        client.register_device.assert_awaited_once()
        client._api_run.assert_awaited_once_with()

    async def test_concurrent_start_is_rejected_without_duplicate_initialization(self):
        client = Client(auth="test-auth")
        networks = []
        start_handler_entered = asyncio.Event()
        release_start_handler = asyncio.Event()

        def make_network(**kwargs):
            network = FakeNetwork(**kwargs)
            networks.append(network)
            return network

        async def hold_start_handler():
            start_handler_entered.set()
            await release_start_handler.wait()

        with (
            patch("fast_rub.pyrubi.client.client.Network", side_effect=make_network),
            patch("fast_rub.pyrubi.client.client.Socket", side_effect=FakeSocket),
            patch("fast_rub.pyrubi.client.client.Cryption", return_value=object()),
        ):
            client._process_on_start = AsyncMock(side_effect=hold_start_handler)
            first_start = asyncio.create_task(client.start())
            await start_handler_entered.wait()

            with self.assertRaisesRegex(RuntimeError, "startup is already in progress"):
                await client.start()

            release_start_handler.set()
            await first_start

        self.assertTrue(client._is_started)
        self.assertFalse(client._is_starting)
        self.assertEqual(len(networks), 1)

    async def test_late_startup_failure_closes_runtime_and_allows_restart(self):
        client = Client(auth="test-auth")
        networks = []

        def make_network(**kwargs):
            network = FakeNetwork(**kwargs)
            networks.append(network)
            return network

        with (
            patch("fast_rub.pyrubi.client.client.Network", side_effect=make_network),
            patch("fast_rub.pyrubi.client.client.Socket", side_effect=FakeSocket),
            patch("fast_rub.pyrubi.client.client.Cryption", return_value=object()),
        ):
            client._process_on_ready = AsyncMock(
                side_effect=[RuntimeError("ready hook failed"), None]
            )

            with self.assertRaisesRegex(RuntimeError, "ready hook failed"):
                await client.start()

            self.assertFalse(client._is_started)
            self.assertFalse(client._is_starting)
            self.assertFalse(hasattr(client, "network"))
            networks[0].close.assert_awaited_once_with()

            await client.start()

        self.assertTrue(client._is_started)
        self.assertEqual(len(networks), 2)
        self.assertIs(client.network, networks[1])
        networks[1].close.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()

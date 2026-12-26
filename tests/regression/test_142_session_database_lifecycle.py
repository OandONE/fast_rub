import logging
import tempfile
import unittest
from pathlib import Path

from fast_rub.core.client.client import Client
from fast_rub.db.session import Session


class _Network:
    def __init__(self, fail_on_close: bool = False) -> None:
        self.fail_on_close = fail_on_close

    async def close(self) -> None:
        if self.fail_on_close:
            raise RuntimeError("network close failed")


def _make_client(session: Session, network: _Network) -> Client:
    client = object.__new__(Client)
    client.logger = logging.getLogger("fast_rub.session-lifecycle-test")
    client._running = False
    client._dashboard_task = None
    client._admin_task = None
    client.stats = None
    client._pending_tasks = set()
    client.network = network
    client.session = session
    client.token = session.token
    client.name_session = "bot"
    client.base_urls = []
    client.main_url = ""
    client._on_shutdown_handlers = []
    client._on_closed_handlers = []
    return client


class SessionDatabaseLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def _open_reconnected_session(self, directory: str) -> Session:
        session = await Session.open(
            str(Path(directory) / "bot"),
            token="test-token",
        )

        # Client.start() closes the connection after loading the session.
        await session.close()
        self.assertIsNone(session._db._conn)

        # Polling later calls Session.save(), which lazily reopens it.
        session.offset_id = "next-update"
        await session.save()
        self.assertIsNotNone(session._db._conn)
        self.assertFalse(session._db._closed)
        return session

    async def test_client_close_releases_connection_reopened_by_session_save(self):
        with tempfile.TemporaryDirectory() as directory:
            session = await self._open_reconnected_session(directory)
            try:
                client = _make_client(session, _Network())
                await client.close()

                self.assertIsNone(session._db._conn)
                self.assertTrue(session._db._closed)
            finally:
                await session.close()

    async def test_session_connection_closes_even_if_network_close_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            session = await self._open_reconnected_session(directory)
            try:
                client = _make_client(session, _Network(fail_on_close=True))
                closed_state = []

                async def after_cleanup():
                    closed_state.append((
                        hasattr(client, "network"),
                        hasattr(client, "session"),
                        hasattr(client, "logger"),
                    ))

                client._on_closed_handlers.append(after_cleanup)
                with self.assertRaisesRegex(RuntimeError, "network close failed"):
                    await client.close()

                self.assertIsNone(session._db._conn)
                self.assertTrue(session._db._closed)
                self.assertEqual(closed_state, [(False, False, True)])
            finally:
                await session.close()


if __name__ == "__main__":
    unittest.main()

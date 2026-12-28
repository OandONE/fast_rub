import asyncio
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fast_rub.pyrubi.client.client import Client as PyrubiClient
import fast_rub.pyrubi.network.socket as socket_module
from fast_rub.pyrubi.network.socket import Socket


class FakeWebSocket:
    def __init__(self):
        self.sent_text = []
        self.close = AsyncMock()

    async def send_text(self, payload):
        self.sent_text.append(payload)


class FakeWebSocketContext:
    def __init__(self, websocket):
        self.websocket = websocket

    async def __aenter__(self):
        return self.websocket

    async def __aexit__(self, *_args):
        return False


class FakeHTTPClient:
    def __init__(self, websocket):
        self.websocket_instance = websocket

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    def websocket(self, _url):
        return FakeWebSocketContext(self.websocket_instance)


class PyrubiSocketLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_connect_runs_hooks_in_order_and_cancels_keep_alive(self):
        events = []
        websocket = FakeWebSocket()
        client = SimpleNamespace(
            antispam=None,
            session_data={"auth": "test-auth"},
            api_version=6,
            _process_before_run=AsyncMock(side_effect=lambda: events.append("before")),
            _process_on_live=AsyncMock(side_effect=lambda: events.append("live")),
            _process_after_run=AsyncMock(side_effect=lambda: events.append("after")),
            _process_on_error=AsyncMock(),
            get_chats_updates=AsyncMock(),
        )
        socket = Socket(client)
        keep_alive_tasks = []

        async def process_on_run():
            events.append("run")
            keep_alive_tasks.append(socket._keep_alive_task)
            socket._running = False

        client._process_on_run = process_on_run

        http_context = FakeHTTPClient(websocket)
        websocket_module = ModuleType("httpx2.websockets")
        websocket_module.WebSocketDisconnect = type("WebSocketDisconnect", (Exception,), {})

        with (
            patch.dict("sys.modules", {"httpx2.websockets": websocket_module}),
            patch.object(
                socket_module.Helper,
                "get_socket_server",
                new=AsyncMock(return_value="wss://socket.test"),
            ),
            patch.object(socket_module.httpx2, "AsyncClient", return_value=http_context),
        ):
            await socket.connect()

        self.assertEqual(events, ["before", "live", "run", "after"])
        self.assertEqual(len(keep_alive_tasks), 1)
        self.assertTrue(keep_alive_tasks[0].cancelled())
        self.assertIsNone(socket._keep_alive_task)
        client.get_chats_updates.assert_not_awaited()

    async def test_connect_aborts_if_stopped_while_resolving_socket_server(self):
        lookup_started = asyncio.Event()
        allow_lookup_to_finish = asyncio.Event()
        client = SimpleNamespace(
            antispam=None,
            _process_before_run=AsyncMock(),
            _process_after_run=AsyncMock(),
            _process_on_error=AsyncMock(),
        )
        socket = Socket(client)

        async def resolve_socket_server():
            lookup_started.set()
            await allow_lookup_to_finish.wait()
            return "wss://socket.test"

        with (
            patch.object(
                socket_module.Helper,
                "get_socket_server",
                new=AsyncMock(side_effect=resolve_socket_server),
            ),
            patch.object(socket_module.httpx2, "AsyncClient") as http_factory,
        ):
            connecting = asyncio.create_task(socket.connect())
            await lookup_started.wait()
            await socket.stop()
            allow_lookup_to_finish.set()
            await connecting

        http_factory.assert_not_called()
        client._process_after_run.assert_awaited_once_with()
        self.assertFalse(socket._running)
        self.assertIsNone(socket._ws)

    async def test_on_run_callback_supports_sync_and_async_handlers_and_continues_after_error(self):
        events = []
        logger = Mock()

        def sync_handler():
            events.append("sync")

        async def async_handler():
            events.append("async")

        def failing_handler():
            raise RuntimeError("callback failed")

        def final_handler():
            events.append("final")

        client = SimpleNamespace(
            _on_run_handlers=[sync_handler, async_handler, failing_handler, final_handler],
            logger=logger,
        )

        await PyrubiClient._process_on_run(client)

        self.assertEqual(events, ["sync", "async", "final"])
        logger.exception.assert_called_once_with("Pyrubi on_run callback failed")

    async def test_stop_cancels_and_awaits_keep_alive_task(self):
        client = SimpleNamespace(
            antispam=None,
            _process_on_error=AsyncMock(),
        )
        socket = Socket(client)
        websocket = FakeWebSocket()
        socket._ws = websocket
        socket._running = True
        task_started = asyncio.Event()

        async def waiting_keep_alive(_websocket):
            task_started.set()
            await asyncio.Event().wait()

        socket.keep_alive = waiting_keep_alive
        task = asyncio.create_task(socket.keep_alive(websocket))
        socket._keep_alive_task = task
        await task_started.wait()

        await socket.stop()

        self.assertTrue(task.cancelled())
        self.assertIsNone(socket._keep_alive_task)
        websocket.close.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()

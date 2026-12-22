import asyncio
import sys
import threading
import types
import unittest
from unittest.mock import AsyncMock, patch

from fast_rub.core.webhook_server import WebhookServer
from fast_rub.types import WebhookConfig


class FakeJSONResponse:
    def __init__(self, content, status_code=200):
        self.content = content
        self.status_code = status_code


class WebhookServerTests(unittest.IsolatedAsyncioTestCase):
    def make_server(self, client=None, backend="fastapi"):
        server = WebhookServer.__new__(WebhookServer)
        server.client = client or types.SimpleNamespace(
            token="secret",
            _process_webhook_push=AsyncMock(),
            _process_button_push=AsyncMock(),
        )
        server.config = WebhookConfig(backend=backend)
        server.logger = __import__("logging").getLogger("test.webhook")
        server.backend = backend
        server._server = None
        server._loop = None
        return server

    def fake_fastapi_modules(self):
        package = types.ModuleType("fastapi")
        package.__path__ = []
        responses = types.ModuleType("fastapi.responses")
        responses.JSONResponse = FakeJSONResponse
        return {"fastapi": package, "fastapi.responses": responses}

    async def test_fastapi_handler_routes_regular_and_inline_payloads(self):
        server = self.make_server()
        request = types.SimpleNamespace(json=AsyncMock(return_value={"update": 1}))
        with patch.dict(sys.modules, self.fake_fastapi_modules()):
            regular = await server._handle_webhook(request, "ReceiveUpdate")
            inline = await server._handle_webhook(request, "ReceiveInlineMessage")

        self.assertEqual(regular.content, {"status": "ok"})
        self.assertEqual(inline.content, {"status": "ok"})
        server.client._process_webhook_push.assert_awaited_once_with(
            {"update": 1}, "ReceiveUpdate"
        )
        server.client._process_button_push.assert_awaited_once_with({"update": 1})

    async def test_fastapi_handler_returns_error_response_on_bad_payload(self):
        server = self.make_server()
        server.client._process_webhook_push.side_effect = ValueError("invalid payload")
        request = types.SimpleNamespace(json=AsyncMock(return_value={"bad": True}))
        with patch.dict(sys.modules, self.fake_fastapi_modules()):
            response = await server._handle_webhook(request, "ReceiveUpdate")

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.content["status"], "error")
        self.assertIn("invalid payload", response.content["detail"])

    async def test_fastapi_stop_waits_for_server_task(self):
        server = self.make_server()

        class FakeConfig:
            def __init__(self, app, **kwargs):
                self.app = app
                self.kwargs = kwargs

        class FakeServer:
            def __init__(self, config):
                self.config = config
                self.should_exit = False
                self.exited = False

            async def serve(self):
                while not self.should_exit:
                    await asyncio.sleep(0)
                self.exited = True

        uvicorn = types.ModuleType("uvicorn")
        uvicorn.Config = FakeConfig
        uvicorn.Server = FakeServer
        server.app = object()

        with patch.dict(sys.modules, {"uvicorn": uvicorn}):
            start_task = asyncio.create_task(server.start())
            while server._server is None:
                await asyncio.sleep(0)

            await server.stop()
            self.assertTrue(start_task.done())

        self.assertTrue(server._server.should_exit)
        self.assertTrue(server._server.exited)

    async def test_fastapi_start_and_stop_control_uvicorn_server(self):
        server = self.make_server()
        class FakeConfig:
            def __init__(self, app, **kwargs):
                self.app = app
                self.kwargs = kwargs
        class FakeServer:
            def __init__(self, config):
                self.config = config
                self.should_exit = False
                self.serve = AsyncMock()
        uvicorn = types.ModuleType("uvicorn")
        uvicorn.Config = FakeConfig
        uvicorn.Server = FakeServer
        server.app = object()
        with patch.dict(sys.modules, {"uvicorn": uvicorn}):
            await server.start()
            self.assertIs(server._loop, asyncio.get_running_loop())
            self.assertEqual(server._server.config.kwargs["host"], server.config.host)
            await server.stop()

        self.assertTrue(server._server.should_exit)
        server._server.serve.assert_awaited_once()


class FlaskWebhookHandlerTests(unittest.IsolatedAsyncioTestCase):
    async def test_flask_handler_dispatches_update_on_client_loop(self):
        client = types.SimpleNamespace(
            _process_webhook_push=AsyncMock(),
            _process_button_push=AsyncMock(),
        )
        server = WebhookServer.__new__(WebhookServer)
        server.client = client
        server.logger = __import__("logging").getLogger("test.webhook.flask")
        server._loop = asyncio.get_running_loop()
        flask = types.ModuleType("flask")
        flask.jsonify = lambda payload: {"json": payload}
        request = types.SimpleNamespace(get_json=lambda: {"event": 7})

        with patch.dict(sys.modules, {"flask": flask}):
            result = await asyncio.to_thread(
                server._handle_webhook_flask, request, "ReceiveUpdate"
            )

        self.assertEqual(result, {"json": {"status": "ok"}})
        client._process_webhook_push.assert_awaited_once_with(
            {"event": 7}, "ReceiveUpdate"
        )

    async def test_flask_handler_returns_error_when_client_loop_is_unavailable(self):
        client = types.SimpleNamespace(
            _process_webhook_push=AsyncMock(),
            _process_button_push=AsyncMock(),
        )
        server = WebhookServer.__new__(WebhookServer)
        server.client = client
        server.logger = __import__("logging").getLogger("test.webhook.flask")
        server._loop = None
        flask = types.ModuleType("flask")
        flask.jsonify = lambda payload: {"json": payload}
        request = types.SimpleNamespace(get_json=lambda: {})

        with patch.dict(sys.modules, {"flask": flask}):
            result, status = server._handle_webhook_flask(
                request, "ReceiveUpdate"
            )

        self.assertEqual(status, 500)
        self.assertEqual(result["json"]["status"], "error")
        self.assertIn("event loop is not running", result["json"]["detail"])

    async def test_flask_server_runs_outside_and_stops_cleanly(self):
        class FakeWerkzeugServer:
            def __init__(self):
                self.started = threading.Event()
                self.stopped = threading.Event()
                self.closed = False

            def serve_forever(self):
                self.started.set()
                self.stopped.wait(timeout=2)

            def shutdown(self):
                self.stopped.set()

            def server_close(self):
                self.closed = True

        fake_server = FakeWerkzeugServer()
        werkzeug = types.ModuleType("werkzeug")
        werkzeug.__path__ = []
        serving = types.ModuleType("werkzeug.serving")
        serving.make_server = lambda *args, **kwargs: fake_server
        server = WebhookServer.__new__(WebhookServer)
        server.client = types.SimpleNamespace()
        server.config = WebhookConfig(backend="flask", host="127.0.0.1", port=0)
        server.logger = __import__("logging").getLogger("test.webhook.flask.server")
        server.backend = "flask"
        server._server = None
        server._loop = None
        server._server_thread = None
        server._serve_future = None
        server.app = object()

        with patch.dict(sys.modules, {"werkzeug": werkzeug, "werkzeug.serving": serving}):
            start_task = asyncio.create_task(server.start())
            await asyncio.to_thread(fake_server.started.wait, 1)
            self.assertTrue(fake_server.started.is_set())
            await server.stop()
            await start_task

        self.assertTrue(fake_server.closed)
        self.assertIsNone(server._server)


if __name__ == "__main__":
    unittest.main()

import asyncio
import sys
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

    async def test_loop_is_reused_and_recreated_after_close(self):
        server = self.make_server()
        first = server._get_or_create_loop()
        self.assertIs(server._get_or_create_loop(), first)
        first.close()
        second = server._get_or_create_loop()
        self.assertIsNot(second, first)
        second.close()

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
            self.assertEqual(server._server.config.kwargs["host"], server.config.host)
            await server.stop()

        self.assertTrue(server._server.should_exit)
        server._server.serve.assert_awaited_once()


class FlaskWebhookHandlerTests(unittest.TestCase):
    def test_flask_handler_dispatches_update_and_returns_json(self):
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
        request = types.SimpleNamespace(get_json=lambda: {"event": 7})
        with patch.dict(sys.modules, {"flask": flask}):
            result = server._handle_webhook_flask(request, "ReceiveUpdate")
        self.assertEqual(result, {"json": {"status": "ok"}})
        client._process_webhook_push.assert_awaited_once_with(
            {"event": 7}, "ReceiveUpdate"
        )
        server._loop.close()

    def test_flask_handler_returns_error_and_invalid_backend_is_rejected(self):
        flask = types.ModuleType("flask")
        flask.jsonify = lambda payload: {"json": payload}
        client = types.SimpleNamespace(
            _process_webhook_push=AsyncMock(side_effect=RuntimeError("boom")),
            _process_button_push=AsyncMock(),
        )
        server = WebhookServer.__new__(WebhookServer)
        server.client = client
        server.logger = __import__("logging").getLogger("test.webhook.flask")
        server._loop = None
        request = types.SimpleNamespace(get_json=lambda: {})
        with patch.dict(sys.modules, {"flask": flask}):
            result, status = server._handle_webhook_flask(request, "ReceiveUpdate")
        self.assertEqual(status, 500)
        self.assertEqual(result["json"]["status"], "error")
        server._loop.close()

        with self.assertRaises(ValueError):
            WebhookServer(object(), WebhookConfig(backend="unknown"))


if __name__ == "__main__":
    unittest.main()

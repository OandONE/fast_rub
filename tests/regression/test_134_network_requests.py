import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx2

from fast_rub.network.network import Network
from fast_rub.exceptions.api import ServerRubikaError


class FakeResponse:
    def __init__(self, status_code=200, payload=None, headers=None, text=""):
        self.status_code = status_code
        self.payload = {"status": "OK", "data": {}} if payload is None else payload
        self.headers = headers or {}
        self.text = text
        self.is_success = 200 <= status_code < 300

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload

    def raise_for_status(self):
        if not self.is_success:
            request = httpx2.Request("GET", "https://example.test")
            httpx2.Response(self.status_code, request=request).raise_for_status()


class FakeHTTPClient:
    def __init__(self, responses=None):
        self.responses = list(responses or [])
        self.is_closed = False
        self.calls = []

    async def _respond(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        result = self.responses.pop(0)
        if isinstance(result, BaseException):
            raise result
        return result

    async def post(self, url, **kwargs):
        return await self._respond("POST", url, **kwargs)

    async def get(self, url, **kwargs):
        return await self._respond("GET", url, **kwargs)

    async def head(self, url, **kwargs):
        return await self._respond("HEAD", url, **kwargs)

    async def aclose(self):
        self.is_closed = True


def make_core(**overrides):
    values = {
        "max_retries": 2,
        "max_retries_download": 1,
        "max_retries_upload": 1,
        "config": SimpleNamespace(retry_on_timeout=True),
        "default_disable_notification": None,
        "base_urls": [],
        "token": "token",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class NetworkRequestTests(unittest.IsolatedAsyncioTestCase):
    def make_network(self, responses=None, **core_options):
        core = make_core(**core_options)
        network = Network(core, rate_limit=2, user_agent="FastRub-Test")
        network._client = FakeHTTPClient(responses)
        return network, core

    def test_constructor_and_retry_helpers_validate_inputs(self):
        with self.assertRaises(ValueError):
            Network(make_core(), rate_limit=0)
        with self.assertRaises(ValueError):
            Network(make_core(), rate_limit=True)

        network, _ = self.make_network()
        self.assertTrue(network._is_retryable_status(503))
        self.assertFalse(network._is_retryable_status(404))
        self.assertEqual(network._retry_after(None), None)
        self.assertEqual(network._retry_after(FakeResponse(headers={"Retry-After": "2.5"})), 2.5)
        self.assertEqual(network._retry_after(FakeResponse(headers={"Retry-After": "-3"})), 0.0)
        self.assertIsNone(network._retry_after(FakeResponse(headers={"Retry-After": "not-a-date"})))
        self.assertEqual(network._resolve_retries(3), 3)
        self.assertEqual(network._resolve_retries(None, 4), 4)
        with self.assertRaises(ValueError):
            network._resolve_retries(0)

    async def test_build_client_kwargs_and_lifecycle(self):
        network = Network(make_core(), proxy="http://proxy.test:8080", ssl_verify=False)
        network.user_agent = "FastRub-Test"
        kwargs = network._build_client_kwargs()
        self.assertEqual(kwargs["proxy"], "http://proxy.test:8080")
        self.assertFalse(kwargs["verify"])
        self.assertEqual(kwargs["headers"]["User-Agent"], "FastRub-Test")
        self.assertTrue(kwargs["http1"])

        created = FakeHTTPClient()
        with patch("fast_rub.network.network.httpx2.AsyncClient", return_value=created):
            await network.start(start_worker=False)
            self.assertIs(network._client, created)
            await network.close()
        self.assertTrue(network._closed)
        self.assertTrue(created.is_closed)
        with self.assertRaises(RuntimeError):
            await network._ensure_client()

    async def test_do_request_supports_post_get_and_head(self):
        responses = [FakeResponse(), FakeResponse(), FakeResponse()]
        network, _ = self.make_network(responses)
        for method in ("POST", "GET", "HEAD"):
            response = await network._do_request(
                "https://example.test", method, {"key": "value"}, None,
                max_retries=1, timeout=7,
            )
            self.assertEqual(response.status_code, 200)

        self.assertEqual([call[0] for call in network._client.calls], ["POST", "GET", "HEAD"])
        self.assertEqual(network._client.calls[0][2]["headers"]["User-Agent"], "FastRub-Test")
        with self.assertRaises(ValueError):
            await network._do_request(
                "https://example.test", "PATCH", None, None,
                max_retries=1, timeout=1,
            )

    async def test_do_request_retries_retryable_status_and_connection_errors(self):
        network, _ = self.make_network([FakeResponse(503), FakeResponse()])
        network._retry_delay = lambda *_args: 0
        with patch("fast_rub.network.network.asyncio.sleep", new=AsyncMock()):
            response = await network._do_request(
                "https://example.test", "GET", None, None,
                max_retries=2, timeout=1,
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(network._client.calls), 2)

        network, _ = self.make_network([
            httpx2.ConnectError("temporary failure"),
            FakeResponse(),
        ])
        network._retry_delay = lambda *_args: 0
        with patch("fast_rub.network.network.asyncio.sleep", new=AsyncMock()):
            response = await network._do_request(
                "https://example.test", "GET", None, None,
                max_retries=2, timeout=1,
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(network._client.calls), 2)

    async def test_timeout_retry_obeys_client_configuration(self):
        network, _ = self.make_network(
            [httpx2.TimeoutException("timeout")],
            config=SimpleNamespace(retry_on_timeout=False),
        )
        with self.assertRaises(httpx2.TimeoutException):
            await network._do_request(
                "https://example.test", "GET", None, None,
                max_retries=2, timeout=1,
            )

    async def test_request_runs_before_and_after_hooks(self):
        before = AsyncMock(side_effect=lambda **kwargs: kwargs["data"])
        after = AsyncMock()
        core = make_core()
        core._trigger_before_send_request = before
        core._trigger_after_send_request = after
        network = Network(core)
        network._client = FakeHTTPClient([FakeResponse()])
        result = await network.request(
            "https://example.test", {"text": "hello"}, "POST"
        )
        self.assertEqual(result.status_code, 200)
        before.assert_awaited_once()
        after.assert_awaited_once()
        self.assertEqual(after.await_args.kwargs["result"], result)


class NetworkHighLevelTests(unittest.IsolatedAsyncioTestCase):
    async def test_send_request_falls_back_to_next_base_url_and_runs_hooks(self):
        core = make_core(base_urls=["https://one/", "https://two/"])
        before = AsyncMock(side_effect=lambda **kwargs: kwargs["data"])
        after = AsyncMock()
        core._trigger_before_send_request = before
        core._trigger_after_send_request = after
        network = Network(core)
        network.request = AsyncMock(side_effect=[
            httpx2.ConnectError("first host unavailable"),
            FakeResponse(payload={"status": "OK", "data": {"message_id": "x"}}),
        ])

        result = await network.send_request(
            "sendMessage", {"disable_notification": None, "text": "hi"}
        )
        self.assertEqual(result, {"message_id": "x"})
        self.assertEqual(network.request.await_count, 2)
        self.assertEqual(core.default_disable_notification, None)
        before.assert_awaited_once()
        after.assert_awaited_once()

    async def test_send_request_rejects_invalid_json_and_error_payload(self):
        core = make_core(base_urls=["https://one/"])
        network = Network(core)
        network.request = AsyncMock(return_value=FakeResponse(payload=ValueError("bad json")))
        with self.assertRaises(ServerRubikaError):
            await network.send_request("getMe")

        network.request = AsyncMock(return_value=FakeResponse(payload={"status": "ERROR"}))
        with self.assertRaises(ServerRubikaError):
            await network.send_request("getMe")

    async def test_send_request_raises_last_connection_error(self):
        core = make_core(base_urls=["https://one/"])
        network = Network(core)
        network.request = AsyncMock(side_effect=httpx2.ConnectError("offline"))
        with self.assertRaises(httpx2.ConnectError):
            await network.send_request("getMe")


if __name__ == "__main__":
    unittest.main()

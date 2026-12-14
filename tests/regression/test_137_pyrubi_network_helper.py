import unittest
from unittest.mock import AsyncMock, patch

import httpx2

from fast_rub.pyrubi.network.helper import Helper


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload
        self.checked = False

    def raise_for_status(self):
        self.checked = True

    def json(self):
        return self.payload


class PyrubiNetworkHelperTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.old_client = Helper._client
        self.old_lock = Helper._client_lock
        Helper._client = None
        Helper._client_lock = None

    async def asyncTearDown(self):
        await Helper.close()
        Helper._client = self.old_client
        Helper._client_lock = self.old_lock

    async def test_get_client_is_shared_and_recreated_when_closed(self):
        client = type("FakeClient", (), {"is_closed": False, "aclose": AsyncMock()})()
        with patch("fast_rub.pyrubi.network.helper.httpx2.AsyncClient", return_value=client) as factory:
            first, second = await __import__("asyncio").gather(
                Helper._get_client(), Helper._get_client()
            )
        self.assertIs(first, second)
        factory.assert_called_once()

        client.is_closed = True
        replacement = type("FakeClient", (), {"is_closed": False, "aclose": AsyncMock()})()
        with patch("fast_rub.pyrubi.network.helper.httpx2.AsyncClient", return_value=replacement):
            self.assertIs(await Helper._get_client(), replacement)

    async def test_get_dcmess_checks_http_status_and_returns_data(self):
        response = FakeResponse({"data": {"socket": {"one": "wss://socket.test"}}})
        client = type("FakeClient", (), {"get": AsyncMock(return_value=response)})()
        with patch.object(Helper, "_get_client", new=AsyncMock(return_value=client)):
            result = await Helper.get_dcmess()
        self.assertEqual(result, {"socket": {"one": "wss://socket.test"}})
        self.assertTrue(response.checked)
        client.get.assert_awaited_once_with("https://getdcmess.iranlms.ir/")

    async def test_api_and_socket_server_selection(self):
        with patch("fast_rub.pyrubi.network.helper.randint", return_value=3):
            self.assertEqual(Helper.get_api_server(), "https://messengerg2c3.iranlms.ir")

        servers = {"socket": {"one": "wss://one", "two": "wss://two"}}
        with patch.object(Helper, "get_dcmess", new=AsyncMock(return_value=servers)), patch(
            "fast_rub.pyrubi.network.helper.choice", side_effect=lambda values: values[0]
        ):
            self.assertEqual(await Helper.get_socket_server(), "wss://one")

    async def test_close_only_closes_an_open_shared_client(self):
        client = type("FakeClient", (), {"is_closed": False, "aclose": AsyncMock()})()
        Helper._client = client
        await Helper.close()
        client.aclose.assert_awaited_once()
        self.assertIsNone(Helper._client)

        already_closed = type("FakeClient", (), {"is_closed": True, "aclose": AsyncMock()})()
        Helper._client = already_closed
        await Helper.close()
        already_closed.aclose.assert_not_awaited()
        self.assertIs(Helper._client, already_closed)


if __name__ == "__main__":
    unittest.main()

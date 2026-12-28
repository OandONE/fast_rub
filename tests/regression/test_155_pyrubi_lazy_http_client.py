import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fast_rub.pyrubi.client.client import Client
from fast_rub.pyrubi.network.network import Network


class FakeResponse:
    def __init__(self, content=b"image-bytes"):
        self.content = content
        self.status_checked = False

    def raise_for_status(self):
        self.status_checked = True


class FakeHTTPClient:
    def __init__(self, response=None, *, is_closed=False):
        self.response = response or FakeResponse()
        self.is_closed = is_closed
        self.get = AsyncMock(return_value=self.response)
        self.aclose = AsyncMock()


class PyrubiLazyHTTPClientTests(unittest.IsolatedAsyncioTestCase):
    def make_network(self):
        core = SimpleNamespace(
            session_data={},
            crypto=object(),
            platform="web",
            api_version=6,
            time_out=10,
            show_progress_bar=False,
            proxy=None,
        )
        return Network(core)

    async def test_get_url_content_initializes_client_on_first_request(self):
        network = self.make_network()
        response = FakeResponse(b"first-image")
        http_client = FakeHTTPClient(response)

        with patch(
            "fast_rub.pyrubi.network.network.httpx2.AsyncClient",
            return_value=http_client,
        ) as factory:
            content = await network.get_url_content("https://example.test/image.jpg")

        self.assertEqual(content, b"first-image")
        self.assertIs(network._client, http_client)
        self.assertTrue(response.status_checked)
        http_client.get.assert_awaited_once_with("https://example.test/image.jpg")
        factory.assert_called_once()

    async def test_get_url_content_recreates_a_closed_client(self):
        network = self.make_network()
        closed_client = FakeHTTPClient(is_closed=True)
        replacement = FakeHTTPClient(FakeResponse(b"replacement-image"))
        network._client = closed_client

        with patch(
            "fast_rub.pyrubi.network.network.httpx2.AsyncClient",
            return_value=replacement,
        ) as factory:
            content = await network.get_url_content("https://example.test/image.jpg")

        self.assertEqual(content, b"replacement-image")
        self.assertIs(network._client, replacement)
        closed_client.get.assert_not_awaited()
        replacement.get.assert_awaited_once()
        factory.assert_called_once()

    async def test_send_live_fetches_url_thumbnail_through_network(self):
        network = SimpleNamespace(
            get_url_content=AsyncMock(return_value=b"remote-image"),
            request=AsyncMock(return_value={"status": "OK"}),
        )
        client = SimpleNamespace(network=network)
        send_live_impl = Client._api_send_live.__wrapped__

        with patch("fast_rub.pyrubi.client.client.Utils.checkLink", return_value=True), patch(
            "fast_rub.pyrubi.client.client.Utils.getImageThumbnail",
            return_value="encoded-thumbnail",
        ):
            result = await send_live_impl(
                client,
                object_guid="g0chat",
                thumb_inline="https://example.test/live.jpg",
            )

        self.assertEqual(result, {"status": "OK"})
        network.get_url_content.assert_awaited_once_with(
            "https://example.test/live.jpg"
        )
        network.request.assert_awaited_once()
        self.assertEqual(
            network.request.await_args.kwargs["input"]["thumb_inline"],
            "encoded-thumbnail",
        )

    async def test_file_custom_thumbnail_uses_managed_network_client(self):
        upload_data = {
            "dc_id": "1",
            "id": "uploaded-file-id",
            "file_name": "image.jpg",
            "size": 12,
            "mime": "image/jpeg",
            "access_hash_rec": "access-hash",
            "file": b"uploaded-image",
        }
        network = SimpleNamespace(
            upload=AsyncMock(return_value=upload_data),
            get_url_content=AsyncMock(return_value=b"remote-thumbnail"),
            request=AsyncMock(return_value={"status": "OK"}),
        )
        client = SimpleNamespace(
            network=network,
            config=SimpleNamespace(validate_chat_id=False),
            _wait_send=AsyncMock(),
        )
        send_file_impl = Client.base_send_file_inline.__wrapped__

        with patch("fast_rub.pyrubi.client.client.Utils.checkLink", return_value=True), patch(
            "fast_rub.pyrubi.client.client.Utils.getImageThumbnail",
            return_value="encoded-thumbnail",
        ), patch(
            "fast_rub.pyrubi.client.client.Utils.getImageSize",
            return_value=(640, 480),
        ):
            result = await send_file_impl(
                client,
                object_guid="g0chat",
                file="local-image.jpg",
                type="Image",
                custom_thumb_inline="https://example.test/thumb.jpg",
            )

        self.assertEqual(result, {"status": "OK"})
        network.get_url_content.assert_awaited_once_with(
            "https://example.test/thumb.jpg"
        )
        self.assertEqual(
            network.request.await_args.kwargs["input"]["file_inline"]["thumb_inline"],
            "encoded-thumbnail",
        )


if __name__ == "__main__":
    unittest.main()

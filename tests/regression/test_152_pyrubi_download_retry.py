import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fast_rub.exceptions.pyrubi import PyrubiDownloadError
from fast_rub.pyrubi.network.network import Network


class FakeStreamResponse:
    def __init__(self, chunks):
        self.chunks = chunks

    def raise_for_status(self):
        pass

    async def aiter_bytes(self, _chunk_size):
        for chunk in self.chunks:
            if isinstance(chunk, BaseException):
                raise chunk
            yield chunk


class FakeStreamContext:
    def __init__(self, response):
        self.response = response

    async def __aenter__(self):
        return self.response

    async def __aexit__(self, *_args):
        return False


class FakeHTTPClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
        self.is_closed = False

    def stream(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return FakeStreamContext(self.responses.pop(0))


def make_network(responses):
    client = SimpleNamespace(
        session_data={"auth": "test-auth"},
        crypto=object(),
        platform="android",
        api_version=6,
        time_out=10,
        show_progress_bar=False,
        proxy=None,
    )
    network = Network(client, max_retries_download=2)
    http_client = FakeHTTPClient(responses)
    network._client = http_client
    return network, http_client


class PyrubiDownloadRetryTests(unittest.IsolatedAsyncioTestCase):
    async def test_retry_discards_partial_data_from_failed_attempt(self):
        expected = b"valid-file-content"
        network, http_client = make_network([
            FakeStreamResponse([b"bad-prefix", OSError("connection interrupted")]),
            FakeStreamResponse([expected]),
        ])

        with patch(
            "fast_rub.pyrubi.network.network.asyncio.sleep", new=AsyncMock()
        ):
            result = await network.download(
                access_hash_rec="hash",
                file_id="file-id",
                dc_id="1",
                size=len(expected),
                file_name="file.bin",
                max_attempts=2,
            )

        self.assertEqual(result, expected)
        self.assertEqual(len(http_client.calls), 2)

    async def test_incomplete_response_without_exception_is_retried(self):
        expected = b"complete-file-content"
        network, http_client = make_network([
            FakeStreamResponse([b"partial"]),
            FakeStreamResponse([expected]),
        ])

        with patch(
            "fast_rub.pyrubi.network.network.asyncio.sleep", new=AsyncMock()
        ):
            result = await network.download(
                access_hash_rec="hash",
                file_id="file-id",
                dc_id="1",
                size=len(expected),
                file_name="file.bin",
                max_attempts=2,
            )

        self.assertEqual(result, expected)
        self.assertEqual(len(http_client.calls), 2)

    async def test_download_raises_after_all_attempts_are_incomplete(self):
        network, http_client = make_network([
            FakeStreamResponse([b"first partial"]),
            FakeStreamResponse([b"second partial"]),
        ])

        with patch(
            "fast_rub.pyrubi.network.network.asyncio.sleep", new=AsyncMock()
        ):
            with self.assertRaises(PyrubiDownloadError):
                await network.download(
                    access_hash_rec="hash",
                    file_id="file-id",
                    dc_id="1",
                    size=100,
                    file_name="file.bin",
                    max_attempts=2,
                )

        self.assertEqual(len(http_client.calls), 2)


if __name__ == "__main__":
    unittest.main()

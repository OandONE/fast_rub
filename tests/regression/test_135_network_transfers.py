import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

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
        return self.payload

    def raise_for_status(self):
        if not self.is_success:
            request = httpx2.Request("GET", "https://example.test")
            httpx2.Response(self.status_code, request=request).raise_for_status()


class FakeStreamResponse(FakeResponse):
    def __init__(self, chunks, status_code=200, headers=None):
        super().__init__(status_code=status_code, headers=headers or {})
        self.chunks = chunks

    async def aiter_bytes(self):
        for chunk in self.chunks:
            yield chunk


class FakeStreamContext:
    def __init__(self, response):
        self.response = response

    async def __aenter__(self):
        return self.response

    async def __aexit__(self, *_args):
        return False


class TransferHTTPClient:
    def __init__(self, response=None):
        self.transfer_response = response
        self.is_closed = False
        self.uploaded_body = b""
        self.calls = []

    def stream(self, method, url):
        self.calls.append((method, url, {}))
        return FakeStreamContext(self.transfer_response)

    async def post(self, url, **kwargs):
        self.calls.append(("POST", url, kwargs))
        content = kwargs.get("content")
        if content is not None:
            self.uploaded_body = b"".join([chunk async for chunk in content])
        return self.transfer_response


def make_core():
    return SimpleNamespace(
        max_retries=2,
        max_retries_download=1,
        max_retries_upload=1,
        config=SimpleNamespace(retry_on_timeout=True),
        default_disable_notification=None,
        base_urls=[],
        token="token",
    )


class NetworkTransferTests(unittest.IsolatedAsyncioTestCase):
    async def test_download_writes_chunks_and_replaces_target_file(self):
        client = TransferHTTPClient(
            FakeStreamResponse([b"first", b"-second"], headers={"content-length": "12"})
        )
        network = Network(make_core(), rate_limit=1)
        network._client = client
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "nested" / "download.bin"
            self.assertTrue(await network.download("https://example.test/file", str(target)))
            self.assertEqual(target.read_bytes(), b"first-second")
            self.assertEqual(list(target.parent.glob("*.part")), [])

    async def test_download_returns_false_for_non_retryable_http_error(self):
        client = TransferHTTPClient(FakeStreamResponse([], status_code=404))
        network = Network(make_core(), rate_limit=1)
        network._client = client
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "failed.bin"
            self.assertFalse(await network.download("https://example.test/file", str(target)))
            self.assertFalse(target.exists())

    async def test_upload_bytes_streams_multipart_body_and_cleans_temp_file(self):
        client = TransferHTTPClient(FakeResponse(payload={"data": {"file_id": "file-1"}}))
        network = Network(make_core(), rate_limit=1)
        network._client = client

        result = await network.upload(
            "https://example.test/upload", b"payload", "example.bin", chunk_size=2
        )
        self.assertEqual(result, {"file_id": "file-1"})
        self.assertIn(b'filename="example.bin"', client.uploaded_body)
        self.assertIn(b"payload", client.uploaded_body)
        self.assertIn(b"multipart/form-data", client.calls[0][2]["headers"]["Content-Type"])

    async def test_upload_rejects_error_status_and_invalid_json_shape(self):
        client = TransferHTTPClient(FakeResponse(status_code=400, text="bad request"))
        network = Network(make_core(), rate_limit=1)
        network._client = client
        with self.assertRaises(ServerRubikaError):
            await network.upload("https://example.test/upload", b"x", "x.bin")

        client = TransferHTTPClient(FakeResponse(payload={"status": "OK"}))
        network._client = client
        with self.assertRaises(ServerRubikaError):
            await network.upload("https://example.test/upload", b"x", "x.bin")


if __name__ == "__main__":
    unittest.main()

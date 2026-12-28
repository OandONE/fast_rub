import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fast_rub.network.network import Network


class NetworkUploadChunkSizeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        core = SimpleNamespace(
            max_retries=1,
            max_retries_upload=1,
            config=SimpleNamespace(retry_on_timeout=True),
        )
        self.network = Network(core)
        self.network._ensure_client = AsyncMock()

    async def test_upload_rejects_non_positive_chunk_sizes(self):
        for chunk_size in (0, -1, -1024):
            with self.subTest(chunk_size=chunk_size):
                with self.assertRaises(ValueError):
                    await self.network.upload(
                        "https://example.test/upload",
                        "nonexistent-file.bin",
                        "file.bin",
                        chunk_size=chunk_size,
                    )

    async def test_upload_rejects_non_integer_chunk_sizes(self):
        for chunk_size in (1.5, True, False, "1024"):
            with self.subTest(chunk_size=chunk_size):
                with self.assertRaises(ValueError):
                    await self.network.upload(
                        "https://example.test/upload",
                        "nonexistent-file.bin",
                        "file.bin",
                        chunk_size=chunk_size,
                    )

    async def test_invalid_chunk_size_is_rejected_before_network_setup(self):
        with self.assertRaises(ValueError):
            await self.network.upload(
                "https://example.test/upload",
                "nonexistent-file.bin",
                "file.bin",
                chunk_size=0,
            )

        self.network._ensure_client.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()

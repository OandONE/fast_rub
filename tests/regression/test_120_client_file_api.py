import tempfile
import unittest
from pathlib import Path
from fast_rub import Client, LoggingConfig


class ClientFileApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = Client("file-api-test", dry_run=True, logging_config=LoggingConfig(save_logs=False, view_logs=False))
        await self.bot.start()

    async def asyncTearDown(self):
        await self.bot.close()

    async def test_get_file_and_download_url(self):
        file = await self.bot.get_file("file-123")
        self.assertEqual(file.file_id, "file-123")
        url = await self.bot.get_download_file_url("file-123")
        self.assertEqual(url, "mock://download/file-123")

    async def test_download_file_writes_mock_content(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "download.bin"
            await self.bot.download_file("file-123", str(target))
            self.assertEqual(target.read_bytes(), b"fastrub mock file")

    async def test_upload_file_returns_mock_file_metadata(self):
        result = await self.bot.upload_file("mock://upload", "test.bin", b"payload")
        self.assertEqual(result["file_name"], "test.bin")

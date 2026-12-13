import tempfile
import unittest
from pathlib import Path
from fast_rub import Client

class MockTransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_request_upload_and_download_are_offline(self):
        mock = Client("mock", dry_run=True).mock
        response = await mock.request("mock://example", type_send="GET")
        self.assertEqual(response.json()["status"], "OK")
        uploaded = await mock.upload("mock://upload", b"data", "data.bin")
        self.assertEqual(uploaded["file_name"], "data.bin")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "download.bin"
            self.assertTrue(await mock.download("mock://download", str(path)))
            self.assertEqual(path.read_bytes(), b"fastrub mock file")

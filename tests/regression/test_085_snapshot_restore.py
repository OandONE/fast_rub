import tempfile
import unittest
from types import SimpleNamespace
from fast_rub.utils.snapshot import SnapshotManager
from fast_rub.utils.wait_manager import WaitManager
from fast_rub.utils.cache import Cache

class SnapshotRestoreTests(unittest.IsolatedAsyncioTestCase):
    async def test_restore_applies_client_wait_manager_and_cache_values(self):
        with tempfile.TemporaryDirectory() as directory:
            client = SimpleNamespace(version="v", main_parse_mode="Markdown", time_out=5, ssl_verify=True, poll_interval=0, wait_manager=WaitManager(), cache=Cache(ttl=5, max_size=2), _middleware_manager=None, _conversation_manager=None, _loaded_plugins=[], scheduler=None)
            manager = SnapshotManager(client, directory)
            await manager.save("state")
            client.main_parse_mode = "HTML"
            client.time_out = 99
            client.wait_manager.low_wait = 12
            client.cache.ttl = 99
            self.assertTrue(await manager.restore("state"))
            self.assertEqual(client.main_parse_mode, "Markdown")
            self.assertEqual(client.time_out, 5)
            self.assertEqual(client.wait_manager.low_wait, 0.0)
            self.assertEqual(client.cache.ttl, 5)

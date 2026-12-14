import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from fast_rub.utils.snapshot import SnapshotManager
from fast_rub.utils.wait_manager import WaitManager
from fast_rub.utils.cache import Cache

class SnapshotManagerTests(unittest.IsolatedAsyncioTestCase):
    async def test_save_load_list_and_delete_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            client = SimpleNamespace(version="7", name_session="test", main_parse_mode="HTML", time_out=10, ssl_verify=True, poll_interval=1, wait_manager=WaitManager(), _middleware_manager=None, _conversation_manager=None, _loaded_plugins=[], cache=Cache(ttl=30, max_size=5), scheduler=None)
            manager = SnapshotManager(client, directory)
            path = await manager.save("before")
            self.assertTrue(Path(path).is_file())
            data = await manager.load("before")
            self.assertEqual(data["client"]["parse_mode"], "HTML")
            self.assertEqual(await manager.list_all(), ["before"])
            self.assertTrue(await manager.delete("before"))
            self.assertFalse(await manager.delete("before"))

    async def test_missing_snapshot_returns_none(self):
        with tempfile.TemporaryDirectory() as directory:
            client = SimpleNamespace()
            manager = SnapshotManager(client, directory)
            self.assertIsNone(await manager.load("missing"))

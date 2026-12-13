import tempfile
import unittest
from pathlib import Path
from fast_rub.core.plugins import PluginManager

class PluginLoadSingleTests(unittest.TestCase):
    def test_load_single_calls_setup_and_returns_true(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plugin.py"
            path.write_text("def setup(client): client.ready = True\n", encoding="utf-8")
            client = type("Client", (), {})()
            self.assertTrue(PluginManager.load_single(client, str(path)))
            self.assertTrue(client.ready)

    def test_invalid_plugin_is_reported_as_false(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "broken.py"
            path.write_text("raise RuntimeError('bad')\n", encoding="utf-8")
            self.assertFalse(PluginManager.load_single(object(), str(path)))

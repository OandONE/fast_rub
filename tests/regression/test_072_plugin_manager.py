import tempfile
import unittest
from pathlib import Path
from fast_rub.core.plugins import PluginManager

class PluginManagerTests(unittest.TestCase):
    def test_load_plugins_in_sorted_order_and_skip_private_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "b.py").write_text("def setup(client): client.events.append('b')\n", encoding="utf-8")
            (root / "a.py").write_text("def setup(client): client.events.append('a')\n", encoding="utf-8")
            (root / "_private.py").write_text("raise RuntimeError('should skip')\n", encoding="utf-8")
            class Client:
                events = []
            self.assertEqual(PluginManager.load(Client(), directory), 2)
            self.assertEqual(Client.events, ["a", "b"])

    def test_non_directory_path_is_skipped(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "file.py"
            path.write_text("pass", encoding="utf-8")
            self.assertEqual(PluginManager.load(object(), str(path)), 0)

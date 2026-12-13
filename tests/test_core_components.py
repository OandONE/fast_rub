import logging
import tempfile
import unittest
from pathlib import Path

from fast_rub.core.forms.data_form import DataForm
from fast_rub.core.forms.fields import Choice, Number, Text
from fast_rub.core.plugins import PluginManager
from fast_rub.core.signals import SignalManager


class DataFormDefinitionTests(unittest.TestCase):
    def test_fields_are_collected_in_declaration_order(self):
        class ProfileForm(DataForm):
            name: Text = Text("Your name", min_len=2)
            age: Number = Number("Your age", min=1, max=120)
            color: Choice = Choice("Favorite color", ["blue", "green"])

        fields = ProfileForm.get_fields()
        self.assertEqual(
            ProfileForm.get_field_order(),
            ["name", "age", "color"],
        )
        self.assertIs(fields["name"].__class__, Text)
        self.assertEqual(fields["age"].min, 1)
        self.assertEqual(fields["age"].max, 120)
        self.assertEqual(fields["color"].options, ["blue", "green"])


class SignalManagerTests(unittest.IsolatedAsyncioTestCase):
    async def test_emit_runs_sync_and_async_handlers_in_order(self):
        manager = SignalManager()
        calls = []

        @manager.on("created")
        def sync_handler(value):
            calls.append(("sync", value))

        @manager.on("created")
        async def async_handler(value):
            calls.append(("async", value))

        await manager.emit("created", 7)
        self.assertEqual(calls, [("sync", 7), ("async", 7)])

    async def test_one_failing_handler_does_not_stop_later_handlers(self):
        logger = logging.getLogger("test.fast_rub.signals")
        manager = SignalManager(logger=logger)
        calls = []

        @manager.on("event")
        async def failing_handler():
            raise RuntimeError("expected test failure")

        @manager.on("event")
        def later_handler():
            calls.append("called")

        await manager.emit("event")
        self.assertEqual(calls, ["called"])

    async def test_clear_can_remove_one_signal_or_everything(self):
        manager = SignalManager()
        manager.on("first")(lambda: None)
        manager.on("second")(lambda: None)

        manager.clear("first")
        self.assertNotIn("first", manager._signals)
        self.assertIn("second", manager._signals)

        manager.clear()
        self.assertEqual(manager._signals, {})


class PluginManagerTests(unittest.TestCase):
    def test_load_only_modules_with_callable_setup(self):
        class Client:
            loaded = False

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "valid.py").write_text(
                "def setup(client):\n    client.loaded = True\n",
                encoding="utf-8",
            )
            (root / "no_setup.py").write_text(
                "VALUE = 1\n",
                encoding="utf-8",
            )
            (root / "_private.py").write_text(
                "raise RuntimeError('must not be imported')\n",
                encoding="utf-8",
            )
            (root / "notes.txt").write_text("ignored", encoding="utf-8")

            client = Client()
            loaded = PluginManager.load(client, folder=directory)

        self.assertEqual(loaded, 1)
        self.assertTrue(client.loaded)

    def test_missing_plugin_folder_is_created(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "plugins"
            self.assertEqual(PluginManager.load(object(), str(target)), 0)
            self.assertTrue(target.is_dir())

    def test_load_single_returns_false_for_missing_file(self):
        self.assertFalse(PluginManager.load_single(object(), "missing-plugin.py"))


if __name__ == "__main__":
    unittest.main()

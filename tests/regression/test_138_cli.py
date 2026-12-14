import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fast_rub.utils import cli


class FastRubCliTests(unittest.TestCase):
    def in_temp_directory(self):
        directory = tempfile.TemporaryDirectory()
        previous = os.getcwd()
        os.chdir(directory.name)
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir, previous)
        return Path(directory.name)

    def test_new_command_creates_project_scaffold_and_refuses_overwrite(self):
        root = self.in_temp_directory()
        output = io.StringIO()
        with redirect_stdout(output):
            cli.cmd_new(SimpleNamespace(name="sample_bot"))

        project = root / "sample_bot"
        self.assertTrue((project / "main.py").is_file())
        self.assertIn("from fast_rub.types import Message", (project / "main.py").read_text(encoding="utf-8"))
        self.assertTrue((project / "config.py").is_file())
        self.assertTrue((project / "plugins" / "example.py").is_file())
        for folder in ("plugins", "snapshots", "backups", "logs"):
            self.assertTrue((project / folder).is_dir())
        self.assertIn("sample_bot", (project / "README.md").read_text(encoding="utf-8"))
        self.assertIn("venv/", (project / ".gitignore").read_text(encoding="utf-8"))

        with redirect_stdout(output):
            cli.cmd_new(SimpleNamespace(name="sample_bot"))
        self.assertIn("از قبل وجود داره", output.getvalue())

    def test_run_command_handles_missing_file_invalid_interval_and_success(self):
        self.in_temp_directory()
        output = io.StringIO()
        args = SimpleNamespace(poll_interval=None, reload=False)
        with redirect_stdout(output):
            cli.cmd_run(args)
        self.assertIn("main.py پیدا نشد", output.getvalue())

        Path("main.py").write_text("pass", encoding="utf-8")
        with redirect_stdout(output):
            cli.cmd_run(SimpleNamespace(poll_interval=-1, reload=False))
        self.assertIn("منفی", output.getvalue())

        with patch.object(cli.subprocess, "run") as run:
            cli.cmd_run(SimpleNamespace(poll_interval=0.25, reload=True))
        command, kwargs = run.call_args
        self.assertEqual(command[0], [cli.sys.executable, "main.py", "--reload"])
        self.assertEqual(kwargs["env"]["FASTRUB_POLL_INTERVAL"], "0.25")

    def test_run_command_swallows_keyboard_interrupt(self):
        self.in_temp_directory()
        Path("main.py").write_text("pass", encoding="utf-8")
        with patch.object(cli.subprocess, "run", side_effect=KeyboardInterrupt):
            cli.cmd_run(SimpleNamespace(poll_interval=None, reload=False))

    def test_version_command_prints_installed_version(self):
        output = io.StringIO()
        with redirect_stdout(output):
            cli.cmd_version(SimpleNamespace())
        self.assertIn("Fast Rub v", output.getvalue())

    def test_docs_command_opens_first_reachable_url_or_reports_failure(self):
        output = io.StringIO()
        fake_connection = SimpleNamespace(close=lambda: None)
        with patch("socket.create_connection", return_value=fake_connection), patch.object(
            cli.webbrowser, "open"
        ) as open_browser, redirect_stdout(output):
            cli.cmd_docs(SimpleNamespace())
        open_browser.assert_called_once_with("https://fast-rub.parssource.ir/")
        self.assertIn("باز کردن", output.getvalue())

        output = io.StringIO()
        with patch("socket.create_connection", side_effect=OSError("offline")), patch.object(
            cli.webbrowser, "open"
        ) as open_browser, redirect_stdout(output):
            cli.cmd_docs(SimpleNamespace())
        open_browser.assert_not_called()
        self.assertIn("در دسترس نیست", output.getvalue())

    def test_main_prints_help_and_dispatches_subcommands(self):
        output = io.StringIO()
        with patch.object(cli.sys, "argv", ["fastrub"]), redirect_stdout(output):
            cli.main()
        self.assertIn("usage:", output.getvalue())

        with patch.object(cli.sys, "argv", ["fastrub", "version"]), redirect_stdout(output):
            cli.main()
        self.assertIn("Fast Rub v", output.getvalue())


if __name__ == "__main__":
    unittest.main()

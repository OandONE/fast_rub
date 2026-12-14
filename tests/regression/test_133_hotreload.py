import asyncio
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fast_rub.core import hotreload
from fast_rub.core.hotreload import HotReload, _reload_requested, run_hot_reload_if_enabled
from fast_rub.types import HotReloadConfig


class FakeProcess:
    _next_pid = 100

    def __init__(self):
        self.pid = FakeProcess._next_pid
        FakeProcess._next_pid += 1
        self.returncode = None
        self.terminated = False
        self.killed = False

    def terminate(self):
        self.terminated = True
        self.returncode = 0

    def kill(self):
        self.killed = True
        self.returncode = -9

    async def wait(self):
        return self.returncode


class SlowProcess(FakeProcess):
    async def wait(self):
        if not self.killed:
            await asyncio.sleep(1)
        return self.returncode


class HotReloadTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.script = Path(self.temp.name) / "bot.py"
        self.script.write_text("pass\n", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    async def test_resolve_watch_paths_defaults_and_validates_custom_paths(self):
        reloader = HotReload()
        self.assertEqual(
            reloader._resolve_watch_paths(self.script),
            (str(self.script.parent.resolve()),),
        )
        watched = self.script.parent / "src"
        watched.mkdir()
        custom = HotReload(config=HotReloadConfig(watch_paths=[watched]))
        self.assertEqual(custom._resolve_watch_paths(self.script), (str(watched),))
        with self.assertRaises(FileNotFoundError):
            HotReload(config=HotReloadConfig(watch_paths=["/path/that/does/not/exist"]))._resolve_watch_paths(self.script)
        with self.assertRaises(ValueError):
            HotReload(config=HotReloadConfig(watch_paths=[]))._resolve_watch_paths(self.script)

    async def test_spawn_uses_current_python_and_reload_child_marker(self):
        reloader = HotReload()
        process = FakeProcess()
        spawn = AsyncMock(return_value=process)
        env = {"PATH": "test"}
        with patch.object(hotreload.asyncio, "create_subprocess_exec", spawn):
            await reloader._spawn(str(self.script), env)
        args, kwargs = spawn.call_args
        self.assertEqual(args[0], sys.executable)
        self.assertEqual(args[1], str(self.script))
        self.assertEqual(kwargs["env"]["FASTRUB_RELOAD_CHILD"], "1")
        self.assertIs(reloader._process, process)

    async def test_terminate_child_handles_absent_finished_and_terminated_processes(self):
        reloader = HotReload()
        await reloader._terminate_child()
        finished = FakeProcess()
        finished.returncode = 0
        reloader._process = finished
        await reloader._terminate_child()
        self.assertFalse(finished.terminated)
        active = FakeProcess()
        reloader._process = active
        await reloader._terminate_child()
        self.assertTrue(active.terminated)
        self.assertIsNone(reloader._process)

    async def test_terminate_child_kills_process_that_exceeds_shutdown_timeout(self):
        reloader = HotReload(config=HotReloadConfig(shutdown_timeout=0.001))
        process = SlowProcess()
        reloader._process = process
        await reloader._terminate_child()
        self.assertTrue(process.terminated)
        self.assertTrue(process.killed)

    async def test_run_async_spawns_restarts_and_cleans_up_child(self):
        processes = [FakeProcess(), FakeProcess()]
        spawn = AsyncMock(side_effect=processes)
        async def awatch(*_paths, **kwargs):
            yield {(1, str(self.script))}
        watchfiles = types.ModuleType("watchfiles")
        watchfiles.awatch = awatch
        reloader = HotReload(config=HotReloadConfig(shutdown_timeout=0.1))
        with patch.dict(sys.modules, {"watchfiles": watchfiles}), patch.object(
            hotreload.asyncio, "create_subprocess_exec", spawn
        ):
            await reloader.run_async(str(self.script))

        self.assertEqual(spawn.await_count, 2)
        self.assertTrue(all(process.terminated for process in processes))
        self.assertIsNone(reloader._process)
        self.assertIsNone(reloader._stop_event)

    async def test_run_async_rejects_missing_entry_and_running_instance(self):
        with self.assertRaises(FileNotFoundError):
            await HotReload().run_async(str(self.script.parent / "missing.py"))
        reloader = HotReload()
        reloader._process = FakeProcess()
        watchfiles = types.ModuleType("watchfiles")
        watchfiles.awatch = lambda *_args, **_kwargs: None
        with patch.dict(sys.modules, {"watchfiles": watchfiles}):
            with self.assertRaises(RuntimeError):
                await reloader.run_async(str(self.script))

    async def test_run_async_reports_missing_optional_dependency(self):
        reloader = HotReload()
        with patch.dict(sys.modules, {"watchfiles": None}):
            with self.assertRaises(ImportError):
                await reloader.run_async(str(self.script))

    async def test_reload_requested_respects_config_environment_and_cli(self):
        self.assertEqual(_reload_requested(False), (False, None))
        config = HotReloadConfig(enabled=False)
        self.assertEqual(_reload_requested(config), (False, config))
        with patch.dict("os.environ", {"FASTRUB_RELOAD": "yes"}):
            self.assertTrue(_reload_requested(False)[0])
        with patch.object(sys, "argv", ["bot.py", "--reload"]):
            self.assertTrue(_reload_requested(False)[0])

    async def test_run_hot_reload_if_enabled_skips_child_and_disabled_modes(self):
        with patch.dict("os.environ", {"FASTRUB_RELOAD_CHILD": "1"}):
            self.assertFalse(await run_hot_reload_if_enabled(True))
        with patch.dict("os.environ", {}, clear=False):
            sys.modules.get("os").environ.pop("FASTRUB_RELOAD_CHILD", None)
            self.assertFalse(await run_hot_reload_if_enabled(False))

    async def test_run_hot_reload_if_enabled_runs_and_clears_supervisor(self):
        original = (hotreload._active_reload_task, hotreload._active_reload_loop, hotreload._active_reload_config)
        class FakeReloader:
            def __init__(self, **_kwargs):
                pass
            async def run_async(self, _script):
                return None
        try:
            with patch.object(hotreload, "HotReload", FakeReloader), patch.dict(
                "os.environ", {"FASTRUB_RELOAD_CHILD": ""}
            ):
                self.assertTrue(await run_hot_reload_if_enabled(True))
            self.assertIsNone(hotreload._active_reload_task)
            self.assertIsNone(hotreload._active_reload_loop)
        finally:
            hotreload._active_reload_task, hotreload._active_reload_loop, hotreload._active_reload_config = original


if __name__ == "__main__":
    unittest.main()

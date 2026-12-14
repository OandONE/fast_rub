from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import sys
from pathlib import Path

from ..types.hotreload_config import HotReloadConfig


class HotReload:
    """Run the entry-point script in a child process and restart it on changes"""

    def __init__(
        self,
        logger: logging.Logger | None = None,
        config: HotReloadConfig | None = None,
    ) -> None:
        self.logger = logger or logging.getLogger("fast_rub.hotreload")
        self.config = config if config is not None else HotReloadConfig()
        self._process: asyncio.subprocess.Process | None = None
        self._stop_event: asyncio.Event | None = None

    def run_sync(self, script_path: str) -> None:
        """Synchronous wrapper; prefer run_async() inside async applications."""
        asyncio.run(self.run_async(script_path))

    async def run_async(self, script_path: str) -> None:
        try:
            import watchfiles
        except ImportError as exc:
            raise ImportError(
                "The 'watchfiles' package is required for hot reload. "
                "Install it with: pip install watchfiles"
            ) from exc

        script = Path(script_path).expanduser().resolve()
        if not script.is_file():
            raise FileNotFoundError(f"Hot reload entry-point not found: {script}")
        if self._process is not None:
            raise RuntimeError("This HotReload instance is already running.")

        watch_paths = self._resolve_watch_paths(script)
        env = os.environ.copy()
        self._stop_event = asyncio.Event()

        self.logger.info(
            "Hot Reload فعال شد. مسیرهای تحت نظر: %s",
            ", ".join(watch_paths),
        )

        try:
            await self._spawn(str(script), env)

            async for changes in watchfiles.awatch(
                *watch_paths,
                watch_filter=self.config.watch_filter,
                debounce=self.config.debounce,
                step=self.config.step,
                stop_event=self._stop_event,
                rust_timeout=self.config.rust_timeout,
                debug=self.config.debug,
                force_polling=self.config.force_polling,
                poll_delay_ms=self.config.poll_delay_ms,
                recursive=self.config.recursive,
                ignore_permission_denied=self.config.ignore_permission_denied,
            ):
                if not changes:
                    continue

                changed = sorted({path for _, path in changes})
                self.logger.info("تغییر در فایل‌ها: %s", changed)

                # stop() may be called while awatch is yielding changes
                if self._stop_event.is_set():
                    break
                await self._restart(str(script), env)
        finally:
            self._stop_event.set()
            await self._shutdown_uninterruptible()
            self._stop_event = None

    async def stop(self) -> None:
        """Request watcher shutdown and stop the child process"""
        if self._stop_event is not None:
            self._stop_event.set()
        await self._shutdown_uninterruptible()

    def _resolve_watch_paths(self, script: Path) -> tuple[str, ...]:
        configured = self.config.watch_paths
        if configured is None:
            paths = (script.parent,)
        else:
            paths = tuple(Path(path).expanduser().resolve() for path in configured)
            if not paths:
                raise ValueError("watch_paths cannot be empty")

        for path in paths:
            if not path.exists():
                raise FileNotFoundError(f"Hot reload watch path not found: {path}")

        return tuple(str(path) for path in paths)

    async def _spawn(self, script_path: str, env: dict[str, str]) -> None:
        child_env = env.copy()
        child_env["FASTRUB_RELOAD_CHILD"] = "1"
        self._process = await asyncio.create_subprocess_exec(
            sys.executable,
            script_path,
            env=child_env,
        )
        self.logger.info("ربات با PID %s شروع شد", self._process.pid)

    async def _restart(self, script_path: str, env: dict[str, str]) -> None:
        await self._terminate_child()
        if self._stop_event is not None and self._stop_event.is_set():
            return
        await self._spawn(script_path, env)

    async def _terminate_child(self) -> None:
        process = self._process
        self._process = None

        if process is None or process.returncode is not None:
            return

        try:
            process.terminate()
        except ProcessLookupError:
            return

        try:
            await asyncio.wait_for(
                process.wait(),
                timeout=self.config.shutdown_timeout,
            )
        except asyncio.TimeoutError:
            self.logger.warning(
                "فرآیند فرزند (PID %s) در %ss متوقف نشد؛ kill اجباری",
                process.pid,
                self.config.shutdown_timeout,
            )
            with contextlib.suppress(ProcessLookupError):
                process.kill()
            await process.wait()

    async def _shutdown_uninterruptible(self) -> None:
        """Complete child cleanup even if the caller is cancelled"""
        cleanup_task = asyncio.create_task(self._terminate_child())
        cancelled = False

        while not cleanup_task.done():
            try:
                await asyncio.shield(cleanup_task)
            except asyncio.CancelledError:
                cancelled = True

        # Surface cleanup errors instead of hiding them
        cleanup_task.result()

        if cancelled:
            raise asyncio.CancelledError()


# There is one application process, so all FastRub clients must share one
# watcher.  In particular, a project may run both Bot API and Pyrubi clients
_active_reload_task: asyncio.Task[None] | None = None
_active_reload_loop: asyncio.AbstractEventLoop | None = None
_active_reload_config: HotReloadConfig | None = None


def _reload_requested(reload: bool | HotReloadConfig) -> tuple[bool, HotReloadConfig | None]:
    config = reload if isinstance(reload, HotReloadConfig) else None
    enabled = config.enabled if config is not None else bool(reload)

    env_value = os.environ.get("FASTRUB_RELOAD", "").strip().lower()
    if env_value in {"1", "true", "yes", "on"} or "--reload" in sys.argv:
        enabled = True

    return enabled, config


async def run_hot_reload_if_enabled(
    reload: bool | HotReloadConfig = False,
    *,
    logger: logging.Logger | None = None,
) -> bool:
    """
    Start or join the process-wide Hot Reload supervisor

    Returns True when the caller must not start its client in this process
    Every client run method can call this function; concurrent Bot API and
    Pyrubi clients then share a single watcher and a single child process
    """
    global _active_reload_task, _active_reload_loop, _active_reload_config

    # The re-executed application must run clients normally, not spawn another
    # supervisor.  This environment marker is shared by all client types
    if os.environ.get("FASTRUB_RELOAD_CHILD"):
        return False

    enabled, requested_config = _reload_requested(reload)
    loop = asyncio.get_running_loop()

    # Give sibling run() coroutines from asyncio.gather/create_task one event
    # loop turn to register the shared supervisor before this client starts
    if not enabled:
        await asyncio.sleep(0)

    task = _active_reload_task
    if task is not None and not task.done():
        if _active_reload_loop is not loop:
            raise RuntimeError(
                "FastRub Hot Reload is already active in another event loop."
            )
        if enabled and requested_config is not None:
            if requested_config != _active_reload_config and logger is not None:
                logger.warning(
                    "Hot Reload is already active; the first HotReloadConfig will be used."
                )
        await asyncio.shield(task)
        return True

    if not enabled:
        return False

    script_path = str(Path(sys.argv[0]).expanduser().resolve())
    reloader = HotReload(logger=logger, config=requested_config)

    async def supervise() -> None:
        global _active_reload_task, _active_reload_loop, _active_reload_config
        current_task = asyncio.current_task()
        try:
            await reloader.run_async(script_path)
        finally:
            # Clear only our own registration.  This also keeps cancellation or
            # an exception from leaving the process-wide coordinator stuck
            if _active_reload_task is current_task:
                _active_reload_task = None
                _active_reload_loop = None
                _active_reload_config = None

    task = loop.create_task(supervise(), name="fastrub-hot-reload")
    _active_reload_task = task
    _active_reload_loop = loop
    _active_reload_config = requested_config

    try:
        await asyncio.shield(task)
    except KeyboardInterrupt:
        (logger or logging.getLogger("fast_rub.hotreload")).info(
            "Hot Reload با Ctrl+C متوقف شد"
        )
    return True

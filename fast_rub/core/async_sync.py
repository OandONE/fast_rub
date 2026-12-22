"""Run wrapped async methods from synchronous code safely

When called from a thread that already has a running event loop, wrapped
methods keep their asynchronous behavior and return the original coroutine
or async generator. Otherwise, coroutines are submitted to one dedicated
background event loop and the synchronous caller waits for their result
"""

from __future__ import annotations

import asyncio
import functools
import inspect
import threading
from collections.abc import AsyncGenerator, Generator
from types import ModuleType
from typing import Any, Optional


class _BackgroundEventLoop:
    """A lazily started event loop running in a dedicated daemon thread"""

    def __init__(self) -> None:
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._thread_id: Optional[int] = None
        self._ready = threading.Event()
        self._start_lock = threading.Lock()
        self._startup_error: Optional[BaseException] = None

    def _run(self) -> None:
        loop: Optional[asyncio.AbstractEventLoop] = None
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            self._loop = loop
            self._thread_id = threading.get_ident()

            # Set readiness from inside run_forever(), so callers never race
            # against the event loop's transition to the running state
            loop.call_soon(self._ready.set)
            loop.run_forever()
        except BaseException as exc:
            self._startup_error = exc
            self._ready.set()
            raise
        finally:
            if loop is not None and not loop.is_closed():
                pending = asyncio.all_tasks(loop)
                for task in pending:
                    task.cancel()

                if pending:
                    loop.run_until_complete(
                        asyncio.gather(*pending, return_exceptions=True)
                    )

                loop.run_until_complete(loop.shutdown_asyncgens())
                loop.close()

    def _get_loop(self) -> asyncio.AbstractEventLoop:
        # Keep the lock until startup finishes. Otherwise two first-time
        # callers could both observe a not-yet-running loop and start two
        # background threads
        with self._start_lock:
            if self._thread is None or not self._thread.is_alive():
                self._ready.clear()
                self._startup_error = None
                self._loop = None
                self._thread_id = None
                self._thread = threading.Thread(
                    target=self._run,
                    name="fast-rub-async-loop",
                    daemon=True,
                )
                self._thread.start()
                self._ready.wait()

            if self._startup_error is not None:
                raise RuntimeError(
                    "Could not start Fast Rub's background event loop"
                ) from self._startup_error

            loop = self._loop
            if loop is None or not loop.is_running():
                raise RuntimeError(
                    "Fast Rub's background event loop is not running"
                )
            return loop

    def run(self, coroutine: Any) -> Any:
        """Run a coroutine on the background loop and return its result"""
        loop = self._get_loop()

        if threading.get_ident() == self._thread_id:
            coroutine.close()
            raise RuntimeError(
                "A synchronous Fast Rub method cannot wait for its own "
                "background event loop. Use 'await' in this thread instead."
            )

        future = asyncio.run_coroutine_threadsafe(coroutine, loop)
        return future.result()


_BACKGROUND_LOOP = _BackgroundEventLoop()


def _sync_generator(
    async_generator: AsyncGenerator[Any, Any],
) -> Generator[Any, None, None]:
    """Expose an async generator as a blocking synchronous generator"""

    async def _next() -> tuple[Any, bool]:
        try:
            return await async_generator.__anext__(), False
        except StopAsyncIteration:
            return None, True

    completed = False
    try:
        while True:
            item, completed = _BACKGROUND_LOOP.run(_next())
            if completed:
                return
            yield item
    finally:
        if not completed:
            _BACKGROUND_LOOP.run(async_generator.aclose())


def _wrap_async_method(obj: Any, method_name: str) -> None:
    func = getattr(obj, method_name)

    @functools.wraps(func)
    def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
        result = func(*args, **kwargs)

        # In an async context, preserve the original API: callers must await
        # coroutines or iterate async generators themselves
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            return result

        if inspect.iscoroutine(result):
            return _BACKGROUND_LOOP.run(result)
        if inspect.isasyncgen(result):
            return _sync_generator(result)
        return result

    setattr(obj, method_name, sync_wrapper)


def wrap_all_async_methods(cls: type) -> None:
    """Wrap public async methods so they also work from synchronous code"""
    for name in dir(cls):
        method = getattr(cls, name)
        if not name.startswith("_") and (
            inspect.iscoroutinefunction(method)
            or inspect.isasyncgenfunction(method)
        ):
            _wrap_async_method(cls, name)


def wrap_module_methods(module: ModuleType) -> None:
    """Wrap public async methods on classes defined or exposed by a module"""
    for class_name in dir(module):
        cls = getattr(module, class_name)
        if inspect.isclass(cls):
            wrap_all_async_methods(cls)

from collections.abc import Callable
from ..utils.filters import Filter
from ..types import Update
from ..utils.utils import Utils

import logging

class MiddlewareManager:
    def __init__(
        self,
        logger: logging.Logger | None = None
    ):
        self._middlewares: list = []
        self.logger = logger if logger else logging.Logger("Middleware.Fast_Rub")
    
    def add(
        self,
        middleware: Callable,
        filters: Filter | None = None,
    ):
        """اضافه کردن Middleware"""
        self._middlewares.append({
            "handler": middleware,
            "filters": filters
        })
    
    def remove(self, middleware: Callable):
        for item in self._middlewares:
            if item["handler"] == middleware:
                self._middlewares.remove(item)
                break
    
    async def execute(self, update: Update, handler: Callable):
        """اجرای زنجیره Middlewareها"""
        chain = handler
        for item in reversed(self._middlewares):
            middleware_func = item["handler"]
            filters = item["filters"]
            chain = self._wrap_middleware(middleware_func, filters, chain)
        await chain(update)
    
    def _wrap_middleware(self, middleware: Callable, filters: Filter | None, next_handler: Callable):
        async def wrapped(update):
            status_filter = await Utils.run_filter(
                filters,
                update
            )
            if not status_filter:
                await next_handler(update)
                return
            next_called: bool = False
            next_exception: Exception | None = None

            async def guarded_next_handler(inner_update):
                nonlocal next_called, next_exception
                next_called = True
                try:
                    return await next_handler(inner_update)
                except Exception as exc:
                    next_exception = exc
                    raise

            try:
                await middleware(update, guarded_next_handler)
            except Exception as e:
                if e is next_exception:
                    raise

                self.logger.error(f"middleware error: {e}")
                if not next_called:
                    await next_handler(update)
        return wrapped
    
    @property
    def count(self) -> int:
        return len(self._middlewares)
    
    def clear(self):
        self._middlewares.clear()

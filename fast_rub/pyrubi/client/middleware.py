from collections.abc import Callable
from typing import Any, TYPE_CHECKING

from ..filters import Filter, legacy_filter
from ..types import Message
from ...utils.utils import Utils as UtilsFastRub

if TYPE_CHECKING:
    from .client import Client

class MiddlewareManager:
    """Manage the middleware chain used by Pyrubi message handlers"""

    def __init__(self, client: "Client") -> None:
        self.client = client
        self._middlewares: list[dict[str, Any]] = []

    @staticmethod
    def _normalize_filters(
        filters: Filter | list[Filter] | list[str] | None,
    ) -> list:
        if filters is None:
            return []
        if isinstance(filters, list):
            if not filters:
                return []
            if all(isinstance(item, str) for item in filters):
                return [legacy_filter(filters)] # pyright: ignore[reportArgumentType]
            return filters
        return [filters]

    def add(
        self,
        middleware: Callable[..., Any],
        filters: Filter | list[Filter] | list[str] | None = None,
    ) -> Callable[..., Any]:
        """Register a middleware and its optional message filters."""
        if not callable(middleware):
            raise TypeError("middleware must be callable")
        self._middlewares.append({
            "handler": middleware,
            "filters": self._normalize_filters(filters),
        })
        return middleware

    def remove(self, middleware: Callable[..., Any]) -> None:
        for item in self._middlewares:
            if item["handler"] is middleware:
                self._middlewares.remove(item)
                break

    async def execute(
        self,
        message: Message,
        handler: Callable[[Message], Any],
    ) -> Any:
        """Run middleware in registration order, then call the handler."""
        chain = handler
        for item in reversed(self._middlewares):
            chain = self._wrap_middleware(
                middleware=item["handler"],
                filters=item["filters"],
                next_handler=chain,
            )
        return await chain(message)

    def _wrap_middleware(
        self,
        middleware: Callable[..., Any],
        filters: list[Filter],
        next_handler: Callable[[Message], Any],
    ) -> Callable[[Message], Any]:
        async def wrapped(message: Message) -> Any:
            for filter_ in filters:
                if not await UtilsFastRub.run_filter(filter_, message):
                    return await next_handler(message)

            try:
                return await UtilsFastRub.run_handler(middleware, message, next_handler)
            except Exception as error:
                await self.client._process_on_error(e=error, update=message)
                return await next_handler(message)

        return wrapped

    @property
    def count(self) -> int:
        return len(self._middlewares)

    def clear(self) -> None:
        self._middlewares.clear()

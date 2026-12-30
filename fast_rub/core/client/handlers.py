"""HandlerMethods: handlers responsibilities for the Bot API Client."""

from typing import TYPE_CHECKING

from ._common import *  # noqa: F403

if TYPE_CHECKING:
    from .client import Client
    from ..conversation import Conversation


class HandlerMethods:
    def add_conversation(
        self: "Client",
        conversation: 'Conversation'
    ):
        self._conversation_manager.add(conversation)
        self._fetch_messages_polling = True

    def on_message(self: "Client",
        filters: Filter | None = None,
        edited_messages: Literal[False, True, "both"] = False,
        deleted_messages: Literal[False, True, "both"] = False,
    ):
        """Receive new Polling messages / دریافت پیام جدید با Polling"""
        def decorator(handler):
            self.add_handler(
                handler=handler,
                type_handler="polling",
                filters=filters,
                edited_messages=edited_messages,
                deleted_messages=deleted_messages,
            )
            return handler
        return decorator

    def on_message_updates(
        self: "Client",
        filters: Filter | None = None,
        edited_messages: Literal[False, True, "both"] = False,
        deleted_messages: Literal[False, True, "both"] = False,
    ):
        """Receive messages through Webhook / دریافت پیام از وب‌هوک"""
        def decorator(handler):
            self.add_handler(
                handler=handler,
                type_handler="webhook",
                filters=filters,
                edited_messages=edited_messages,
                deleted_messages=deleted_messages,
            )
            return handler
        return decorator

    def on_button_updates(
        self: "Client",
        filters: InlineFilter | None = None
    ):
        """دکوراتور دریافت کلیک های دکمه های شیشه ای"""
        def decorator(handler):
            self.add_handler(
                handler=handler,
                type_handler="button",
                filters=filters
            )
            return handler
        return decorator

    on_button = on_button_updates

    def on_button_url(
        self: "Client",
        path_url: str,
        filters: InlineFilter | None = None
    ):
        """دکوراتور دریافت کلیک های دکمه های شیشه ای از آدرس خاص"""
        def decorator(handler):
            self.add_handler(
                handler=handler,
                type_handler="button_url",
                filters=filters,
                path_url=path_url,
            )
            return handler
        return decorator

    on_inline = on_button
    on_inline_button = on_button
    on_glass_buttons = on_button
    on_glass_inline = on_button

    def on_edit_updates(self: "Client", filters: Filter | None = None):
        """Receive edited Webhook messages / دریافت ویرایش پیام از وب‌هوک"""
        return self.on_message_updates(filters=filters, edited_messages=True)

    def on_delete_updates(self: "Client", filters: Filter | None = None):
        """Receive deleted Webhook messages / دریافت حذف پیام از وب‌هوک"""
        return self.on_message_updates(filters=filters, deleted_messages=True)

    def on_all_message_updates(self: "Client", filters: Filter | None = None):
        """Receive all Webhook message events / دریافت همه رویدادهای پیام وب‌هوک"""
        return self.on_message_updates(
            filters=filters, edited_messages="both", deleted_messages="both"
        )

    def on_edit(self: "Client", filters: Filter | None = None):
        """Receive edited Polling messages / دریافت ویرایش پیام با Polling"""
        return self.on_message(filters=filters, edited_messages=True)

    def on_delete(self: "Client", filters: Filter | None = None):
        """Receive deleted Polling messages / دریافت حذف پیام با Polling"""
        return self.on_message(filters=filters, deleted_messages=True)

    def on_all_message(self: "Client", filters: Filter | None = None):
        """Receive all Polling message events / دریافت همه رویدادهای پیام Polling"""
        return self.on_message(
            filters=filters, edited_messages="both", deleted_messages="both"
        )

    def failover_on_message(
        self: "Client",
        filters: Filter | None = None,
        edited_messages: Literal[False, True, "both"] = False,
        deleted_messages: Literal[False, True, "both"] = False,
        config: AutoFailoverConfig | None = None,
    ):
        """Register a Webhook<->Polling handler / ثبت هندلر با جابه‌جایی خودکار"""
        # This decorator is the opt-in; normal message decorators stay unchanged.
        def decorator(handler):
            self.add_handler(
                handler=handler,
                type_handler="failover",
                filters=filters,
                edited_messages=edited_messages,
                deleted_messages=deleted_messages,
                failover_config=config,
            )
            return handler
        return decorator

    def failover_on_delete(
        self: "Client",
        filters: Filter | None = None,
        config: AutoFailoverConfig | None = None
    ):
        """Register a Webhook<->Polling handler (But Message Delete) / ثبت هندلر با جابه‌جایی خودکار (فقط حذف پیام)"""
        return self.failover_on_message(
            filters=filters,
            deleted_messages=True,
            config=config
        )

    def failover_on_edit(
        self: "Client",
        filters: Filter | None = None,
        config: AutoFailoverConfig | None = None
    ):
        """Register a Webhook<->Polling handler (But Message Edit) / ثبت هندلر با جابه‌جایی خودکار (فقط ویرایش پیام)"""
        return self.failover_on_message(
            filters=filters,
            edited_messages=True,
            config=config
        )

    on_message_webhook = on_message_updates
    on_message_webhook_delete = on_delete_updates
    on_message_webhook_edit = on_edit_updates
    on_message_webhook_all = on_all_message_updates
    on_message_polling = on_message
    on_message_polling_delete = on_delete
    on_message_polling_edit = on_edit
    on_message_polling_all = on_all_message
    failover_on_message_updates = failover_on_message
    failover_on_delete_updates = failover_on_delete
    failover_on_edit_updates = failover_on_edit

    def on_ready(self: "Client"):
        """when client read for sending requests and no has problem for sending requests / زمانی که کلاینت آماده برای ارسال درخواست ها شده و مشکلی برای ارسال درخواست ها ندارد"""
        def decorator(func):
            self.add_handler(
                handler=func,
                type_handler="ready"
            )
            return func
        return decorator

    def on_start(self: "Client"):
        """when client read for sending requests / زمانی که کلاینت آماده برای ارسال درخواست ها شد"""
        def decorator(func):
            self.add_handler(
                handler=func,
                type_handler="start"
            )
            return func
        return decorator

    on_startup = on_start

    def on_run(self: "Client"):
        """when start getting messages / زمانی که گرفتن پیام ها شروع می شود"""
        def decorator(func):
            self.add_handler(
                handler=func,
                type_handler="run"
            )
            return func
        return decorator

    def on_live(self: "Client"):
        """when mode polling , getting new messages / زمانی که در حالت پولینگ به پیام های جدید می رسد"""
        def decorator(func):
            self.add_handler(
                handler=func,
                type_handler="live"
            )
            return func
        return decorator

    def on_error(
        self: "Client",
        error_detail: Literal["full", "message", "type"] = "message"
    ):
        """Manage errors in handlers / مدیریت خطا های پیش بینی نشده در هندلر ها"""
        def decorator(func):
            self.add_handler(
                handler=func,
                type_handler="error",
                error_detail=error_detail
            )
            return func
        return decorator

    def middleware(
        self: "Client",
        filters: Filter | None = None
    ):
        """دکوراتور برای ثبت Middleware"""
        def decorator(func: Callable):
            self.add_handler(func, "middleware", filters)
            return func
        return decorator

    def load_plugins(self: "Client", folder: str = "plugins") -> int:
        """لود کردن همه پلاگین‌ها از پوشه."""
        if os.path.exists(folder):
            for f in os.listdir(folder):
                if f.endswith(".py") and not f.startswith("_"):
                    name = f[:-3]
                    if name not in self._loaded_plugins:
                        self._loaded_plugins.append(name)
        return PluginManager.load(self, folder, self.logger)

    def load_plugin(self: "Client", filepath: str) -> bool:
        """لود یه پلاگین خاص."""
        if os.path.exists(filepath):
            self._loaded_plugins.append(filepath)
        return PluginManager.load_single(self, filepath, self.logger)

    def on_shutdown(
        self: "Client"
    ):
        """ثبت هندلری که پس از توقف سرویس‌ها و پیش از آزادسازی منابع اجرا می‌شود."""
        def decorator(func: Callable):
            self.add_handler(func, "shutdown")
            return func
        return decorator

    def on_closed(
        self: "Client"
    ):
        """ثبت هندلری که پس از تلاش برای آزادسازی منابع اجرا می‌شود."""
        def decorator(func: Callable):
            self.add_handler(func, "closed")
            return func
        return decorator

    # Keep the former post-cleanup behavior of on_close for compatibility
    on_close = on_closed

    def before_send(self: "Client"):
        """دکوراتور - قبل از هر ارسال اجرا می‌شود. اگر False برگرداند، ارسال لغو می‌شود"""
        def decorator(func: Callable):
            self.add_handler(
                func,
                "before_send"
            )
            return func
        return decorator

    def before_send_request(self: "Client", filters: RequestFilter | None = None):
        """یک هوک پیش‌درخواست ثبت کنید که در صورت نیاز، با استفاده از یک RequestFilter محدود شود"""
        if filters is not None and not isinstance(filters, RequestFilter):
            raise TypeError("filters باید از نوع RequestFilter یا None باشد")

        def decorator(func: Callable):
            self.add_handler(func, "before_send_request", filters=filters)
            return func
        return decorator

    def after_send_request(self: "Client", filters: RequestFilter | None = None):
        """یک هوک پس‌از‌درخواست ثبت کنید که در صورت نیاز، با استفاده از یک RequestFilter محدود شود"""
        if filters is not None and not isinstance(filters, RequestFilter):
            raise TypeError("filters باید از نوع RequestFilter یا None باشد")

        def decorator(func: Callable):
            self.add_handler(func, "after_send_request", filters=filters)
            return func
        return decorator

    def after_send(self: "Client"):
        """دکوراتور - بعد از هر ارسال اجرا می‌شود."""
        def decorator(func: Callable):
            self.add_handler(
                func,
                "after_send"
            )
            return func
        return decorator

    def before_run(self: "Client"):
        """دکوراتور برای ثبت handler قبل از اجرای run"""
        def decorator(func):
            self.add_handler(
                func,
                "before_run"
            )
            return func
        return decorator

    def after_run(self: "Client"):
        """دکوراتور برای ثبت handler بعد از اجرای run"""
        def decorator(func):
            self.add_handler(
                func,
                "after_run"
            )
            return func
        return decorator

    def on_log(self: "Client"):
        def decorator(func):
            self.add_handler(
                func,
                "log"
            )
            return func
        return decorator

    def add_handler(
        self: "Client",
        handler: Callable | tuple,
        type_handler: Literal[
            "polling",
            "webhook",
            "failover",
            "button",
            "start",
            "ready",
            "run",
            "live",
            "error",
            "conversation",
            "middleware",
            "shutdown",
            "closed",
            "button_url",
            "webhook_url",
            "before_send",
            "before_send_request",
            "after_send_request",
            "after_send",
            "before_run",
            "after_run",
            "log",
        ],
        filters: Filter | InlineFilter | RequestFilter | None = None,
        edited_messages: Literal[False, True, "both"] = False,
        deleted_messages: Literal[False, True, "both"] = False,
        failover_config: AutoFailoverConfig | None = None,
        **values
    ):
        """Register a callback / ثبت هندلر"""
        if isinstance(handler, Callable):
            if type_handler in ("polling", "webhook", "failover"):
                self._fetch_messages = True
                @wraps(handler)
                async def wrapped(update):
                    try:
                        # Run filters only in the shared pipeline to avoid duplicate filter calls.
                        return await Utils.run_handler(
                            handler,
                            update
                        )

                    except Exception as e:
                        await self._process_on_error(
                            e=e,
                            update=update,
                        )
                        return None
                handler_info = {
                    "handler": wrapped,
                    "filters": filters,
                    "edited_messages": edited_messages,
                    "deleted_messages": deleted_messages,
                    "source": type_handler,
                }
                if edited_messages:
                    self._fetch_edit = True
                if type_handler == "polling":
                    self._fetch_messages_polling = True
                    self._message_handlers_polling.append(handler_info)
                elif type_handler == "webhook":
                    self._fetch_messages_webhook = True
                    self._message_handlers_webhook.append(handler_info)
                else:
                    # Store one logical handler shared by both transports; start with Webhook
                    # The seen set handles duplicate payloads, pending stores candidates, and
                    # the recovery streak controls when Webhook becomes preferred again
                    handler_info.update({
                        "source": "failover",
                        "active_source": "webhook",
                        "auto_failover_config": self._resolve_auto_failover_config(failover_config),
                        "_auto_failover_recovery_streak": 0,
                        "_auto_failover_seen": set(),
                        "_auto_failover_seen_order": deque(),
                        "_auto_failover_pending": {},
                    })
                    self._fetch_messages_polling = True
                    self._fetch_messages_webhook = True
                    self._message_handlers_failover.append(handler_info)
                return wrapped
            elif type_handler == "button":
                self._fetch_buttons = True
                self._button_handlers.append(
                    {
                        "handler": handler,
                        "filters": filters
                    }
                )
            elif type_handler == "start":
                self._on_start_handlers.append(handler)
            elif type_handler == "ready":
                self._on_ready_handlers.append(handler)
            elif type_handler == "run":
                self._on_run_handlers.append(handler)
            elif type_handler == "live":
                self._on_live_handlers.append(handler)
            elif type_handler == "error":
                handler_info = {
                    "handler": handler
                }
                handler_info.update(
                    values
                )
                self._on_error_handlers.append(
                    handler_info
                )
            elif type_handler == "middleware":
                self._middleware_manager.add(handler, filters) # type: ignore
            elif type_handler == "shutdown":
                self._on_shutdown_handlers.append(handler)
            elif type_handler == "closed":
                self._on_closed_handlers.append(handler)
            elif type_handler == "button_url":
                self._button_handlers_url.append(
                    {
                        "handler": handler,
                        "filters": filters,
                        "url": values["path_url"]
                    }
                )
            elif type_handler == "webhook_url":
                self._webhook_handlers_url.append(
                    {
                        "handler": handler,
                        "filters": filters,
                        "url": values["path_url"]
                    }
                )
            elif type_handler == "log":
                self._log_handlers.append(handler)
            elif type_handler == "before_send":
                self._before_send_handlers.append(handler)
            elif type_handler == "before_send_request":
                if filters is not None and not isinstance(filters, RequestFilter):
                    raise TypeError("filters برای before_send_request باید از نوع RequestFilter باشد")
                self._before_send_request_handlers.append({
                    "handler": handler,
                    "filters": filters,
                })
            elif type_handler == "after_send_request":
                if filters is not None and not isinstance(filters, RequestFilter):
                    raise TypeError("filters برای after_send_request باید از نوع RequestFilter باشد")
                self._after_send_request_handlers.append({
                    "handler": handler,
                    "filters": filters,
                })
            elif type_handler == "after_send":
                self._after_send_handlers.append(handler)
            elif type_handler == "before_run":
                self._before_run_handlers.append(handler)
            elif type_handler == "after_run":
                self._after_run_handlers.append(handler)
        else:
            if type_handler == "conversation":
                _name, conv = handler
                self.add_conversation(conv)

    # endregion

    # ═══════════════════════════════════
    # region ⚙️ Processs | فرایند ها
    # ═══════════════════════════════════

    async def _trigger_before_send(self: "Client", **kwargs) -> bool:
        for handler in self._before_send_handlers:
            result = await Utils.run_handler(handler, **kwargs) # Exceptions intentionally propagate so handler errors remain visible to the developer
            if result is False:
                return False
        return True

    async def _trigger_before_send_request(
        self: "Client",
        *,
        method: str,
        data: dict[str, Any],
        url: str,
        api_method: str | None = None,
    ) -> dict[str, Any]:
        """Run request-payload hooks in order and return the final payload"""
        payload = data
        context = {
            "method": method,
            "http_method": method,
            "api_method": api_method,
            "data": payload,
            "url": url,
            "client": self,
        }
        for handler_info in self._before_send_request_handlers:
            # Keep compatibility with a raw handler in case code registered one
            # directly against this private list before filters were introduced
            if isinstance(handler_info, dict):
                handler = handler_info["handler"]
                request_filter = handler_info.get("filters")
            else:
                handler = handler_info
                request_filter = None

            context["data"] = payload
            if request_filter is not None and not request_filter.matches(**context):
                continue

            # Pass only supported named arguments for simple handler signatures
            # (e.g. ``def hook(data)``), while preserving ``**kwargs`` support
            try:
                parameters = signature(handler).parameters
            except (TypeError, ValueError):
                handler_kwargs = context
            else:
                accepts_kwargs = any(
                    parameter.kind is Parameter.VAR_KEYWORD
                    for parameter in parameters.values()
                )
                handler_kwargs = context if accepts_kwargs else {
                    name: value
                    for name, value in context.items()
                    if name in parameters and parameters[name].kind in (
                        Parameter.POSITIONAL_OR_KEYWORD,
                        Parameter.KEYWORD_ONLY,
                    )
                }
            result = await Utils.run_handler(handler, **handler_kwargs)
            if result is not None:
                if not isinstance(result, dict):
                    raise TypeError(
                        "before_send_request handlers must return None, dict; "
                        f"got {type(result).__name__}"
                    )
                payload = result
        return payload

    async def _trigger_after_send_request(
        self: "Client",
        *,
        method: str,
        data: dict,
        url: str,
        result: Any,
        api_method: str | None = None,
    ) -> None:
        """Run matching post-request hooks after a successful API response"""
        context = {
            "method": method,
            "http_method": method,
            "api_method": api_method,
            "data": data,
            "url": url,
            "result": result,
            "client": self,
        }

        for handler_info in self._after_send_request_handlers:
            # Also accept a raw handler for compatibility with private-list users.
            if isinstance(handler_info, dict):
                handler = handler_info["handler"]
                request_filter = handler_info.get("filters")
            else:
                handler = handler_info
                request_filter = None

            if request_filter is not None and not request_filter.matches(**context):
                continue

            try:
                parameters = signature(handler).parameters
            except (TypeError, ValueError):
                handler_kwargs = context
            else:
                accepts_kwargs = any(
                    parameter.kind is Parameter.VAR_KEYWORD
                    for parameter in parameters.values()
                )
                handler_kwargs = context if accepts_kwargs else {
                    name: value
                    for name, value in context.items()
                    if name in parameters and parameters[name].kind in (
                        Parameter.POSITIONAL_OR_KEYWORD,
                        Parameter.KEYWORD_ONLY,
                    )
                }

            # Hook exceptions intentionally propagate; return values are ignored.
            await Utils.run_handler(handler, **handler_kwargs)

    async def _trigger_after_send(self: "Client", result: Any, **kwargs):
        kwargs["result"] = result
        for handler in self._after_send_handlers:
            await Utils.run_handler(handler, **kwargs) # Exceptions intentionally propagate so handler errors remain visible to the developer

    async def _process_before_run(self: "Client"):
        for handler in self._before_run_handlers:
            await Utils.run_handler(handler) # Exceptions intentionally propagate so handler errors remain visible to the developer

    async def _process_after_run(self: "Client"):
        for handler in self._after_run_handlers:
            await Utils.run_handler(handler) # Exceptions intentionally propagate so handler errors remain visible to the developer

    # endregion

    # ═══════════════════════════════════
    # region ⚙️ Utils | متدهای کمکی
    # ═══════════════════════════════════

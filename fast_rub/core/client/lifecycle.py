"""LifecycleMethods: lifecycle responsibilities for the Bot API Client."""

import asyncio
from functools import partial
from typing import Any, Callable, Coroutine, TYPE_CHECKING

from ._common import *  # noqa: F403

if TYPE_CHECKING:
    from .client import Client


def _ensure_sync_context_manager() -> None:
    """Prevent sync context managers from leaking async lifecycle coroutines"""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return

    raise RuntimeError(
        "Client's synchronous context manager cannot be used while an event "
        "loop is running; use 'async with' instead."
    )


class LifecycleMethods:
    async def start(self: "Client"):
        """Initialize or reinitialize Client runtime resources"""
        if self._is_started:
            return
        if getattr(self, "_is_starting", False):
            raise RuntimeError("Client startup is already in progress")

        self._is_starting = True
        try:
            await self._initialize_runtime()
        except BaseException:
            try:
                await self._cleanup_failed_start()
            except BaseException:
                self.logger.exception("خطا هنگام پاک‌سازی راه‌اندازی ناموفق Client")
            self._is_started = False
            self._running = False
            raise
        else:
            self._is_started = True
        finally:
            self._is_starting = False

    async def _initialize_runtime(self: "Client"):
        """Create runtime resources; the public start() marks success afterwards."""
        self._running = False
        # Rebuild these flags from registered handlers. Resetting them here made
        # handlers registered before run() disappear from run-time validation.
        failover_enabled = bool(self._message_handlers_failover)
        conversations_enabled = bool(self._conversation_manager._conversations)
        self._fetch_messages_webhook = bool(self._message_handlers_webhook or failover_enabled)
        self._fetch_messages_polling = bool(
            self._message_handlers_polling or failover_enabled or conversations_enabled
        )
        self._fetch_buttons = bool(self._button_handlers)
        self._fetch_edit = any(
            info.get("edited_messages") for info in
            (self._message_handlers_polling + self._message_handlers_webhook + self._message_handlers_failover)
        )
        self.next_offset_id_get_message = None
        self.geted_u = 0
        self.list_commands = []
        self.messages = deque(maxlen=self.keeper_messages_ram)
        self.messages_db = MessageKeeper(
            db_path=self.name_session,
            number_keeper=self.keeper_messages_db
        )
        if getattr(self, "signals", None) is None:
            self.signals = SignalManager(logger=self.logger)
        self.scheduler = Scheduler(self.logger)
        self.snapshots = SnapshotManager(self)
        if self.dry_run:
            # A full close marks the reusable mock transport as closed. Reopen
            # the same object so callers keep their configured mock responses
            self.mock._closed = False
            # Try run - no session, database, valid token
            self.token = self.token or ("0" * 64)
            self.session = MockSession(
                token=self.token,
                user_agent=self.user_agent,
                time_out=self.time_out,
                display_welcome=self.display_welcome,
                view_logs=self.view_logs or False,
                save_logs=self.save_logs or False,
                offset_id=self.offset_id,
                save_offset_id=self.save_offset_id,
            )
            self.logger.info("حالت Dry Run فعال است - اتصال واقعی به سرور روبیکا وجود ندارد")
        else:
            self.session = await Session.open(
                name=self.name_session,
                token=self.token,
                user_agent=self.user_agent,
                time_out=self.time_out,
                display_welcome=self.display_welcome,
                view_logs=self.view_logs,
                save_logs=self.save_logs,
                offset_id=self.offset_id,
                save_offset_id=self.save_offset_id
            )
            await self.session.close()
        self.token: str = self.session.token
        self.time_out = self.session.time_out
        self.user_agent = self.session.user_agent
        try:
            self.log_to_file = self.session.save_logs
            self.log_to_console = self.session.view_logs
        except KeyError:
            pass
        if self.log_to_file is None:
            self.log_to_file = False
        if self.log_to_console is None:
            self.log_to_console = False
        setup_logging(
            log_to_console=self.log_to_console,
            log_to_file=self.log_to_file
        )
        self.exists_wait_manager = bool(self.wait_manager)
        self.main_url = self.base_urls[0]
        self.base_urls = Utils.format_url(self.base_urls)
        self.next_offset_id = self.session.offset_id
        self.save_offset_id = self.session.save_offset_id
        if self.dry_run:
            self.network = self.mock
        else:
            self.network = Network(
                client=self,
                logger=self.logger,
                user_agent=self.user_agent,
                proxy=self.proxy,
                ssl_verify=self.ssl_verify,
                rate_limit=self.network_rate_limit,
            )
            await self.network.start(
                start_worker=True,
                limits=self.network_limits
            )
        self._webhook_server = None
        if self.webhook:
            self._webhook_server = WebhookServer(client=self, config=self.webhook, logger=self.logger)
        # Middleware registrations belong to the Client, not one runtime
        # session, so retain them when the Client is started again
        if getattr(self, "_middleware_manager", None) is None:
            self._middleware_manager = MiddlewareManager(self.logger)
        self._background = BackgroundManager(self.logger)
        if self._cache is not None:
            self.cache = self._cache
        else:
            self.cache = None
        self._is_live = False
        if self.enable_stats:
            db_path = self.stats_db_path
            if db_path is None:
                db_path = f"messages_state-fastrub-{self.name_session}.db"
            self.stats = StatsTracker(db_path=db_path, logger=self.logger)
            self.stats.attach_client(self)
            await self.stats.start()
            self.logger.info(f"📊 Stats enabled (DB: {db_path})")
        def _log_callback(log_entry):
            for handler in self._log_handlers:
                try:
                    result = handler(log_entry)
                    if asyncio.iscoroutine(result):
                        asyncio.create_task(result)
                except Exception:
                    pass
        set_log_callback(_log_callback)
        await self._process_on_start()
        await self._process_on_ready()
        if self.display_welcome:
            Utils.print_time("Welcome To FastRub", color=Colors.GREEN)
        self.logger.info("سشن اماده است")

    async def _cleanup_failed_start(self: "Client") -> None:
        """Release only resources created during an unsuccessful startup

        Shutdown hooks are intentionally skipped because the Client never
        reached the fully-started state. Cleanup failures are logged and do
        not replace the exception that caused startup to fail
        """
        self._running = False

        webhook_server = getattr(self, "_webhook_server", None)
        if webhook_server is not None:
            try:
                await webhook_server.stop()
            except Exception:
                self.logger.exception("خطا در توقف Webhook پس از راه‌اندازی ناموفق")

        for task_attr, service_attr, label in (
            ("_dashboard_task", "_dashboard", "Dashboard"),
            ("_admin_task", "_admin", "Admin Panel"),
        ):
            task = getattr(self, task_attr, None)
            if task is not None:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
                setattr(self, task_attr, None)
            service = getattr(self, service_attr, None)
            if service is not None:
                try:
                    await service.stop()
                except Exception:
                    self.logger.exception("خطا در توقف %s پس از راه‌اندازی ناموفق", label)
                setattr(self, service_attr, None)

        pending_tasks = getattr(self, "_pending_tasks", None)
        if pending_tasks:
            for task in pending_tasks:
                task.cancel()
            await asyncio.gather(*pending_tasks, return_exceptions=True)
            pending_tasks.clear()

        scheduler = getattr(self, "scheduler", None)
        if scheduler is not None:
            scheduler_tasks = tuple(getattr(scheduler, "_tasks", ()))
            scheduler.cancel_all()
            if scheduler_tasks:
                await asyncio.gather(*scheduler_tasks, return_exceptions=True)

        background = getattr(self, "_background", None)
        if background is not None:
            background_tasks = tuple(getattr(background, "_tasks", ()))
            background.cancel_all()
            if background_tasks:
                await asyncio.gather(*background_tasks, return_exceptions=True)

        for attribute, label in (
            ("stats", "Stats"),
            ("network", "Network"),
            ("session", "Session"),
            ("messages_db", "MessageKeeper"),
        ):
            resource = getattr(self, attribute, None)
            if resource is None:
                continue
            try:
                await resource.close()
            except Exception:
                self.logger.exception(
                    "خطا در بستن %s پس از راه‌اندازی ناموفق", label
                )
            finally:
                if attribute == "stats":
                    self.stats = None
                elif hasattr(self, attribute):
                    delattr(self, attribute)

        self._webhook_server = None
        set_log_callback(None)

    async def _run_receiver_tasks(
        self: "Client",
        receiver_factories: list[
            tuple[str, Callable[[], Coroutine[Any, Any, Any]]]
        ],
        auto_failover_enabled: bool,
    ) -> None:
        """Monitor receiver tasks and surface failures without hiding them"""
        receiver_tasks: dict[asyncio.Task[Any], str] = {}

        try:
            for name, factory in receiver_factories:
                task = asyncio.create_task(
                    factory(),
                    name=f"fast-rub-{name}-receiver",
                )
                receiver_tasks[task] = name

            pending = set(receiver_tasks)
            while pending:
                done, pending = await asyncio.wait(
                    pending,
                    return_when=asyncio.FIRST_COMPLETED,
                )
                failures: list[tuple[str, Exception]] = []

                # Iterate in registration order so simultaneous failures are
                # reported consistently across runs
                for task, name in receiver_tasks.items():
                    if task not in done:
                        continue

                    try:
                        task.result()
                    except asyncio.CancelledError as exc:
                        if self._running:
                            error = RuntimeError(
                                f"The {name} receiver task was cancelled unexpectedly"
                            )
                            error.__cause__ = exc
                            failures.append((name, error))
                    except Exception as exc:
                        failures.append((name, exc))
                    else:
                        if self._running:
                            failures.append((
                                name,
                                RuntimeError(
                                    f"The {name} receiver task stopped unexpectedly"
                                ),
                            ))

                if not failures:
                    continue

                if auto_failover_enabled and self._running:
                    if any(name == "polling" for name, _error in failures):
                        await self._on_polling_receiver_stopped()

                    if pending:
                        for name, error in failures:
                            self.logger.error(
                                "مسیر دریافت %s متوقف شد؛ مسیر جایگزین Auto Failover ادامه می‌دهد.",
                                name,
                                exc_info=(type(error), error, error.__traceback__),
                            )
                        continue

                for name, error in failures[1:]:
                    self.logger.error(
                        "مسیر دریافت %s نیز متوقف شد.",
                        name,
                        exc_info=(type(error), error, error.__traceback__),
                    )
                raise failures[0][1]

            if self._running:
                raise RuntimeError("All update receiver tasks stopped unexpectedly")
        except BaseException:
            remaining_tasks = list(receiver_tasks)
            for task in remaining_tasks:
                if not task.done():
                    task.cancel()
            if remaining_tasks:
                await asyncio.gather(*remaining_tasks, return_exceptions=True)
            raise

    async def _run_all(self: "Client", *, started_at: float | None = None):
        """Start configured receiver tasks / راه‌اندازی مسیرهای دریافت آپدیت"""
        receiver_factories = []
        
        auto_failover_enabled = bool(self._message_handlers_failover)
        if auto_failover_enabled and self._webhook_server is None:
            raise ValueError("failover_on_message() requires webhook=WebhookConfig(...)")

        if self._webhook_server and (
            self._message_handlers_webhook or self._button_handlers or auto_failover_enabled
        ):
            receiver_factories.append(("webhook", self._webhook_server.start))

        if self._fetch_messages_polling and (
            self._message_handlers_polling
            or auto_failover_enabled
            or self._conversation_manager._conversations
        ):
            poll = self._process_messages_polling
            if self.drop_pending_updates:
                # Finish the startup scan before on_run can enqueue live updates
                cutoff = started_at if started_at is not None else time.time()
                first_page = await self._skip_pending_updates(cutoff)
                if first_page is not None:
                    poll = partial(poll, first_page=first_page)
            receiver_factories.append(("polling", poll))

        if not receiver_factories:
            raise ValueError("No handlers registered. Use decorator first.")
        
        await self._process_on_run()
        await self._run_receiver_tasks(receiver_factories, auto_failover_enabled)

    async def run(
        self: "Client",
        poll_interval: float = 0.0,
        reload: bool | HotReloadConfig = False
    ):
        """اجرای کلاینت؛ برای Hot Reload می‌توان True یا HotReloadConfig داد"""

        if await run_hot_reload_if_enabled(reload, logger=self.logger):
            return

        started_at = time.time() if self.drop_pending_updates else None
        try:
            if not self._is_started:
                await self.start()

            if not (
                self._fetch_messages_webhook
                or self._fetch_buttons
                or self._fetch_messages_polling
                or self._fetch_edit
            ):
                raise ValueError("No update types selected. Use decorator first.")

            has_failover_handlers = bool(self._message_handlers_failover)
            has_conversations = bool(self._conversation_manager._conversations)
            if (
                self._fetch_messages_webhook and not (self._message_handlers_webhook or has_failover_handlers)
            ) or (
                self._fetch_messages_polling
                and not (
                    self._message_handlers_polling
                    or has_failover_handlers
                    or has_conversations
                )
            ):
                raise ValueError(
                    "Message handlers registered but no message callbacks defined."
                )

            if self._fetch_buttons and not self._button_handlers:
                raise ValueError(
                    "Button handlers registered but no button callbacks defined."
                )

            if self._fetch_edit and not (
                self._message_handlers_polling or self._message_handlers_webhook or self._message_handlers_failover
            ):
                raise ValueError(
                    "Edit handlers registered but no message callbacks defined."
                )

            if poll_interval != 0.0:
                self.poll_interval = poll_interval
            else:
                env_pi = os.environ.get("FASTRUB_POLL_INTERVAL")
                if env_pi:
                    try:
                        self.poll_interval = float(env_pi)
                        self.logger.info(
                            f"poll_interval از متغیر محیطی تنظیم شد: {self.poll_interval}"
                        )
                    except ValueError:
                        self.logger.warning(
                            f"مقدار نامعتبر FASTRUB_POLL_INTERVAL: {env_pi!r}"
                        )

            self._running = True

            await self._process_before_run()

            self.logger.info("ربات در حال دریافت پیام ها")
            if self.display_welcome:
                Utils.print_time("Start", color=Colors.BLUE)

            await self._run_all(started_at=started_at)

        except KeyboardInterrupt:
            self.logger.info("Ctrl+C received")
        finally:
            if self._is_started:
                await self._process_after_run()
                await self.close()


    run_sync = run

    async def close(
        self: "Client",
        type_stop: Literal["all", "running"] = "all"
    ):
        """خاموش کردن کلاینت؛ هوک‌های خاموشی فقط در بستن کامل اجرا می‌شوند"""
        self.logger.info("ربات متوقف شد !")
        self._running = False

        webhook_server: WebhookServer | None = getattr(self, "_webhook_server", None)
        if webhook_server is not None:
            try:
                await webhook_server.stop()
            except Exception:
                self.logger.exception("خطا در توقف سرور Webhook")

        if self._dashboard_task is not None:
            self._dashboard_task.cancel()
            try:
                await self._dashboard_task
            except (asyncio.CancelledError, Exception):
                pass
            self._dashboard_task = None
            if self._dashboard:
                try:
                    await self._dashboard.stop()
                except Exception:
                    self.logger.exception("خطا در توقف Dashboard")

        if self._admin_task is not None:
            self._admin_task.cancel()
            try:
                await self._admin_task
            except (asyncio.CancelledError, Exception):
                pass
            self._admin_task = None
            if self._admin:
                try:
                    await self._admin.stop()
                except Exception:
                    self.logger.exception("خطا در توقف Admin Panel")
            self._admin = None

        # A handler may call stop()/close() itself. Keep that caller alive so
        # it can finish the shutdown call and unwind normally; cancel and wait
        # for every other task managed by this Client
        current_task = asyncio.current_task()
        pending_tasks = {
            task for task in self._pending_tasks
            if task is not current_task
        }
        for task in pending_tasks:
            task.cancel()
        if pending_tasks:
            await asyncio.gather(*pending_tasks, return_exceptions=True)
        self._pending_tasks.difference_update(pending_tasks)

        if type_stop == "all":
            scheduler = getattr(self, "scheduler", None)
            if scheduler is not None:
                scheduler_tasks = tuple(getattr(scheduler, "_tasks", ()))
                scheduler.cancel_all()
                if scheduler_tasks:
                    await asyncio.gather(*scheduler_tasks, return_exceptions=True)

            background = getattr(self, "_background", None)
            if background is not None:
                background_tasks = tuple(getattr(background, "_tasks", ()))
                background.cancel_all()
                if background_tasks:
                    await asyncio.gather(*background_tasks, return_exceptions=True)

            # All receiver services and background work have stopped; keep
            # Network, Session and Stats available for this hook
            await self._process_on_shutdown()

        if type_stop == "all":
            if getattr(self, "stats", None) is not None:
                try:
                    await self.stats.close()  # pyright: ignore[reportOptionalMemberAccess]
                except Exception:
                    self.logger.exception("خطا در بستن Stats")
                self.stats = None

            cleanup_error: Exception | None = None

            network = getattr(self, "network", None)
            if network is not None:
                try:
                    await network.close()
                except Exception as exc:
                    cleanup_error = exc
                    self.logger.exception("خطا در بستن Network")

            session = getattr(self, "session", None)
            if session is not None:
                try:
                    await session.close()
                except Exception as exc:
                    if cleanup_error is None:
                        cleanup_error = exc
                    self.logger.exception("خطا در بستن Session")

            messages_db = getattr(self, "messages_db", None)
            if messages_db is not None:
                try:
                    await messages_db.close()
                except Exception as exc:
                    if cleanup_error is None:
                        cleanup_error = exc
                    self.logger.exception("خطا در بستن MessageKeeper")

            # Match the old on_close state: resources are no longer exposed to
            # post-cleanup callbacks, but the logger remains available to them
            for attribute in ("network", "session", "messages_db"):
                if hasattr(self, attribute):
                    delattr(self, attribute)

            self._is_started = False
            self._running = False
            self._webhook_server = None
            await self._process_on_closed()
            set_log_callback(None)

            # Preserve cleanup failures, but only after every resource and
            # post-cleanup callback has had its opportunity to run
            if cleanup_error is not None:
                raise cleanup_error

    async def stop(
        self: "Client"
    ):
        """stop getting updates / متوقف شدن گرفتن آپدیت ها"""
        await self.close(type_stop="running")

    def __enter__(self: "Client"):
        _ensure_sync_context_manager()
        self.start()  # type: ignore
        return self

    def __exit__(self: "Client", exc_type, exc_val, exc_tb):
        _ensure_sync_context_manager()
        self.close()  # type: ignore

    async def __aenter__(self: "Client"):
        await self.start()
        return self

    async def __aexit__(self: "Client", exc_type, exc_val, exc_tb):
        await self.close()

    @property
    def TOKEN(self: "Client"):
        self.logger.warning("توکن دریافت شد")
        return self.token

    @TOKEN.setter
    def TOKEN(
        self: "Client",
        value: str
    ):
        self.token = value
        self.logger.info("توکن تغییر کرد")

    # endregion

    # ═══════════════════════════════════
    # region ⚙️ Internal Utils | متدهای داخلی
    # ═══════════════════════════════════

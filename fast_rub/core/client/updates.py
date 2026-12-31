"""UpdateMethods: updates responsibilities for the Bot API Client."""

import math
from typing import TYPE_CHECKING

from ._common import *  # noqa: F403

if TYPE_CHECKING:
    from .client import Client


class UpdateMethods:
    def _resolve_auto_failover_config(
        self: "Client",
        decorator_config: AutoFailoverConfig | None = None,
    ) -> dict[str, Any]:
        """Merge failover options / تنظیمات Failover را ادغام می‌کند"""
        resolved = dict(self._auto_failover_defaults)
        # Client options provide defaults; decorator options override them.
        for config in (self.auto_failover, decorator_config):
            if config is None:
                continue
            if not isinstance(config, AutoFailoverConfig):
                raise TypeError("auto_failover باید از نوع AutoFailoverConfig یا None باشد")
            for name in resolved:
                value = getattr(config, name)
                if value is not None:
                    resolved[name] = value
        return resolved

    def _auto_failover_infos(self: "Client") -> list[dict[str, Any]]:
        """Return dedicated failover handlers / هندلرهای اختصاصی Failover را برمی‌گرداند"""
        return self._message_handlers_failover

    def _auto_failover_enabled(self: "Client") -> bool:
        """Check whether failover handlers exist / فعال بودن هندلرهای Failover را بررسی می‌کند"""
        return bool(self._message_handlers_failover)

    @staticmethod
    def _auto_failover_update_key(message: dict[str, Any] | props) -> str:
        """Build a stable event key / شناسه‌ای پایدار برای آپدیت می‌سازد"""
        # get_updates wraps nested fields in props. Hash the same JSON structure
        # as the Webhook, not the string representation of nested wrappers
        normalized = message.to_dict() if isinstance(message, props) else dict(message)
        event_type = normalized.get("type", "")
        if event_type in ("RemoveMessage", "RemovedMessage"):
            event_type = "RemovedMessage"
        normalized["type"] = event_type
        payload = json.dumps(
            normalized,
            sort_keys=True,
            ensure_ascii=False,
            default=str,
            separators=(",", ":"),
        )
        digest = hashlib.sha256(payload.encode("utf-8", errors="replace")).hexdigest()
        return f"{event_type}:{digest}"

    @staticmethod
    def _remember_handler_update(handler_info: dict[str, Any], key: str) -> bool:
        """Reject duplicate deliveries / دریافت تکراری آپدیت را رد می‌کند"""
        seen = handler_info.setdefault("_auto_failover_seen", set())
        order = handler_info.setdefault("_auto_failover_seen_order", deque())
        if key in seen:
            return False
        seen.add(key)
        order.append(key)
        # Bound memory usage while retaining a useful recent deduplication window.
        while len(order) > 2048:
            seen.discard(order.popleft())
        return True

    def _remember_pipeline_update(self: "Client", key: str) -> bool:
        """Track updates already passed through the shared pipeline / عبور قبلی آپدیت از مسیر مشترک را ثبت می‌کند"""
        if key in self._auto_failover_pipeline_keys:
            return False
        self._auto_failover_pipeline_keys.add(key)
        self._auto_failover_pipeline_order.append(key)
        while len(self._auto_failover_pipeline_order) > 4096:
            self._auto_failover_pipeline_keys.discard(self._auto_failover_pipeline_order.popleft())
        return True

    def _auto_failover_check_interval(self: "Client") -> float:
        """Get the fastest configured monitor interval / کمترین فاصله بررسی را می‌گیرد"""
        values = [
            info["auto_failover_config"]["check_interval"]
            for info in self._auto_failover_infos()
        ]
        return min(values) if values else 5.0

    def _remember_conversation_consumed(self: "Client", key: str) -> None:
        """Remember updates consumed by Conversation / آپدیت مصرف‌شده توسط Conversation را ثبت می‌کند"""
        if key in self._auto_failover_conversation_keys:
            return
        self._auto_failover_conversation_keys.add(key)
        self._auto_failover_conversation_order.append(key)
        while len(self._auto_failover_conversation_order) > 4096:
            self._auto_failover_conversation_keys.discard(self._auto_failover_conversation_order.popleft())

    async def _dispatch_auto_failover_update(
        self: "Client",
        message: dict[str, Any],
        handler_infos: list[dict[str, Any]],
        source: str,
        normal_pipeline_ran: bool = False,
    ) -> bool:
        """Dispatch one update once / آپدیت را فقط یک‌بار توزیع می‌کند"""
        if not handler_infos:
            return False
        key = self._auto_failover_update_key(message)
        if source == "webhook":
            # Acknowledged even if another delivery is still in conversation handling.
            for info in self._auto_failover_infos():
                info.get("_auto_failover_pending", {}).pop(key, None)
        # A second transport must wait for the conversation decision, but only
        # for this event. Unrelated updates can still run concurrently
        lock = self._auto_failover_locks.setdefault(key, asyncio.Lock())
        async with lock:
            if key in self._auto_failover_conversation_keys:
                return True
            fresh_infos = [
                info for info in handler_infos
                if self._remember_handler_update(info, key)
            ]
            if not fresh_infos:
                return False

            # Each registration receives its own callback, but conversation,
            # traffic accounting, stats and storage belong to the event
            run_shared = self._remember_pipeline_update(key) and not normal_pipeline_ran
            deleted_type = message.get("type")
            if deleted_type not in ("RemoveMessage", "RemovedMessage"):
                deleted_type = "RemoveMessage" if source == "polling" else "RemovedMessage"
            consumed = await self._process_message_update(
                message=message,
                handler_infos=fresh_infos,
                deleted_message_type=deleted_type,
                handle_conversation=run_shared,
                store_message=run_shared,
            )
            if consumed:
                self._remember_conversation_consumed(key)
                for info in self._auto_failover_infos():
                    info.get("_auto_failover_pending", {}).pop(key, None)
            return consumed

    async def _queue_or_dispatch_polling_update(self: "Client", message: dict[str, Any]) -> None:
        """Queue webhook-missing updates or dispatch polling fallback / آپدیت‌های مفقود وب‌هوک را صف یا با Polling ارسال می‌کند"""
        key = self._auto_failover_update_key(message)
        if key in self._auto_failover_conversation_keys:
            return
        now = time.monotonic()
        normal_pipeline_ran = bool(self._message_handlers_polling)

        for info in self._auto_failover_infos():
            if info.get("active_source") == "polling":
                consumed = await self._dispatch_auto_failover_update(
                    message, [info], "polling", normal_pipeline_ran=normal_pipeline_ran
                )
                if consumed:
                    return
            elif key not in info.get("_auto_failover_seen", set()):
                # The timer is created only once; repeated polling batches must not reset it.
                info.setdefault("_auto_failover_pending", {}).setdefault(
                    key, (now, message, normal_pipeline_ran)
                )
        await self._flush_auto_failover_pending()

    async def _flush_auto_failover_pending(self: "Client") -> None:
        """Switch to Polling when Webhook misses an update / در صورت مفقودی آپدیت، به Polling سوییچ می‌کند"""
        now = time.monotonic()
        for info in self._auto_failover_infos():
            if info.get("active_source") != "webhook":
                continue
            pending = info.get("_auto_failover_pending", {})
            timeout = info["auto_failover_config"]["failure_timeout"]
            ready = [
                (key, created, message, normal_ran)
                for key, (created, message, normal_ran) in list(pending.items())
                if key not in info.get("_auto_failover_seen", set())
                and now - created >= timeout
            ]
            # Webhook may have delivered queued updates while we were waiting.
            for key in list(pending):
                if key in info.get("_auto_failover_seen", set()):
                    pending.pop(key, None)
            if not ready:
                continue

            info["active_source"] = "polling"
            info["_auto_failover_recovery_streak"] = 0
            self.logger.warning("Auto Failover: Webhook missed an update; switched to Polling.")
            # Deliver the entire pending queue after the switch to avoid dropping newer events.
            for key, (_created, message, normal_ran) in list(pending.items()):
                pending.pop(key, None)
                await self._dispatch_auto_failover_update(
                    message, [info], "polling", normal_pipeline_ran=normal_ran
                )

    def _on_polling_success(self: "Client") -> None:
        """Reset Polling failure timer / شمارنده خطای Polling را پاک می‌کند"""
        self._auto_failover_polling_failure_since = None

    async def _on_polling_receiver_stopped(self: "Client") -> None:
        """Flush queued updates and fall back to Webhook when Polling stops"""
        self._auto_failover_polling_failure_since = None
        for info in self._auto_failover_infos():
            pending = info.get("_auto_failover_pending", {})
            for _key, (_created, message, normal_pipeline_ran) in list(pending.items()):
                try:
                    await self._dispatch_auto_failover_update(
                        message,
                        [info],
                        "polling",
                        normal_pipeline_ran=normal_pipeline_ran,
                    )
                except Exception:
                    self.logger.exception(
                        "Failed to deliver a queued Auto Failover update after Polling stopped."
                    )
            pending.clear()
            info["active_source"] = "webhook"
            info["_auto_failover_recovery_streak"] = 0
        self.logger.warning(
            "Auto Failover: Polling receiver stopped; switched back to Webhook."
        )

    def _on_polling_failure(self: "Client") -> None:
        """Return to Webhook if fallback Polling stays unavailable / هنگام خرابی طولانی Polling به وب‌هوک برمی‌گردد"""
        now = time.monotonic()
        if self._auto_failover_polling_failure_since is None:
            self._auto_failover_polling_failure_since = now
        elapsed = now - self._auto_failover_polling_failure_since
        for info in self._auto_failover_infos():
            if info.get("active_source") != "polling":
                continue
            if elapsed >= info["auto_failover_config"]["failure_timeout"]:
                info["active_source"] = "webhook"
                info["_auto_failover_recovery_streak"] = 0
                self.logger.warning("Auto Failover: Polling is unavailable; switched back to Webhook.")

    async def _process_message_update(
        self: "Client",
        message: dict[str, Any],
        handler_infos: list[dict[str, Any]],
        deleted_message_type: Literal["RemoveMessage", "RemovedMessage"],
        handle_conversation: bool = True,
        store_message: bool = True,
    ) -> bool:
        """Process shared message logic / پردازش مشترک پیام"""
        if handle_conversation and self.wait_manager and self.wait_manager.auto_track:
            self.wait_manager.track()

        update = Update(message, self)
        is_edited = message["type"] == "UpdatedMessage"
        is_deleted = message["type"] == deleted_message_type

        if handle_conversation and await self._conversation_manager.handle(update, self):
            return True

        for handler_info in handler_infos:
            handler = handler_info["handler"]
            edited_messages_option = handler_info["edited_messages"]
            deleted_messages_option = handler_info["deleted_messages"]

            if edited_messages_option == False and is_edited:
                continue
            elif edited_messages_option == True and not is_edited:
                continue

            if deleted_messages_option == False and is_deleted:
                continue
            elif deleted_messages_option == True and not is_deleted:
                continue

            filters: Filter | None = handler_info["filters"]
            status_filter = await Utils.run_filter(filters, update)
            if not status_filter:
                continue

            self._schedule_handler(handler, update)

        if store_message and not is_edited and not is_deleted:
            if self.enable_stats and self.stats:
                await self.stats.track(update)
            if self.keeper_messages_ram:
                self.messages.append(update)
            if self.keeper_messages_db:
                await self.messages_db.append(update)
        return False

    @staticmethod
    def _polling_timestamp(message: dict[str, Any] | props) -> float | None:
        """Prefer the event time for edits and deletions over the original send time"""
        value = message.get("update_time")
        if value is None:
            payload = message.get("new_message") or message.get("updated_message")
            if not isinstance(payload, (dict, props)):
                return None
            value = payload.get("time")
        if isinstance(value, bool):
            return None
        try:
            timestamp = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return timestamp if math.isfinite(timestamp) else None

    async def _advance_polling_offset(self: "Client", offset: str | None) -> None:
        if offset is None or offset == self.next_offset_id:
            return
        if self.save_offset_id:
            previous = self.session.offset_id
            self.session.offset_id = offset
            try:
                await self.session.save()
            except BaseException:
                self.session.offset_id = previous
                raise
        self.next_offset_id = offset

    async def _skip_pending_updates(self: "Client", cutoff: float) -> dict[str, Any] | None:
        """Skip complete backlog pages. Dispatch the boundary page before committing it"""
        # Rubika timestamps have second precision. Keep ambiguous events in
        # the startup second rather than dropping a message sent during run()
        cutoff = math.floor(cutoff)
        while self._running:
            page = await self.get_updates(limit=100, offset_id=self.next_offset_id)
            offset = page.get("next_offset_id")
            updates = page.get("updates") or []
            keep = []
            for message in updates:
                timestamp = self._polling_timestamp(message)
                # A missing time in an old page must not expose the rest of
                # the history. Only a dated live event establishes the boundary
                if timestamp is None:
                    if keep:
                        keep.append(message)
                elif timestamp >= cutoff:
                    keep.append(message)
            if keep:
                return {"updates": keep, "next_offset_id": offset}
            if not offset or offset == self.next_offset_id:
                if updates:
                    raise RuntimeError("Cannot skip pending updates: polling offset did not advance")
                break
            await self._advance_polling_offset(offset)
            if not updates:
                break
        return None

    async def _process_messages_polling(
        self: "Client", *, first_page: dict[str, Any] | None = None
    ):
        """Poll updates and monitor Webhook delivery / دریافت Polling و پایش وب‌هوک"""
        while self._running:
            auto_failover_enabled = self._auto_failover_enabled() and bool(self._webhook_server)
            try:
                messages = first_page
                if messages is None:
                    messages = await self.get_updates(limit=100, offset_id=self.next_offset_id)
                updates = messages["updates"]
                self._on_polling_success() if auto_failover_enabled else None
                new_offset_id = messages.get("next_offset_id")

                cutoff = time.time() - self.max_update_age if self.max_update_age is not None else None
                for message in updates:
                    if message.get("type") not in ("NewMessage", "UpdatedMessage", "RemoveMessage"):
                        continue
                    if cutoff is not None:
                        timestamp = self._polling_timestamp(message)
                        if timestamp is not None and timestamp <= cutoff:
                            continue

                    if not self._is_live:
                        await self._process_on_live()
                        self._is_live = True

                    if auto_failover_enabled:
                        consumed = await self._dispatch_auto_failover_update(
                            message, self._message_handlers_polling, "polling"
                        )
                        if not consumed:
                            await self._queue_or_dispatch_polling_update(message)
                    elif self._message_handlers_polling or self._conversation_manager._conversations:
                        await self._process_message_update(
                            message=message,
                            handler_infos=self._message_handlers_polling,
                            deleted_message_type="RemoveMessage",
                        )
                if auto_failover_enabled:
                    await self._flush_auto_failover_pending()

                await self._advance_polling_offset(new_offset_id)
                first_page = None

            except (httpx2.ReadError, httpx2.ConnectError) as e:
                if auto_failover_enabled:
                    self._on_polling_failure()
                    self.logger.warning(f"Auto Failover monitor: polling network error: {e}")
                else:
                    self.logger.warning(f"خطای شبکه در _process_messages_polling: {e} - انتظار 5 ثانیه...")
                    await asyncio.sleep(5)
            except Exception as e:
                if auto_failover_enabled:
                    self._on_polling_failure()
                self.logger.error(f"خطای ناشناخته در _process_messages_polling: {e}", exc_info=True)

            if auto_failover_enabled:
                await asyncio.sleep(self._auto_failover_check_interval())
            else:
                await asyncio.sleep(self.poll_interval)

    async def _process_webhook_push(self: "Client", data: dict, endpoint_type: str):
        """Route Webhook updates to normal and failover handlers / آپدیت وب‌هوک را به هندلرها می‌رساند"""
        updates = data if isinstance(data, list) else [data]
        failover_infos = self._auto_failover_infos()
        # Recovery is counted per Webhook request, not per item in a batch.
        recovering_infos = [
            info for info in failover_infos if info.get("active_source") == "polling"
        ]
        supported_updates = []

        for result in updates:
            if not isinstance(result, dict) or result.get("type") not in (
                "NewMessage", "UpdatedMessage", "RemovedMessage"
            ):
                continue
            supported_updates.append(result)

            if failover_infos:
                await self._dispatch_auto_failover_update(
                    result, self._message_handlers_webhook + failover_infos, "webhook"
                )
            elif self._message_handlers_webhook:
                await self._process_message_update(
                    message=result,
                    handler_infos=self._message_handlers_webhook,
                    deleted_message_type="RemovedMessage",
                )

        if not supported_updates:
            # An empty/unsupported request does not count as a consecutive recovery success.
            for info in recovering_infos:
                info["_auto_failover_recovery_streak"] = 0
            return

        for info in recovering_infos:
            # Each supported Webhook request advances one consecutive recovery step.
            info["_auto_failover_recovery_streak"] += 1
            required = info["auto_failover_config"]["recovery_successes"]
            if info["_auto_failover_recovery_streak"] >= required:
                info["active_source"] = "webhook"
                info["_auto_failover_recovery_streak"] = 0
                info.get("_auto_failover_pending", {}).clear()
                self.logger.info("Auto Failover: Webhook recovered; switched back to Webhook.")

    async def _process_button_push(self: "Client", data: dict):
        """پردازش وب‌هوک Push برای کلیک دکمه‌های اینلاین"""
        updates = data if isinstance(data, list) else [data]
        for result in updates:
            update = UpdateButton(result, self)
            for handler in self._button_handlers:
                filters: InlineFilter | None = handler["filters"]

                status_filter = await Utils.run_filter(
                    filters,
                    update
                )
                if not status_filter:
                    continue
                self._schedule_handler(handler["handler"], update)

    # ═══════════════════════════════════
    # region 🧪 Dry Run | شبیه‌سازی آپدیت
    # ═══════════════════════════════════

    async def _mock_dispatch_message(self: "Client", update_data: dict) -> Update:
        """اجرای آپدیت شبیه‌سازی‌شده در خط لولهٔ هندلرها (Dry Run) - برخلاف پولینگ، هندلرها همزمان(await) اجرا می‌شوند تا تست‌ها قطعی باشند"""
        update = Update(update_data, self)
        if self.wait_manager and self.wait_manager.auto_track:
            self.wait_manager.track()

        if await self._conversation_manager.handle(update, self):
            return update

        is_edited = update_data.get("type") == "UpdatedMessage"
        is_deleted = update_data.get("type") in ("RemoveMessage", "RemovedMessage")

        handlers = self._message_handlers_polling + self._message_handlers_webhook + self._message_handlers_failover

        async def _run_handler(upd: Update, _handler):
            try:
                await _handler(upd)
            except Exception as e:
                await self._process_on_error(e=e, update=upd)

        for handler_info in handlers:
            if is_edited and handler_info["edited_messages"] == False:
                continue
            elif (not is_edited) and handler_info["edited_messages"] == True:
                continue
            if is_deleted and handler_info["deleted_messages"] == False:
                continue
            elif (not is_deleted) and handler_info["deleted_messages"] == True:
                continue

            status_filter = await Utils.run_filter(handler_info["filters"], update)
            if not status_filter:
                continue

            middleware = getattr(self, "_middleware_manager", None)
            if middleware is not None and middleware.count > 0:
                await middleware.execute(update, lambda u, _h=handler_info["handler"]: _run_handler(u, _h))
            else:
                await _run_handler(update, handler_info["handler"])

        if not is_edited and not is_deleted:
            if self.enable_stats and self.stats is not None:
                await self.stats.track(update)
            if self.keeper_messages_ram and getattr(self, "messages", None) is not None:
                self.messages.append(update)
            if self.keeper_messages_db and getattr(self, "messages_db", None) is not None:
                await self.messages_db.append(update)
        return update

    async def _mock_dispatch_button(self: "Client", data: dict) -> UpdateButton:
        """اجرای کلیک دکمهٔ شبیه‌سازی‌شده در خط لولهٔ هندلرها (Dry Run)"""
        update = UpdateButton(data, self)

        async def _run_handler(upd: UpdateButton, _handler):
            try:
                await _handler(upd)
            except Exception as e:
                await self._process_on_error(e=e, update=upd)

        for handler_info in self._button_handlers:
            status_filter = await Utils.run_filter(handler_info["filters"], update)
            if not status_filter:
                continue

            middleware = getattr(self, "_middleware_manager", None)
            if middleware is not None and middleware.count > 0:
                await middleware.execute(update, lambda u, _h=handler_info["handler"]: _run_handler(u, _h))
            else:
                await _run_handler(update, handler_info["handler"])
        return update

    # endregion

    async def _process_on_start(self: "Client"):
        for handler in self._on_start_handlers:
            try:
                await handler()
            except Exception as e:
                self.logger.error(f"on_start error : {e}")

    async def _process_on_ready(self: "Client"):
        if self._on_ready_handlers:
            try:
                me = await self.get_me()
                self.logger.info("دکوراتور های on ready با موفقیت در حال اجرا هستند")
                self.logger.info(f"bot info :\n{me}")
                is_ok = True
            except:
                is_ok = False
            if is_ok:
                for handler in self._on_ready_handlers:
                    try:
                        await handler()
                    except Exception as e:
                        self.logger.error(f"on_ready error : {e}")
            else:
                raise httpx2.NetworkError("Can't Cannecting To Server BotAPI for GetMe !")

    async def _process_on_run(self: "Client"):
        for handler in self._on_run_handlers:
            try:
                await handler()
            except Exception as e:
                self.logger.error(f"on_run error : {e}")

    async def _process_on_live(self: "Client"):
        for handler in self._on_live_handlers:
            try:
                await handler()
            except Exception as e:
                self.logger.error(f"on_live error : {e}")

    async def _process_on_error(
        self: "Client",
        e: Exception,
        update: Update | UpdateButton | None = None
    ) -> None:
        if self._on_error_handlers:
            for handler_info in self._on_error_handlers:
                try:
                    error_handler = handler_info["handler"]
                    type_error = handler_info["error_detail"]
                    if type_error == "full":
                        error = format_exc()
                    elif type_error == "message":
                        error = str(e)
                    elif type_error == "type":
                        error = type(e).__name__
                    else:
                        error = "error invalid input"
                        self.logger.warning(error)
                    await error_handler(error, update)
                except Exception as exc:
                    self.logger.error(f"Error in on_error handler : {exc}")
                    self._report_handler_error(exc, force=True)
        else:
            self.logger.error(f"Handler error : {e}", exc_info=True)
            self._report_handler_error(e)

    async def _process_on_shutdown(self: "Client"):
        for handler in self._on_shutdown_handlers:
            try:
                await handler()
            except Exception as e:
                self.logger.error(f"on_shutdown error : {e}", exc_info=True)

    async def _process_on_closed(self: "Client"):
        for handler in self._on_closed_handlers:
            try:
                await handler()
            except Exception as e:
                self.logger.error(f"on_closed error : {e}", exc_info=True)

    async def _process_messages_webhook(self: "Client"):
        while self._running:
            for handler_info in self._webhook_handlers_url:
                url = handler_info["url"]
                response = await self.network.request(
                    url,
                    timeout=self.time_out,
                    type_send="GET"
                )
                result = response.json()
                if isinstance(result, dict) and result and result.get('status') is True and response.status_code == 200:
                    results = result.get('updates', [])
                    if results:
                        for result in results:
                            if result["type"] not in ("NewMessage", "UpdatedMessage", "RemovedMessage"):
                                continue
                            if self.wait_manager and self.wait_manager.auto_track:
                                self.wait_manager.track()
                            update = Update(result, self)
                            if await self._conversation_manager.handle(update, self):
                                continue
                            is_edited = result["type"] == "UpdatedMessage"
                            is_deleted = result["type"] == "RemovedMessage"
                            handler = handler_info["handler"]
                            edited_messages_option = handler_info["edited_messages"]
                            deleted_messages_option = handler_info["deleted_messages"]
                            if edited_messages_option == False and is_edited:
                                continue
                            elif edited_messages_option == True and not is_edited:
                                continue
                            if deleted_messages_option == False and is_deleted:
                                continue
                            elif deleted_messages_option == True and not is_deleted:
                                continue
                            filters: Filter | None = handler_info["filters"]

                            status_filter = await Utils.run_filter(
                                filters,
                                update
                            )
                            if not status_filter:
                                continue
                            self._schedule_handler(handler, update)
                            if not is_edited and not is_deleted:
                                if self.keeper_messages_ram:
                                    self.messages.append(update)
                                if self.keeper_messages_db:
                                    await self.messages_db.append(update)
            await asyncio.sleep(self.poll_interval)

    async def _fetch_button_updates(self: "Client"):
        while self._running:
            for handler_info in self._button_handlers_url:
                url = handler_info["url"]
                response = await self.network.request(
                    url,
                    timeout=self.time_out,
                    type_send="GET"
                )
                result = response.json()
                if isinstance(result, dict) and result and result.get('status') is True:
                    results = result.get('updates', [])
                    if results:
                        for result in results:
                            update = UpdateButton(result, self)
                            filters: InlineFilter | None = handler_info["filters"]
                        
                            status_filter = await Utils.run_filter(
                                filters,
                                update
                            )
                            if not status_filter:
                                continue
                            self._schedule_handler(handler_info["handler"], update)
            await asyncio.sleep(self.poll_interval)

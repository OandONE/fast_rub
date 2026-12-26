"""InternalMethods: internal responsibilities for the Bot API Client."""

from typing import TYPE_CHECKING

from ._common import *  # noqa: F403

if TYPE_CHECKING:
    from .client import Client


class InternalMethods:
    def _report_handler_error(
        self: "Client",
        e: BaseException,
        *,
        force: bool = False
    ) -> None:
        """Always surface handler errors on stderr without flooding the terminal"""
        mode = getattr(self, "error_reporting", "auto")
        if mode == "quiet" and not force:
            return
        if mode == "auto" and self._on_error_handlers and not force:
            return

        now = time.monotonic()
        key = f"{type(e).__module__}.{type(e).__qualname__}"
        state = self._error_report_state.setdefault(
            key, {"count": 0, "last_log": 0.0, "full_shown": False}
        )
        state["count"] += 1

        if not state["full_shown"]:
            state["full_shown"] = True
            state["last_log"] = now
            sys.stderr.write(f"\n[fast_rub] خطا در هندلر ({key}):\n{format_exc()}\n")
            sys.stderr.flush()
        elif now - state["last_log"] >= 60.0:
            suppressed = state["count"] - 1
            state["last_log"] = now
            sys.stderr.write(
                f"[fast_rub] {key}: {suppressed} بار دیگر رخ داد - "
                f"آخرین: {type(e).__name__}: {e}\n"
            )
            sys.stderr.flush()

        if not self._error_hint_shown:
            self._error_hint_shown = True
            sys.stderr.write(
                "[fast_rub] نکته: برای مدیریت سفارشی خطاها از @bot.on_error() استفاده کنید، "
                "یا با error_reporting='quiet' این پیام‌ها را خاموش کنید\n"
            )
            sys.stderr.flush()

    async def _auto_delete(
        self: "Client",
        chat_id: str,
        message_id: str,
        time_sleep: float
    ) -> props:
        Utils.check_message_id_raise(message_id)
        Utils.check_id_raise(chat_id)
        await asyncio.sleep(time_sleep)
        result = await self.delete_message(
            chat_id=chat_id,
            message_id=message_id
        )
        
        if isinstance(result, props):
            return result
        return props(result)

    def _parse_mode_text(
        self: "Client",
        text: str,
        parse_mode: Literal["Markdown","HTML","Null",None] = "Markdown"
    ) -> tuple[list[dict[str, Any]], str]:
        """setting parse mode text / تنظیم پارس مود متن"""
        if parse_mode is not None and self.main_parse_mode != "Null":
            parse_mode = self.main_parse_mode
        if self.config.strip_text:
            text = Utils.trim_text(text)
        if self.config.optimize_text:
            text = " ".join(text.split())
        if self.config.max_text_length and len(text) > self.config.max_text_length:
            if self.config.compress_long_text:
                text = text[:self.config.max_text_length - 3] + "..."
            else:
                text = text[:self.config.max_text_length]
        if parse_mode == "Markdown":
            data = TextParser.markdown(text)
            return data
        elif parse_mode == "HTML":
            data = TextParser.html(text)
            return data
        return [], text

    async def _wait(
        self: "Client",
        wait_send: float | None = None,
        *,
        channel: Literal[
            "sending", "banning", "forwarding", "uploading", "editing", "deleting"
        ] = "sending",
        chat_id: str | None = None,
    ) -> float | None:
        # An explicitly supplied value (including 0) takes precedence
        if wait_send is not None:
            return wait_send

        manager_wait = (
            await self.wait_manager.get_time(channel=channel, chat_id=chat_id)
            if self.wait_manager
            else None
        )
        return manager_wait or self.defult_wait

    async def _manage_auto_delete(
        self: "Client",
        data: dict,
        auto_delete: int | None = None
    ) -> None:
        if auto_delete:
            message_id = data["message_id"]
            chat_id = data["chat_id"]
            await self.auto_delete(
                chat_id=chat_id,
                message_id=message_id,
                time_sleep=auto_delete,
                separate_task=True
            )

    async def _auto_edit(
        self: "Client",
        chat_id: str,
        message_id: str,
        text: str,
        auto_edit: int,
        inline_keypad: list | KeyPad | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list | None = None,
        context: dict | None = None,
        auto_escape: bool = True,
    ) -> msg_update:
        await asyncio.sleep(auto_edit)
        editing = await self.edit_message_text(
            chat_id,
            message_id,
            text,
            inline_keypad,
            parse_mode,
            meta_data,
            context=context,
            auto_escape=auto_escape
        )
        return editing # type: ignore

    def _schedule_handler(
        self: "Client",
        handler,
        update: Update | UpdateButton
    ):
        async def _run_handler(
            upd: Update | UpdateButton
        ):
            try:
                await handler(upd)
            except Exception as e:
                await self._process_on_error(
                    e=e,
                    update=upd
                )
        async def _wrapped():
            if self._middleware_manager.count > 0 and isinstance(update, Update):
                await self._middleware_manager.execute(update, _run_handler)
            else:
                await _run_handler(update)
        task = asyncio.create_task(_wrapped())
        self._pending_tasks.add(task)
        task.add_done_callback(self._pending_tasks.discard)

    # endregion

    # ═══════════════════════════════════
    # region 👤 Chat & User | مدیریت کاربر و چت
    # ═══════════════════════════════════

"""MessageMethods: messages responsibilities for the Bot API Client."""

from typing import TYPE_CHECKING

from ._common import *  # noqa: F403

if TYPE_CHECKING:
    from .client import Client


class MessageMethods:
    @_managed_action(channel='sending', tracked={'chat_id': 'chat_id'}, hooks={'chat_id': 'chat_id', 'text': 'text'})
    async def send_text(
        self: "Client",
        chat_id: str,
        text: str,
        inline_keypad: list | KeyPad | None = None,
        keypad: list | KeyPad | None = None,
        resize_keyboard: bool | None = True,
        on_time_keyboard: bool | None = False,
        disable_notification: bool | None = None,
        reply_to_message_id: str | None = None,
        auto_delete: int | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list | None = None,
        wait_send: float | None = None,
        context: dict | None = None,
        auto_escape: bool = True,
    ) -> msg_update:
        """sending text to chat id"""
        self.logger.debug("send_text called")
        
        _meta_data = meta_data if meta_data is not None else []
        _text = text
        _parse_mode = parse_mode

        if context is not None:
            _text, extra_metadata = self.render(_text, parse_mode=_parse_mode, auto_escape=auto_escape, **context)
            _meta_data = _meta_data + extra_metadata
            # TemplateEngine already parsed the rendered template and returned metadata
            # Avoid parsing the cleaned text a second time; this also protects user values
            _parse_mode = None

        metadata, _text = self._parse_mode_text(_text, _parse_mode)
        data = {
            "chat_id": chat_id,
            "text": _text,
            "disable_notification": disable_notification,
            "reply_to_message_id": reply_to_message_id
        }
        data = Utils.data_format(data, inline_keypad, keypad, resize_keyboard, on_time_keyboard, metadata, _meta_data)
        result = await self.network.send_request("sendMessage", data)
        result["chat_id"] = chat_id
        await self._manage_auto_delete(result, auto_delete)
        return msg_update(result, self)

    async def send_message(
        self: "Client",
        chat_id: str,
        text: str | None = None,
        inline_keypad: list | KeyPad | None = None,
        keypad: list | KeyPad | None = None,
        resize_keyboard: bool | None = True,
        on_time_keyboard: bool | None = False,
        disable_notification: bool | None = None,
        reply_to_message_id: str | None = None,
        auto_delete: int | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list | None = None,
        wait_send: float | None = None,
        context: dict | None = None,
        auto_escape: bool = True,
        # file
        file: str  | Path  | bytes  | None = None,
        name_file: str | None = None,
        type_file: Literal["File", "Image", "Voice", "Music", "Gif" , "Video"] = "File",
        file_id: str | None = None,
        show_progress: bool = False,
        chunk_size: int = 1024 * 1024,
        # poll
        question: str | None = None,
        options: list | None = None,
        type_poll: Literal["Regular", "Quiz"] = "Regular",
        is_anonymous: bool = True,
        correct_option_index: int | None = None,
        allows_multiple_answers: bool = False,
        hint: str | None = None,
        # location
        latitude: str | None = None,
        longitude: str | None = None,
        # contact
        first_name: str | None = None,
        last_name: str | None = None,
        phone_number: str | None = None,
    ) -> msg_update:
        """send message / ارسال پیام"""
        if file_id:
            return await self.send_file_by_file_id(
                chat_id=chat_id,
                file_id=file_id,
                text=text,
                reply_to_message_id=reply_to_message_id,
                disable_notification=disable_notification,
                auto_delete=auto_delete,
                parse_mode=parse_mode,
                meta_data=meta_data,
                inline_keypad=inline_keypad,
                keypad=keypad,
                resize_keyboard=resize_keyboard,
                on_time_keyboard=on_time_keyboard,
                wait_send=wait_send,
                context=context,
                auto_escape=auto_escape,
            )
        elif file:
            return await self.base_send_file(
                chat_id=chat_id,
                file=file,
                name_file=name_file,
                text=text,
                reply_to_message_id=reply_to_message_id,
                type_file=type_file,
                disable_notification=disable_notification,
                auto_delete=auto_delete,
                parse_mode=parse_mode,
                meta_data=meta_data,
                inline_keypad=inline_keypad,
                keypad=keypad,
                resize_keyboard=resize_keyboard,
                on_time_keyboard=on_time_keyboard,
                show_progress=show_progress,
                chunk_size=chunk_size,
                wait_send=wait_send,
                context=context,
                auto_escape=auto_escape,
            )
        elif (not question is None) and (not options is None):
            return await self.send_poll(
                chat_id=chat_id,
                question=question,
                options=options,
                type_poll=type_poll,
                is_anonymous=is_anonymous,
                correct_option_index=correct_option_index,
                allows_multiple_answers=allows_multiple_answers,
                hint=hint,
                auto_delete=auto_delete,
                reply_to_message_id=reply_to_message_id,
                disable_notification=disable_notification,
                wait_send=wait_send,
            )
        elif (not latitude is None) and (not longitude is None):
            return await self.send_location(
                chat_id=chat_id,
                latitude=latitude,
                longitude=longitude,
                disable_notification=disable_notification,
                reply_to_message_id=reply_to_message_id,
                auto_delete=auto_delete,
                wait_send=wait_send,
            )
        elif first_name and last_name and phone_number:
            return await self.send_contact(
                chat_id=chat_id,
                first_name=first_name,
                last_name=last_name,
                phone_number=phone_number,
                reply_to_message_id=reply_to_message_id,
                disable_notification=disable_notification,
                auto_delete=auto_delete,
                inline_keypad=inline_keypad,
                wait_send=wait_send,
            )
        elif not text is None:
            return await self.send_text(
                chat_id=chat_id,
                text=text,
                inline_keypad=inline_keypad,
                disable_notification=disable_notification,
                reply_to_message_id=reply_to_message_id,
                auto_delete=auto_delete,
                parse_mode=parse_mode,
                keypad=keypad,
                on_time_keyboard=on_time_keyboard,
                resize_keyboard=resize_keyboard,
                meta_data=meta_data,
                wait_send=wait_send,
                context=context,
                auto_escape=auto_escape,
            )
        raise ValueError("Please Write The Args !")

    @_managed_action(channel='sending', tracked={'chat_id': 'chat_id'}, hooks={})
    async def send_poll(
        self: "Client",
        chat_id: str,
        question: str,
        options: list,
        type_poll: Literal["Regular", "Quiz"] = "Regular",
        is_anonymous: bool = True,
        correct_option_index: int | None = None,
        allows_multiple_answers: bool = False,
        hint: str | None = None,
        disable_notification: bool | None = None,
        reply_to_message_id: str | None = None,
        auto_delete: int | None = None,
        wait_send: float | None = None,
    ) -> msg_update:
        """sending poll to chat id / ارسال نظرسنجی به یک چت آیدی"""
        self.logger.debug("send_poll called")

        if len(options) > 10:
            raise PollInvalid("len for options is logner from 10 option")
        data = {
            "chat_id": chat_id,
            "question": question,
            "options": options,
            "type": type_poll,
            "is_anonymous": is_anonymous,
            "correct_option_index": correct_option_index,
            "hint": hint,
            "allows_multiple_answers": allows_multiple_answers,
            "reply_to_message_id": reply_to_message_id,
            "disable_notification": disable_notification
        }
        result = await self.network.send_request(
            "sendPoll",
            data,
        )
        result["chat_id"] = chat_id
        await self._manage_auto_delete(result, auto_delete)
        return msg_update(result, self)

    @_managed_action(channel='sending', tracked={'chat_id': 'chat_id'}, hooks={})
    async def send_location(
        self: "Client",
        chat_id: str,
        latitude: str,
        longitude: str,
        chat_keypad : str | None = None,
        disable_notification: bool | None = None,
        reply_to_message_id: str | None = None,
        chat_keypad_type: str | None = None,
        auto_delete: int | None = None,
        wait_send: float | None = None,
    ) -> msg_update:
        """sending location to chat id / ارسال لوکیشن(موقعیت مکانی) به یک چت آیدی"""
        self.logger.debug("send_location called")

        data = {
            "chat_id": chat_id,
            "latitude": latitude,
            "longitude": longitude,
            "chat_keypad": chat_keypad,
            "disable_notification": disable_notification,
            "reply_to_message_id": reply_to_message_id,
            "chat_keypad_type": chat_keypad_type,
        }
        result = await self.network.send_request(
            "sendLocation",
            data,
        )
        result["chat_id"] = chat_id
        await self._manage_auto_delete(result, auto_delete)
        return msg_update(result, self)

    @_managed_action(channel='sending', tracked={'chat_id': 'chat_id'}, hooks={})
    async def send_contact(
        self: "Client",
        chat_id: str,
        first_name: str,
        last_name: str,
        phone_number: str,
        chat_keypad : str | None = None,
        chat_keypad_type: str | None = None,
        inline_keypad: list | KeyPad | None = None,
        reply_to_message_id: str | None = None,
        disable_notification: bool | None = None,
        auto_delete: int | None = None,
        wait_send: float | None = None,
    ) -> msg_update:
        """sending contact to chat id / ارسال مخاطب به یک چت آیدی"""
        self.logger.debug("send_contact called")

        data = {
            "chat_id": chat_id,
            "first_name": first_name,
            "last_name": last_name,
            "phone_number": phone_number,
            "chat_keypad": chat_keypad,
            "disable_notification": disable_notification,
            "chat_keypad_type": chat_keypad_type,
            "inline_keypad": inline_keypad,
            "reply_to_message_id": reply_to_message_id,
        }
        result = await self.network.send_request(
            "sendContact",
            data,
        )
        result["chat_id"] = chat_id
        await self._manage_auto_delete(result, auto_delete)
        return msg_update(result, self)

    @_managed_action(channel='forwarding', tracked={'chat_id': 'from_chat_id', 'to_chat_id': 'to_chat_id'}, hooks={})
    async def forward_message(
        self: "Client",
        from_chat_id: str,
        message_id: str,
        to_chat_id: str,
        disable_notification : bool | None = None,
        auto_delete: int | None = None,
        wait_send: float | None = None,
    ) -> msg_update:
        """forwarding message to chat id / فوروارد پیام به یک چت آیدی"""
        self.logger.debug("forward_message called")

        data = {
            "from_chat_id": from_chat_id,
            "message_id": message_id,
            "to_chat_id": to_chat_id,
            "disable_notification": disable_notification,
        }
        result = await self.network.send_request(
            "forwardMessage",
            data,
        )
        result["chat_id"] = to_chat_id
        await self._manage_auto_delete(result, auto_delete)
        return msg_update(result, self)

    async def forward_messages(
        self: "Client",
        from_chat_id: str,
        message_ids: list,
        to_chat_id: str,
        disable_notification: bool | None = None,
        auto_delete: int | None = None,
        wait_send: float | None = None,
    ) -> list[msg_update]:
        """forwarding messages to chat id / فوروارد چند پیام به یک چت آیدی"""
        tasks: list = [
            self.forward_message(
                from_chat_id,
                ms_id,
                to_chat_id,
                disable_notification,
                auto_delete,
                wait_send=wait_send,
            )
            for ms_id in message_ids
        ]
        return await asyncio.gather(*tasks)  # type: ignore[call-overload]

    # ═══════════════════════════════════
    # region ✏️ Messaging | ویرایش و مدیریت پیام
    # ═══════════════════════════════════

    @_managed_action(channel='editing', tracked={'chat_id': 'chat_id'}, hooks={})
    async def edit_message_text(
        self: "Client",
        chat_id: str,
        message_id: str,
        text: str,
        inline_keypad: list | KeyPad | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list | None = None,
        wait_send: float | None = None,
        context: dict | None = None,
        auto_escape: bool = True,
    ) -> msg_update:
        """editing message text / ویرایش متن پیام"""
        self.logger.debug("edit_message_text called")

        _meta_data = meta_data if meta_data is not None else []
        _text = text
        _parse_mode = parse_mode

        if context is not None:
            _text, extra_metadata = self.render(_text, parse_mode=_parse_mode, auto_escape=auto_escape, **context)
            _meta_data = _meta_data + extra_metadata
            # TemplateEngine already parsed the rendered template and returned metadata
            # Avoid parsing the cleaned text a second time; this also protects user values
            _parse_mode = None
        
        metadata, _text  = self._parse_mode_text(_text, _parse_mode)
        data = {"chat_id": chat_id, "message_id": message_id, "text": _text}
        data = Utils.data_format(data, inline_keypad, metadata=metadata, meta_data=_meta_data)
        result = await self.network.send_request(
            "editMessageText",
            data,
        )
        result["chat_id"] = chat_id
        return msg_update(result, self)

    edit_text = edit_message_text
    edit_message = edit_message_text

    async def auto_edit(
        self: "Client",
        chat_id: str,
        message_id: str,
        text: str,
        auto_edit: int,
        inline_keypad: list | KeyPad | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list = [],
        separate_task: bool = False,
        context: dict | None = None,
        auto_escape: bool = True,
    ) -> msg_update | None:
        """auto edit message text {time_sleep} time s / ویرایش خودکار متن پیام بعد از فلان مقدار ثانیه"""
        async def _edit():
            Utils.check_message_id_raise(message_id)
            return await self._auto_edit(
                chat_id=chat_id,
                message_id=message_id,
                text=text,
                auto_edit=auto_edit,
                inline_keypad=inline_keypad,
                parse_mode=parse_mode,
                meta_data=meta_data,
                context=context,
                auto_escape=auto_escape
            )
        if separate_task:
            asyncio.create_task(
                _edit()
            )
            return None
        else:
            await _edit()

    # endregion

    # ═══════════════════════════════════
    # region ❌ Deleteing Message | حذف پیام
    # ═══════════════════════════════════

    @_managed_action(channel='deleting', tracked={'chat_id': 'chat_id'}, hooks={})
    async def delete_message(
        self: "Client",
        chat_id: str,
        message_id: str,
        wait_send: float | None = None,
    ) -> props:
        """delete message / پاکسازی(حذف) یک پیام"""
        self.logger.debug("delete_message called")

        data = {
            "chat_id": chat_id,
            "message_id": message_id
        }
        result = await self.network.send_request(
            "deleteMessage",
            data,
        )
        return props(result)

    async def auto_delete(
        self: "Client",
        chat_id: str,
        message_id: str,
        time_sleep: float,
        separate_task: bool = False
    ) -> props | None:
        """auto delete message next {time_sleep} time s / حذف خودکار پیام بعد از فلان مقدار ثانیه"""
        if separate_task:
            asyncio.create_task(
                self._auto_delete(
                    chat_id=chat_id,
                    message_id=message_id,
                    time_sleep=time_sleep
                )
            )
            return None
        else:
            return await self._auto_delete(
                chat_id=chat_id,
                message_id=message_id,
                time_sleep=time_sleep
            )

    # endregion

    async def resend_message(
        self: "Client",
        message_id: str,
        from_chat_id: str,
        to_chat_id: str,
        auto_delete: int | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list | None = None,
        name_save_file: str | None = None,
        show_progress: bool = False,
        chunk_size: int = 1024 * 1024,
        wait_send: float | None = None,
        context: dict | None = None,
        auto_escape: bool = True,
        max_retries: int | None = None,
    ) -> msg_update:
        """re send message / ارسال مجدد پیام"""
        self.logger.debug("resend_message called")
        if self.config.validate_chat_id:
            Utils.check_id_raise(from_chat_id)
            Utils.check_id_raise(to_chat_id)

        msg = await self.get_message_by_id(from_chat_id, message_id)
        if msg:
            text = msg.new_message.text
            file_file_id = msg.new_message.file.file_id
            file_file_name = str(msg.new_message.file.file_name)

            _text = text
            _meta_data = meta_data if meta_data is not None else []
            _parse_mode = parse_mode
            if context is not None and _text:
                _text, extra_metadata = self.render(_text, parse_mode=_parse_mode, auto_escape=auto_escape, **context)
                _meta_data = _meta_data + extra_metadata
                # TemplateEngine already parsed the rendered template and returned metadata
                _parse_mode = None
            
            if (not file_file_id) and _text:
                return await self.send_text(
                    chat_id=to_chat_id,
                    text=_text,
                    auto_delete=auto_delete,
                    parse_mode=_parse_mode,
                    meta_data=_meta_data,
                    wait_send=wait_send,
                )
            if file_file_id:
                download_name = name_save_file if name_save_file else file_file_name
                type_file = Utils.type_file(name_file=download_name)
                await self.download_file(
                    file_file_id,
                    download_name,
                    show_progress,
                    max_retries
                )
                return await self.base_send_file(
                    chat_id=to_chat_id,
                    file=download_name,
                    name_file=download_name,
                    text=_text,
                    auto_delete=auto_delete,
                    parse_mode=_parse_mode,
                    meta_data=_meta_data,
                    show_progress=show_progress,
                    chunk_size=chunk_size,
                    type_file=type_file,
                    wait_send=wait_send,
                )
            self.logger.warning("Can't Find Message !")
            raise KeyError("Can't Find Message !")
        else:
            self.logger.warning("Can't Find Message !")
            raise KeyError("Can't Find Message !")

    copy_message = resend_message

    # endregion

    # ═══════════════════════════════════
    # region 🎛️ Handlers | دکوراتورهای ثبت هندلر
    # ═══════════════════════════════════

    async def get_updates(
        self: "Client",
        limit: int | None = None,
        offset_id : str | None = None
    ) -> props:
        """getting messages chats / گرفتن پیام های چت ها"""
        self.logger.debug("get_updates called")
        data = {
            "offset_id": offset_id,
            "limit": limit
        }
        result = await self.network.send_request(
            "getUpdates",
            data,
        )
        return props(result)

    async def get_message(
        self: "Client",
        chat_id: str | None = None,
        message_id: str | None = None,
        limit_search: int = 100,
        search_by: Literal["messages", "get_updates", "all"] = "all",
        max_attempts: int = 10
    ) -> Update | None:
        """get message by id / گرفتن پیام با آیدی"""
        if not message_id:
            raise ValueError("The Message Id not goted .")
        Utils.check_message_id_raise(message_id)
        if chat_id:
            Utils.check_id_raise(chat_id)

        self.logger.debug("get_message called")
        
        if search_by in ("all", "messages"):
            self.logger.info("در حال جستجو پیام در بین پیام های ذخیره شده ...")
            for msg in self.messages:
                if isinstance(msg, Update):
                    if msg.new_message.message_id == message_id:
                        if msg.chat_id == chat_id or chat_id is None:
                            self.logger.info("پیام در بین پیام های ذخیره شده پیدا شد !")
                            return msg
            
            if self.keeper_messages_db and chat_id:
                finder = await self.messages_db.find_message(
                    chat_id=chat_id,
                    message_id=message_id
                )
                if finder:
                    self.logger.info("پیام در بین پیام های دیتابیس پیدا شد !")
                    return Update(
                        update_data=finder,
                        client=self
                    )
            self.logger.warning("پیام در بین پیام های ذخیره شده و دیتابیس پیدا نشد !")
        
        if search_by in ("all", "get_updates"):
            self.logger.info("در حال جستجو پیام با get_updates ...")
            attempts = 0
            
            # original_offset = self.next_offset_id_get_message
            
            while attempts < max_attempts:
                attempts += 1
                self.logger.info(f"تلاش {attempts}/{max_attempts}...")
                
                updates = await self.get_updates(limit_search, self.next_offset_id_get_message)
                
                if not updates or "updates" not in updates:
                    break
                
                update_count = len(updates["updates"])
                self.logger.info(f"تعداد پیام‌های دریافتی: {update_count}")
                
                for msg in updates["updates"]:
                    if msg["type"] == "NewMessage":
                        message = Update(msg, self)
                        if message.new_message.message_id == message_id:
                            if message.chat_id == chat_id or chat_id is None:
                                self.logger.info("پیام در get_updates پیدا شد !")
                                return message
                
                if update_count < limit_search:
                    self.logger.info("به انتهای پیام‌ها رسیدیم.")
                    break
                
                try:
                    self.next_offset_id_get_message = updates["next_offset_id"]
                except KeyError:
                    break
            
            self.logger.warning(f"پیام در بین get_updates پیدا نشد (بعد از {attempts} تلاش)")
        
        self.logger.error("پیام پیدا نشد !")
        return None

    get_message_by_id = get_message

    async def get_messages(
        self: "Client",
        chat_id: str,
        message_id: str,
        limit_search: int = 100,
        get_before: int = 10,
        search_by: Literal["messages", "get_updates", "all"] = "all",
        max_attempts: int = 10
    ) -> list[Update] | None:
        """get messages / گرفتن پیام ها"""
        self.logger.debug("get_messages called")
        Utils.check_id_raise(chat_id)
        Utils.check_message_id_raise(message_id)
        messages = deque(maxlen=get_before)
        
        if search_by in ("all", "messages"):
            self.logger.info("در حال جستجو پیام در بین پیام های ذخیره شده ...")
            for msg in self.messages:
                if isinstance(msg, Update):
                    if chat_id is not None and msg.chat_id != chat_id:
                        continue
                    if msg.new_message.message_id == message_id:
                        self.logger.info("پیام ها در بین پیام های ذخیره شده پیدا شد !")
                        return list(messages)
                    messages.append(msg)
            messages.clear()
            self.logger.warning("پیام ها در بین پیام های ذخیره شده پیدا نشد !")
        
        if search_by in ("all", "get_updates"):
            self.logger.info("در حال جستجو پیام با get_updates ...")
            attempts = 0
            
            while attempts < max_attempts:
                attempts += 1
                self.logger.info(f"تلاش {attempts}/{max_attempts}...")
                
                updates = await self.get_updates(limit_search, self.next_offset_id_get_message)
                
                if not updates or "updates" not in updates:
                    break
                
                update_count = len(updates["updates"])
                
                for msg in updates["updates"]:
                    if msg.get("type") == "NewMessage":
                        message = Update(msg, self)
                        if chat_id is not None and message.chat_id != chat_id:
                            continue
                        if message.new_message.message_id == message_id:
                            self.logger.info("پیام ها در get_updates پیدا شدند !")
                            return list(messages)
                        messages.append(message)
                
                if update_count < limit_search:
                    self.logger.info("به انتهای پیام‌ها رسیدیم.")
                    break
                
                try:
                    self.next_offset_id_get_message = updates["next_offset_id"]
                except KeyError:
                    break
            
            self.logger.warning(f"پیام ها در بین get_updates پیدا نشدند (بعد از {attempts} تلاش)")
        
        self.logger.error("پیام ها پیدا نشدند !")
        return None

    get_messages_by_id = get_messages
    get_message_interval = get_messages

    # endregion

    # ═══════════════════════════════════
    # region ⚙️ WebHook Setting | تنظیمات وبهوک
    # ═══════════════════════════════════

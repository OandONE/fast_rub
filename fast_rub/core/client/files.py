"""FileMethods: files responsibilities for the Bot API Client."""

from typing import TYPE_CHECKING

from ._common import *  # noqa: F403

if TYPE_CHECKING:
    from .client import Client


class FileMethods:
    async def download_me_profile(
        self: "Client",
        name_file: str = "bot_avatar.jpg",
        show_progress: bool = False,
        wait_send: float | None = None,
        max_retries: int | None = None
    ) -> bool:
        self.logger.debug("download_me_profile called")
        bot = await self.get_me()
        avator_file_id = bot.avatar_file_id
        if avator_file_id:
            await self.download_file(
                id_file=avator_file_id,
                path=name_file,
                show_progress=show_progress,
                wait_send=wait_send,
                max_retries=max_retries,
            )
            self.logger.info("پروفایل ربات دانلود شد")
            return True
        return False

    async def get_file(
        self: "Client",
        id_file: str
    ) -> props:
        """getting info file / گرفتن اطلاعات فایل"""
        self.logger.debug("get_file called")
        result = await self.network.send_request("getFile", {"file_id": id_file})
        return props(result)

    async def get_download_file_url(
        self: "Client",
        id_file: str,
        wait_send: float | None = None,
    ) -> str:
        """get download url file / گرفتن آدرس دانلود فایل"""
        self.logger.debug("get_download_file_url called")
        if self.wait_manager and self.wait_manager.track_after_send:
            self.wait_manager.add_traffic(channel="uploading")
        wait_time = (
            wait_send
            if wait_send is not None
            else await self.wait_manager.get_time("uploading")
            if self.wait_manager
            else None
        )
        if wait_time:
            await asyncio.sleep(wait_time)
        file = await self.get_file(id_file)
        url = file["download_url"]
        return url

    async def download_by_url(
        self: "Client",
        url: str,
        path: str = "file",
        show_progress: bool = False,
        max_retries: int | None = None,
    ) -> None:
        if not self.show_progress is None:
            show_progress = self.show_progress
        download = await self.network.download(
            url,
            path,
            show_progress,
            max_retries
        )
        if download:
            self.logger.info("فایل دانلود شد")
        else:
            self.logger.error("خطا در دانلود فایل !")

    async def download_file(
        self: "Client",
        id_file: str ,
        path: str = "file",
        show_progress: bool = False,
        wait_send: float | None = None,
        max_retries: int | None = None,
    ) -> None:
        """download file / دانلود فایل"""
        self.logger.debug("download_file called")
        url = await self.get_download_file_url(id_file, wait_send=wait_send)
        await self.download_by_url(url, path, show_progress, max_retries) # type: ignore

    # endregion

    # ═══════════════════════════════════
    # region 📩 Sending Messages | ارسال پیام
    # ═══════════════════════════════════

    async def upload_file(
        self: "Client",
        url: str,
        file_name: str,
        file: str | Path | bytes,
        show_progress: bool = False,
        chunk_size: int = 1024 * 1024
    ) -> dict:
        """upload file to rubika server / آپلود فایل در سرور روبیکا"""
        self.logger.debug("upload_file called")
        if not self.show_progress is None:
            show_progress = self.show_progress
        response = await self.network.upload(url, file, file_name, show_progress, chunk_size)
        return response

    async def _send_file_by_file_id_impl(
        self: "Client",
        chat_id: str,
        file_id: str,
        text: str | None = None,
        reply_to_message_id: str | None = None,
        disable_notification: bool | None = None,
        auto_delete: int | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list | None = None,
        inline_keypad: list | KeyPad | None = None,
        keypad: list | KeyPad | None = None,
        resize_keyboard: bool | None = True,
        on_time_keyboard: bool | None = False,
        context: dict | None = None,
        auto_escape: bool = True,
    ) -> msg_update:
        """Send an uploaded file without applying the managed-action lifecycle."""
        self.logger.debug("send_file_by_id called")

        _text = text
        _meta_data = meta_data if meta_data is not None else []
        _parse_mode = parse_mode

        if context is not None and _text:
            _text, extra_metadata = self.render(_text, parse_mode=_parse_mode, auto_escape=auto_escape, **context)
            _meta_data = _meta_data + extra_metadata
            # TemplateEngine already parsed the rendered template and returned metadata
            # Avoid parsing the cleaned text a second time; this also protects user values
            _parse_mode = None

        metadata = []
        Utils.check_id_raise(chat_id)
        if _text:
            metadata, _text  = self._parse_mode_text(_text, _parse_mode)
        data = {
            "chat_id": chat_id,
            "text": _text,
            "file_id": file_id,
            "reply_to_message_id": reply_to_message_id,
            "disable_notification": disable_notification,
        }
        data = Utils.data_format(data, inline_keypad,keypad,resize_keyboard,on_time_keyboard, metadata=metadata, meta_data=_meta_data)
        sending = await self.network.send_request("sendFile", data)
        sending["chat_id"] = chat_id
        await self._manage_auto_delete(sending, auto_delete)
        return msg_update(sending, self)

    @_managed_action(channel='sending', tracked={'chat_id': 'chat_id'}, hooks={})
    async def send_file_by_file_id(
        self: "Client",
        chat_id: str,
        file_id: str,
        text: str | None = None,
        reply_to_message_id: str | None = None,
        disable_notification: bool | None = None,
        auto_delete: int | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list | None = None,
        inline_keypad: list | KeyPad | None = None,
        keypad: list | KeyPad | None = None,
        resize_keyboard: bool | None = True,
        on_time_keyboard: bool | None = False,
        wait_send: float | None = None,
        context: dict | None = None,
        auto_escape: bool = True,
    ) -> msg_update:
        """sending file by file id / ارسال فایل با آیدی فایل"""
        return await self._send_file_by_file_id_impl(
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
            context=context,
            auto_escape=auto_escape,
        )

    async def request_send_file(
        self: "Client",
        type: Literal["File", "Image", "Voice", "Music", "Gif" , "Video"] = "File"
    ) -> dict:
        return await self.network.send_request(
            "requestSendFile",
            {
                "type": type
            }
        )

    @_managed_action(channel='sending', tracked={'chat_id': 'chat_id'}, hooks={})
    async def base_send_file(
        self: "Client",
        chat_id: str,
        file: str  | Path  | bytes,
        name_file: str | None = None,
        text : str | None = None,
        reply_to_message_id : str | None = None,
        type_file: Literal["File", "Image", "Voice", "Music", "Gif" , "Video"] = "File",
        disable_notification : bool | None = None,
        auto_delete: int | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list | None = None,
        inline_keypad: list | KeyPad | None = None,
        keypad: list | KeyPad | None = None,
        resize_keyboard: bool | None = True,
        on_time_keyboard: bool | None = False,
        show_progress: bool = False,
        chunk_size: int = 1024 * 1024,
        wait_send: float | None = None,
        context: dict | None = None,
        auto_escape: bool = True,
    ) -> msg_update:
        """sending file with types ['File', 'Image', 'Voice', 'Music', 'Gif' , 'Video'] / ارسال فایل با نوع های فایل و عکس و پیغام صوتی و موزیک و گیف و ویدیو"""
        self.logger.debug("base_send_file called")

        request_file = await self.request_send_file(type_file)
        upload_url_file = request_file["upload_url"]
        _name_file = name_file
        if not _name_file:
            _name_file = Utils.format_file(type_file)
        if not _name_file:
            raise ValueError("type file is invalud !")
        upload_file = await self.upload_file(
            url=upload_url_file,
            file_name=_name_file,
            file=file,
            show_progress=show_progress,
            chunk_size=chunk_size
        )
        file_id = upload_file["file_id"]
        send = await self._send_file_by_file_id_impl(
            chat_id=chat_id,
            file_id=file_id,
            text=text,
            reply_to_message_id=reply_to_message_id,
            disable_notification=disable_notification,
            parse_mode=parse_mode,
            auto_delete=auto_delete,
            meta_data=meta_data,
            inline_keypad=inline_keypad,
            keypad=keypad,
            resize_keyboard=resize_keyboard,
            on_time_keyboard=on_time_keyboard,
            context=context,
            auto_escape=auto_escape
        )
        sended = send.to_dict() # type: ignore
        sended["file_id"] = file_id
        sended["type_file"] = type_file
        if isinstance(file, (bytes, bytearray, memoryview)):
            size_file = len(file)
        if isinstance(file, (str, Path)):
            file_str = str(file)
            if file_str.startswith("http://") or file_str.startswith("https://"):
                try:
                    response = await self.network.request(file_str, type_send="HEAD")
                    size_file = int(response.headers.get("content-length", 0))
                except:
                    size_file = 0
            else:
                size_file = os.path.getsize(file_str)
        elif isinstance(file, (bytes, bytearray, memoryview)):
            size_file = len(file)
        else:
            raise FileExistsError("file not found !")
        sended["size_file"] = size_file
        return msg_update(sended, self)

    async def send_file(
        self: "Client",
        chat_id: str,
        file: str  | Path  | bytes,
        name_file: str | None = None,
        text: str | None = None,
        reply_to_message_id: str | None = None,
        disable_notification: bool | None = None,
        auto_delete: int | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list | None = None,
        inline_keypad: list | KeyPad | None = None,
        keypad: list | KeyPad | None = None,
        resize_keyboard: bool | None = True,
        on_time_keyboard: bool | None = False,
        show_progress: bool = False,
        chunk_size: int = 1024 * 1024,
        wait_send: float | None = None,
        context: dict | None = None,
        auto_escape: bool = True,
    ) -> msg_update:
        "ارسال فایل / send file"
        self.logger.debug("send_file called")
        result = await self.base_send_file(
            chat_id=chat_id,
            file=file,
            name_file=name_file,
            text=text,
            reply_to_message_id=reply_to_message_id,
            type_file="File",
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
            auto_escape=auto_escape
        )
        return result

    send_document = send_file

    async def send_image(
        self: "Client",
        chat_id: str,
        image: str  | Path  | bytes,
        name_file: str | None = None,
        text : str | None = None,
        reply_to_message_id : str | None = None,
        disable_notification: bool | None = None,
        auto_delete: int | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list | None = None,
        inline_keypad: list | KeyPad | None = None,
        keypad: list | KeyPad | None = None,
        resize_keyboard: bool | None = True,
        on_time_keyboard: bool | None = False,
        show_progress: bool = False,
        chunk_size: int = 1024 * 1024,
        wait_send: float | None = None,
        context: dict | None = None,
        auto_escape: bool = True,
    ) -> msg_update:
        """sending image / ارسال تصویر"""
        self.logger.debug("send_image called")
        result = await self.base_send_file(
            chat_id=chat_id,
            file=image,
            name_file=name_file,
            text=text,
            reply_to_message_id=reply_to_message_id,
            type_file="Image",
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
            auto_escape=auto_escape
        )
        return result

    send_photo = send_image
    send_picture = send_image

    async def send_video(
        self: "Client",
        chat_id: str,
        video: str  | Path  | bytes,
        name_file: str | None = None,
        text : str | None = None,
        reply_to_message_id : str | None = None,
        disable_notification : bool | None = None,
        auto_delete: int | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list | None = None,
        inline_keypad: list | KeyPad | None = None,
        keypad: list | KeyPad | None = None,
        resize_keyboard: bool | None = True,
        on_time_keyboard: bool | None = False,
        show_progress: bool = False,
        chunk_size: int = 1024 * 1024,
        wait_send: float | None = None,
        context: dict | None = None,
        auto_escape: bool = True,
    ) -> msg_update:
        """sending video / ارسال ویدیو"""
        self.logger.debug("send_video called")
        result = await self.base_send_file(
            chat_id=chat_id,
            file=video,
            name_file=name_file,
            text=text,
            reply_to_message_id=reply_to_message_id,
            type_file="Video",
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
            auto_escape=auto_escape
        )
        return result

    async def send_voice(
        self: "Client",
        chat_id: str,
        voice: str  | Path  | bytes,
        name_file: str | None = None,
        text : str | None = None,
        reply_to_message_id: str | None = None,
        disable_notification: bool | None = None,
        auto_delete: int | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list | None = None,
        inline_keypad: list | KeyPad | None = None,
        keypad: list | KeyPad | None = None,
        resize_keyboard: bool | None = True,
        on_time_keyboard: bool | None = False,
        show_progress: bool = False,
        chunk_size: int = 1024 * 1024,
        wait_send: float | None = None,
        context: dict | None = None,
        auto_escape: bool = True,
    ) -> msg_update:
        """sending voice / ارسال ویس"""
        self.logger.debug("send_voice called")
        result = await self.base_send_file(
            chat_id=chat_id,
            file=voice,
            name_file=name_file,
            text=text,
            reply_to_message_id=reply_to_message_id,
            type_file="Voice",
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
            auto_escape=auto_escape
        )
        return result

    async def send_music(
        self: "Client",
        chat_id: str,
        music: str  | Path  | bytes,
        name_file: str | None = None,
        text: str | None = None,
        reply_to_message_id: str | None = None,
        disable_notification: bool | None = None,
        auto_delete: int | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list | None = None,
        inline_keypad: list | KeyPad | None = None,
        keypad: list | KeyPad | None = None,
        resize_keyboard: bool | None = True,
        on_time_keyboard: bool | None = False,
        show_progress: bool = False,
        chunk_size: int = 1024 * 1024,
        wait_send: float | None = None,
        context: dict | None = None,
        auto_escape: bool = True,
    ) -> msg_update:
        """sending music / ارسال موزیک"""
        self.logger.debug("send_music called")
        result = await self.base_send_file(
            chat_id=chat_id,
            file=music,
            name_file=name_file,
            text=text,
            reply_to_message_id=reply_to_message_id,
            type_file="Music",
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
            auto_escape=auto_escape
        )
        return result

    async def send_gif(
        self: "Client",
        chat_id: str,
        gif: str  | Path  | bytes,
        name_file: str | None = None,
        text : str | None = None,
        reply_to_message_id : str | None = None,
        disable_notification : bool | None = None,
        auto_delete: int | None = None,
        parse_mode: Literal["Markdown", "HTML", None] = "Markdown",
        meta_data: list | None = None,
        inline_keypad: list | KeyPad | None = None,
        keypad: list | KeyPad | None = None,
        resize_keyboard: bool | None = True,
        on_time_keyboard: bool | None = False,
        show_progress: bool = False,
        chunk_size: int = 1024 * 1024,
        wait_send: float | None = None,
        context: dict | None = None,
        auto_escape: bool = True,
    ) -> msg_update:
        """sending gif / ارسال گیف"""
        self.logger.debug("send_gif called")
        result = await self.base_send_file(
            chat_id=chat_id,
            file=gif,
            name_file=name_file,
            text=text,
            reply_to_message_id=reply_to_message_id,
            type_file="Gif",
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
            auto_escape=auto_escape
        )
        return result

    @_managed_action(channel='sending', tracked={'chat_id': 'chat_id'}, hooks={})
    async def send_sticker(
        self: "Client",
        chat_id: str,
        id_sticker: str,
        reply_to_message_id: str | None = None,
        disable_notification: bool | None = None,
        auto_delete: int | None = None,
        wait_send: float | None = None,
    ) -> msg_update:
        """sending sticker by id / ارسال استیکر با آیدی"""
        self.logger.debug("send_stiker called")
        
        data = {
            "chat_id": chat_id,
            "sticker_id": id_sticker,
            "reply_to_message_id": reply_to_message_id,
            "disable_notification": disable_notification
        }
        sender = await self.network.send_request("sendSticker", data)
        sender["chat_id"] = chat_id
        await self._manage_auto_delete(sender, auto_delete)
        return msg_update(sender, self)

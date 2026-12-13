from typing import TYPE_CHECKING, Literal, Any
from collections.abc import Callable, Awaitable
from pathlib import Path
import aiofiles
import asyncio
from .colors import cprint, Colors
import time
import re
import inspect
import warnings

if TYPE_CHECKING:
    from ..network.network import Network
    from .filters import Filter
    from .inline_filters import InlineFilter
    from ..types import Update, UpdateButton
    from ..button import KeyPad
    from ..pyrubi.filters import Filter as FilterUserBot
    from ..pyrubi.types import Message as MessageUserBot

DATA_SUFFIXS = {
    "Image": ("png", "jpg", "gif", "jpeg", "webp", "svg", "ico"),
    "Video": ("mp4", "mkv", "mov", "avi", "webm", "m4v", "mpg", "mpeg"),
    "Music": ("mp3", "wav", "aac", "m4a", "ogg")
}

class Utils:
    @staticmethod
    def get_conversation_key(update: Any) -> str:
        """Return the identifier used to route a conversation

        Bot API updates are scoped by ``chat_id``. Pyrubi messages are scoped
        by ``object_guid``. These identifiers are deliberately not mixed with
        sender identifiers (``sender_id`` / ``author_guid``): a conversation
        belongs to the destination chat, not to the author field
        """
        # Prefer Pyrubi's object_guid whenever it exists. Some wrappers may
        # expose additional identifiers, but they must not replace the chat GUID.
        key = getattr(update, "object_guid", None)
        if key is None:
            key = getattr(update, "chat_id", None)
        if key is None:
            raise AttributeError(
                "Object must expose chat_id (Bot API) or object_guid (Pyrubi)"
            )
        return str(key)

    @staticmethod
    def format_file(type_file: str | None = None) -> str | None:
        if type_file:
            for type_, pass_ in {
                "File": "",
                "Image": ".png",
                "Voice": ".mp3",
                "Music": ".mp3",
                "Gif": ".mp4",
                "Video": ".mp4"
            }.items():
                if type_ == type_file:
                    name_file = type_+pass_
                    return name_file
        return None
    
    @staticmethod
    def print_time(text: str, time_sleep: float = 0.07, color: str = Colors.WHITE) -> None:
        k = ""
        for ch in text:
            k += ch
            print(f"{color}{k}{Colors.RESET}", end="\r")
            time.sleep(time_sleep)
        cprint("",Colors.WHITE)
    
    @staticmethod
    def get_input(text_output: str) -> str:
        text = None
        while text is None or len(text) != 64:
            cprint("Write the valid ! Your text invalid.",Colors.RED)
            text = input(text_output)
        return text
    
    @staticmethod
    def calculate_upload_timeout(file_size_bytes: int, upload_speed_bps: int = 300_000) -> int:
        SAFETY_FACTOR = 1.5
        timeout_seconds = (file_size_bytes / upload_speed_bps) * SAFETY_FACTOR
        return max(int(timeout_seconds), 30)

    # Mata Data

    @staticmethod
    def data_format(
        data: dict,
        inline_keypad: "list | KeyPad | None" = None,
        keypad: "list | KeyPad | None" = None,
        resize_keyboard: bool | None = True,
        on_time_keyboard: bool | None = False,
        metadata: list | None = None,
        meta_data: list | None = None
    ) -> dict:
        from ..button import KeyPad
        if isinstance(inline_keypad, KeyPad):
            inline_keypad = inline_keypad.build()
        if isinstance(keypad, KeyPad):
            keypad = keypad.build()
        if meta_data is None:
            meta_data = []
        if inline_keypad:
            data["inline_keypad"] = {"rows": inline_keypad}
        if keypad:
            data["chat_keypad"] = {
                "rows": keypad,
                "resize_keyboard": resize_keyboard,
                "on_time_keyboard": on_time_keyboard,
            }
            data["chat_keypad_type"] = "New"
        if metadata:
            for md in metadata:
                meta_data.append(md)
        if meta_data:
            data["metadata"] = {"meta_data_parts": meta_data}
        return data
    
    # Other

    @staticmethod
    async def d_file(
        file: str  | Path  | bytes,
        file_name: str,
        network: 'Network'
    ) -> dict[str, tuple[str, bytes | bytearray, str]]:
        if isinstance(file, (bytes, bytearray)):
            d_file = {"file": (file_name, file, "application/octet-stream")}
        else:
            try:
                async with aiofiles.open(file, "rb") as fi:
                    fil = await fi.read()
                    d_file = {"file": (file_name, fil , "application/octet-stream")}
            except:
                file_ = (await network.request(str(file),type_send="GET")).content
                d_file = {"file": (file_name, file_, "application/octet-stream")}
        return d_file # type: ignore
    
    @staticmethod
    def check_data(data: dict) -> bool:
        if data.get("status", "") == "OK":
            return True
        return False

    @staticmethod
    def prefer_first(value1: str | None = None, value2: str | None = None) -> str:
        return value1 if value1 else str(value2)

    @staticmethod
    def get_chat_id_type(chat_id: str) -> Literal['User', 'Group', 'Channel']:
        if chat_id.startswith("b"):
            return "User"
        elif chat_id.startswith("g"):
            return "Group"
        elif chat_id.startswith("c"):
            return "Channel"
        else:
            raise ValueError("chat id is not found")
    
    @staticmethod
    def format_url(urls: list) -> list:
        new_urls = []
        for url in urls:
            if not url.endswith("/"):
                new_urls.append(url + "/")
            else:
                new_urls.append(url)
        return new_urls
    
    @staticmethod
    def suffix_file(name_file: str) -> str:
        end = name_file.split(".")[-1]
        return end
    
    @staticmethod
    def type_file(name_file: str) -> Literal["File", "Image", "Voice", "Music", "Gif" , "Video"]:
        suffix = Utils.suffix_file(name_file=name_file).lower()
        for tp, suf in DATA_SUFFIXS.items():
            if suffix in suf:
                return tp # pyright: ignore[reportReturnType]
        return "File"

    @staticmethod
    def check_id(id: str) -> bool:
        return (
            isinstance(id, str)
            and len(id) == 32
            and id.startswith(("b", "u", "g", "c"))
            and all(char.isascii() and char.isalnum() for char in id)
        )

    @staticmethod
    def check_id_raise(id: str):
        from ..exceptions.api import InvalidID
        if not isinstance(id, str):
            raise TypeError("id must be a string")
        if not Utils.check_id(id=id):
            raise InvalidID('Invalid Id. The ID must be 32 characters long and must also start with one of the letters "b", "u", "c" or "g".')
    
    @staticmethod
    def check_message_id(id: str) -> bool:
        from .validation import is_valid_message_id
        return is_valid_message_id(id)

    @staticmethod
    def check_message_id_raise(id: str):
        from ..exceptions.api import InvalidID
        if not isinstance(id, str):
            raise TypeError("message_id must be a string")
        if not Utils.check_message_id(id=id):
            raise InvalidID('Invalid Message Id. The Message Id must be 19 digits long.')
    
    @staticmethod
    def clean_dict(data: dict) -> dict:
        if not isinstance(data, dict):
            return data
        result = {}
        for key, value in data.items():
            if value is None:
                continue
            if isinstance(value, list) and len(value) == 0:
                continue
            if isinstance(value, dict) and len(value) == 0:
                continue
            if isinstance(value, dict):
                cleaned = Utils.clean_dict(value)
                if cleaned:
                    result[key] = cleaned
            else:
                result[key] = value
        return result

    @staticmethod
    def trim_text(text: str) -> str:
        """حذف فاصله‌های اضافی از اول، آخر هر خط، و خط‌های خالی انتهای متن"""
        if not text:
            return text

        # Fast path for single-line text
        if not any(
            separator in text
            for separator in "\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"
        ):
            return text.strip()

        # Original multiline behavior
        text = text.lstrip()
        text = '\n'.join(line.rstrip() for line in text.splitlines())
        text = re.sub(r'(\n\s*)+$', '', text)
        return text
        
    trim_trailing_newlines = trim_text

    @staticmethod
    async def when(
        condition: Callable[[], bool | Awaitable[bool]],
        action: Callable[[], Any | Awaitable[Any]] | None = None,
        sleep: float = 1.0,
        timeout: float | None = None,
        error_message: str | None = None,
        raise_on_error: bool = False,
        logger: Any | None = None,
    ) -> bool:
        """
        منتظر می‌ماند تا یک شرط برقرار شود، سپس action را اجرا می‌کند.
        
        Args:
            condition: تابعی که True/False برمی‌گرداند (sync یا async)
            action: تابعی که وقتی شرط True شد اجرا می‌شود
            sleep: فاصله بین هر بررسی (ثانیه)
            timeout: حداکثر زمان انتظار (ثانیه). None = بی‌نهایت
            error_message: پیام خطا در صورت timeout
            raise_on_error: اگر True باشد، خطای condition را raise می‌کند
            logger: اگر داده شود، خطاها لاگ می‌شوند
        
        Returns:
            True اگر شرط برقرار شد و action اجرا شد
            False اگر timeout شد
        """
        start = time.time()
        last_exception: Exception | None = None
        
        while True:
            # check timeout
            if timeout is not None and time.time() - start > timeout:
                if error_message:
                    msg = f"⏰ Timeout: {error_message}"
                    if logger:
                        logger.warning(msg)
                    else:
                        print(msg)
                if raise_on_error and last_exception:
                    raise last_exception
                return False
            
            try:
                result = condition()
                if asyncio.iscoroutine(result):
                    result = await result
                
                if result:
                    if action:
                        act = action()
                        if asyncio.iscoroutine(act):
                            await act
                    return True
                    
            except Exception as e:
                last_exception = e
                if raise_on_error:
                    raise
                if logger:
                    logger.debug(f"when(): condition raised {type(e).__name__}: {e}")

                
            await asyncio.sleep(sleep)
    
    @staticmethod
    async def run_handler(
        handler: Callable,
        *args,
        **values
    ) -> Any:
        result = handler(*args, **values)

        if inspect.isawaitable(result):
            result = await result

        return result
    
    @staticmethod
    def deprecated_property(old_name: str, new_name: str):
        """هشدار منسوخ شدن پراپرتی"""
        warnings.warn(
            f"`{old_name}` is deprecated and will be removed in Fast Rub 7.0. "
            f"Use `{new_name}` instead.",
            DeprecationWarning,
            stacklevel=2
        )

    @staticmethod
    async def run_filter(
        filters: "Filter | InlineFilter | FilterUserBot | None",
        update: "Update | UpdateButton | MessageUserBot"
    ):
        if filters is not None:
            try:
                filter_class = type(filters)
                if "__acall__" in filter_class.__dict__.keys():
                    return await filters.__acall__(update)  # type: ignore
                else:
                    return filters(update)  # type: ignore
            except Exception as e:
                return False
        return True
    
    @staticmethod
    def _default_hotreload_filter(change, path: str) -> bool:
        return path.endswith(".py") and "__pycache__" not in path


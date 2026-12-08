import re as _re
from .types import Message
from .utils import Utils
from ..db import DataBase

from typing import Callable, Awaitable, Literal, Any

import inspect

class Filter:
    def __call__(self, message: Message) -> bool:
        raise NotImplementedError

class AsyncFilter(Filter):
    def __call__(self, message: 'Message') -> bool:
        raise RuntimeError("The Class Is Async. Sync -> Filter class")
    async def __acall__(self, message: 'Message') -> bool:
        raise NotImplementedError

    @property
    def type_filter(self) -> str:
        return "async"

class is_user(Filter):
    def __call__(self, message: Message) -> bool:
        return message.chat_type.lower() == "user"

class is_group(Filter):
    def __call__(self, message: Message) -> bool:
        return message.chat_type.lower() == "group"

class is_channel(Filter):
    def __call__(self, message: Message) -> bool:
        return message.chat_type.lower() == "channel"

class is_bot(Filter):
    def __call__(self, message: Message) -> bool:
        return message.chat_type.lower() == "bot"

class is_text(Filter):
    def __call__(self, message: Message) -> bool:
        return message.message_type.lower() == "text"

class is_image(Filter):
    def __call__(self, message: Message) -> bool:
        return message.message_type.lower() == "image"

class is_video(Filter):
    def __call__(self, message: Message) -> bool:
        return message.message_type.lower() == "video"

class is_gif(Filter):
    def __call__(self, message: Message) -> bool:
        return message.message_type.lower() == "gif"

class is_voice(Filter):
    def __call__(self, message: Message) -> bool:
        return message.message_type.lower() == "voice"

class is_music(Filter):
    def __call__(self, message: Message) -> bool:
        return message.message_type.lower() == "music"

class is_file(Filter):
    def __call__(self, message: Message) -> bool:
        return message.message_type.lower() == "file"

class is_sticker(Filter):
    def __call__(self, message: Message) -> bool:
        return message.message_type.lower() == "sticker"

class is_me(Filter):
    def __call__(self, message: Message) -> bool:
        chat_updates = message.chat_updates
        if isinstance(chat_updates, list):
            if not chat_updates:
                return False
            chat_updates = chat_updates[0]
        elif not isinstance(chat_updates, dict):
            return False
        chat = chat_updates.get("chat")
        if not isinstance(chat, dict):
            return False
        last_message = chat.get("last_message")
        if not isinstance(last_message, dict):
            return False
        return last_message.get("is_mine", False)

class text(Filter):
    def __init__(self, pattern: str):
        self.pattern = pattern

    def __call__(self, message: Message) -> bool:
        return message.text == self.pattern

class regex(Filter):
    def __init__(self, pattern: str, flags=0):
        self.pattern = _re.compile(pattern, flags)

    def __call__(self, message: Message) -> bool:
        return bool(self.pattern.search(message.text or ""))

class commands(Filter):
    def __init__(self, commands: list[str]):
        self.commands = [cmd.lower() for cmd in commands]

    def __call__(self, message: Message) -> bool:
        if not message.text:
            return False
        text = message.text.lower()
        return any(text == cmd or text.startswith(cmd + ' ') for cmd in self.commands)

class object_guid(Filter):
    def __init__(self, guid: str):
        self.guid = guid.lower()

    def __call__(self, message: Message) -> bool:
        return (message.object_guid or "").lower() == self.guid

class object_guids(Filter):
    def __init__(self, guids: list[str]):
        self.guids = [guid.lower() for guid in guids]

    def __call__(self, message: Message) -> bool:
        return (message.object_guid or "").lower() in self.guids

class author_guid(Filter):
    def __init__(self, guid: str):
        self.guid = guid.lower()

    def __call__(self, message: Message) -> bool:
        return (message.author_guid or "").lower() == self.guid

class author_guids(Filter):
    def __init__(self, guids: list[str]):
        self.guids = [guid.lower() for guid in guids]

    def __call__(self, message: Message) -> bool:
        return (message.author_guid or "").lower() in self.guids

class time_range(Filter):
    def __init__(self, from_time: float = 0, to_time: float = float("inf")):
        self.from_time = from_time
        self.to_time = to_time

    def __call__(self, message: Message) -> bool:
        message_time = int(message.time)
        return self.from_time <= message_time <= self.to_time

class starts_with(Filter):
    def __init__(self, prefix: str):
        self.prefix = prefix
    def __call__(self, message: Message) -> bool:
        return message.text is not None and message.text.startswith(self.prefix)

class ends_with(Filter):
    def __init__(self, suffix: str):
        self.suffix = suffix
    def __call__(self, message: Message) -> bool:
        return message.text is not None and message.text.endswith(self.suffix)

class and_filter(Filter):
    def __init__(self, *filters):
        self.filters = filters

    def __call__(self, message: Message) -> bool:
        return all(f(message) for f in self.filters)

class or_filter(Filter):
    def __init__(self, *filters):
        self.filters = filters

    def __call__(self, message: Message) -> bool:
        return any(f(message) for f in self.filters)

class not_filter(Filter):
    def __init__(self, filter_obj):
        self.filter_obj = filter_obj

    def __call__(self, message: Message) -> bool:
        return not self.filter_obj(message)

class legacy_filter(Filter):
    def __init__(self, filters_list: list[str]):
        self.filters_list = [f.lower() for f in filters_list]
    def __call__(self, message: Message) -> bool:
        for filter_item in self.filters_list:
            if filter_item in ["user", "group", "channel", "bot"]:
                if message.chat_type.lower() == filter_item:
                    return True
            elif filter_item in ["text", "image", "video", "gif", "voice", "music", "file", "sticker"]:
                if message.message_type.lower() == filter_item:
                    return True
            elif Utils.getChatTypeByGuid(filter_item):
                if (message.object_guid or "").lower() == filter_item:
                    return True
        return False

class in_text(Filter):
    def __init__(self, text: str) -> None:
        self.text = text
    def __call__(self, message: 'Message') -> bool:
        return message.text is not None and self.text in message.text

class text_length(Filter):
    def __init__(self, min_len: int = 0, max_len: float = float('inf')):
        self.min_len = min_len
        self.max_len = max_len
    def __call__(self, message: 'Message') -> bool:
        if message.text is not None:
            return self.min_len <= len(message.text) <= self.max_len
        return False

class command(Filter):
    def __init__(self, command: str):
        self.command = command

    def __call__(self, message: 'Message') -> bool:
        return message.text == f"/{self.command}"

class IsForward(Filter):
    def __call__(self, message: 'Message') -> bool:
        return message.is_forward

class IsReply(Filter):
    def __call__(self, message: 'Message') -> bool:
        return message.reply_message_id is not None

class HasUserName(Filter):
    def __call__(self, message: 'Message') -> bool:
        return bool(_re.compile(r"@[a-zA-Z0-9_]{2,32}").search(message.text or ""))

class forward_from_object_guid(Filter):
    def __init__(
        self,
        object_guid: str
    ) -> None:
        self.object_guid = object_guid
    def __call__(self, message: 'Message') -> bool:
        return message.forward_object_guid == self.object_guid

class contact_phone_number(Filter):
    def __init__(
        self,
        phone_number: str
    ) -> None:
        self.phone_number = phone_number
    def __call__(self, message: 'Message') -> bool:
        return message.contact_phone_number == self.phone_number

class contact_first_name(Filter):
    def __init__(
        self,
        first_name: str
    ) -> None:
        self.first_name = first_name
    def __call__(self, message: 'Message') -> bool:
        return message.contact_first_name == self.first_name

class contact_last_name(Filter):
    def __init__(
        self,
        last_name: str
    ) -> None:
        self.last_name = last_name
    def __call__(self, message: 'Message') -> bool:
        return message.contact_last_name == self.last_name

class sticker_emoji_character(Filter):
    def __init__(
        self,
        emoji_character: str
    ) -> None:
        self.emoji_character = emoji_character
    def __call__(self, message: 'Message') -> bool:
        return message.sticker_emoji_character == self.emoji_character

class sticker_sticker_id(Filter):
    def __init__(
        self,
        id_character: str
    ) -> None:
        self.id_character = id_character
    def __call__(self, message: 'Message') -> bool:
        return message.sticker_sticker_id == self.id_character

class has_metadata_type(Filter):
    def __init__(self, type: str) -> None:
        self.type = type
    def __call__(self, message: 'Message') -> bool:
        if message.metadata_meta_data_parts:
            for mata_data in message.metadata_meta_data_parts:
                if mata_data["type"].lower() == self.type.lower():
                    return True
        return False

class is_metadata_type(Filter):
    def __init__(self, type: str) -> None:
        self.type = type
    def __call__(self, message: 'Message') -> bool:
        if message.metadata_meta_data_parts:
            return all(
                part["type"].lower() == self.type.lower()
                for part in message.metadata_meta_data_parts
            )
        return False

class HasBold(Filter):
    def __call__(self, message: 'Message') -> bool:
        return has_metadata_type("bold")(message)

class HasItalic(Filter):
    def __call__(self, message: 'Message') -> bool:
        return has_metadata_type("italic")(message)

class HasUnderline(Filter):
    def __call__(self, message: 'Message') -> bool:
        return has_metadata_type("underline")(message)

class HasStrike(Filter):
    def __call__(self, message: 'Message') -> bool:
        return has_metadata_type("strike")(message)

class HasMono(Filter):
    def __call__(self, message: 'Message') -> bool:
        return has_metadata_type("mono")(message)

class HasSpoiler(Filter):
    def __call__(self, message: 'Message') -> bool:
        return has_metadata_type("spoiler")(message)

class HasLink(Filter):
    def __call__(self, message: 'Message') -> bool:
        return has_metadata_type("link")(message)

class IsBold(Filter):
    def __call__(self, message: 'Message') -> bool:
        return is_metadata_type("bold")(message)

class IsItalic(Filter):
    def __call__(self, message: 'Message') -> bool:
        return is_metadata_type("italic")(message)

class IsUnderline(Filter):
    def __call__(self, message: 'Message') -> bool:
        return is_metadata_type("underline")(message)

class IsStrike(Filter):
    def __call__(self, message: 'Message') -> bool:
        return is_metadata_type("strike")(message)

class IsMono(Filter):
    def __call__(self, message: 'Message') -> bool:
        return is_metadata_type("mono")(message)

class IsSpoiler(Filter):
    def __call__(self, message: 'Message') -> bool:
        return is_metadata_type("spoiler")(message)

class IsLink(Filter):
    def __call__(self, message: 'Message') -> bool:
        return is_metadata_type("link")(message)

class db_exists(AsyncFilter):
    def __init__(
        self,
        tabel_name: str,
        where_builder: Callable[['Message'], dict],
        db: DataBase | None = None,
        db_name: str | None = None,
        timeout: float = 10,
        journal_mode: Literal["DELETE", "TRUNCATE", "PERSIST", "MEMORY", "WAL", "OFF", "ROLLBACK"] = "WAL",
        synchronous: Literal["OFF", "NORMAL", "FULL", "EXTRA"] = "NORMAL",
    ) -> None:
        if db:
            self.db = db
        elif db_name:
            self.db = DataBase(db_name, timeout, journal_mode, synchronous)
        else:
            raise ValueError("db or db_name is required")
        self.tabel_name = tabel_name
        self.where_builder = where_builder

    async def __acall__(self, message: 'Message') -> bool:
        where_values = self.where_builder(message)
        return await self.db.exists(self.tabel_name, where_values)

class db_not_exists(AsyncFilter):
    def __init__(
        self,
        tabel_name: str,
        where_builder: Callable[['Message'], dict],
        db: DataBase | None = None,
        db_name: str | None = None,
        timeout: float = 10,
        journal_mode: Literal["DELETE", "TRUNCATE", "PERSIST", "MEMORY", "WAL", "OFF", "ROLLBACK"] = "WAL",
        synchronous: Literal["OFF", "NORMAL", "FULL", "EXTRA"] = "NORMAL",
    ) -> None:
        if db:
            self.db = db
        elif db_name:
            self.db = DataBase(db_name, timeout, journal_mode, synchronous)
        else:
            raise ValueError("db or db_name is required")
        self.tabel_name = tabel_name
        self.where_builder = where_builder

    async def __acall__(self, message: 'Message') -> bool:
        where_values = self.where_builder(message)
        return not await self.db.exists(self.tabel_name, where_values)

class db_count(AsyncFilter):
    def __init__(
        self,
        tabel_name: str,
        where_builder: Callable[['Message'], dict],
        min_count: int = 1,
        db: DataBase | None = None,
        db_name: str | None = None,
        timeout: float = 10,
        journal_mode: Literal["DELETE", "TRUNCATE", "PERSIST", "MEMORY", "WAL", "OFF", "ROLLBACK"] = "WAL",
        synchronous: Literal["OFF", "NORMAL", "FULL", "EXTRA"] = "NORMAL",
    ) -> None:
        if db:
            self.db = db
        elif db_name:
            self.db = DataBase(db_name, timeout, journal_mode, synchronous)
        else:
            raise ValueError("db or db_name is required")
        self.tabel_name = tabel_name
        self.where_builder = where_builder
        self.min_count = min_count

    async def __acall__(self, message: 'Message') -> bool:
        where_values = self.where_builder(message)
        count = await self.db.len_rows(self.tabel_name, where_values)
        return count >= self.min_count

class db_value_equals(AsyncFilter):
    def __init__(
        self,
        tabel_name: str,
        column: str,
        where_builder: Callable[['Message'], dict],
        expected_value: Any,
        db: DataBase | None

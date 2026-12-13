"""ChatMethods: chats responsibilities for the Bot API Client."""

from typing import TYPE_CHECKING

from ._common import *  # noqa: F403

if TYPE_CHECKING:
    from .client import Client


class ChatMethods:
    async def get_me(
        self: "Client"
    ) -> BotModel:
        """geting info accont bot / گرفتن اطلاعات اکانت ربات"""
        self.logger.debug("get_me called")
        if self.cache:
            cached = await self.cache.get("me")
            if cached:
                return cached
        result = await self.network.send_request(method="getMe")
        bot = result["bot"]
        if self.cache:
            await self.cache.set("me", bot)
        return BotModel(data=bot)

    async def get_chat(
        self: "Client",
        chat_id: str
    ) -> ChatModel:
        """geting info chat id info / گرفتن اطلاعات های یک چت"""
        self.logger.debug("get_chat called")
        Utils.check_id_raise(chat_id)
        if self.cache:
            cached = await self.cache.get(f"chat:{chat_id}")
            if cached:
                return cached
        data = {
            "chat_id": chat_id
        }
        result = await self.network.send_request(
            "getChat",
            data,
        )
        chat = result["chat"]
        if self.cache:
            await self.cache.set(f"chat:{chat_id}", chat)
        return ChatModel(data=chat)

    @_managed_action(channel='banning', tracked={'chat_id': 'chat_id'}, hooks={})
    async def ban_chat_member(
        self: "Client",
        chat_id: str,
        user_id: str,
        wait_send: float | None = None,
    ) -> props:
        """ban member in chat / بن کردن کاربر در چت"""
        self.logger.info("در حال استفاده از متئد ban_chat_member")
        
        data = {
            "chat_id": chat_id,
            "user_id": user_id
        }
        result = await self.network.send_request("banChatMember", data)
        return props(result)

    @_managed_action(channel='banning', tracked={'chat_id': 'chat_id'}, hooks={})
    async def unban_chat_member(
        self: "Client",
        chat_id: str,
        user_id: str,
        wait_send: float | None = None,
    ) -> props:
        """un ban member in chat / آنبن کردن کاربر در چت"""
        self.logger.info("در حال استفاده از متئد unban_chat_member")

        data = {
            "chat_id": chat_id,
            "user_id": user_id
        }
        result = await self.network.send_request("unbanChatMember", data)
        return props(result)

    ban_member = ban_chat_member
    unban_member = unban_chat_member
    ban_group_member = ban_chat_member
    unban_group_member = unban_chat_member
    ban_channel_member = ban_chat_member
    unban_channel_member = unban_chat_member

    async def check_join(
        self: "Client",
        chat_id: str,
        guid_channel: str,
        client: PyrubiClient
    ) -> bool:
        user = await self.get_chat(chat_id)
        search_by = user.username
        if not search_by:
            search_by = user.first_name
        info_members: dict = await client.get_all_members(
            object_guid=guid_channel,
            search_text=search_by
        ) # type: ignore
        members: list[dict] = info_members.get('in_chat_members', [])
        return any((m.get('username') == user.username or m.get("first_name") == user.first_name) for m in members)

    async def add_commands(
        self: "Client",
        command: str,
        description: str
    ) -> None:
        """add command to commands list / افزودن دستور به لیست دستورات"""
        self.logger.debug("add_commands called")
        self.list_commands.append(
            {
                "command": command.replace("/", ""),
                "description": description
            }
        )

    async def set_commands(
        self: "Client",
        list_commands: list | None = None
    ) -> dict:
        """set the commands for robot / تنظیم دستورات برای ربات"""
        self.logger.debug("set_commands called")
        result = await self.network.send_request(
            "setCommands",
            {
                "bot_commands": list_commands if list_commands else self.list_commands
            }
        )
        return result

    async def delete_commands(
        self: "Client"
    ) -> dict:
        """clear the commands list / پاکسازی لیست دستورات"""
        self.logger.debug("delete_commands called")
        self.list_commands = []
        result = await self.set_commands()
        return result

    # endregion

    # ═══════════════════════════════════
    # region 📩 File Download | دانلود فایل
    # ═══════════════════════════════════

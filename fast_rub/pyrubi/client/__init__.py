from .client import Client
from ..voice_chat.manager import VoiceChatManager


def _get_voice_chat_manager(self: Client) -> VoiceChatManager:
    manager = getattr(self, "_voice_chat_manager", None)
    if manager is None:
        manager = VoiceChatManager(self)
        self._voice_chat_manager = manager
    return manager


# Keep the substantial Client module focused while exposing the manager lazily.
Client.voice_chats = property(_get_voice_chat_manager)

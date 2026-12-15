from __future__ import annotations

import asyncio
import os
from collections.abc import Mapping
from typing import Any

from ...exceptions.pyrubi import VoiceChatStateError
from ..utils.utils import Utils
from .session import VoiceChatSession


class VoiceChatManager:
    """Keeps independent voice-chat sessions for a Pyrubi Client."""

    def __init__(self, client: Any) -> None:
        self.client = client
        self._sessions: dict[str, VoiceChatSession] = {}

    @property
    def sessions(self) -> dict[str, VoiceChatSession]:
        return dict(self._sessions)

    def for_chat(
        self,
        object_guid: str,
        *,
        voice_chat_id: str | None = None,
    ) -> VoiceChatSession:
        Utils.check_guid_raise(object_guid)
        if voice_chat_id is not None and not isinstance(voice_chat_id, str):
            raise TypeError("voice_chat_id must be a string or None")
        if not object_guid.startswith(("g0", "c0")):
            raise ValueError("Voice Chat is supported for group (g0...) and channel (c0...) GUIDs")
        session = self._sessions.get(object_guid)
        if session is None:
            session = VoiceChatSession(
                client=self.client,
                object_guid=object_guid,
                voice_chat_id=voice_chat_id,
            )
            self._sessions[object_guid] = session
        elif voice_chat_id is not None:
            if session.connected and session.voice_chat_id != voice_chat_id:
                raise VoiceChatStateError(
                    "Cannot change voice_chat_id while this session is connected"
                )
            session.voice_chat_id = voice_chat_id
        return session

    get = for_chat

    async def play(
        self,
        object_guid: str,
        source: str | os.PathLike[str],
        *,
        volume: float = 1.0,
        voice_chat_id: str | None = None,
        format: str | None = None,
        options: Mapping[str, str] | None = None,
        timeout: float | tuple[float, float] | None = None,
    ):
        session = self.for_chat(object_guid, voice_chat_id=voice_chat_id)
        return await session.play(
            source,
            volume=volume,
            format=format,
            options=options,
            timeout=timeout,
        )

    async def close(self, object_guid: str, *, leave: bool = True) -> None:
        session = self._sessions.get(object_guid)
        if session is not None:
            await session.close(leave=leave)
            self._sessions.pop(object_guid, None)

    async def close_all(self, *, leave: bool = True) -> None:
        items = tuple(self._sessions.items())
        results = await asyncio.gather(
            *(session.close(leave=leave) for _, session in items),
            return_exceptions=True,
        )
        errors: list[BaseException] = []
        for (object_guid, session), result in zip(items, results):
            if isinstance(result, BaseException):
                errors.append(result)
            elif self._sessions.get(object_guid) is session:
                self._sessions.pop(object_guid, None)

        if errors:
            logger = getattr(self.client, "logger", None)
            for error in errors:
                if logger is not None:
                    logger.error(
                        "Voice Chat session cleanup failed: %s",
                        error,
                        exc_info=(type(error), error, error.__traceback__),
                    )
            if isinstance(errors[0], asyncio.CancelledError):
                raise errors[0]
            raise RuntimeError(
                f"Failed to close {len(errors)} of {len(items)} Voice Chat session(s)"
            ) from errors[0]

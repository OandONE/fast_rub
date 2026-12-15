from __future__ import annotations

import asyncio
import os
from collections.abc import Mapping
from typing import Any

from ...exceptions.pyrubi import VoiceChatConnectionError, VoiceChatDependencyError
from ..utils.utils import Utils
from .player import (
    PlayerState,
    VoiceChatPlayer,
    create_audio_source_track,
    create_controlled_audio_track,
)


class VoiceChatSession:
    """A reusable connection to one Rubika group or channel voice chat."""

    def __init__(
        self,
        client: Any,
        object_guid: str,
        voice_chat_id: str | None = None,
    ) -> None:
        Utils.check_guid_raise(object_guid)
        if not object_guid.startswith(("g0", "c0")):
            raise ValueError("Voice Chat is supported for group (g0...) and channel (c0...) GUIDs")
        if voice_chat_id is not None and not isinstance(voice_chat_id, str):
            raise TypeError("voice_chat_id must be a string or None")

        self.client = client
        self.object_guid = object_guid
        self.voice_chat_id = voice_chat_id
        self.player: VoiceChatPlayer | None = None
        self._pc: Any = None
        self._sender: Any = None
        self._heartbeat_task: asyncio.Task[Any] | None = None
        self._joined = False
        self._user_guid: str | None = None
        self._lock = asyncio.Lock()

    @property
    def connected(self) -> bool:
        if not self._joined or self._pc is None:
            return False
        return self._pc.connectionState not in ("closed", "failed")

    async def play(
        self,
        source: str | os.PathLike[str],
        *,
        volume: float = 1.0,
        format: str | None = None,
        options: Mapping[str, str] | None = None,
        timeout: float | tuple[float, float] | None = None,
    ) -> VoiceChatPlayer:
        if not isinstance(source, (str, os.PathLike)):
            raise TypeError("source must be a path or URL")
        source_value = os.fspath(source)
        if not source_value:
            raise ValueError("source cannot be empty")
        if isinstance(volume, bool) or not isinstance(volume, (int, float)):
            raise TypeError("volume must be a number between 0.0 and 1.0")
        if not 0.0 <= volume <= 1.0:
            raise ValueError("volume must be between 0.0 and 1.0")
        if format is not None and not isinstance(format, str):
            raise TypeError("format must be a string or None")
        if options is not None:
            if not isinstance(options, Mapping):
                raise TypeError("options must be a mapping of FFmpeg option strings")
            if any(
                not isinstance(key, str) or not isinstance(value, str)
                for key, value in options.items()
            ):
                raise TypeError("FFmpeg option keys and values must be strings")
            options = dict(options)

        async with self._lock:
            if self._joined and not self.connected:
                raise VoiceChatConnectionError(
                    "The previous Voice Chat connection is no longer active. "
                    "Call 'await session.close()' before starting playback again."
                )

            try:
                from aiortc import RTCPeerConnection, RTCSessionDescription
            except ImportError as error:
                raise VoiceChatDependencyError(
                    "Voice Chat playback requires aiortc. "
                    "Install it with pip install 'fastrub[userbot,userbot-rtc]'."
                ) from error

            loop = asyncio.get_running_loop()
            try:
                source_track = await asyncio.to_thread(
                    create_audio_source_track,
                    source_value,
                    format=format,
                    options=options,
                    timeout=timeout,
                    loop=loop,
                )
            except (VoiceChatConnectionError, VoiceChatDependencyError):
                raise

            try:
                track = create_controlled_audio_track(source_track, float(volume))
            except BaseException:
                source_track.stop()
                close = getattr(source_track, "aclose", None)
                if callable(close):
                    await close()
                raise

            previous_player = self.player
            player = None

            try:
                # Register the source-ended event before WebRTC starts consuming frames.
                player = VoiceChatPlayer(
                    session=self,
                    source=source_value,
                    media_player=None,
                    source_track=source_track,
                    track=track,
                    volume=float(volume),
                )

                if not self.connected:
                    self._pc = RTCPeerConnection()
                    self._sender = self._pc.addTrack(track)
                    offer = await self._pc.createOffer()
                    await self._pc.setLocalDescription(offer)

                    self._user_guid = self._get_user_guid()
                    self.voice_chat_id = await self._resolve_voice_chat_id()
                    joined = await self.client.join_voice_chat(
                        object_guid=self.object_guid,
                        my_guid=self._user_guid,
                        voice_chat_id=self.voice_chat_id,
                        sdp_offer_data=self._pc.localDescription.sdp,
                    )
                    answer_sdp = (
                        joined.get("sdp_answer_data")
                        if isinstance(joined, dict)
                        else None
                    )
                    if not answer_sdp:
                        raise VoiceChatConnectionError(
                            "Rubika did not return sdp_answer_data while joining the voice chat"
                        )

                    # The server accepted the join; make cleanup leave even if SDP setup fails.
                    self._joined = True
                    await self.client.set_voice_chat_state(
                        object_guid=self.object_guid,
                        voice_chat_id=self.voice_chat_id,
                        activity="Unmute",
                        participant_object_guid=self._user_guid,
                    )
                    await self._pc.setRemoteDescription(
                        RTCSessionDescription(answer_sdp, "answer")
                    )
                    self._start_heartbeat()
                else:
                    if self._sender is None:
                        self._sender = next(
                            (
                                sender for sender in self._pc.getSenders()
                                if sender.track is not None and sender.track.kind == "audio"
                            ),
                            None,
                        )
                    if self._sender is None:
                        self._sender = self._pc.addTrack(track)
                    else:
                        self._sender.replaceTrack(track)

                self.player = player
                if previous_player is not None:
                    await previous_player.stop()
                return player
            except BaseException:
                try:
                    track.stop()
                finally:
                    close = getattr(track, "aclose", None)
                    if callable(close):
                        try:
                            await close()
                        except Exception:
                            logger = getattr(self.client, "logger", None)
                            if logger is not None:
                                logger.warning(
                                    "Could not close the failed Voice Chat audio source",
                                    exc_info=True,
                                )

                if previous_player is not None:
                    try:
                        await previous_player.stop()
                    except Exception:
                        logger = getattr(self.client, "logger", None)
                        if logger is not None:
                            logger.warning(
                                "Could not stop the previous Voice Chat player",
                                exc_info=True,
                            )

                self.player = None
                pc = self._pc
                self._pc = None
                self._sender = None
                was_joined = self._joined
                self._joined = False

                try:
                    await self._cancel_heartbeat()
                finally:
                    try:
                        if pc is not None and pc.connectionState != "closed":
                            await pc.close()
                    finally:
                        if was_joined and self.voice_chat_id:
                            try:
                                await self.client.leave_voice_chat(
                                    object_guid=self.object_guid,
                                    voice_chat_id=self.voice_chat_id,
                                )
                            except Exception:
                                logger = getattr(self.client, "logger", None)
                                if logger is not None:
                                    logger.warning(
                                        "Could not leave voice chat %s after playback setup failed",
                                        self.object_guid,
                                        exc_info=True,
                                    )
                raise

    def _get_user_guid(self) -> str:
        session_data = getattr(self.client, "session_data", None) or {}
        user = session_data.get("user") or {}
        user_guid = user.get("user_guid")
        if not user_guid:
            raise VoiceChatConnectionError(
                "The Userbot is not started or session_data.user.user_guid is missing"
            )
        return user_guid

    async def _resolve_voice_chat_id(self) -> str:
        if self.voice_chat_id:
            return self.voice_chat_id

        info = await self.client.get_chat_info(object_guid=self.object_guid)
        chat = info.get("chat", info) if isinstance(info, dict) else {}
        if not isinstance(chat, dict):
            chat = {}
        voice_chat_id = (
            chat.get("group_voice_chat_id")
            or chat.get("channel_voice_chat_id")
            or chat.get("voice_chat_id")
        )
        if voice_chat_id:
            return str(voice_chat_id)

        created = await self.client.create_voice_chat(object_guid=self.object_guid)
        for key in ("group_voice_chat_update", "channel_voice_chat_update"):
            update = created.get(key) if isinstance(created, dict) else None
            if isinstance(update, dict) and update.get("voice_chat_id"):
                return str(update["voice_chat_id"])

        voice_chat_id = self._find_value(created, "voice_chat_id")
        if voice_chat_id:
            return str(voice_chat_id)
        raise VoiceChatConnectionError(
            "Rubika did not return a voice_chat_id when creating the voice chat"
        )

    @classmethod
    def _find_value(cls, value: Any, key: str) -> Any:
        if isinstance(value, dict):
            if key in value and value[key]:
                return value[key]
            for item in value.values():
                found = cls._find_value(item, key)
                if found:
                    return found
        elif isinstance(value, (list, tuple)):
            for item in value:
                found = cls._find_value(item, key)
                if found:
                    return found
        return None

    def _start_heartbeat(self) -> None:
        if self._heartbeat_task is None or self._heartbeat_task.done():
            self._heartbeat_task = asyncio.create_task(self._keep_alive())

    async def _keep_alive(self) -> None:
        while self._pc is not None and self._pc.connectionState not in ("closed", "failed"):
            try:
                if self.player is not None and self.player.state is PlayerState.PLAYING:
                    await self.client.send_voice_chat_activity(
                        object_guid=self.object_guid,
                        voice_chat_id=self.voice_chat_id,
                        activity="Speaking",
                        participant_object_guid=self._user_guid,
                    )
                await self.client.get_voice_chat_updates(
                    object_guid=self.object_guid,
                    voice_chat_id=self.voice_chat_id,
                )
            except asyncio.CancelledError:
                raise
            except Exception:
                logger = getattr(self.client, "logger", None)
                if logger is not None:
                    logger.warning(
                        "Voice Chat heartbeat failed for %s",
                        self.object_guid,
                        exc_info=True,
                    )
            await asyncio.sleep(8)

    async def _cancel_heartbeat(self) -> None:
        task = self._heartbeat_task
        self._heartbeat_task = None
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def close(self, *, leave: bool = True) -> None:
        async with self._lock:
            player = self.player
            self.player = None
            pc = self._pc
            self._pc = None
            self._sender = None
            was_joined = self._joined
            self._joined = False

            try:
                if player is not None:
                    await player.stop()
            finally:
                try:
                    await self._cancel_heartbeat()
                finally:
                    try:
                        if pc is not None and pc.connectionState != "closed":
                            await pc.close()
                    finally:
                        if leave and was_joined and self.voice_chat_id:
                            try:
                                await self.client.leave_voice_chat(
                                    object_guid=self.object_guid,
                                    voice_chat_id=self.voice_chat_id,
                                )
                            except Exception:
                                logger = getattr(self.client, "logger", None)
                                if logger is not None:
                                    logger.warning(
                                        "Could not leave voice chat %s cleanly",
                                        self.object_guid,
                                        exc_info=True,
                                    )

    async def discard(self) -> None:
        voice_chat_id = self.voice_chat_id
        await self.close(leave=False)
        if voice_chat_id:
            await self.client.discard_voice_chat(
                object_guid=self.object_guid,
                voice_chat_id=voice_chat_id,
            )
        self.voice_chat_id = None

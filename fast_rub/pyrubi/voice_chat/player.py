from __future__ import annotations

import asyncio
import inspect
from enum import Enum
from typing import Any, Callable

from .errors import VoiceChatDependencyError, VoiceChatStateError


class PlayerState(str, Enum):
    PREPARING = "preparing"
    PLAYING = "playing"
    PAUSED = "paused"
    STOPPED = "stopped"
    ENDED = "ended"
    FAILED = "failed"


def create_controlled_audio_track(source_track: Any, volume: float = 1.0) -> Any:
    """Wrap an aiortc audio track with pause/resume and software volume control."""
    try:
        from aiortc import MediaStreamTrack
    except ImportError as error:
        raise VoiceChatDependencyError(
            "Voice Chat playback requires aiortc. Install it with "
            "`pip install 'fastrub[userbot,userbot-rtc]'`."
        ) from error

    class ControlledAudioTrack(MediaStreamTrack):
        kind = "audio"

        def __init__(self, source: Any, initial_volume: float) -> None:
            super().__init__()
            self._source = source
            self._volume = initial_volume
            self._resumed = asyncio.Event()
            self._resumed.set()

        async def recv(self) -> Any:
            await self._resumed.wait()
            if self.readyState != "live":
                from aiortc.mediastreams import MediaStreamError
                raise MediaStreamError
            frame = await self._source.recv()
            return self._apply_volume(frame)

        def pause(self) -> None:
            self._resumed.clear()

        def resume(self) -> None:
            self._resumed.set()

        def set_volume(self, volume: float) -> None:
            self._volume = volume

        def _apply_volume(self, frame: Any) -> Any:
            if self._volume == 1.0:
                return frame

            try:
                import numpy as np
            except ImportError as error:
                raise VoiceChatDependencyError(
                    "Changing playback volume requires NumPy, which is normally "
                    "installed with aiortc/PyAV."
                ) from error

            from av import AudioFrame

            samples = frame.to_ndarray()
            if samples.dtype.kind in "iu":
                limits = np.iinfo(samples.dtype)
                adjusted = np.clip(
                    samples.astype(np.float64) * self._volume,
                    limits.min,
                    limits.max,
                ).astype(samples.dtype)
            else:
                adjusted = np.clip(samples * self._volume, -1.0, 1.0)

            result = AudioFrame.from_ndarray(
                adjusted,
                format=frame.format.name,
                layout=frame.layout.name,
            )
            result.sample_rate = frame.sample_rate
            result.pts = frame.pts
            result.time_base = frame.time_base
            return result

        def stop(self) -> None:
            if self.readyState == "ended":
                return
            self._resumed.set()
            try:
                self._source.stop()
            finally:
                super().stop()

    return ControlledAudioTrack(source_track, volume)


class PlayerTimeline:
    """Schedules player operations relative to the moment an action is added."""

    def __init__(self, player: "VoiceChatPlayer") -> None:
        self._player = player
        self._tasks: set[asyncio.Task[Any]] = set()

    def at(self, seconds: float) -> "TimelinePoint":
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
            raise TypeError("seconds must be a number")
        if seconds < 0:
            raise ValueError("seconds must be greater than or equal to zero")
        return TimelinePoint(self, float(seconds))

    def _schedule(self, seconds: float, callback: Callable[..., Any], *args: Any) -> asyncio.Task[Any]:
        async def run() -> Any:
            await asyncio.sleep(seconds)
            if self._player.state in (PlayerState.STOPPED, PlayerState.ENDED, PlayerState.FAILED):
                return None
            result = callback(*args)
            if inspect.isawaitable(result):
                return await result
            return result

        task = asyncio.create_task(run())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    async def cancel(self) -> None:
        current = asyncio.current_task()
        tasks = tuple(task for task in self._tasks if task is not current)
        self._tasks.difference_update(tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)


class TimelinePoint:
    def __init__(self, timeline: PlayerTimeline, seconds: float) -> None:
        self._timeline = timeline
        self._seconds = seconds

    def set_volume(self, volume: float) -> asyncio.Task[Any]:
        return self._timeline._schedule(self._seconds, self._timeline._player.set_volume, volume)

    def pause(self) -> asyncio.Task[Any]:
        return self._timeline._schedule(self._seconds, self._timeline._player.pause)

    def resume(self) -> asyncio.Task[Any]:
        return self._timeline._schedule(self._seconds, self._timeline._player.resume)

    def stop(self) -> asyncio.Task[Any]:
        return self._timeline._schedule(self._seconds, self._timeline._player.stop)


class VoiceChatPlayer:
    """Controls one audio source sent through a voice-chat session."""

    _EVENTS = {"ended", "paused", "resumed", "stopped", "volume_changed"}

    def __init__(
        self,
        session: Any,
        source: str,
        media_player: Any,
        source_track: Any,
        track: Any,
        volume: float = 1.0,
    ) -> None:
        self.session = session
        self.source = source
        self._media_player = media_player
        self._source_track = source_track
        self._track = track
        self.volume = volume
        self.state = PlayerState.PLAYING
        self.timeline = PlayerTimeline(self)
        self._listeners: dict[str, list[Callable[..., Any]]] = {name: [] for name in self._EVENTS}
        self._loop = asyncio.get_running_loop()
        self._ended_callback = self._on_source_ended

        event_on = getattr(source_track, "on", None)
        if callable(event_on):
            try:
                event_on("ended", self._ended_callback)
            except (TypeError, RuntimeError):
                pass

    @property
    def is_playing(self) -> bool:
        return self.state is PlayerState.PLAYING

    def on(self, event: str, callback: Callable[..., Any]) -> Callable[..., Any]:
        if event not in self._EVENTS:
            raise ValueError(f"Unsupported player event: {event!r}")
        if not callable(callback):
            raise TypeError("callback must be callable")
        self._listeners[event].append(callback)
        return callback

    def off(self, event: str, callback: Callable[..., Any]) -> None:
        if event not in self._EVENTS:
            raise ValueError(f"Unsupported player event: {event!r}")
        try:
            self._listeners[event].remove(callback)
        except ValueError:
            pass

    async def _emit(self, event: str) -> None:
        for callback in tuple(self._listeners[event]):
            try:
                result = callback(self)
                if inspect.isawaitable(result):
                    await result
            except Exception:
                logger = getattr(self.session.client, "logger", None)
                if logger is not None:
                    logger.exception("Voice Chat player '%s' event handler failed", event)

    def _on_source_ended(self, *_: Any) -> None:
        try:
            self._loop.call_soon_threadsafe(
                lambda: asyncio.create_task(self._mark_ended())
            )
        except RuntimeError:
            pass

    async def _mark_ended(self) -> None:
        if self.state not in (PlayerState.PLAYING, PlayerState.PAUSED):
            return
        self.state = PlayerState.ENDED
        await self.timeline.cancel()
        self._track.stop()
        await self._emit("ended")

    async def set_volume(self, volume: float) -> None:
        if isinstance(volume, bool) or not isinstance(volume, (int, float)):
            raise TypeError("volume must be a number between 0.0 and 1.0")
        if not 0.0 <= volume <= 1.0:
            raise ValueError("volume must be between 0.0 and 1.0")
        if self.state in (PlayerState.STOPPED, PlayerState.ENDED, PlayerState.FAILED):
            raise VoiceChatStateError("Cannot change the volume of an inactive player")
        self._track.set_volume(float(volume))
        self.volume = float(volume)
        await self._emit("volume_changed")

    async def pause(self) -> None:
        if self.state is PlayerState.PAUSED:
            return
        if self.state is not PlayerState.PLAYING:
            raise VoiceChatStateError("Only a playing source can be paused")
        self._track.pause()
        self.state = PlayerState.PAUSED
        await self._emit("paused")

    async def resume(self) -> None:
        if self.state is PlayerState.PLAYING:
            return
        if self.state is not PlayerState.PAUSED:
            raise VoiceChatStateError("Only a paused source can be resumed")
        self._track.resume()
        self.state = PlayerState.PLAYING
        await self._emit("resumed")

    async def stop(self) -> None:
        if self.state in (PlayerState.STOPPED, PlayerState.ENDED):
            return
        await self.timeline.cancel()
        self.state = PlayerState.STOPPED
        self._track.stop()
        await self._emit("stopped")

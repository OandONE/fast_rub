from __future__ import annotations

import asyncio
import inspect
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from enum import Enum
from fractions import Fraction
from typing import Any, Callable, Mapping

from ...exceptions.pyrubi import VoiceChatDependencyError, VoiceChatStateError

try:
    from aiortc import MediaStreamTrack as _MediaStreamTrack
except ImportError:
    _MediaStreamTrack = object


class PlayerState(str, Enum):
    PREPARING = "preparing"
    PLAYING = "playing"
    PAUSED = "paused"
    STOPPED = "stopped"
    ENDED = "ended"
    FAILED = "failed"


class AVAudioSourceTrack(_MediaStreamTrack):
    """Audio-only PyAV source with seeking and runtime tempo control."""

    kind = "audio"
    OUTPUT_RATE = 48_000
    OUTPUT_FRAME_SIZE = 960

    def __init__(
        self,
        source: str,
        *,
        format: str | None = None,
        options: Mapping[str, str] | None = None,
        timeout: float | tuple[float, float] | None = None,
        loop: asyncio.AbstractEventLoop,
    ) -> None:
        if _MediaStreamTrack is object:
            raise VoiceChatDependencyError(
                "Voice Chat playback requires aiortc and PyAV. "
                "Install them with: pip install 'fastrub[userbot,userbot-rtc]'."
            )

        try:
            import av
        except ImportError as error:
            raise VoiceChatDependencyError(
                "Voice Chat playback requires PyAV. "
                "Install it with: pip install 'fastrub[userbot,userbot-rtc]'."
            ) from error

        super().__init__()
        self._av = av
        self._loop = loop
        self._executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="fastrub-voice-audio",
        )
        self._control_lock = asyncio.Lock()
        self._container = None
        self._closed = False
        self._speed = 1.0
        self._position = 0.0
        self._output_samples = 0
        self._clock_start: float | None = None
        self._discard_before: float | None = None
        self._pending: deque[tuple[Any, float]] = deque()
        self._eof = False
        self._pipeline_flushed = False
        self._graph = None

        try:
            self._container = av.open(
                file=source,
                mode="r",
                format=format,
                options=dict(options) if options else None,
                timeout=timeout,
            )
            self._stream = next(
                (stream for stream in self._container.streams if stream.type == "audio"),
                None,
            )
            if self._stream is None:
                raise ValueError("The source does not contain an audio stream")

            self._frames = iter(self._container.decode(self._stream))
            self._resampler = self._new_resampler()
            self.duration = self._get_duration()
        except Exception:
            if self._container is not None:
                self._container.close()
            self._executor.shutdown(wait=False, cancel_futures=True)
            raise

    def _get_duration(self) -> float | None:
        duration = getattr(self._container, "duration", None)
        if duration is not None:
            return float(duration) / float(self._av.time_base)

        stream_duration = getattr(self._stream, "duration", None)
        time_base = getattr(self._stream, "time_base", None)
        if stream_duration is not None and time_base is not None:
            return float(stream_duration * time_base)
        return None

    def _new_resampler(self) -> Any:
        return self._av.AudioResampler(
            format="s16",
            layout="stereo",
            rate=self.OUTPUT_RATE,
            frame_size=self.OUTPUT_FRAME_SIZE,
        )

    def _new_tempo_graph(self, speed: float) -> Any:
        if speed == 1.0:
            return None

        try:
            graph = self._av.filter.Graph()
            graph.link_nodes(
                graph.add_abuffer(template=self._stream),
                graph.add("atempo", f"{speed:.6g}"),
                graph.add("abuffersink"),
            ).configure()
            return graph
        except Exception as error:
            raise VoiceChatStateError(
                "The installed FFmpeg/PyAV build cannot create the audio tempo filter"
            ) from error

    def _queue_resampled(self, frame: Any, speed: float) -> None:
        for output in self._resampler.resample(frame):
            output.pts = self._output_samples
            output.time_base = Fraction(1, self.OUTPUT_RATE)
            self._output_samples += output.samples
            self._pending.append((output, speed))

    def _drain_graph(self, speed: float) -> None:
        if self._graph is None:
            return

        while True:
            try:
                frame = self._graph.pull()
            except (self._av.BlockingIOError, self._av.EOFError):
                break
            self._queue_resampled(frame, speed)

    def _trim_to_position(self, frame: Any, target: float) -> Any | None:
        if frame.pts is None or frame.time_base is None:
            return frame

        stream_time_base = self._stream.time_base
        stream_start = getattr(self._stream, "start_time", None)
        media_start = (
            float(stream_start * stream_time_base)
            if stream_start is not None and stream_time_base
            else 0.0
        )
        frame_start = float(frame.pts * frame.time_base)
        frame_duration = frame.samples / frame.sample_rate
        frame_end = frame_start + frame_duration
        target_timestamp = target + media_start
        if frame_end <= target_timestamp:
            return None
        if frame_start >= target_timestamp:
            return frame

        trim_samples = int((target_timestamp - frame_start) * frame.sample_rate)
        if trim_samples <= 0:
            return frame
        if trim_samples >= frame.samples:
            return None

        samples = frame.to_ndarray()
        if frame.format.is_planar:
            samples = samples[..., trim_samples:]
        else:
            channels = len(frame.layout.channels)
            samples = samples[..., trim_samples * channels:]

        trimmed = self._av.AudioFrame.from_ndarray(
            samples,
            format=frame.format.name,
            layout=frame.layout.name,
        )
        trimmed.sample_rate = frame.sample_rate
        trimmed.pts = frame.pts + trim_samples
        trimmed.time_base = frame.time_base
        return trimmed

    def _flush_resampler(self, speed: float) -> None:
        """Queue samples buffered by the current resampler before replacing it."""
        for frame in self._resampler.resample(None):
            frame.pts = self._output_samples
            frame.time_base = Fraction(1, self.OUTPUT_RATE)
            self._output_samples += frame.samples
            self._pending.append((frame, speed))

    def _flush_pipeline(self) -> None:
        if self._graph is not None:
            try:
                self._graph.push(None)
            except (self._av.BlockingIOError, self._av.EOFError):
                pass
            self._drain_graph(self._speed)
            self._graph = None

        self._flush_resampler(self._speed)
        self._pipeline_flushed = True

    def _next_output_frame(self) -> tuple[Any, float] | None:
        while not self._pending:
            if self._closed:
                return None

            if self._eof:
                if not self._pipeline_flushed:
                    self._flush_pipeline()
                if not self._pending:
                    return None
                break

            try:
                frame = next(self._frames)
            except StopIteration:
                self._eof = True
                continue

            if self._discard_before is not None:
                frame = self._trim_to_position(frame, self._discard_before)
                if frame is None:
                    continue
                self._discard_before = None

            if self._graph is None:
                self._queue_resampled(frame, self._speed)
            else:
                self._graph.push(frame)
                self._drain_graph(self._speed)

        return self._pending.popleft()

    async def recv(self) -> Any:
        from aiortc.mediastreams import MediaStreamError

        if self.readyState != "live":
            raise MediaStreamError

        async with self._control_lock:
            if self._closed:
                raise MediaStreamError

            item = await self._loop.run_in_executor(
                self._executor,
                self._next_output_frame,
            )
            if item is None:
                self.stop()
                raise MediaStreamError

            frame, frame_speed = item
            frame_time = float(frame.pts * frame.time_base)
            if self._clock_start is None:
                self._clock_start = time.monotonic() - frame_time
            else:
                wait = self._clock_start + frame_time - time.monotonic()
                if wait > 0:
                    await asyncio.sleep(wait)

            if self._closed or self.readyState != "live":
                raise MediaStreamError

            self._position += (frame.samples / self.OUTPUT_RATE) * frame_speed
            return frame

    @property
    def position(self) -> float:
        return self._position

    @property
    def speed(self) -> float:
        return self._speed

    async def seek(self, position: float) -> None:
        async with self._control_lock:
            if self._closed or self.readyState != "live":
                raise VoiceChatStateError("Cannot seek an inactive audio source")
            await self._loop.run_in_executor(
                self._executor,
                self._seek_sync,
                float(position),
            )

    def _seek_sync(self, position: float) -> None:
        time_base = self._stream.time_base
        if not time_base:
            raise VoiceChatStateError(
                "This source does not expose timestamps required for seeking"
            )

        timestamp = int(position / float(time_base))
        start_time = getattr(self._stream, "start_time", None)
        if start_time is not None:
            timestamp += int(start_time)

        try:
            self._container.seek(
                timestamp,
                stream=self._stream,
                backward=True,
                any_frame=True,
            )
        except Exception as error:
            raise VoiceChatStateError(
                "This audio source is not seekable or the requested seek failed"
            ) from error

        self._frames = iter(self._container.decode(self._stream))
        self._pending.clear()
        self._graph = self._new_tempo_graph(self._speed)
        self._resampler = self._new_resampler()
        self._position = position
        self._output_samples = 0
        self._clock_start = None
        self._discard_before = (
            position + float(start_time * time_base)
            if start_time is not None
            else position
        )
        self._eof = False
        self._pipeline_flushed = False

    async def set_speed(self, speed: float) -> None:
        async with self._control_lock:
            if self._closed or self.readyState != "live":
                raise VoiceChatStateError("Cannot change the speed of an inactive audio source")
            await self._loop.run_in_executor(
                self._executor,
                self._set_speed_sync,
                float(speed),
            )

    def _set_speed_sync(self, speed: float) -> None:
        if speed == self._speed:
            return

        # Prepare replacement processing objects before mutating the active pipeline.
        # PyAV's AudioResampler locks onto the format/layout/rate of its first input.
        # Frames emitted by FFmpeg's atempo filter can use a different format from
        # the decoder frames sent directly at 1.0x, so reusing the old resampler
        # across a speed transition raises "Frame does not match AudioResampler setup".
        new_graph = self._new_tempo_graph(speed)
        new_resampler = self._new_resampler()

        # Drain the old filter and resampler so buffered audio is not lost.
        if self._graph is not None:
            try:
                self._graph.push(None)
            except (self._av.BlockingIOError, self._av.EOFError):
                pass
            self._drain_graph(self._speed)

        self._flush_resampler(self._speed)

        self._speed = speed
        self._graph = new_graph
        self._resampler = new_resampler

    def stop(self) -> None:
        if self.readyState != "ended":
            super().stop()

    async def aclose(self) -> None:
        if self._closed:
            return
        self.stop()
        async with self._control_lock:
            if self._closed:
                return
            self._closed = True
            try:
                await self._loop.run_in_executor(
                    self._executor,
                    self._close_sync,
                )
            finally:
                self._executor.shutdown(wait=False, cancel_futures=True)

    def _close_sync(self) -> None:
        if self._container is not None:
            self._container.close()
            self._container = None


def create_audio_source_track(
    source: str,
    *,
    format: str | None = None,
    options: Mapping[str, str] | None = None,
    timeout: float | tuple[float, float] | None = None,
    loop: asyncio.AbstractEventLoop,
) -> AVAudioSourceTrack:
    """Open a local file, direct URL, playlist or stream as an audio-only track."""
    if options is not None:
        if not isinstance(options, Mapping):
            raise TypeError("options must be a mapping of FFmpeg option strings")
        if any(
            not isinstance(key, str) or not isinstance(value, str)
            for key, value in options.items()
        ):
            raise TypeError("FFmpeg option keys and values must be strings")

    try:
        return AVAudioSourceTrack(
            source,
            format=format,
            options=options,
            timeout=timeout,
            loop=loop,
        )
    except VoiceChatDependencyError:
        raise
    except VoiceChatStateError:
        raise
    except Exception as error:
        from ...exceptions.pyrubi import VoiceChatConnectionError

        raise VoiceChatConnectionError(
            f"Could not open an audio stream from source: {source}"
        ) from error


def create_controlled_audio_track(source_track: Any, volume: float = 1.0) -> Any:
    """Wrap an audio source with pause/resume and software volume control."""
    try:
        from aiortc import MediaStreamTrack
    except ImportError as error:
        raise VoiceChatDependencyError(
            "Voice Chat playback requires aiortc. Install it with "
            "pip install 'fastrub[userbot,userbot-rtc]'."
        ) from error

    class ControlledAudioTrack(MediaStreamTrack):
        kind = "audio"

        def __init__(self, source: Any, initial_volume: float) -> None:
            super().__init__()
            self._source = source
            self._volume = initial_volume
            self._resumed = asyncio.Event()
            self._resumed.set()

        @property
        def position(self) -> float:
            return float(getattr(self._source, "position", 0.0))

        @property
        def duration(self) -> float | None:
            duration = getattr(self._source, "duration", None)
            return float(duration) if duration is not None else None

        @property
        def speed(self) -> float:
            return float(getattr(self._source, "speed", 1.0))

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

        async def seek(self, position: float) -> None:
            await self._source.seek(position)

        async def set_speed(self, speed: float) -> None:
            await self._source.set_speed(speed)

        def _apply_volume(self, frame: Any) -> Any:
            if self._volume == 1.0:
                return frame

            try:
                import numpy as np
            except ImportError as error:
                raise VoiceChatDependencyError(
                    "Changing playback volume requires NumPy. "
                    "Install fastrub[userbot,userbot-rtc]."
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

        async def aclose(self) -> None:
            self.stop()
            close = getattr(self._source, "aclose", None)
            if callable(close):
                await close()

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

    def set_speed(self, speed: float) -> asyncio.Task[Any]:
        return self._timeline._schedule(self._seconds, self._timeline._player.set_speed, speed)

    def seek(self, position: float) -> asyncio.Task[Any]:
        return self._timeline._schedule(self._seconds, self._timeline._player.seek, position)

    def pause(self) -> asyncio.Task[Any]:
        return self._timeline._schedule(self._seconds, self._timeline._player.pause)

    def resume(self) -> asyncio.Task[Any]:
        return self._timeline._schedule(self._seconds, self._timeline._player.resume)

    def stop(self) -> asyncio.Task[Any]:
        return self._timeline._schedule(self._seconds, self._timeline._player.stop)


class VoiceChatPlayer:
    """Controls one audio source sent through a voice-chat session."""

    _EVENTS = {
        "ended",
        "paused",
        "resumed",
        "stopped",
        "volume_changed",
        "seeked",
        "speed_changed",
    }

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
        self._listeners: dict[str, list[Callable[..., Any]]] = {
            name: [] for name in self._EVENTS
        }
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

    @property
    def position(self) -> float:
        return float(getattr(self._track, "position", getattr(self._source_track, "position", 0.0)))

    @property
    def duration(self) -> float | None:
        duration = getattr(self._track, "duration", getattr(self._source_track, "duration", None))
        return float(duration) if duration is not None else None

    @property
    def speed(self) -> float:
        return float(getattr(self._track, "speed", getattr(self._source_track, "speed", 1.0)))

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

    async def _close_track(self) -> None:
        close = getattr(self._track, "aclose", None)
        if callable(close):
            await close()
        else:
            self._track.stop()

    async def _mark_ended(self) -> None:
        if self.state not in (PlayerState.PLAYING, PlayerState.PAUSED):
            return
        self.state = PlayerState.ENDED
        await self.timeline.cancel()
        self._track.stop()
        await self._close_track()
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

    async def seek(self, position: float) -> None:
        if isinstance(position, bool) or not isinstance(position, (int, float)):
            raise TypeError("position must be a non-negative number of seconds")
        if position < 0:
            raise ValueError("position must be greater than or equal to zero")
        if self.duration is not None and position > self.duration:
            raise ValueError("position cannot be greater than the source duration")
        if self.state not in (PlayerState.PLAYING, PlayerState.PAUSED):
            raise VoiceChatStateError("Only an active player can seek")
        await self._track.seek(float(position))
        await self._emit("seeked")

    async def set_speed(self, speed: float) -> None:
        if isinstance(speed, bool) or not isinstance(speed, (int, float)):
            raise TypeError("speed must be a number between 0.5 and 2.0")
        if not 0.5 <= speed <= 2.0:
            raise ValueError("speed must be between 0.5 and 2.0")
        if self.state not in (PlayerState.PLAYING, PlayerState.PAUSED):
            raise VoiceChatStateError("Cannot change the speed of an inactive player")
        await self._track.set_speed(float(speed))
        await self._emit("speed_changed")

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
        await self._close_track()
        await self._emit("stopped")

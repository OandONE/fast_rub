import asyncio
import importlib.util
import sys
import tempfile
import types
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from fast_rub.pyrubi.voice_chat import (
    PlayerState,
    VoiceChatManager,
    VoiceChatPlayer,
    VoiceChatSession,
    VoiceChatStateError,
)
from fast_rub.pyrubi.exceptions import InvalidGuid
from fast_rub.pyrubi import Client


class FakeTrack:
    def __init__(self):
        self.volume = 1.0
        self.paused = False
        self.stopped = False
        self.position = 0.0
        self.duration = 100.0
        self.speed = 1.0

    def set_volume(self, volume):
        self.volume = volume

    async def seek(self, position):
        self.position = position

    async def set_speed(self, speed):
        self.speed = speed

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False

    def stop(self):
        self.stopped = True

    async def aclose(self):
        self.stop()


class FakeSourceTrack:
    def __init__(self):
        self.listeners = {}
        self.position = 0.0
        self.duration = 100.0
        self.speed = 1.0
        self.ended = False

    def on(self, event, callback):
        self.listeners[event] = callback

    def stop(self):
        if self.ended:
            return
        self.ended = True
        callback = self.listeners.get("ended")
        if callback is not None:
            callback()

    async def aclose(self):
        self.stop()


class FakeMediaPlayer:
    pass


class VoiceChatManagerTests(unittest.TestCase):
    def test_client_exposes_one_lazy_manager(self):
        client = Client()
        first = client.voice_chats
        second = client.voice_chats

        self.assertIsInstance(first, VoiceChatManager)
        self.assertIs(first, second)

    def test_sessions_are_cached_per_chat(self):
        manager = VoiceChatManager(object())
        first = manager.for_chat("g0" + "1" * 30)
        second = manager.for_chat("g0" + "1" * 30)
        other = manager.for_chat("c0" + "2" * 30)

        self.assertIs(first, second)
        self.assertIsNot(first, other)
        self.assertEqual(len(manager.sessions), 2)

    def test_invalid_guid_is_rejected(self):
        manager = VoiceChatManager(object())
        with self.assertRaises(ValueError):
            manager.for_chat("u0" + "1" * 30)

    def test_invalid_guid_format_is_rejected(self):
        manager = VoiceChatManager(object())
        with self.assertRaises(InvalidGuid):
            manager.for_chat("g0-not-a-valid-guid")

    def test_voice_chat_id_cannot_change_while_connected(self):
        manager = VoiceChatManager(object())
        session = manager.for_chat("g0" + "1" * 30, voice_chat_id="one")
        session._joined = True
        session._pc = type("PC", (), {"connectionState": "connected"})()

        with self.assertRaises(VoiceChatStateError):
            manager.for_chat(session.object_guid, voice_chat_id="two")


class VoiceChatManagerAsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_close_all_attempts_every_session_and_retains_failures(self):
        class Closeable:
            async def close(self, leave=True):
                self.closed = True

        class Failing:
            async def close(self, leave=True):
                raise OSError("close failed")

        manager = VoiceChatManager(object())
        first_guid = "g0" + "1" * 30
        second_guid = "c0" + "2" * 30
        first = Closeable()
        second = Failing()
        manager._sessions = {first_guid: first, second_guid: second}

        with self.assertRaises(RuntimeError):
            await manager.close_all()

        self.assertTrue(first.closed)
        self.assertNotIn(first_guid, manager.sessions)
        self.assertIs(manager.sessions[second_guid], second)


class VoiceChatSessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_failed_sdp_setup_closes_peer_and_leaves_chat(self):
        class FakeMediaStreamTrack:
            def __init__(self):
                self.readyState = "live"

            def stop(self):
                self.readyState = "ended"

        class Sender:
            def __init__(self, track):
                self.track = track

            def replaceTrack(self, track):
                self.track = track

        peer_connections = []

        class FakePeerConnection:
            def __init__(self):
                self.connectionState = "new"
                self.localDescription = None
                self.closed = False
                self.senders = []
                peer_connections.append(self)

            def addTrack(self, track):
                sender = Sender(track)
                self.senders.append(sender)
                return sender

            def getSenders(self):
                return self.senders

            async def createOffer(self):
                return types.SimpleNamespace(sdp="offer-sdp")

            async def setLocalDescription(self, description):
                self.localDescription = description

            async def setRemoteDescription(self, description):
                raise RuntimeError("invalid remote SDP")

            async def close(self):
                self.closed = True
                self.connectionState = "closed"

        class FakeClient:
            session_data = {"user": {"user_guid": "u0" + "3" * 30}}
            logger = None

            def __init__(self):
                self.left_voice_chats = []

            async def get_chat_info(self, object_guid):
                return {"chat": {"group_voice_chat_id": "voice-chat-1"}}

            async def join_voice_chat(self, **kwargs):
                return {"sdp_answer_data": "answer-sdp"}

            async def set_voice_chat_state(self, **kwargs):
                return {}

            async def leave_voice_chat(self, object_guid, voice_chat_id):
                self.left_voice_chats.append((object_guid, voice_chat_id))

        aiortc = types.ModuleType("aiortc")
        aiortc.__path__ = []
        aiortc.MediaStreamTrack = FakeMediaStreamTrack
        aiortc.RTCPeerConnection = FakePeerConnection
        aiortc.RTCSessionDescription = lambda sdp, type: types.SimpleNamespace(
            sdp=sdp, type=type
        )
        media_streams = types.ModuleType("aiortc.mediastreams")
        media_streams.MediaStreamError = type("MediaStreamError", (Exception,), {})

        client = FakeClient()
        session = VoiceChatSession(client, "g0" + "1" * 30)
        source_track = FakeSourceTrack()

        with patch.dict(
            sys.modules,
            {
                "aiortc": aiortc,
                "aiortc.mediastreams": media_streams,
            },
        ), patch(
            "fast_rub.pyrubi.voice_chat.session.create_audio_source_track",
            return_value=source_track,
        ):
            with self.assertRaisesRegex(RuntimeError, "invalid remote SDP"):
                await session.play("sample.mp3")

        self.assertEqual(
            client.left_voice_chats,
            [("g0" + "1" * 30, "voice-chat-1")],
        )
        self.assertIsNone(session._pc)
        self.assertFalse(session._joined)
        self.assertTrue(peer_connections[0].closed)
        await asyncio.sleep(0.01)


class VoiceChatPlayerTests(unittest.IsolatedAsyncioTestCase):
    def make_player(self):
        session = type("Session", (), {"client": None})()
        track = FakeTrack()
        source_track = FakeSourceTrack()
        player = VoiceChatPlayer(
            session=session,
            source="sample.mp3",
            media_player=FakeMediaPlayer(),
            source_track=source_track,
            track=track,
        )
        return player, track, source_track

    async def test_volume_pause_resume_and_stop(self):
        player, track, _ = self.make_player()

        await player.set_volume(0.7)
        self.assertEqual(track.volume, 0.7)
        self.assertEqual(player.volume, 0.7)

        await player.pause()
        self.assertTrue(track.paused)
        self.assertIs(player.state, PlayerState.PAUSED)

        await player.resume()
        self.assertFalse(track.paused)
        self.assertIs(player.state, PlayerState.PLAYING)

        await player.stop()
        self.assertTrue(track.stopped)
        self.assertIs(player.state, PlayerState.STOPPED)

    async def test_volume_validation(self):
        player, _, _ = self.make_player()

        with self.assertRaises(ValueError):
            await player.set_volume(1.1)

        with self.assertRaises(TypeError):
            await player.set_volume(True)

    async def test_seek_and_speed(self):
        player, track, _ = self.make_player()

        await player.seek(25.0)
        await player.set_speed(2.0)

        self.assertEqual(track.position, 25.0)
        self.assertEqual(track.speed, 2.0)
        self.assertEqual(player.position, 25.0)
        self.assertEqual(player.speed, 2.0)

    async def test_seek_and_speed_validation(self):
        player, _, _ = self.make_player()

        with self.assertRaises(ValueError):
            await player.seek(-1)
        with self.assertRaises(ValueError):
            await player.seek(101)
        with self.assertRaises(TypeError):
            await player.seek(True)
        with self.assertRaises(ValueError):
            await player.set_speed(2.1)
        with self.assertRaises(TypeError):
            await player.set_speed(False)

    async def test_invalid_state_operations_raise(self):
        player, _, _ = self.make_player()
        await player.stop()

        with self.assertRaises(VoiceChatStateError):
            await player.pause()
        with self.assertRaises(VoiceChatStateError):
            await player.seek(1)
        with self.assertRaises(VoiceChatStateError):
            await player.set_speed(1.5)

    async def test_timeline_schedules_volume_change(self):
        player, track, _ = self.make_player()

        task = player.timeline.at(0.01).set_volume(0.4)
        await task
        self.assertEqual(track.volume, 0.4)
        self.assertEqual(player.volume, 0.4)

    async def test_timeline_schedules_seek_and_speed(self):
        player, track, _ = self.make_player()

        seek_task = player.timeline.at(0.01).seek(12.0)
        speed_task = player.timeline.at(0.01).set_speed(1.5)
        await asyncio.gather(seek_task, speed_task)

        self.assertEqual(track.position, 12.0)
        self.assertEqual(track.speed, 1.5)

    async def test_timeline_rejects_negative_delay(self):
        player, _, _ = self.make_player()
        with self.assertRaises(ValueError):
            player.timeline.at(-1)

    async def test_timeline_can_stop_without_cancelling_itself(self):
        player, track, _ = self.make_player()
        task = player.timeline.at(0.01).stop()

        await asyncio.wait_for(task, timeout=1)

        self.assertTrue(track.stopped)
        self.assertIs(player.state, PlayerState.STOPPED)

    async def test_source_end_updates_player_state(self):
        player, track, source_track = self.make_player()
        source_track.listeners["ended"]()

        await asyncio.sleep(0.01)

        self.assertIs(player.state, PlayerState.ENDED)
        self.assertTrue(track.stopped)


@unittest.skipUnless(
    importlib.util.find_spec("av") and importlib.util.find_spec("aiortc"),
    "PyAV and aiortc are optional RTC dependencies",
)
class AVAudioSourceTrackTests(unittest.IsolatedAsyncioTestCase):
    def create_wave_file(self):
        temporary = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        path = Path(temporary.name)
        temporary.close()

        with wave.open(str(path), "wb") as stream:
            stream.setnchannels(2)
            stream.setsampwidth(2)
            stream.setframerate(48_000)
            stream.writeframes(b"\x00\x00\x00\x00" * 96_000)
        self.addCleanup(path.unlink, missing_ok=True)
        return path

    async def test_audio_source_exposes_duration_seek_and_tempo(self):
        from fast_rub.pyrubi.voice_chat.player import create_audio_source_track

        path = self.create_wave_file()
        source = await asyncio.to_thread(
            create_audio_source_track,
            str(path),
            loop=asyncio.get_running_loop(),
        )
        self.addAsyncCleanup(source.aclose)

        self.assertAlmostEqual(source.duration, 2.0, delta=0.05)

        # Exercise transitions between decoder frames and atempo-filter frames.
        # Each transition must replace the format-locked AudioResampler.
        frame = await source.recv()
        self.assertEqual(frame.sample_rate, 48_000)

        for speed in (0.5, 2.0, 1.0, 1.5, 1.0):
            await source.set_speed(speed)
            self.assertEqual(source.speed, speed)
            frame = await source.recv()
            self.assertEqual(frame.sample_rate, 48_000)

        await source.seek(0.75)
        frame = await source.recv()

        self.assertGreaterEqual(source.position, 0.75)
        self.assertEqual(frame.sample_rate, 48_000)


if __name__ == "__main__":
    unittest.main()

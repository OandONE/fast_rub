import asyncio
import sys
import types
import unittest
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

    def set_volume(self, volume):
        self.volume = volume

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False

    def stop(self):
        self.stopped = True


class FakeSourceTrack:
    def __init__(self):
        self.listeners = {}

    def on(self, event, callback):
        self.listeners[event] = callback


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
        class SourceTrack:
            kind = "audio"

            def __init__(self):
                self.listeners = {}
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

        class FakeMediaPlayer:
            def __init__(self, source, decode=True):
                self.audio = SourceTrack()
                self.video = None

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
        contrib = types.ModuleType("aiortc.contrib")
        contrib.__path__ = []
        media = types.ModuleType("aiortc.contrib.media")
        media.MediaPlayer = FakeMediaPlayer

        client = FakeClient()
        session = VoiceChatSession(client, "g0" + "1" * 30)

        with patch.dict(
            sys.modules,
            {
                "aiortc": aiortc,
                "aiortc.contrib": contrib,
                "aiortc.contrib.media": media,
            },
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

    async def test_invalid_state_operations_raise(self):
        player, _, _ = self.make_player()
        await player.stop()

        with self.assertRaises(VoiceChatStateError):
            await player.pause()

    async def test_timeline_schedules_volume_change(self):
        player, track, _ = self.make_player()

        task = player.timeline.at(0.01).set_volume(0.4)
        await task
        self.assertEqual(track.volume, 0.4)
        self.assertEqual(player.volume, 0.4)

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


if __name__ == "__main__":
    unittest.main()

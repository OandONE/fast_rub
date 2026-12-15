import asyncio
import unittest

from fast_rub.pyrubi.voice_chat import (
    PlayerState,
    VoiceChatManager,
    VoiceChatPlayer,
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

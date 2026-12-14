import os
import tempfile
import unittest
from fast_rub.db.session import Session


class SessionPersistenceTests(unittest.IsolatedAsyncioTestCase):
    async def test_session_round_trip_persists_encrypted_token_and_options(self):
        with tempfile.TemporaryDirectory() as directory:
            previous = os.getcwd()
            os.chdir(directory)
            session = None
            reopened = None
            try:
                session = await Session.open(
                    "bot",
                    token="secret-token",
                    user_agent="test-agent",
                    time_out=12,
                    offset_id="next",
                    save_logs=True,
                )
                self.assertEqual(session.token, "secret-token")
                session.offset_id = "new-offset"
                await session.save()
                await session.close()
                session = None

                reopened = await Session.open("bot")
                self.assertEqual(reopened.token, "secret-token")
                self.assertEqual(reopened.offset_id, "new-offset")
                self.assertTrue(reopened.save_logs)
                self.assertEqual(reopened.user_agent, "test-agent")
            finally:
                if session is not None:
                    await session.close()
                if reopened is not None:
                    await reopened.close()
                os.chdir(previous)


if __name__ == "__main__":
    unittest.main()

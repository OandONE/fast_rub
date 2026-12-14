import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace

from fast_rub.pyrubi.sessions.sessions import Sessions


class PyrubiSessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_session_exists_and_loads_json_data(self):
        with tempfile.TemporaryDirectory() as directory:
            session_name = str(Path(directory) / "account")
            client = SimpleNamespace(session=session_name)
            sessions = Sessions(client)
            self.assertFalse(sessions.check_session_exists())

            expected = {"auth": "secret", "user": {"user_id": "u1"}}
            Path(session_name + ".pyrubi").write_text(
                json.dumps(expected), encoding="utf-8"
            )
            self.assertTrue(sessions.check_session_exists())
            self.assertEqual(sessions.load_session_data(), expected)
            self.assertIs(sessions.cheackSessionExists, sessions.check_session_exists)

    async def test_create_session_retries_phone_passkey_and_code_then_persists(self):
        with tempfile.TemporaryDirectory() as directory:
            session_name = str(Path(directory) / "new-account")
            sent = []
            signed = []

            class Client:
                session = session_name

                async def send_code(self, phone_number, pass_key=None):
                    sent.append((phone_number, pass_key))
                    if phone_number == "bad":
                        raise ValueError("invalid phone")
                    if pass_key is None:
                        return {"status": "SendPassKey", "hint_pass_key": "e***"}
                    if pass_key == "wrong":
                        return {"status": "InvalidPassKey", "hint_pass_key": "e***"}
                    return {"status": "OK", "phone_code_hash": "hash"}

                async def sign_in(self, **kwargs):
                    signed.append(kwargs)
                    if len(signed) == 1:
                        return {"status": "InvalidCode"}
                    return {
                        "status": "OK",
                        "private_key": "private",
                        "auth": "encrypted",
                        "user": {"user_id": "u123"},
                    }

            sessions = Sessions(Client())
            inputs = ["bad", "+100000000", "wrong", "correct", "0000", "1234"]
            with patch("builtins.input", side_effect=inputs), patch(
                "fast_rub.pyrubi.crypto.Cryption.decryptRsaOaep",
                return_value="decrypted-auth",
            ):
                result = await sessions.create_session()

            self.assertEqual(result["auth"], "decrypted-auth")
            self.assertEqual(result["private_key"], "private")
            self.assertEqual(sent, [
                ("bad", None),
                ("+100000000", None),
                ("+100000000", "wrong"),
                ("+100000000", "correct"),
            ])
            self.assertEqual(len(signed), 2)
            self.assertEqual(signed[-1]["phone_code_hash"], "hash")
            saved = json.loads(Path(session_name + ".pyrubi").read_text(encoding="utf-8"))
            self.assertEqual(saved, result)
            self.assertTrue(sessions.check_session_exists())


if __name__ == "__main__":
    unittest.main()

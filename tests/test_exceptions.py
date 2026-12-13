import inspect
import tempfile
import unittest
from pathlib import Path

from fast_rub.exceptions import (
    ClientException,
    DataBaseBackupError,
    DataBaseConnectionError,
    DataBaseQueryError,
    FormTimedOut,
    InvalidID,
    PyrubiDownloadError,
    PyrubiTransferError,
    PyrubiUploadError,
    TemplateNotFound,
)
from fast_rub.utils.validation import is_valid_message_id
from fast_rub.db import DataBase


class ExceptionHierarchyTests(unittest.TestCase):
    def test_builtin_exception_compatibility(self):
        self.assertTrue(issubclass(InvalidID, ValueError))
        self.assertTrue(issubclass(DataBaseConnectionError, ConnectionError))
        self.assertTrue(issubclass(FormTimedOut, TimeoutError))
        self.assertTrue(issubclass(TemplateNotFound, FileNotFoundError))
        self.assertTrue(issubclass(PyrubiTransferError, ClientException))
        self.assertTrue(issubclass(PyrubiUploadError, PyrubiTransferError))
        self.assertTrue(issubclass(PyrubiDownloadError, PyrubiTransferError))

        from fast_rub import exceptions as public_exceptions
        self.assertIs(public_exceptions.DataBaseQueryError, DataBaseQueryError)

    def test_message_id_validation_is_shared(self):
        from fast_rub.types.errors import InvalidID as BotAPIError
        from fast_rub.pyrubi.exceptions import ClientException, InvalidMessageId as PyrubiError

        self.assertTrue(issubclass(BotAPIError, ValueError))
        self.assertTrue(issubclass(PyrubiError, ClientException))
        self.assertTrue(is_valid_message_id("1234567890123456789"))
        self.assertFalse(is_valid_message_id("not-a-message-id"))
        from fast_rub.utils import Utils
        from fast_rub.pyrubi.utils import Utils as PyrubiUtils

        with self.assertRaises(BotAPIError):
            Utils.check_message_id_raise("bad")
        with self.assertRaises(PyrubiError):
            PyrubiUtils.check_message_id_raise("bad")
        with self.assertRaises(TypeError):
            Utils.check_message_id_raise(123)
        with self.assertRaises(TypeError):
            PyrubiUtils.check_message_id_raise(123)

    def test_chat_identifier_validation_checks_every_character(self):
        from fast_rub.utils import Utils
        from fast_rub.pyrubi.utils import Utils as PyrubiUtils

        valid_bot_id = "b" + "1" * 31
        invalid_bot_id = "b" + "1" * 30 + "!"
        self.assertTrue(Utils.check_id(valid_bot_id))
        self.assertFalse(Utils.check_id(invalid_bot_id))
        with self.assertRaises(TypeError):
            Utils.check_id_raise(123)

        valid_guid = "g" + "1" * 31
        invalid_guid = "g" + "1" * 30 + "!"
        self.assertTrue(PyrubiUtils.check_guid(valid_guid))
        self.assertFalse(PyrubiUtils.check_guid(invalid_guid))
        with self.assertRaises(TypeError):
            PyrubiUtils.check_guid_raise(123)

    def test_legacy_import_paths_are_same_classes(self):
        from fast_rub.db.exceptions import DataBaseQueryError as LegacyQueryError
        from fast_rub.core.forms import FormTimedOut as LegacyFormTimedOut
        from fast_rub.utils.template.exceptions import TemplateNotFound as LegacyTemplateNotFound
        from fast_rub.pyrubi.exceptions import InvalidMessageId as LegacyPyrubiMessageId
        from fast_rub.exceptions import PyrubiInvalidMessageId

        self.assertIs(LegacyQueryError, DataBaseQueryError)
        self.assertIs(LegacyFormTimedOut, FormTimedOut)
        self.assertIs(LegacyTemplateNotFound, TemplateNotFound)
        self.assertIs(LegacyPyrubiMessageId, PyrubiInvalidMessageId)


class DatabaseExceptionTests(unittest.IsolatedAsyncioTestCase):
    async def test_database_errors_raise_by_default(self):
        self.assertNotIn("raise_errors", inspect.signature(DataBase).parameters)

        with tempfile.TemporaryDirectory() as directory:
            db = DataBase(str(Path(directory) / "test.sqlite"))
            try:
                with self.assertRaises(DataBaseQueryError) as raised:
                    await db.find("missing_table", "id")
                self.assertIsNotNone(raised.exception.__cause__)

                with self.assertRaises(DataBaseBackupError):
                    await db.restore(str(Path(directory) / "missing-backup.sqlite"))
            finally:
                await db.close()


if __name__ == "__main__":
    unittest.main()

import tempfile
import unittest
from pathlib import Path
from fast_rub.db import DataBase
from fast_rub.exceptions import DataBaseBackupError

class DatabaseBackupRestoreTests(unittest.IsolatedAsyncioTestCase):
    async def test_backup_and_restore_recover_previous_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            db = DataBase(str(root / "main.db"), journal_mode="DELETE")
            try:
                await db.start({"t": {"id": "INTEGER PRIMARY KEY", "value": "TEXT"}})
                await db.write("t", {"id": 1, "value": "before"})
                backup = await db.backup(str(root / "backup.db"))
                await db.update("t", {"value": "after"}, {"id": 1})
                self.assertTrue(await db.restore(backup))
                self.assertEqual(await db.find("t", "value", {"id": 1}), "before")
            finally:
                await db.close()

    async def test_missing_backup_raises_typed_error(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DataBase(str(Path(directory) / "main.db"), journal_mode="DELETE")
            try:
                with self.assertRaises(DataBaseBackupError):
                    await db.restore(str(Path(directory) / "nope.db"))
            finally:
                await db.close()

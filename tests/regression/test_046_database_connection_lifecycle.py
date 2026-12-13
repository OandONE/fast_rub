import tempfile
import unittest
from pathlib import Path
from fast_rub.db import DataBase

class DatabaseConnectionLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_database_can_open_use_close_and_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DataBase(str(Path(directory) / "data.sqlite"), journal_mode="DELETE")
            await db.start({"items": {"id": "INTEGER PRIMARY KEY", "value": "TEXT"}})
            await db.write("items", {"id": 1, "value": "first"})
            await db.close()
            self.assertEqual(await db.find("items", "value", {"id": 1}), "first")
            await db.close()

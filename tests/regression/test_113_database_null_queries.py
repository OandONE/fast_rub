import tempfile
import unittest
from pathlib import Path
from fast_rub.db import DataBase

class DatabaseNullQueryTests(unittest.IsolatedAsyncioTestCase):
    async def test_null_values_use_is_null_semantics(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DataBase(str(Path(directory) / "null.db"), journal_mode="DELETE")
            try:
                await db.start({"items": {"id": "INTEGER PRIMARY KEY", "label": "TEXT"}})
                await db.write("items", {"id": 1, "label": None})
                self.assertTrue(await db.exists("items", {"label": None}))
                self.assertEqual(await db.find("items", "id", {"label": None}), 1)
            finally:
                await db.close()

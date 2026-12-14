import tempfile
import unittest
from pathlib import Path
from fast_rub.db import DataBase

class DatabaseSchemaMigrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_start_adds_missing_columns_without_dropping_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DataBase(str(Path(directory) / "migrate.db"), journal_mode="DELETE")
            try:
                await db.start({"users": {"id": "INTEGER PRIMARY KEY", "name": "TEXT"}})
                await db.write("users", {"id": 1, "name": "Ada"})
                await db.start({"users": {"id": "INTEGER PRIMARY KEY", "name": "TEXT", "city": "TEXT"}})
                self.assertEqual(await db.find("users", "name", {"id": 1}), "Ada")
                self.assertIsNone(await db.find("users", "city", {"id": 1}))
            finally:
                await db.close()

    async def test_add_column_returns_false_when_column_already_exists(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DataBase(str(Path(directory) / "columns.db"), journal_mode="DELETE")
            try:
                await db.start({"t": {"id": "INTEGER PRIMARY KEY"}})
                self.assertTrue(await db.add_column_if_not_exists("t", "name", "TEXT"))
                self.assertFalse(await db.add_column_if_not_exists("t", "name", "TEXT"))
            finally:
                await db.close()

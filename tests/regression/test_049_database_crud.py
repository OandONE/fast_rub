import tempfile
import unittest
from pathlib import Path
from fast_rub.db import DataBase

class DatabaseCrudTests(unittest.IsolatedAsyncioTestCase):
    async def test_insert_select_update_increment_delete_and_exists(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DataBase(str(Path(directory) / "crud.db"), journal_mode="DELETE")
            try:
                await db.start({"users": {"id": "INTEGER PRIMARY KEY", "name": "TEXT", "score": "INTEGER DEFAULT 0"}})
                self.assertTrue(await db.write("users", {"id": 1, "name": "Ada", "score": 2}))
                self.assertEqual(await db.find("users", "name", {"id": 1}), "Ada")
                self.assertTrue(await db.exists("users", {"name": "Ada"}))
                self.assertFalse(await db.exists("users", {"name": "missing"}))
                self.assertTrue(await db.update("users", {"name": "Grace"}, {"id": 1}))
                self.assertTrue(await db.increment("users", "score", {"id": 1}, 3))
                self.assertEqual(await db.find("users", "score", {"id": 1}), 5)
                self.assertTrue(await db.delete("users", {"id": 1}))
                self.assertEqual(await db.len_rows("users"), 0)
            finally:
                await db.close()

    async def test_invalid_write_and_unbounded_update_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DataBase(str(Path(directory) / "args.db"), journal_mode="DELETE")
            try:
                await db.start({"users": {"id": "INTEGER PRIMARY KEY", "name": "TEXT"}})
                with self.assertRaises(ValueError):
                    await db.write("users", {})
                with self.assertRaises(ValueError):
                    await db.update("users", {"name": "x"}, {})
                with self.assertRaises(ValueError):
                    await db.increment("users", "id", {}, 1)
            finally:
                await db.close()

import tempfile
import unittest
from pathlib import Path
from fast_rub.db import DataBase

class DatabaseProjectionPaginationTests(unittest.IsolatedAsyncioTestCase):
    async def test_projection_order_limit_and_offset(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DataBase(str(Path(directory) / "page.db"), journal_mode="DELETE")
            try:
                await db.start({"items": {"id": "INTEGER PRIMARY KEY", "label": "TEXT"}})
                for i in range(5):
                    await db.write("items", {"id": i, "label": f"v{i}"})
                page = await db.find_all("items", "id, label", order_by="id DESC", limit=2, offset=1)
                self.assertEqual(page, [(3, "v3"), (2, "v2")])
            finally:
                await db.close()

    async def test_invalid_projection_and_negative_pagination_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DataBase(str(Path(directory) / "bad-page.db"), journal_mode="DELETE")
            try:
                await db.start({"items": {"id": "INTEGER PRIMARY KEY"}})
                with self.assertRaises(ValueError):
                    await db.find_all("items", "id; DROP TABLE items")
                with self.assertRaises(ValueError):
                    await db.find_all("items", limit=-1)
            finally:
                await db.close()

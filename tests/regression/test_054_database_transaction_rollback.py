import tempfile
import unittest
from pathlib import Path
from fast_rub.db import DataBase

class DatabaseTransactionRollbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_connection_context_rolls_back_failed_transaction(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DataBase(str(Path(directory) / "rollback.db"), journal_mode="DELETE")
            try:
                await db.start({"items": {"id": "INTEGER PRIMARY KEY", "value": "TEXT"}})
                with self.assertRaises(RuntimeError):
                    async with db._connection() as conn:
                        await db._execute(conn, "INSERT INTO items (id, value) VALUES (?, ?)", (1, "temporary"))
                        raise RuntimeError("abort")
                self.assertEqual(await db.len_rows("items"), 0)
            finally:
                await db.close()

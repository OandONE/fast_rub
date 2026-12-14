import tempfile
import unittest
from pathlib import Path
from fast_rub.db import DataBase
from fast_rub.exceptions import DataBaseQueryError

class DatabaseQueryErrorTests(unittest.IsolatedAsyncioTestCase):
    async def test_sqlite_errors_are_wrapped_and_keep_cause(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DataBase(str(Path(directory) / "errors.db"), journal_mode="DELETE")
            try:
                with self.assertRaises(DataBaseQueryError) as error:
                    await db.find("missing_table", "id")
                self.assertIsNotNone(error.exception.__cause__)
            finally:
                await db.close()

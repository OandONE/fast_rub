import tempfile
import unittest
from pathlib import Path
from fast_rub.db import DataBase

class DatabaseAggregateTests(unittest.IsolatedAsyncioTestCase):
    async def test_count_distinct_top_n_and_most_frequent(self):
        with tempfile.TemporaryDirectory() as directory:
            db = DataBase(str(Path(directory) / "aggregate.db"), journal_mode="DELETE")
            try:
                await db.start({"events": {"id": "INTEGER PRIMARY KEY", "kind": "TEXT", "owner": "TEXT"}})
                for i, kind, owner in ((1, "a", "x"), (2, "a", "y"), (3, "b", "x")):
                    await db.write("events", {"id": i, "kind": kind, "owner": owner})
                self.assertEqual(await db.count_where("events", "id >= ?", [2]), 2)
                self.assertEqual(set(await db.find_distinct("events", "kind")), {"a", "b"})
                self.assertEqual(await db.find_top_n("events", "kind", n=1), [{"kind": "a", "count": 2}])
                self.assertEqual(await db.most_frequent("events", "owner"), "x")
            finally:
                await db.close()

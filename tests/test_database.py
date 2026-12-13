import tempfile
import unittest
from pathlib import Path

from fast_rub.db import DataBase
from fast_rub.exceptions import DataBaseBackupError


class DataBaseTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.db = DataBase(str(self.root / "test.sqlite3"), journal_mode="DELETE")
        await self.db.start({
            "users": {
                "id": "INTEGER PRIMARY KEY",
                "name": "TEXT NOT NULL",
                "score": "INTEGER NOT NULL DEFAULT 0",
            }
        })

    async def asyncTearDown(self):
        await self.db.close()
        self.temp_dir.cleanup()

    async def test_crud_and_parameterized_values(self):
        self.assertTrue(await self.db.write(
            "users", {"id": 1, "name": "O'Reilly", "score": 5}
        ))
        self.assertTrue(await self.db.write(
            "users", {"id": 2, "name": "Alice", "score": 9}
        ))

        self.assertEqual(
            await self.db.find("users", "name", {"id": 1}),
            "O'Reilly",
        )
        self.assertTrue(await self.db.exists("users", {"name": "Alice"}))
        self.assertFalse(await self.db.exists("users", {"name": "missing"}))
        self.assertEqual(await self.db.len_rows("users"), 2)

        self.assertTrue(await self.db.update(
            "users", {"name": "Updated"}, {"id": 1}
        ))
        self.assertTrue(await self.db.increment(
            "users", "score", {"id": 1}, amount=3
        ))
        self.assertEqual(
            await self.db.find("users", "score", {"id": 1}),
            8,
        )

        rows = await self.db.find_all(
            "users", "id, name, score", order_by="score DESC"
        )
        self.assertEqual(rows[0], (2, "Alice", 9))
        self.assertEqual(rows[1], (1, "Updated", 8))

        self.assertTrue(await self.db.delete("users", {"id": 2}))
        self.assertEqual(await self.db.len_rows("users"), 1)

    async def test_aggregate_and_distinct_queries(self):
        for row in (
            {"id": 1, "name": "A", "score": 10},
            {"id": 2, "name": "A", "score": 20},
            {"id": 3, "name": "B", "score": 30},
        ):
            await self.db.write("users", row)

        self.assertEqual(await self.db.count_where(
            "users", "score >= ?", [20]
        ), 2)
        self.assertEqual(
            sorted(await self.db.find_distinct("users", "name")),
            ["A", "B"],
        )
        self.assertEqual(
            await self.db.find_top_n("users", "name", n=1),
            [{"name": "A", "count": 2}],
        )
        self.assertEqual(await self.db.most_frequent("users", "name"), "A")

    async def test_schema_can_be_extended_without_dropping_data(self):
        await self.db.write("users", {"id": 1, "name": "Ada", "score": 7})
        await self.db.start({
            "users": {
                "id": "INTEGER PRIMARY KEY",
                "name": "TEXT NOT NULL",
                "score": "INTEGER NOT NULL DEFAULT 0",
                "city": "TEXT",
            }
        })
        self.assertTrue(await self.db.add_column_if_not_exists(
            "users", "country", "TEXT", default="'Unknown'"
        ))
        self.assertFalse(await self.db.add_column_if_not_exists(
            "users", "country", "TEXT"
        ))
        self.assertEqual(
            await self.db.find("users", "name", {"id": 1}),
            "Ada",
        )
        self.assertEqual(
            await self.db.find("users", "country", {"id": 1}),
            "Unknown",
        )

    async def test_backup_and_restore(self):
        await self.db.write("users", {"id": 1, "name": "Before", "score": 1})
        backup_path = self.root / "backup.sqlite3"
        self.assertEqual(
            await self.db.backup(str(backup_path)),
            str(backup_path),
        )

        await self.db.update("users", {"name": "After"}, {"id": 1})
        self.assertEqual(
            await self.db.find("users", "name", {"id": 1}),
            "After",
        )
        self.assertTrue(await self.db.restore(str(backup_path)))
        self.assertEqual(
            await self.db.find("users", "name", {"id": 1}),
            "Before",
        )

    async def test_invalid_queries_are_rejected_before_execution(self):
        with self.assertRaises(ValueError):
            DataBase._identifier("users; DROP TABLE users")
        with self.assertRaises(ValueError):
            await self.db.find_all(
                "users", order_by="id DESC; DROP TABLE users"
            )
        with self.assertRaises(ValueError):
            await self.db.update("users", {"name": "unsafe"}, {})
        with self.assertRaises(ValueError):
            await self.db.write(
                "users; DROP TABLE users",
                {"id": 1, "name": "bad", "score": 0},
            )

    async def test_restore_rejects_missing_backup(self):
        with self.assertRaises(DataBaseBackupError):
            await self.db.restore(str(self.root / "missing.sqlite3"))


if __name__ == "__main__":
    unittest.main()

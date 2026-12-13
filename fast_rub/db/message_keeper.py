import json
import asyncio
from typing import Any
from .database import DataBase
from ..types.update import Message

SUFFIX = "db.faru"


class MessageKeeper:
    """کلاس مدیریت ذخیره‌سازی و بازیابی پیام‌ها با محدودیت تعداد (Async) - با DataBase"""

    def __init__(self, db_path: str, number_keeper: int):
        self.db_path = self._make_path(db_path)
        self.number_keeper = number_keeper
        if number_keeper < 0:
            raise ValueError("number_keeper must be >= 0")
        self._db: DataBase | None = None
        self._db_lock = asyncio.Lock()

    def _make_path(self, name: str) -> str:
        return f"{name}.{SUFFIX}"

    async def _get_db(self) -> DataBase:
        """Return the lazily-created database, initializing it exactly once."""
        async with self._db_lock:
            if self._db is not None:
                return self._db
            db = DataBase(self.db_path)
            try:
                await db.start(tables={
                    "message_storage": {
                        "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                        "chat_id": "TEXT NOT NULL",
                        "message_id": "TEXT NOT NULL",
                        "data": "TEXT NOT NULL",
                        "created_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
                    }
                })
                async with db._connection() as conn:
                    await db._execute(
                        conn,
                        "CREATE INDEX IF NOT EXISTS idx_message_lookup ON message_storage (chat_id, message_id)",
                    )
                    await db._execute(
                        conn,
                        "CREATE INDEX IF NOT EXISTS idx_created_at ON message_storage (created_at, id)",
                    )
                    await conn.commit()
            except Exception:
                await db.close()
                raise
            self._db = db
            return db

    @staticmethod
    def _make_json_serializable(obj):
        """تبدیل آبجکت‌های غیرقابل سریالایز به نوع قابل تبدیل به JSON"""
        if isinstance(obj, dict):
            return {key: MessageKeeper._make_json_serializable(value) for key, value in obj.items()}
        elif hasattr(obj, "model_dump") and callable(obj.model_dump):
            return MessageKeeper._make_json_serializable(obj.model_dump())
        elif hasattr(obj, "dict") and callable(obj.dict):
            return MessageKeeper._make_json_serializable(obj.dict())
        elif hasattr(obj, "_asdict") and callable(obj._asdict):
            return MessageKeeper._make_json_serializable(obj._asdict())
        elif isinstance(obj, (list, tuple)):
            return [MessageKeeper._make_json_serializable(item) for item in obj]
        elif hasattr(obj, 'slots'):
            result = {}
            for slot in obj.slots:
                if hasattr(obj, slot):
                    result[slot] = MessageKeeper._make_json_serializable(getattr(obj, slot))
            return result
        elif isinstance(obj, (str, int, float, bool, type(None))):
            return obj
        else:
            try:
                return str(obj)
            except:
                return repr(obj)

    async def _enforce_limit(self):
        """Trim oldest messages atomically to the configured global limit"""
        db = await self._get_db()
        async with db._connection() as conn:
            await db._execute(conn, "BEGIN IMMEDIATE")
            await db._execute(
                conn,
                "DELETE FROM message_storage WHERE id NOT IN ("
                "SELECT id FROM message_storage ORDER BY created_at DESC, id DESC LIMIT ?)",
                (self.number_keeper,),
            )
            await conn.commit()

    async def append(self, message: Message) -> int:
        """Store a message and enforce the limit in the same transaction"""
        db = await self._get_db()
        chat_id = message.chat_id
        message_id = message.new_message.message_id
        raw_data = self._make_json_serializable(message.raw_data)
        json_data = json.dumps(raw_data, ensure_ascii=False, separators=(",", ":"))

        async with db._connection() as conn:
            await db._execute(conn, "BEGIN IMMEDIATE")
            cursor = await conn.execute(
                "INSERT INTO message_storage (chat_id, message_id, data) VALUES (?, ?, ?)",
                (chat_id, message_id, json_data),
            )
            row_id = cursor.lastrowid
            await cursor.close()
            await db._execute(
                conn,
                "DELETE FROM message_storage WHERE id NOT IN ("
                "SELECT id FROM message_storage ORDER BY created_at DESC, id DESC LIMIT ?)",
                (self.number_keeper,),
            )
            await conn.commit()
        return int(row_id or 0)

    async def find_message(self, chat_id: str, message_id: str) -> dict[str, Any] | None:
        """جستجوی پیام بر اساس chat_id و message_id"""
        db = await self._get_db()
        result = await db.find("message_storage", "data", {
            "chat_id": chat_id,
            "message_id": message_id,
        })
        if result:
            return json.loads(result if isinstance(result, str) else result[0])
        return None

    async def find_all_messages(self, chat_id: str) -> list[dict[str, Any]]:
        """دریافت تمام پیام‌های یک چت"""
        db = await self._get_db()
        rows = await db.find_all("message_storage", "data", {"chat_id": chat_id})
        return [json.loads(row[0]) for row in rows]

    async def find_recent_messages(self, chat_id: str, limit: int = 10) -> list[dict[str, Any]]:
        """دریافت آخرین پیام‌های یک چت"""
        db = await self._get_db()
        rows = await db.find_all(
            "message_storage",
            "data",
            {"chat_id": chat_id},
            order_by="created_at DESC, id DESC",
            limit=limit,
        )
        return [json.loads(row[0]) for row in rows]

    async def delete_message(self, chat_id: str, message_id: str) -> bool:
        """حذف یک پیام خاص"""
        db = await self._get_db()
        return await db.delete("message_storage", {
            "chat_id": chat_id,
            "message_id": message_id,
        })

    async def count_messages(self, chat_id: str | None = None) -> int:
        """شمارش تعداد پیام‌ها"""
        db = await self._get_db()
        if chat_id is not None:
            return await db.len_rows("message_storage", {"chat_id": chat_id})
        return await db.len_rows("message_storage")

    async def get_limit(self) -> int:
        """دریافت محدودیت تعداد پیام‌ها"""
        return self.number_keeper

    async def set_limit(self, new_limit: int):
        """تغییر محدودیت تعداد پیام‌ها"""
        if not isinstance(new_limit, int) or new_limit < 0:
            raise ValueError("new_limit must be a non-negative integer")
        self.number_keeper = new_limit
        await self._enforce_limit()

    async def clear_chat(self, chat_id: str) -> int:
        """حذف تمام پیام‌های یک چت"""
        db = await self._get_db()
        async with db._connection() as conn:
            await db._execute(conn, "BEGIN IMMEDIATE")
            cursor = await conn.execute(
                "SELECT COUNT(*) FROM message_storage WHERE chat_id = ?", (chat_id,)
            )
            row = await cursor.fetchone(); await cursor.close()
            await db._execute(conn, "DELETE FROM message_storage WHERE chat_id = ?", (chat_id,))
            await conn.commit()
        return int(row[0]) if row else 0

    async def clear_all(self) -> int:
        """حذف تمام پیام‌ها"""
        db = await self._get_db()
        async with db._connection() as conn:
            await db._execute(conn, "BEGIN IMMEDIATE")
            cursor = await conn.execute("SELECT COUNT(*) FROM message_storage")
            row = await cursor.fetchone(); await cursor.close()
            await db._execute(conn, "DELETE FROM message_storage")
            await conn.commit()
        return int(row[0]) if row else 0

    async def close(self):
        """Close the managed database connection"""
        async with self._db_lock:
            db, self._db = self._db, None
        if db is not None:
            await db.close()

    async def __aenter__(self):
        await self._get_db()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

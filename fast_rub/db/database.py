"""Small async-first SQLite data layer used by FastRub

The public CRUD method signatures are intentionally kept compatible. By default,
legacy return values are preserved on SQLite errors; pass ``raise_errors=True``
to receive typed :mod:`fast_rub.db.exceptions` exceptions instead
"""

from __future__ import annotations

from ..core.async_sync import wrap_all_async_methods
from .exceptions import (
    DataBaseBackupError, DataBaseConnectionError, DataBaseQueryError,
    DataBaseSchemaError,
)
from typing import Any, Literal
from datetime import datetime
from contextlib import asynccontextmanager
import aiosqlite
import asyncio
import logging
import os
import re
import threading

_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_ORDER_TERM = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)(?:\s+(ASC|DESC))?\s*$", re.I)
_SIMPLE_SELECT_TERM = re.compile(r"^(?:\*|[A-Za-z_][A-Za-z0-9_]*|(?:COUNT|SUM|AVG|MIN|MAX)\s*\(\s*(?:\*|[A-Za-z_][A-Za-z0-9_]*)\s*\))$", re.I)
_SCHEMA_TYPE = re.compile(r"^[A-Za-z0-9_ (),.+-]+$")


class _CrossLoopLock:
    """A tiny async lock that remains safe across the sync wrapper's event loops"""

    def __init__(self) -> None:
        self._lock = threading.Lock()

    async def __aenter__(self):
        while not self._lock.acquire(blocking=False):
            await asyncio.sleep(0.001)
        return self

    async def __aexit__(self, exc_type, exc, tb):
        self._lock.release()


class DataBase:
    def __init__(
        self,
        db_name: str,
        timeout: float = 10,
        journal_mode: Literal["DELETE", "TRUNCATE", "PERSIST", "MEMORY", "WAL", "OFF", "ROLLBACK"] = "WAL",
        synchronous: Literal["OFF", "NORMAL", "FULL", "EXTRA"] = "NORMAL",
        logger: logging.Logger | None = None,
        *,
        raise_errors: bool = False,
    ) -> None:
        if timeout < 0:
            raise ValueError("timeout must be >= 0")
        self.db_name = os.fspath(db_name)
        self.timeout = timeout
        self.journal_mode = str(journal_mode).upper()
        self.synchronous = str(synchronous).upper()
        if self.journal_mode not in {"DELETE", "TRUNCATE", "PERSIST", "MEMORY", "WAL", "OFF", "ROLLBACK"}:
            raise ValueError(f"Unsupported journal_mode: {journal_mode}")
        if self.synchronous not in {"OFF", "NORMAL", "FULL", "EXTRA"}:
            raise ValueError(f"Unsupported synchronous mode: {synchronous}")
        self.logger = logger or logging.getLogger("fast_rub.db")
        self.raise_errors = raise_errors
        # DataBase's legacy sync wrapper may run different methods in different
        # event loops. A regular asyncio.Lock is not safe across those loops.
        self.db_lock = _CrossLoopLock()
        self._connection_lock = _CrossLoopLock()
        self._conn: aiosqlite.Connection | None = None
        self._closed = False

    @staticmethod
    def _identifier(value: str) -> str:
        if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
            raise ValueError(f"Invalid SQL identifier: {value!r}")
        return f'"{value}"'

    @classmethod
    def _table(cls, value: str) -> str:
        return cls._identifier(value)

    @classmethod
    def _columns(cls, expression: str, *, allow_star: bool = True) -> str:
        if not isinstance(expression, str) or not expression.strip():
            raise ValueError("Column expression cannot be empty")
        expression = expression.strip()
        if allow_star and expression == "*":
            return "*"
        # Only plain column lists and a small set of aggregate expressions are
        # accepted. Arbitrary SQL fragments are never accepted as projections
        terms = [term.strip() for term in expression.split(",")]
        if not terms or any(not _SIMPLE_SELECT_TERM.fullmatch(term) for term in terms):
            raise ValueError(f"Unsafe SQL column expression: {expression!r}")
        return expression

    @classmethod
    def _where(cls, where_values: dict | None) -> tuple[str, list[Any]]:
        if where_values is None:
            return "", []
        if not isinstance(where_values, dict):
            raise TypeError("where_values must be a dict or None")
        if not where_values:
            return "", []
        parts, values = [], []
        for column, value in where_values.items():
            col = cls._identifier(column)
            if value is None:
                parts.append(f"{col} IS NULL")
            else:
                parts.append(f"{col} = ?")
                values.append(value)
        return " WHERE " + " AND ".join(parts), values

    @classmethod
    def _order_by(cls, value: str | None) -> str:
        if not value:
            return ""
        terms = []
        for term in value.split(","):
            match = _ORDER_TERM.fullmatch(term)
            if not match:
                raise ValueError(f"Invalid order_by expression: {value!r}")
            terms.append(f'{cls._identifier(match.group(1))} {match.group(2).upper() if match.group(2) else "ASC"}')
        return " ORDER BY " + ", ".join(terms)

    @staticmethod
    async def _execute(db: aiosqlite.Connection, sql: str, params=()) -> None:
        """Execute a statement that does not need a result and close its cursor."""
        cursor = await db.execute(sql, params)
        await cursor.close()

    def _error(self, message: str, exc: BaseException, error_type=DataBaseQueryError, default=None):
        self.logger.error("%s: %s", message, exc, exc_info=self.logger.isEnabledFor(logging.DEBUG))
        if self.raise_errors:
            if isinstance(exc, (DataBaseConnectionError, DataBaseQueryError, DataBaseSchemaError, DataBaseBackupError)):
                raise exc
            raise error_type(message) from exc
        return default

    async def connect_db(self) -> aiosqlite.Connection:
        """Create and return an independently managed, configured connection

        The caller owns this connection and must close it. Normal ORM operations
        use the shared connection managed by this instance
        """
        conn = None
        try:
            conn = await aiosqlite.connect(self.db_name, timeout=self.timeout)
            await self._configure_connection(conn)
            return conn
        except Exception as exc:
            if conn is not None:
                await conn.close()
            raise DataBaseConnectionError(f"Could not connect to {self.db_name!r}") from exc

    async def _configure_connection(self, conn: aiosqlite.Connection) -> None:
        await self._execute(conn, f"PRAGMA synchronous = {self.synchronous}")
        # journal_mode is persistent for file databases. Avoid issuing a mode
        # change on every connection when the requested mode is already active
        cursor = await conn.execute("PRAGMA journal_mode")
        row = await cursor.fetchone()
        await cursor.close()
        current_mode = str(row[0]).upper() if row else ""
        if current_mode != self.journal_mode:
            cursor = await conn.execute(f"PRAGMA journal_mode = {self.journal_mode}")
            await cursor.fetchone()
            await cursor.close()
        await self._execute(conn, "PRAGMA foreign_keys = ON")

    async def _get_conn(self) -> aiosqlite.Connection:
        async with self._connection_lock:
            if self._closed:
                self._closed = False
            if self._conn is None or not self._conn.is_alive:
                if self._conn is not None:
                    try:
                        await self._conn.close()
                    except Exception:
                        pass
                conn = None
                try:
                    conn = await aiosqlite.connect(self.db_name, timeout=self.timeout)
                    await self._configure_connection(conn)
                    self._conn = conn
                except Exception as exc:
                    if conn is not None:
                        await conn.close()
                    self._conn = None
                    raise DataBaseConnectionError(f"Could not connect to {self.db_name!r}") from exc
            return self._conn

    @asynccontextmanager
    async def _connection(self):
        """Serialize use of the shared aiosqlite connection"""
        async with self.db_lock:
            conn = await self._get_conn()
            try:
                yield conn
            except BaseException:
                if conn.in_transaction:
                    await conn.rollback()
                raise

    async def close(self) -> None:
        async with self.db_lock:
            async with self._connection_lock:
                if self._conn is not None:
                    try:
                        if self._conn.in_transaction:
                            await self._conn.rollback()
                        await self._conn.close()
                    finally:
                        self._conn = None
                self._closed = True

    async def start(self, tables: dict | None = None, primary_keys: dict[str, list[str]] | None = None):
        """Create tables and add missing simple columns without dropping data"""
        tables = tables or {}
        primary_keys = primary_keys or {}
        try:
            async with self._connection() as db:
                await self._execute(db, "BEGIN")
                for table_name, columns in tables.items():
                    table = self._table(table_name)
                    if not isinstance(columns, dict) or not columns:
                        raise ValueError(f"Table {table_name!r} must define at least one column")
                    definitions = []
                    for col_name, col_type in columns.items():
                        col = self._identifier(col_name)
                        if not isinstance(col_type, str) or not _SCHEMA_TYPE.fullmatch(col_type) or ";" in col_type:
                            raise ValueError(f"Invalid column definition for {col_name!r}")
                        definitions.append(f"{col} {col_type}")
                    if table_name in primary_keys:
                        keys = primary_keys[table_name]
                        if not keys or any(key not in columns for key in keys):
                            raise ValueError(f"Invalid PRIMARY KEY definition for {table_name!r}")
                        definitions.append("PRIMARY KEY (" + ", ".join(self._identifier(k) for k in keys) + ")")
                    await self._execute(db, f"CREATE TABLE IF NOT EXISTS {table} ({', '.join(definitions)})")
                    cursor = await db.execute(f"PRAGMA table_info({table})")
                    existing = {row[1] for row in await cursor.fetchall()}
                    await cursor.close()
                    for col_name, col_type in columns.items():
                        if col_name in existing:
                            continue
                        # SQLite cannot add a new PRIMARY KEY column through ALTER TABLE
                        if "PRIMARY KEY" in col_type.upper() or "AUTOINCREMENT" in col_type.upper():
                            raise DataBaseSchemaError(
                                f"Cannot add primary-key column {col_name!r} to existing table {table_name!r}; migrate the table explicitly"
                            )
                        definition = col_type
                        await self._execute(db, f"ALTER TABLE {table} ADD COLUMN {self._identifier(col_name)} {definition}")
                        self.logger.info("Added column '%s' to '%s'", col_name, table_name)
                await db.commit()
            self.logger.info("Database started with %d tables.", len(tables))
        except Exception as exc:
            if isinstance(exc, (ValueError, DataBaseSchemaError)):
                raise
            self._error("Database schema initialization failed", exc, DataBaseSchemaError)

    async def find(self, tabel_name: str, result: str, where_values: dict | None = None):
        table = self._table(tabel_name)
        columns = self._columns(result)
        where, values = self._where(where_values)
        try:
            async with self._connection() as db:
                cursor = await db.execute(f"SELECT {columns} FROM {table}{where} LIMIT 1", values)
                row = await cursor.fetchone(); await cursor.close()
            return (row[0] if len(row) == 1 else row) if row is not None else None
        except Exception as exc:
            return self._error("find failed", exc, default=None)

    async def write(self, tabel_name: str, values: dict) -> bool:
        if not isinstance(values, dict):
            raise TypeError("values must be a dict")
        if not values:
            raise ValueError("values cannot be empty")
        table = self._table(tabel_name)
        columns = [self._identifier(c) for c in values]
        placeholders = ", ".join("?" for _ in values)
        try:
            async with self._connection() as db:
                await self._execute(db, f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})", tuple(values.values()))
                await db.commit()
            return True
        except Exception as exc:
            return self._error("write failed", exc, default=False)

    async def update(self, tabel_name: str, set_values: dict, where_values: dict) -> bool:
        if not isinstance(set_values, dict) or not isinstance(where_values, dict):
            raise TypeError("set_values and where_values must be dicts")
        if not set_values:
            raise ValueError("set_values cannot be empty")
        if not where_values:
            raise ValueError("update requires at least one WHERE condition")
        table = self._table(tabel_name)
        sets = ", ".join(f"{self._identifier(c)} = ?" for c in set_values)
        where, where_vals = self._where(where_values)
        try:
            async with self._connection() as db:
                await self._execute(db, f"UPDATE {table} SET {sets}{where}", [*set_values.values(), *where_vals])
                await db.commit()
            return True
        except Exception as exc:
            return self._error("update failed", exc, default=False)

    async def delete(self, tabel_name: str, where_values: dict) -> bool:
        table = self._table(tabel_name)
        where, values = self._where(where_values)
        try:
            async with self._connection() as db:
                await self._execute(db, f"DELETE FROM {table}{where}", values)
                await db.commit()
            return True
        except Exception as exc:
            return self._error("delete failed", exc, default=False)

    async def len_rows(self, tabel_name: str, where_values: dict | None = None) -> int:
        table = self._table(tabel_name)
        where, values = self._where(where_values)
        try:
            async with self._connection() as db:
                cursor = await db.execute(f"SELECT COUNT(*) FROM {table}{where}", values)
                row = await cursor.fetchone(); await cursor.close()
            return int(row[0]) if row else 0
        except Exception as exc:
            return self._error("len_rows failed", exc, default=0)

    async def find_all(self, tabel_name: str, result: str = "*", where_values: dict | None = None,
                       order_by: str | None = None, limit: int | None = None,
                       offset: int | None = None) -> list[tuple]:
        if limit is not None and (not isinstance(limit, int) or limit < 0):
            raise ValueError("limit must be a non-negative integer")
        if offset is not None and (not isinstance(offset, int) or offset < 0):
            raise ValueError("offset must be a non-negative integer")
        table, columns = self._table(tabel_name), self._columns(result)
        where, values = self._where(where_values)
        order = self._order_by(order_by)
        sql = f"SELECT {columns} FROM {table}{where}{order}"
        params = list(values)
        if limit is not None:
            sql += " LIMIT ?"; params.append(limit)
        elif offset is not None:
            sql += " LIMIT -1"
        if offset is not None:
            sql += " OFFSET ?"; params.append(offset)
        try:
            async with self._connection() as db:
                cursor = await db.execute(sql, params)
                rows = await cursor.fetchall(); await cursor.close()
            return list(rows)
        except Exception as exc:
            return self._error("find_all failed", exc, default=[])

    async def exists(self, tabel_name: str, where_values: dict) -> bool:
        table = self._table(tabel_name)
        where, values = self._where(where_values)
        try:
            async with self._connection() as db:
                cursor = await db.execute(f"SELECT EXISTS(SELECT 1 FROM {table}{where})", values)
                row = await cursor.fetchone(); await cursor.close()
            return bool(row[0]) if row else False
        except Exception as exc:
            return self._error("exists failed", exc, default=False)

    async def increment(self, tabel_name: str, column: str, where_values: dict, amount: int = 1) -> bool:
        if not where_values:
            raise ValueError("increment requires at least one WHERE condition")
        table, col = self._table(tabel_name), self._identifier(column)
        where, values = self._where(where_values)
        try:
            async with self._connection() as db:
                await self._execute(db, f"UPDATE {table} SET {col} = COALESCE({col}, 0) + ?{where}", [amount, *values])
                await db.commit()
            return True
        except Exception as exc:
            return self._error("increment failed", exc, default=False)

    async def find_distinct(self, tabel_name: str, result: str, where_values: dict | None = None) -> list:
        table, columns = self._table(tabel_name), self._columns(result)
        where, values = self._where(where_values)
        try:
            async with self._connection() as db:
                cursor = await db.execute(f"SELECT DISTINCT {columns} FROM {table}{where}", values)
                rows = await cursor.fetchall(); await cursor.close()
            return [row[0] for row in rows]
        except Exception as exc:
            return self._error("find_distinct failed", exc, default=[])

    async def find_top_n(self, tabel_name: str, group_by: str, count_column: str = "COUNT(*)",
                         where_values: dict | None = None, n: int = 3,
                         order_desc: bool = True) -> list[dict[str, Any]]:
        if not isinstance(n, int) or n < 0:
            raise ValueError("n must be a non-negative integer")
        table, group = self._table(tabel_name), self._identifier(group_by)
        count_expr = self._columns(count_column, allow_star=False)
        where, values = self._where(where_values)
        direction = "DESC" if order_desc else "ASC"
        try:
            async with self._connection() as db:
                cursor = await db.execute(
                    f"SELECT {group}, {count_expr} AS count_value FROM {table}{where} GROUP BY {group} ORDER BY count_value {direction} LIMIT ?",
                    [*values, n],
                )
                rows = await cursor.fetchall(); await cursor.close()
            return [{group_by: row[0], "count": row[1]} for row in rows]
        except Exception as exc:
            return self._error("find_top_n failed", exc, default=[])

    async def add_column_if_not_exists(self, table: str, column: str, col_type: str, default: str = "NULL") -> bool:
        table_sql, col_sql = self._table(table), self._identifier(column)
        if not _SCHEMA_TYPE.fullmatch(col_type) or ";" in col_type:
            raise ValueError("Invalid column type")
        if not (default.upper() in {"NULL", "CURRENT_TIMESTAMP", "TRUE", "FALSE"}
                or re.fullmatch(r"-?\d+(?:\.\d+)?", default)
                or re.fullmatch(r"'(?:[^']|'')*'", default)):
            raise ValueError("Invalid SQL default expression")
        try:
            async with self._connection() as db:
                cursor = await db.execute(f"PRAGMA table_info({table_sql})")
                columns = {row[1] for row in await cursor.fetchall()}; await cursor.close()
                if column in columns:
                    return False
                await self._execute(db, f"ALTER TABLE {table_sql} ADD COLUMN {col_sql} {col_type} DEFAULT {default}")
                await db.commit()
            self.logger.info("Column '%s' added to '%s'", column, table)
            return True
        except Exception as exc:
            return self._error("add_column_if_not_exists failed", exc, DataBaseSchemaError, False)

    async def most_frequent(self, table_name: str, column: str, where_values: dict | None = None) -> str | None:
        table, col = self._table(table_name), self._identifier(column)
        where, values = self._where(where_values)
        try:
            async with self._connection() as db:
                cursor = await db.execute(f"SELECT {col}, COUNT({col}) AS cnt FROM {table}{where} GROUP BY {col} ORDER BY cnt DESC LIMIT 1", values)
                row = await cursor.fetchone(); await cursor.close()
            return row[0] if row else None
        except Exception as exc:
            return self._error("most_frequent failed", exc, default=None)

    async def count_where(self, table_name: str, where_conditions: str, vals: list | None = None) -> int:
        """Count using a caller-supplied WHERE fragment

        ``where_conditions`` is intentionally retained for compatibility. Only use
        trusted SQL fragments; always pass external values through ``vals``
        """
        table = self._table(table_name)
        if not isinstance(where_conditions, str) or not where_conditions.strip() or ";" in where_conditions:
            raise ValueError("where_conditions must be a non-empty SQL expression")
        try:
            async with self._connection() as db:
                cursor = await db.execute(f"SELECT COUNT(*) FROM {table} WHERE {where_conditions}", tuple(vals or []))
                row = await cursor.fetchone(); await cursor.close()
            return int(row[0]) if row else 0
        except Exception as exc:
            return self._error("count_where failed", exc, default=0)

    async def backup(self, path: str | None = None) -> str:
        if path is None:
            os.makedirs("backups", exist_ok=True)
            stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f")
            base = os.path.splitext(os.path.basename(self.db_name))[0]
            path = os.path.join("backups", f"{base}_{stamp}.db")
        try:
            if self.db_name != ":memory:" and os.path.exists(self.db_name) and os.path.exists(path) and os.path.samefile(self.db_name, path):
                raise DataBaseBackupError("Backup destination must differ from the database file")
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            async with self._connection() as source:
                target = await aiosqlite.connect(path)
                try:
                    await source.backup(target)
                finally:
                    await target.close()
            self.logger.info("Database backup saved: %s", path)
            return path
        except Exception as exc:
            result = self._error("Database backup failed", exc, DataBaseBackupError, None)
            if result is None:
                raise DataBaseBackupError("Database backup failed") from exc
            return result

    async def restore(self, path: str) -> bool:
        if self.db_name == ":memory:":
            raise DataBaseBackupError("Restore is not supported for an in-memory database")
        if os.path.isfile(path) and os.path.isfile(self.db_name) and os.path.samefile(path, self.db_name):
            return True
        if not os.path.isfile(path):
            if self.raise_errors:
                raise DataBaseBackupError(f"Backup file does not exist: {path}")
            self.logger.error("Backup file does not exist: %s", path)
            return False
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.db_name)), exist_ok=True)
            async with self.db_lock:
                async with self._connection_lock:
                    if self._conn is not None:
                        await self._conn.close()
                        self._conn = None
                    source = await aiosqlite.connect(path)
                    target = None
                    try:
                        target = await aiosqlite.connect(self.db_name, timeout=self.timeout)
                        await source.backup(target)
                    finally:
                        await source.close()
                        if target is not None:
                            await target.close()
            return True
        except Exception as exc:
            return self._error("Database restore failed", exc, DataBaseBackupError, False)


wrap_all_async_methods(DataBase)


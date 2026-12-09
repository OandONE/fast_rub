"""FastRub's lightweight SQLite data layer"""

from .database import DataBase
from .exceptions import (
    DataBaseError,
    DataBaseConnectionError,
    DataBaseQueryError,
    DataBaseSchemaError,
    DataBaseBackupError,
)

__all__ = [
    "DataBase",
    "DataBaseError",
    "DataBaseConnectionError",
    "DataBaseQueryError",
    "DataBaseSchemaError",
    "DataBaseBackupError",
]

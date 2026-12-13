"""Exceptions raised by FastRub's SQLite data layer."""
class DataBaseError(Exception):
    """Base exception for database-layer errors."""
class DataBaseConnectionError(DataBaseError, ConnectionError):
    """A database connection could not be opened or used."""
class DataBaseQueryError(DataBaseError):
    """A SQL statement failed."""
class DataBaseSchemaError(DataBaseError):
    """A schema definition or migration failed."""
class DataBaseBackupError(DataBaseError):
    """A backup or restore operation failed."""

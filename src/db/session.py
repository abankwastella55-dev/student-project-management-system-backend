"""
Async SQL Server connection pool using aioodbc (wrapping pyodbc).
The DSN comes from settings.DATABASE_URL — a full ODBC connection string.
"""
import aioodbc
from src.core.config import settings

_pool: aioodbc.Pool | None = None


async def init_pool() -> None:
    global _pool
    if _pool is None:
        _pool = await aioodbc.create_pool(
            dsn=settings.DATABASE_URL,
            minsize=1,
            maxsize=10,
            autocommit=True,
        )


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        await _pool.wait_closed()
        _pool = None


def get_pool() -> aioodbc.Pool:
    if _pool is None:
        raise RuntimeError("Database pool not initialized")
    return _pool


def row_to_dict(cursor, row) -> dict | None:
    """Convert a pyodbc Row to a dict with lowercase column names."""
    if row is None:
        return None
    return {desc[0].lower(): value for desc, value in zip(cursor.description, row)}


def rows_to_dicts(cursor, rows) -> list[dict]:
    cols = [desc[0].lower() for desc in cursor.description]
    return [dict(zip(cols, row)) for row in rows]

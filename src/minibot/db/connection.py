"""PostgreSQL connection pool and helpers."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import asyncpg

if TYPE_CHECKING:
    from minibot.config.schema import DatabaseConfig

_pool: asyncpg.Pool | None = None
_pool_config: str | None = None  # cache key so we recreate if config changes


def _dsn(config: DatabaseConfig) -> str:
    """Build connection DSN from config."""
    return (
        f"postgresql://{config.user}:{config.password}"
        f"@{config.host}:{config.port}/{config.name}"
    )


async def get_pool(config: DatabaseConfig) -> asyncpg.Pool:
    """Get or create a connection pool for the given config. Reuses pool if config matches."""
    global _pool, _pool_config
    key = f"{config.host}:{config.port}:{config.name}:{config.user}"
    if _pool is not None and _pool_config == key:
        return _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
    if not config.password:
        raise ValueError("DB_PASSWORD (or db.password) must be set to connect to PostgreSQL.")
    _pool = await asyncpg.create_pool(
        _dsn(config),
        min_size=1,
        max_size=5,
        command_timeout=30,
    )
    _pool_config = key
    return _pool


async def run_query(config: DatabaseConfig, query: str, *args: Any) -> list[dict[str, Any]]:
    """
    Execute a parameterized query and return rows as list of dicts.
    Use $1, $2, ... for parameters; pass *args for values.
    """
    pool = await get_pool(config)
    async with pool.acquire() as conn:
        rows = await conn.fetch(query, *args)
    return [dict(r) for r in rows]


async def run_execute(config: DatabaseConfig, query: str, *args: Any) -> str:
    """
    Execute a statement (INSERT/UPDATE/DELETE/etc.) and return status.
    Use $1, $2, ... for parameters.
    """
    pool = await get_pool(config)
    async with pool.acquire() as conn:
        result = await conn.execute(query, *args)
    return result or "OK"


async def list_tables(config: DatabaseConfig) -> list[str]:
    """Return list of table names in the public schema."""
    rows = await run_query(
        config,
        """
        SELECT tablename FROM pg_tables
        WHERE schemaname = 'public'
        ORDER BY tablename
        """,
    )
    return [r["tablename"] for r in rows]


async def close_pool() -> None:
    """Close the global pool if any. Call on shutdown if desired."""
    global _pool, _pool_config
    if _pool is not None:
        await _pool.close()
        _pool = None
        _pool_config = None

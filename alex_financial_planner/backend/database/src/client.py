"""
Database client using asyncpg for Cloud SQL PostgreSQL.
Connects via Unix socket (Cloud SQL Auth Proxy) in production,
or TCP in development via DATABASE_URL env var.
"""
import os
import asyncio
import logging
import asyncpg
from contextlib import asynccontextmanager
from typing import AsyncGenerator

logger = logging.getLogger(__name__)

_pool: asyncpg.Pool | None = None


def _build_dsn() -> str:
    """Build the DSN. In Cloud Run, connect via Unix socket to Cloud SQL Proxy."""
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return database_url

    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME", "alex")
    user = os.getenv("DB_USER", "alex")
    password = os.getenv("DB_PASSWORD", "")

    # Cloud SQL Unix socket path set by Cloud SQL Auth Proxy sidecar
    socket_dir = os.getenv("CLOUD_SQL_SOCKET_DIR")
    connection_name = os.getenv("CLOUD_SQL_CONNECTION_NAME")
    if socket_dir and connection_name:
        socket_path = f"{socket_dir}/{connection_name}"
        return f"postgresql://{user}:{password}@/{name}?host={socket_path}"

    return f"postgresql://{user}:{password}@{host}:{port}/{name}"


async def init_db() -> None:
    global _pool
    dsn = _build_dsn()
    # Retry loop: Cloud SQL Auth Proxy socket may not be ready immediately on startup
    for attempt in range(1, 11):
        try:
            _pool = await asyncpg.create_pool(
                dsn=dsn,
                min_size=1,
                max_size=10,
                command_timeout=30,
            )
            logger.info("Database pool created on attempt %d", attempt)
            return
        except Exception as exc:
            if attempt == 10:
                raise
            wait = min(2 ** attempt, 30)
            logger.warning("DB connect attempt %d failed (%s), retrying in %ds...", attempt, exc, wait)
            await asyncio.sleep(wait)


async def close_db() -> None:
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


@asynccontextmanager
async def get_db() -> AsyncGenerator[asyncpg.Connection, None]:
    if _pool is None:
        await init_db()
    async with _pool.acquire() as conn:
        yield conn


async def fetch_one(query: str, *args) -> asyncpg.Record | None:
    async with get_db() as conn:
        return await conn.fetchrow(query, *args)


async def fetch_all(query: str, *args) -> list[asyncpg.Record]:
    async with get_db() as conn:
        return await conn.fetch(query, *args)


async def execute(query: str, *args) -> str:
    async with get_db() as conn:
        return await conn.execute(query, *args)


async def execute_many(query: str, args_list: list) -> None:
    async with get_db() as conn:
        await conn.executemany(query, args_list)


async def fetch_val(query: str, *args):
    async with get_db() as conn:
        return await conn.fetchval(query, *args)

#!/usr/bin/env python3
"""Run all pending SQL migrations in order."""
import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent.parent / ".env")
sys.path.insert(0, str(Path(__file__).parent))

from src.client import init_db, close_db, get_db


MIGRATIONS_DIR = Path(__file__).parent / "migrations"


async def run_migrations() -> None:
    await init_db()
    migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))

    async with get_db() as conn:
        for migration_file in migration_files:
            print(f"Running migration: {migration_file.name}")
            sql = migration_file.read_text()
            try:
                await conn.execute(sql)
                print(f"  [OK] {migration_file.name} completed")
            except Exception as e:
                # DuplicateObject errors mean schema already exists — safe to skip
                err = str(e)
                if "already exists" in err:
                    print(f"  ↻ {migration_file.name} skipped (already applied): {e}")
                else:
                    print(f"  [ERROR] {migration_file.name} failed: {e}")
                    raise

    print("\nAll migrations completed successfully!")
    await close_db()


if __name__ == "__main__":
    asyncio.run(run_migrations())

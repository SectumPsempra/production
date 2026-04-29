#!/usr/bin/env python3
"""
Drop all tables and re-run migrations + seed.
Optionally create test user data with --with-test-data flag.
"""
import asyncio
import json
import sys
import uuid
from pathlib import Path
from datetime import date
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent.parent / ".env")
sys.path.insert(0, str(Path(__file__).parent))

from src.client import init_db, close_db, execute, get_db
from run_migrations import run_migrations
from seed_data import seed_instruments


async def drop_all() -> None:
    async with get_db() as conn:
        await conn.execute("""
            DROP TABLE IF EXISTS knowledge_base CASCADE;
            DROP TABLE IF EXISTS jobs CASCADE;
            DROP TABLE IF EXISTS positions CASCADE;
            DROP TABLE IF EXISTS accounts CASCADE;
            DROP TABLE IF EXISTS instruments CASCADE;
            DROP TABLE IF EXISTS users CASCADE;
            DROP FUNCTION IF EXISTS update_updated_at_column CASCADE;
        """)
    print("[OK] All tables dropped")


async def create_test_data() -> None:
    test_user_id = "test_user_001"
    async with get_db() as conn:
        await conn.execute(
            """
            INSERT INTO users (clerk_user_id, display_name, years_until_retirement, target_retirement_income)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT DO NOTHING
            """,
            test_user_id, "Test User", 25, 90000.00,
        )

        acct_id = uuid.uuid4()
        await conn.execute(
            """
            INSERT INTO accounts (id, clerk_user_id, account_name, account_purpose, cash_balance)
            VALUES ($1, $2, $3, $4, $5)
            """,
            acct_id, test_user_id, "401(k)", "Employer-sponsored retirement account", 5000.00,
        )

        positions = [
            ("SPY", 50.0), ("QQQ", 30.0), ("BND", 100.0), ("VTI", 40.0), ("GLD", 20.0)
        ]
        for symbol, qty in positions:
            await conn.execute(
                """
                INSERT INTO positions (id, account_id, symbol, quantity, as_of_date)
                VALUES ($1, $2, $3, $4, $5)
                """,
                uuid.uuid4(), acct_id, symbol, qty, date.today(),
            )

        roth_id = uuid.uuid4()
        await conn.execute(
            """
            INSERT INTO accounts (id, clerk_user_id, account_name, account_purpose, cash_balance)
            VALUES ($1, $2, $3, $4, $5)
            """,
            roth_id, test_user_id, "Roth IRA", "Tax-free retirement savings", 2000.00,
        )
        for symbol, qty in [("VTI", 60.0), ("VXUS", 40.0), ("BND", 20.0)]:
            await conn.execute(
                """
                INSERT INTO positions (id, account_id, symbol, quantity, as_of_date)
                VALUES ($1, $2, $3, $4, $5)
                """,
                uuid.uuid4(), roth_id, symbol, qty, date.today(),
            )

    print("[OK] Test data created: 1 user, 2 accounts, 8 positions")


async def main() -> None:
    with_test_data = "--with-test-data" in sys.argv
    await init_db()
    await drop_all()
    await close_db()

    await run_migrations()
    await seed_instruments()

    if with_test_data:
        await create_test_data()

    await close_db()
    print("\n[OK] Database reset complete!")


if __name__ == "__main__":
    asyncio.run(main())

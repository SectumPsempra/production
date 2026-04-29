#!/usr/bin/env python3
"""Seed the instruments table with 22 popular ETFs and their allocation data."""
import asyncio
import json
import sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent.parent / ".env")
sys.path.insert(0, str(Path(__file__).parent))

from src.client import init_db, close_db, execute, fetch_val


INSTRUMENTS = [
    {
        "symbol": "SPY",
        "name": "SPDR S&P 500 ETF Trust",
        "instrument_type": "etf",
        "current_price": 520.00,
        "allocation_regions": {"north_america": 100.0},
        "allocation_sectors": {"technology": 31.0, "healthcare": 12.0, "financials": 13.0, "consumer_discretionary": 10.0, "industrials": 9.0, "other": 25.0},
        "allocation_asset_class": {"stocks": 100.0},
    },
    {
        "symbol": "QQQ",
        "name": "Invesco QQQ Trust (NASDAQ-100)",
        "instrument_type": "etf",
        "current_price": 460.00,
        "allocation_regions": {"north_america": 96.0, "other": 4.0},
        "allocation_sectors": {"technology": 52.0, "consumer_discretionary": 18.0, "healthcare": 7.0, "industrials": 5.0, "other": 18.0},
        "allocation_asset_class": {"stocks": 100.0},
    },
    {
        "symbol": "VTI",
        "name": "Vanguard Total Stock Market ETF",
        "instrument_type": "etf",
        "current_price": 240.00,
        "allocation_regions": {"north_america": 100.0},
        "allocation_sectors": {"technology": 30.0, "healthcare": 13.0, "financials": 13.0, "consumer_discretionary": 10.0, "industrials": 10.0, "other": 24.0},
        "allocation_asset_class": {"stocks": 100.0},
    },
    {
        "symbol": "VXUS",
        "name": "Vanguard Total International Stock ETF",
        "instrument_type": "etf",
        "current_price": 58.00,
        "allocation_regions": {"europe": 40.0, "asia": 35.0, "north_america": 10.0, "other": 15.0},
        "allocation_sectors": {"financials": 20.0, "technology": 15.0, "industrials": 14.0, "consumer_discretionary": 12.0, "other": 39.0},
        "allocation_asset_class": {"stocks": 100.0},
    },
    {
        "symbol": "BND",
        "name": "Vanguard Total Bond Market ETF",
        "instrument_type": "etf",
        "current_price": 72.00,
        "allocation_regions": {"north_america": 100.0},
        "allocation_sectors": {"government": 45.0, "corporate": 30.0, "mortgage_backed": 20.0, "other": 5.0},
        "allocation_asset_class": {"bonds": 100.0},
    },
    {
        "symbol": "AGG",
        "name": "iShares Core U.S. Aggregate Bond ETF",
        "instrument_type": "etf",
        "current_price": 95.00,
        "allocation_regions": {"north_america": 100.0},
        "allocation_sectors": {"government": 44.0, "corporate": 28.0, "mortgage_backed": 22.0, "other": 6.0},
        "allocation_asset_class": {"bonds": 100.0},
    },
    {
        "symbol": "VEA",
        "name": "Vanguard FTSE Developed Markets ETF",
        "instrument_type": "etf",
        "current_price": 48.00,
        "allocation_regions": {"europe": 55.0, "asia": 35.0, "other": 10.0},
        "allocation_sectors": {"financials": 22.0, "industrials": 15.0, "healthcare": 12.0, "consumer_discretionary": 11.0, "other": 40.0},
        "allocation_asset_class": {"stocks": 100.0},
    },
    {
        "symbol": "VWO",
        "name": "Vanguard FTSE Emerging Markets ETF",
        "instrument_type": "etf",
        "current_price": 42.00,
        "allocation_regions": {"asia": 65.0, "other": 25.0, "europe": 10.0},
        "allocation_sectors": {"technology": 22.0, "financials": 20.0, "energy": 8.0, "consumer_discretionary": 10.0, "other": 40.0},
        "allocation_asset_class": {"stocks": 100.0},
    },
    {
        "symbol": "GLD",
        "name": "SPDR Gold Trust",
        "instrument_type": "etf",
        "current_price": 215.00,
        "allocation_regions": {"other": 100.0},
        "allocation_sectors": {"commodities": 100.0},
        "allocation_asset_class": {"commodities": 100.0},
    },
    {
        "symbol": "SLV",
        "name": "iShares Silver Trust",
        "instrument_type": "etf",
        "current_price": 26.00,
        "allocation_regions": {"other": 100.0},
        "allocation_sectors": {"commodities": 100.0},
        "allocation_asset_class": {"commodities": 100.0},
    },
    {
        "symbol": "VNQ",
        "name": "Vanguard Real Estate ETF",
        "instrument_type": "etf",
        "current_price": 85.00,
        "allocation_regions": {"north_america": 100.0},
        "allocation_sectors": {"real_estate": 100.0},
        "allocation_asset_class": {"real_estate": 100.0},
    },
    {
        "symbol": "IVV",
        "name": "iShares Core S&P 500 ETF",
        "instrument_type": "etf",
        "current_price": 525.00,
        "allocation_regions": {"north_america": 100.0},
        "allocation_sectors": {"technology": 31.0, "healthcare": 12.0, "financials": 13.0, "consumer_discretionary": 10.0, "other": 34.0},
        "allocation_asset_class": {"stocks": 100.0},
    },
    {
        "symbol": "VOO",
        "name": "Vanguard S&P 500 ETF",
        "instrument_type": "etf",
        "current_price": 478.00,
        "allocation_regions": {"north_america": 100.0},
        "allocation_sectors": {"technology": 31.0, "healthcare": 12.0, "financials": 13.0, "other": 44.0},
        "allocation_asset_class": {"stocks": 100.0},
    },
    {
        "symbol": "SCHD",
        "name": "Schwab US Dividend Equity ETF",
        "instrument_type": "etf",
        "current_price": 78.00,
        "allocation_regions": {"north_america": 100.0},
        "allocation_sectors": {"financials": 18.0, "healthcare": 16.0, "industrials": 15.0, "consumer_staples": 14.0, "other": 37.0},
        "allocation_asset_class": {"stocks": 100.0},
    },
    {
        "symbol": "IEMG",
        "name": "iShares Core MSCI Emerging Markets ETF",
        "instrument_type": "etf",
        "current_price": 52.00,
        "allocation_regions": {"asia": 68.0, "other": 22.0, "europe": 10.0},
        "allocation_sectors": {"technology": 24.0, "financials": 19.0, "consumer_discretionary": 11.0, "other": 46.0},
        "allocation_asset_class": {"stocks": 100.0},
    },
    {
        "symbol": "LQD",
        "name": "iShares iBoxx $ Investment Grade Corporate Bond ETF",
        "instrument_type": "etf",
        "current_price": 108.00,
        "allocation_regions": {"north_america": 85.0, "europe": 10.0, "other": 5.0},
        "allocation_sectors": {"corporate": 100.0},
        "allocation_asset_class": {"bonds": 100.0},
    },
    {
        "symbol": "TLT",
        "name": "iShares 20+ Year Treasury Bond ETF",
        "instrument_type": "etf",
        "current_price": 88.00,
        "allocation_regions": {"north_america": 100.0},
        "allocation_sectors": {"government": 100.0},
        "allocation_asset_class": {"bonds": 100.0},
    },
    {
        "symbol": "ARKK",
        "name": "ARK Innovation ETF",
        "instrument_type": "etf",
        "current_price": 48.00,
        "allocation_regions": {"north_america": 90.0, "other": 10.0},
        "allocation_sectors": {"technology": 65.0, "healthcare": 20.0, "other": 15.0},
        "allocation_asset_class": {"stocks": 100.0},
    },
    {
        "symbol": "XLE",
        "name": "Energy Select Sector SPDR Fund",
        "instrument_type": "etf",
        "current_price": 92.00,
        "allocation_regions": {"north_america": 100.0},
        "allocation_sectors": {"energy": 100.0},
        "allocation_asset_class": {"stocks": 100.0},
    },
    {
        "symbol": "XLF",
        "name": "Financial Select Sector SPDR Fund",
        "instrument_type": "etf",
        "current_price": 44.00,
        "allocation_regions": {"north_america": 100.0},
        "allocation_sectors": {"financials": 100.0},
        "allocation_asset_class": {"stocks": 100.0},
    },
    {
        "symbol": "XLK",
        "name": "Technology Select Sector SPDR Fund",
        "instrument_type": "etf",
        "current_price": 225.00,
        "allocation_regions": {"north_america": 100.0},
        "allocation_sectors": {"technology": 100.0},
        "allocation_asset_class": {"stocks": 100.0},
    },
    {
        "symbol": "BNDX",
        "name": "Vanguard Total International Bond ETF",
        "instrument_type": "etf",
        "current_price": 48.00,
        "allocation_regions": {"europe": 45.0, "asia": 25.0, "other": 30.0},
        "allocation_sectors": {"government": 60.0, "corporate": 30.0, "other": 10.0},
        "allocation_asset_class": {"bonds": 100.0},
    },
]


async def seed_instruments() -> None:
    await init_db()

    existing = await fetch_val("SELECT COUNT(*) FROM instruments")
    if existing and existing > 0:
        print(f"Instruments table already has {existing} rows — skipping seed.")
        await close_db()
        return

    print(f"Seeding {len(INSTRUMENTS)} instruments...")
    for inst in INSTRUMENTS:
        await execute(
            """
            INSERT INTO instruments (symbol, name, instrument_type, current_price,
                allocation_regions, allocation_sectors, allocation_asset_class)
            VALUES ($1, $2, $3, $4, $5::jsonb, $6::jsonb, $7::jsonb)
            ON CONFLICT (symbol) DO UPDATE SET
                name = EXCLUDED.name,
                current_price = EXCLUDED.current_price,
                allocation_regions = EXCLUDED.allocation_regions,
                allocation_sectors = EXCLUDED.allocation_sectors,
                allocation_asset_class = EXCLUDED.allocation_asset_class
            """,
            inst["symbol"], inst["name"], inst["instrument_type"],
            inst["current_price"],
            json.dumps(inst["allocation_regions"]),
            json.dumps(inst["allocation_sectors"]),
            json.dumps(inst["allocation_asset_class"]),
        )
        print(f"  [OK] {inst['symbol']} - {inst['name']}")

    print(f"\n[OK] Successfully seeded {len(INSTRUMENTS)} instruments")
    await close_db()


if __name__ == "__main__":
    asyncio.run(seed_instruments())

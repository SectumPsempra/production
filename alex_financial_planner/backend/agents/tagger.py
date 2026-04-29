"""
InstrumentTagger agent — classifies financial instruments using structured outputs.
No tools needed; pure LLM classification via OpenRouter.
"""
import os
import json
import asyncio
import logging
from typing import Any

from openai import AsyncOpenAI
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class InstrumentClassification(BaseModel):
    symbol: str
    instrument_type: str = Field(description="etf, stock, mutual_fund, bond, reit")
    asset_class: str = Field(description="stocks, bonds, real_estate, commodities, cash, alternatives")
    allocation_regions: dict[str, float] = Field(description="Must sum to 100")
    allocation_sectors: dict[str, float] = Field(description="Must sum to 100")
    allocation_asset_class: dict[str, float] = Field(description="Must sum to 100")


class TaggerResult(BaseModel):
    instruments: list[InstrumentClassification]


def _get_client() -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=os.environ["OPENROUTER_API_KEY"],
        base_url="https://openrouter.ai/api/v1",
    )


async def tag_instruments(symbols: list[str]) -> list[dict[str, Any]]:
    """
    Classify a list of instrument symbols.
    Returns list of dicts matching the instruments table schema.
    """
    if not symbols:
        return []

    from templates import TAGGER_SYSTEM
    client = _get_client()
    model = os.environ.get("OPENROUTER_MODEL", "anthropic/claude-3.5-sonnet")

    prompt = f"""Classify these financial instruments: {', '.join(symbols)}

For each, provide the instrument_type, asset_class, region allocations,
sector allocations, and asset class allocations. All allocation dicts must sum to 100."""

    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": TAGGER_SYSTEM},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
    )

    raw = response.choices[0].message.content
    try:
        data = json.loads(raw)
        instruments_data = data.get("instruments", data) if isinstance(data, dict) else data
        if not isinstance(instruments_data, list):
            instruments_data = [instruments_data]
    except json.JSONDecodeError as e:
        logger.error(f"Tagger JSON parse error: {e}\nRaw: {raw}")
        return []

    results = []
    for item in instruments_data:
        if isinstance(item, dict) and "symbol" in item:
            results.append({
                "symbol": item.get("symbol", "").upper(),
                "instrument_type": item.get("instrument_type", "etf"),
                "allocation_regions": item.get("allocation_regions", {"north_america": 100.0}),
                "allocation_sectors": item.get("allocation_sectors", {"other": 100.0}),
                "allocation_asset_class": item.get("allocation_asset_class", {"stocks": 100.0}),
            })

    logger.info(f"Tagged {len(results)}/{len(symbols)} instruments")
    return results


async def tag_and_store(symbols: list[str], conn) -> int:
    """Tag instruments and upsert into DB. Returns count updated."""
    classified = await tag_instruments(symbols)
    updated = 0
    for inst in classified:
        await conn.execute(
            """
            UPDATE instruments SET
                instrument_type = $2,
                allocation_regions = $3::jsonb,
                allocation_sectors = $4::jsonb,
                allocation_asset_class = $5::jsonb,
                updated_at = NOW()
            WHERE symbol = $1
            """,
            inst["symbol"],
            inst["instrument_type"],
            json.dumps(inst["allocation_regions"]),
            json.dumps(inst["allocation_sectors"]),
            json.dumps(inst["allocation_asset_class"]),
        )
        updated += 1
    return updated

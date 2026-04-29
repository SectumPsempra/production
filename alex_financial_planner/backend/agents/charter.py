"""
Chart Maker agent — produces Recharts-compatible JSON visualizations.
Returns pure JSON with no prose.
"""
import os
import json
import logging
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)


def _client() -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=os.environ["OPENROUTER_API_KEY"],
        base_url="https://openrouter.ai/api/v1",
    )


def _build_portfolio_metrics(portfolio_data: dict) -> dict:
    """Pre-compute portfolio metrics to feed to the charter agent."""
    accounts = portfolio_data.get("accounts", [])
    instruments = portfolio_data.get("instruments", {})

    asset_class_totals: dict[str, float] = {}
    region_totals: dict[str, float] = {}
    sector_totals: dict[str, float] = {}
    holdings: list[dict] = []
    total_value = 0.0

    for acct in accounts:
        for pos in acct.get("positions", []):
            symbol = pos["symbol"]
            qty = float(pos.get("quantity", 0))
            inst = instruments.get(symbol, {})
            price = float(inst.get("current_price") or 100)
            value = qty * price
            total_value += value
            holdings.append({"symbol": symbol, "value": value, "name": inst.get("name", symbol)})

            for cls, pct in (inst.get("allocation_asset_class") or {}).items():
                asset_class_totals[cls] = asset_class_totals.get(cls, 0) + value * pct / 100

            for reg, pct in (inst.get("allocation_regions") or {}).items():
                region_totals[reg] = region_totals.get(reg, 0) + value * pct / 100

            for sec, pct in (inst.get("allocation_sectors") or {}).items():
                sector_totals[sec] = sector_totals.get(sec, 0) + value * pct / 100

    def to_pct(d: dict) -> dict:
        t = sum(d.values())
        if t == 0:
            return {}
        return {k: round(v / t * 100, 1) for k, v in d.items()}

    holdings.sort(key=lambda x: x["value"], reverse=True)

    return {
        "total_value": round(total_value, 2),
        "asset_class_pct": to_pct(asset_class_totals),
        "region_pct": to_pct(region_totals),
        "sector_pct": to_pct(sector_totals),
        "top_holdings": holdings[:10],
        "accounts": [
            {"name": a["account_name"], "value": sum(
                float(p.get("quantity", 0)) * float((instruments.get(p["symbol"]) or {}).get("current_price") or 100)
                for p in a.get("positions", [])
            ) + float(a.get("cash_balance", 0))}
            for a in accounts
        ],
    }


async def generate_charts(portfolio_data: dict) -> list[dict]:
    """
    Generate Recharts chart data from portfolio_data.
    Returns a list of chart objects.
    """
    from templates import CHARTER_SYSTEM
    model = os.environ.get("OPENROUTER_MODEL", "anthropic/claude-3.5-sonnet")

    metrics = _build_portfolio_metrics(portfolio_data)
    metrics_json = json.dumps(metrics, indent=2)

    response = await _client().chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": CHARTER_SYSTEM},
            {"role": "user", "content": f"Generate 5 charts for this portfolio:\n{metrics_json}"},
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
    )

    raw = response.choices[0].message.content
    try:
        parsed = json.loads(raw)
        # Handle both {"charts": [...]} and direct [...]
        if isinstance(parsed, dict):
            charts = parsed.get("charts", list(parsed.values())[0] if parsed else [])
        else:
            charts = parsed
        logger.info(f"Generated {len(charts)} charts")
        return charts
    except json.JSONDecodeError as e:
        logger.error(f"Charter JSON error: {e}\nRaw: {raw[:500]}")
        return []

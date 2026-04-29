"""
Retirement Specialist agent — Monte Carlo simulation and retirement projections.
Returns structured JSON with projections, charts, and recommendations.
"""
import os
import json
import math
import logging
import random
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)


def _client() -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=os.environ["OPENROUTER_API_KEY"],
        base_url="https://openrouter.ai/api/v1",
    )


def _monte_carlo(
    current_value: float,
    years: int,
    equity_pct: float = 0.6,
    n_simulations: int = 1000,
) -> dict:
    """Simple Monte Carlo retirement projection."""
    equity_return = 0.07
    bond_return = 0.02
    volatility = 0.15
    expected_return = equity_pct * equity_return + (1 - equity_pct) * bond_return

    final_values = []
    for _ in range(n_simulations):
        value = current_value
        for _ in range(years):
            annual_return = random.gauss(expected_return, volatility)
            value *= (1 + annual_return)
        final_values.append(value)

    final_values.sort()
    p10 = final_values[int(n_simulations * 0.10)]
    p50 = final_values[int(n_simulations * 0.50)]
    p90 = final_values[int(n_simulations * 0.90)]

    return {
        "optimistic_10th_percentile": round(p10, 0),
        "median_50th_percentile": round(p50, 0),
        "pessimistic_90th_percentile": round(p90, 0),
    }


def _build_projection_chart(current_value: float, years: int, equity_pct: float) -> dict:
    """Build year-by-year projected portfolio value chart data."""
    equity_return = 0.07
    bond_return = 0.02
    expected_return = equity_pct * equity_return + (1 - equity_pct) * bond_return

    milestones = [5, 10, 15, 20, 25, 30]
    data = []
    for y in milestones:
        if y <= years + 5:
            projected = current_value * ((1 + expected_return) ** y)
            data.append({"name": f"Year {y}", "value": round(projected, 0)})

    return {
        "title": "Portfolio Growth Projection",
        "type": "bar",
        "data": data,
    }


async def generate_retirement_analysis(portfolio_data: dict) -> dict:
    """
    Generate retirement projections.
    Returns structured JSON with Monte Carlo results and recommendations.
    """
    from templates import RETIREMENT_SYSTEM
    model = os.environ.get("OPENROUTER_MODEL", "anthropic/claude-3.5-sonnet")

    user = portfolio_data.get("user", {})
    years = int(user.get("years_until_retirement", 20))
    target_income = float(user.get("target_retirement_income", 80000))
    total_value = float(portfolio_data.get("total_value", 0))

    instruments = portfolio_data.get("instruments", {})
    equity_value = 0.0
    total_invested = 0.0
    for acct in portfolio_data.get("accounts", []):
        for pos in acct.get("positions", []):
            qty = float(pos.get("quantity", 0))
            inst = instruments.get(pos["symbol"], {})
            price = float(inst.get("current_price") or 100)
            value = qty * price
            total_invested += value
            ac = inst.get("allocation_asset_class") or {}
            equity_value += value * float(ac.get("stocks", 0)) / 100

    equity_pct = equity_value / total_invested if total_invested > 0 else 0.6

    monte_carlo = _monte_carlo(total_value, years, equity_pct)
    safe_withdrawal = monte_carlo["median_50th_percentile"] * 0.04
    success_probability = min(100, max(0, int(
        (safe_withdrawal / target_income) * 100 * 0.85
    )))

    projection_chart = _build_projection_chart(total_value, years, equity_pct)

    portfolio_json = json.dumps({
        "total_value": total_value,
        "years_until_retirement": years,
        "target_annual_income": target_income,
        "equity_percentage": round(equity_pct * 100, 1),
        "monte_carlo": monte_carlo,
        "safe_withdrawal": safe_withdrawal,
    }, indent=2)

    response = await _client().chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": RETIREMENT_SYSTEM},
            {"role": "user", "content": f"Provide retirement analysis for:\n{portfolio_json}"},
        ],
        response_format={"type": "json_object"},
        temperature=0.2,
    )

    raw = response.choices[0].message.content
    try:
        llm_output = json.loads(raw)
    except json.JSONDecodeError:
        llm_output = {}

    result = {
        "success_probability": llm_output.get("success_probability", success_probability),
        "projected_portfolio_at_retirement": monte_carlo["median_50th_percentile"],
        "safe_withdrawal_amount": round(safe_withdrawal, 0),
        "gap_analysis": {
            "target_income": target_income,
            "projected_income": round(safe_withdrawal, 0),
            "gap": round(safe_withdrawal - target_income, 0),
        },
        "monte_carlo": monte_carlo,
        "projection_chart": projection_chart,
        "key_findings": llm_output.get("key_findings", [
            f"Portfolio of ${total_value:,.0f} projected to reach ${monte_carlo['median_50th_percentile']:,.0f} at retirement",
            f"4% safe withdrawal rate yields ${safe_withdrawal:,.0f}/year",
        ]),
        "recommendations": llm_output.get("recommendations", [
            "Increase contribution rate to close income gap",
            "Review asset allocation for retirement timeline",
        ]),
    }

    logger.info(f"Retirement analysis: success_prob={result['success_probability']}%")
    return result

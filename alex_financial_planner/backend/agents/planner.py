"""
Financial Planner — the orchestrator agent.
Coordinates all specialist agents for a full portfolio analysis.
Receives job from Cloud Tasks, writes results back to DB.
"""
import os
import json
import asyncio
import logging
import uuid
from datetime import datetime

from openai import AsyncOpenAI

logger = logging.getLogger(__name__)


def _client() -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=os.environ["OPENROUTER_API_KEY"],
        base_url="https://openrouter.ai/api/v1",
    )


async def _load_portfolio_data(clerk_user_id: str, conn) -> dict:
    """Load the user's full portfolio from DB."""
    user_row = await conn.fetchrow(
        "SELECT * FROM users WHERE clerk_user_id = $1", clerk_user_id
    )
    if not user_row:
        raise ValueError(f"User not found: {clerk_user_id}")

    accounts_rows = await conn.fetch(
        "SELECT * FROM accounts WHERE clerk_user_id = $1 ORDER BY created_at", clerk_user_id
    )

    all_symbols = set()
    accounts_data = []
    for acct in accounts_rows:
        positions = await conn.fetch(
            "SELECT * FROM positions WHERE account_id = $1", acct["id"]
        )
        for pos in positions:
            all_symbols.add(pos["symbol"])
        accounts_data.append({
            "id": str(acct["id"]),
            "account_name": acct["account_name"],
            "account_purpose": acct["account_purpose"],
            "cash_balance": float(acct["cash_balance"]),
            "positions": [
                {"symbol": p["symbol"], "quantity": float(p["quantity"]), "as_of_date": str(p["as_of_date"])}
                for p in positions
            ],
        })

    instruments_rows = await conn.fetch(
        "SELECT * FROM instruments WHERE symbol = ANY($1)", list(all_symbols)
    )

    def _jsonb(val):
        if val is None:
            return {}
        if isinstance(val, str):
            return json.loads(val)
        return dict(val)

    instruments = {
        r["symbol"]: {
            "symbol": r["symbol"],
            "name": r["name"],
            "instrument_type": r["instrument_type"],
            "current_price": float(r["current_price"] or 100),
            "allocation_regions": _jsonb(r["allocation_regions"]),
            "allocation_sectors": _jsonb(r["allocation_sectors"]),
            "allocation_asset_class": _jsonb(r["allocation_asset_class"]),
        }
        for r in instruments_rows
    }

    total_value = sum(
        float(p["quantity"]) * float((instruments.get(p["symbol"]) or {}).get("current_price") or 100)
        for acct in accounts_data
        for p in acct["positions"]
    ) + sum(float(a["cash_balance"]) for a in accounts_data)

    def _jsonb(val):
        """asyncpg returns JSONB as a raw JSON string — parse it."""
        if val is None:
            return {}
        if isinstance(val, str):
            return json.loads(val)
        return dict(val)

    return {
        "user": {
            "clerk_user_id": clerk_user_id,
            "display_name": user_row["display_name"],
            "years_until_retirement": user_row["years_until_retirement"],
            "target_retirement_income": float(user_row["target_retirement_income"]),
            "asset_class_targets": _jsonb(user_row["asset_class_targets"]),
            "region_targets": _jsonb(user_row["region_targets"]),
        },
        "accounts": accounts_data,
        "instruments": instruments,
        "total_value": round(total_value, 2),
    }


async def _tag_missing_instruments(portfolio_data: dict, conn) -> None:
    """Find instruments with empty allocations and tag them."""
    from tagger import tag_and_store

    instruments = portfolio_data.get("instruments", {})
    missing = [
        sym for sym, inst in instruments.items()
        if not inst.get("allocation_asset_class")
    ]

    if missing:
        logger.info(f"Tagging {len(missing)} missing instruments: {missing}")
        updated = await tag_and_store(missing, conn)
        logger.info(f"Tagged {updated} instruments")

        updated_rows = await conn.fetch(
            "SELECT * FROM instruments WHERE symbol = ANY($1)", missing
        )
        for row in updated_rows:
            portfolio_data["instruments"][row["symbol"]].update({
                "allocation_regions": dict(row["allocation_regions"] or {}),
                "allocation_sectors": dict(row["allocation_sectors"] or {}),
                "allocation_asset_class": dict(row["allocation_asset_class"] or {}),
            })


async def run_analysis(job_id: str, clerk_user_id: str, conn) -> None:
    """
    Full analysis pipeline:
    1. Load portfolio data
    2. Tag missing instruments
    3. Run reporter + charter + retirement in parallel
    4. Generate planner summary
    5. Update job with results
    """
    from reporter import generate_report
    from charter import generate_charts
    from retirement import generate_retirement_analysis

    await conn.execute(
        "UPDATE jobs SET status = 'processing', started_at = NOW() WHERE id = $1",
        uuid.UUID(job_id),
    )
    logger.info(f"[job={job_id}] Status → processing")

    try:
        logger.info(f"[job={job_id}] Step 1/5 — Loading portfolio data for user {clerk_user_id}")
        portfolio_data = await _load_portfolio_data(clerk_user_id, conn)
        logger.info(
            f"[job={job_id}] Portfolio loaded: total_value=${portfolio_data['total_value']:,.0f}, "
            f"{len(portfolio_data['accounts'])} accounts, "
            f"{sum(len(a['positions']) for a in portfolio_data['accounts'])} positions"
        )

        logger.info(f"[job={job_id}] Step 2/5 — Tagging missing instruments")
        await _tag_missing_instruments(portfolio_data, conn)

        # Run all 3 specialist agents in parallel
        logger.info(f"[job={job_id}] Step 3/5 — Running Report Writer, Chart Maker, Retirement Specialist in parallel")
        report_task = asyncio.create_task(generate_report(portfolio_data, conn))
        charts_task = asyncio.create_task(generate_charts(portfolio_data))
        retirement_task = asyncio.create_task(generate_retirement_analysis(portfolio_data))

        report, charts, retirement = await asyncio.gather(
            report_task, charts_task, retirement_task
        )
        logger.info(
            f"[job={job_id}] All 3 agents done — "
            f"report={len(report)} chars, charts={len(charts)}, "
            f"retirement_success_prob={retirement.get('success_probability')}%"
        )

        # Generate summary via planner LLM
        logger.info(f"[job={job_id}] Step 4/5 — Generating executive summary")
        from templates import PLANNER_SYSTEM
        model = os.environ.get("OPENROUTER_MODEL", "anthropic/claude-3.5-sonnet")
        summary_prompt = f"""Portfolio analysis completed. Provide a 3-5 sentence executive summary.

Total value: ${portfolio_data['total_value']:,.0f}
Accounts: {len(portfolio_data['accounts'])}
User: {portfolio_data['user']['display_name']}
Years to retirement: {portfolio_data['user']['years_until_retirement']}

Report excerpt: {report[:500]}"""

        summary_resp = await _client().chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": PLANNER_SYSTEM},
                {"role": "user", "content": summary_prompt},
            ],
            temperature=0.3,
            max_tokens=500,
        )
        summary_text = summary_resp.choices[0].message.content

        logger.info(f"[job={job_id}] Step 5/5 — Saving results to DB")
        await conn.execute(
            """
            UPDATE jobs SET
                status = 'completed',
                report_payload = $2::jsonb,
                charts_payload = $3::jsonb,
                retirement_payload = $4::jsonb,
                summary_payload = $5::jsonb,
                completed_at = NOW()
            WHERE id = $1
            """,
            uuid.UUID(job_id),
            json.dumps({"report": report}),
            json.dumps({"charts": charts}),
            json.dumps(retirement),
            json.dumps({"summary": summary_text, "total_value": portfolio_data["total_value"]}),
        )
        logger.info(f"[job={job_id}] [OK] COMPLETED successfully")

    except Exception as e:
        logger.exception(f"[job={job_id}] [ERROR] FAILED: {e}")
        await conn.execute(
            "UPDATE jobs SET status = 'failed', error_message = $2 WHERE id = $1",
            uuid.UUID(job_id),
            str(e),
        )
        raise

"""
Alex API Service — FastAPI backend.
Handles all user-facing REST endpoints:
  - User profile management
  - Account & position CRUD
  - AI analysis job triggering
  - Job status polling
"""
import os
import json
import uuid
import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, date

import httpx
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "database"))

from fastapi import FastAPI, Depends, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _jsonb(val):
    """asyncpg returns JSONB columns as raw JSON strings. Parse them."""
    if val is None:
        return None
    if isinstance(val, str):
        return json.loads(val)
    return dict(val)


# ─── Lifespan ────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    from src.client import close_db
    # DB pool is initialised lazily on first request so the container
    # starts listening on the port immediately and passes Cloud Run health checks.
    logger.info("API service started")
    yield
    await close_db()


app = FastAPI(
    title="Alex Financial Advisor API",
    description="REST API for Alex AI Financial Planner",
    version="1.0.0",
    lifespan=lifespan,
)

_env = os.getenv("ENV", "development")
if _env == "production":
    # Allow all Cloud Run origins + any explicitly configured origins
    _cors_origins = os.getenv("CORS_ORIGINS", "").split(",") if os.getenv("CORS_ORIGINS") else []
    _cors_origin_regex = r"https://.*\.run\.app"
else:
    _cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:3001").split(",")
    _cors_origin_regex = None

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_origin_regex=_cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from auth import get_current_user_id


# ─── User endpoints ──────────────────────────────────────────────────────────

@app.get("/api/user")
async def get_or_create_user(
    clerk_user_id: str = Depends(get_current_user_id),
):
    """Get the current user profile, creating one if it doesn't exist."""
    from src.client import get_db

    async with get_db() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM users WHERE clerk_user_id = $1", clerk_user_id
        )
        if not row:
            row = await conn.fetchrow(
                """
                INSERT INTO users (clerk_user_id, display_name)
                VALUES ($1, $2)
                RETURNING *
                """,
                clerk_user_id, "New User",
            )
        return dict(row)


@app.patch("/api/user")
async def update_user(
    body: dict = Body(...),
    clerk_user_id: str = Depends(get_current_user_id),
):
    from src.client import get_db

    allowed = {
        "display_name", "years_until_retirement",
        "target_retirement_income", "asset_class_targets", "region_targets",
    }
    updates = {k: v for k, v in body.items() if k in allowed}
    if not updates:
        raise HTTPException(400, "No valid fields to update")

    set_clauses = []
    values = []
    for i, (k, v) in enumerate(updates.items(), start=1):
        if k in ("asset_class_targets", "region_targets"):
            set_clauses.append(f"{k} = ${i}::jsonb")
            values.append(json.dumps(v))
        else:
            set_clauses.append(f"{k} = ${i}")
            values.append(v)

    values.append(clerk_user_id)
    query = f"UPDATE users SET {', '.join(set_clauses)}, updated_at = NOW() WHERE clerk_user_id = ${len(values)} RETURNING *"

    async with get_db() as conn:
        row = await conn.fetchrow(query, *values)
    return dict(row)


# ─── Account endpoints ────────────────────────────────────────────────────────

@app.get("/api/accounts")
async def list_accounts(clerk_user_id: str = Depends(get_current_user_id)):
    from src.client import get_db

    async with get_db() as conn:
        accounts = await conn.fetch(
            "SELECT * FROM accounts WHERE clerk_user_id = $1 ORDER BY created_at", clerk_user_id
        )
        result = []
        for acct in accounts:
            positions = await conn.fetch(
                """
                SELECT p.*, i.name, i.current_price, i.allocation_asset_class,
                       i.allocation_regions, i.allocation_sectors, i.instrument_type
                FROM positions p
                JOIN instruments i ON p.symbol = i.symbol
                WHERE p.account_id = $1
                ORDER BY p.symbol
                """,
                acct["id"],
            )
            result.append({
                **dict(acct),
                "id": str(acct["id"]),
                "positions": [
                    {
                        **dict(p),
                        "id": str(p["id"]),
                        "account_id": str(p["account_id"]),
                        "quantity": float(p["quantity"]),
                        "current_price": float(p["current_price"] or 0),
                        "value": float(p["quantity"]) * float(p["current_price"] or 0),
                        "allocation_asset_class": _jsonb(p["allocation_asset_class"]) or {},
                        "allocation_regions": _jsonb(p["allocation_regions"]) or {},
                        "allocation_sectors": _jsonb(p["allocation_sectors"]) or {},
                    }
                    for p in positions
                ],
            })
        return result


@app.post("/api/accounts", status_code=201)
async def create_account(
    body: dict = Body(...),
    clerk_user_id: str = Depends(get_current_user_id),
):
    from src.client import get_db

    async with get_db() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO accounts (clerk_user_id, account_name, account_purpose, cash_balance)
            VALUES ($1, $2, $3, $4)
            RETURNING *
            """,
            clerk_user_id,
            body["account_name"],
            body.get("account_purpose"),
            float(body.get("cash_balance", 0)),
        )
    return {**dict(row), "id": str(row["id"]), "positions": []}


@app.patch("/api/accounts/{account_id}")
async def update_account(
    account_id: str,
    body: dict = Body(...),
    clerk_user_id: str = Depends(get_current_user_id),
):
    from src.client import get_db

    async with get_db() as conn:
        row = await conn.fetchrow(
            """
            UPDATE accounts SET
                account_name = COALESCE($3, account_name),
                account_purpose = COALESCE($4, account_purpose),
                cash_balance = COALESCE($5, cash_balance),
                updated_at = NOW()
            WHERE id = $1 AND clerk_user_id = $2
            RETURNING *
            """,
            uuid.UUID(account_id),
            clerk_user_id,
            body.get("account_name"),
            body.get("account_purpose"),
            body.get("cash_balance"),
        )
    if not row:
        raise HTTPException(404, "Account not found")
    return {**dict(row), "id": str(row["id"])}


@app.delete("/api/accounts/{account_id}", status_code=204)
async def delete_account(
    account_id: str,
    clerk_user_id: str = Depends(get_current_user_id),
):
    from src.client import get_db

    async with get_db() as conn:
        result = await conn.execute(
            "DELETE FROM accounts WHERE id = $1 AND clerk_user_id = $2",
            uuid.UUID(account_id), clerk_user_id,
        )
    if result == "DELETE 0":
        raise HTTPException(404, "Account not found")


# ─── Position endpoints ───────────────────────────────────────────────────────

@app.post("/api/positions", status_code=201)
async def upsert_position(
    body: dict = Body(...),
    clerk_user_id: str = Depends(get_current_user_id),
):
    from src.client import get_db

    account_id = uuid.UUID(body["account_id"])
    symbol = body["symbol"].upper()

    async with get_db() as conn:
        acct = await conn.fetchrow(
            "SELECT id FROM accounts WHERE id = $1 AND clerk_user_id = $2",
            account_id, clerk_user_id,
        )
        if not acct:
            raise HTTPException(403, "Account not found or access denied")

        inst = await conn.fetchrow("SELECT symbol FROM instruments WHERE symbol = $1", symbol)
        if not inst:
            await conn.execute(
                "INSERT INTO instruments (symbol, name, instrument_type) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING",
                symbol, symbol, "stock"
            )

        row = await conn.fetchrow(
            """
            INSERT INTO positions (account_id, symbol, quantity, as_of_date)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT (account_id, symbol) DO UPDATE SET
                quantity = $3, as_of_date = $4, updated_at = NOW()
            RETURNING *
            """,
            account_id,
            symbol,
            float(body["quantity"]),
            body.get("as_of_date") or date.today(),
        )
    return {**dict(row), "id": str(row["id"]), "account_id": str(row["account_id"])}


@app.delete("/api/positions/{position_id}", status_code=204)
async def delete_position(
    position_id: str,
    clerk_user_id: str = Depends(get_current_user_id),
):
    from src.client import get_db

    async with get_db() as conn:
        result = await conn.execute(
            """
            DELETE FROM positions
            WHERE id = $1 AND account_id IN (
                SELECT id FROM accounts WHERE clerk_user_id = $2
            )
            """,
            uuid.UUID(position_id), clerk_user_id,
        )
    if result == "DELETE 0":
        raise HTTPException(404, "Position not found")


# ─── Instruments endpoint ─────────────────────────────────────────────────────

@app.get("/api/instruments")
async def list_instruments(_: str = Depends(get_current_user_id)):
    from src.client import get_db

    async with get_db() as conn:
        rows = await conn.fetch("SELECT * FROM instruments ORDER BY symbol")
    return [
        {
            **dict(r),
            "current_price": float(r["current_price"] or 0),
            "allocation_asset_class": _jsonb(r["allocation_asset_class"]) or {},
            "allocation_regions": _jsonb(r["allocation_regions"]) or {},
            "allocation_sectors": _jsonb(r["allocation_sectors"]) or {},
        }
        for r in rows
    ]


# ─── Analysis / Jobs endpoints ────────────────────────────────────────────────

@app.post("/api/analyze", status_code=202)
async def trigger_analysis(clerk_user_id: str = Depends(get_current_user_id)):
    """
    Create a new analysis job and enqueue it to Cloud Tasks.
    Returns the job_id immediately; client polls /api/jobs/{job_id}.
    """
    from src.client import get_db

    async with get_db() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO jobs (clerk_user_id, job_type, status)
            VALUES ($1, 'portfolio_analysis', 'pending')
            RETURNING id
            """,
            clerk_user_id,
        )
        job_id = str(row["id"])

    await _enqueue_analysis(job_id, clerk_user_id)
    return {"job_id": job_id, "status": "pending"}


async def _call_agents_direct(agents_url: str, payload: str, job_id: str) -> None:
    """Call the agents service directly (dev mode). Runs as a background task."""
    logger.info(f"[job={job_id}] Calling agents service at {agents_url}/analyze ...")
    try:
        async with httpx.AsyncClient(timeout=360) as client:
            resp = await client.post(
                f"{agents_url}/analyze",
                content=payload,
                headers={"Content-Type": "application/json"},
            )
        if resp.status_code == 200:
            logger.info(f"[job={job_id}] Agents service responded 200: {resp.text[:200]}")
        else:
            logger.error(f"[job={job_id}] Agents service returned {resp.status_code}: {resp.text[:500]}")
    except Exception as e:
        logger.exception(f"[job={job_id}] Failed to reach agents service at {agents_url}: {e}")
        # Mark job failed in DB so the UI doesn't spin forever
        try:
            from src.client import get_db
            import uuid
            async with get_db() as conn:
                await conn.execute(
                    "UPDATE jobs SET status='failed', error_message=$2 WHERE id=$1",
                    uuid.UUID(job_id), f"Could not reach agents service: {e}",
                )
        except Exception as db_err:
            logger.error(f"[job={job_id}] Also failed to update job status: {db_err}")


async def _enqueue_analysis(job_id: str, clerk_user_id: str) -> None:
    """Dispatch the analysis job — directly in dev, via Cloud Tasks in prod."""
    agents_url = os.environ.get("AGENTS_SERVICE_URL", "http://localhost:8081")
    payload = json.dumps({"job_id": job_id, "clerk_user_id": clerk_user_id})

    if os.environ.get("ENV", "development") == "development":
        logger.info(f"[job={job_id}] Dev mode: dispatching analysis as background task")
        asyncio.create_task(_call_agents_direct(agents_url, payload, job_id))
        return

    # Production: use Cloud Tasks
    project = os.environ.get("GCP_PROJECT_ID", "")
    location = os.environ.get("GCP_REGION", "us-central1")
    queue = os.environ.get("CLOUD_TASKS_QUEUE", "alex-analysis-jobs")
    from google.cloud import tasks_v2
    client = tasks_v2.CloudTasksAsyncClient()
    parent = client.queue_path(project, location, queue)
    task = {
        "http_request": {
            "http_method": tasks_v2.HttpMethod.POST,
            "url": f"{agents_url}/analyze",
            "headers": {"Content-Type": "application/json"},
            "body": payload.encode(),
            "oidc_token": {
                "service_account_email": os.environ.get("TASKS_SA_EMAIL", ""),
            },
        }
    }
    await client.create_task(request={"parent": parent, "task": task})
    logger.info(f"[job={job_id}] Cloud Tasks task created")


@app.get("/api/jobs")
async def list_jobs(clerk_user_id: str = Depends(get_current_user_id)):
    from src.client import get_db

    async with get_db() as conn:
        rows = await conn.fetch(
            """
            SELECT id, clerk_user_id, job_type, status, started_at, completed_at, created_at
            FROM jobs WHERE clerk_user_id = $1 ORDER BY created_at DESC LIMIT 20
            """,
            clerk_user_id,
        )
    return [
        {**dict(r), "id": str(r["id"])}
        for r in rows
    ]


@app.get("/api/jobs/{job_id}")
async def get_job(job_id: str, clerk_user_id: str = Depends(get_current_user_id)):
    from src.client import get_db

    async with get_db() as conn:
        row = await conn.fetchrow(
            "SELECT * FROM jobs WHERE id = $1 AND clerk_user_id = $2",
            uuid.UUID(job_id), clerk_user_id,
        )
    if not row:
        raise HTTPException(404, "Job not found")

    return {
        **dict(row),
        "id": str(row["id"]),
        "report_payload": _jsonb(row["report_payload"]),
        "charts_payload": _jsonb(row["charts_payload"]),
        "retirement_payload": _jsonb(row["retirement_payload"]),
        "summary_payload": _jsonb(row["summary_payload"]),
    }


# ─── Test data endpoint ───────────────────────────────────────────────────────

@app.post("/api/test-data", status_code=201)
async def populate_test_data(clerk_user_id: str = Depends(get_current_user_id)):
    """Populate test portfolio data for the current user."""
    from src.client import get_db
    from datetime import date as dt_date

    async with get_db() as conn:
        await conn.execute(
            "INSERT INTO users (clerk_user_id, display_name) VALUES ($1, $2) ON CONFLICT DO NOTHING",
            clerk_user_id, "Test User",
        )

        accounts_data = [
            ("401(k)", "Employer-sponsored retirement account", 5000.0,
             [("SPY", 50), ("QQQ", 25), ("BND", 100), ("VTI", 40)]),
            ("Roth IRA", "Tax-free retirement savings", 2000.0,
             [("VTI", 60), ("VXUS", 40), ("BND", 20)]),
            ("Taxable", "Brokerage account for long-term investing", 10000.0,
             [("SPY", 30), ("GLD", 20), ("VNQ", 25), ("SCHD", 50)]),
        ]

        for acct_name, purpose, cash, positions in accounts_data:
            acct_id = uuid.uuid4()
            await conn.execute(
                """
                INSERT INTO accounts (id, clerk_user_id, account_name, account_purpose, cash_balance)
                VALUES ($1, $2, $3, $4, $5)
                """,
                acct_id, clerk_user_id, acct_name, purpose, cash,
            )
            for symbol, qty in positions:
                await conn.execute(
                    """
                    INSERT INTO positions (id, account_id, symbol, quantity, as_of_date)
                    VALUES ($1, $2, $3, $4, $5)
                    ON CONFLICT (account_id, symbol) DO UPDATE SET quantity = $4
                    """,
                    uuid.uuid4(), acct_id, symbol, float(qty), dt_date.today(),
                )

    return {"status": "created", "accounts": 3, "message": "Test data populated"}


@app.get("/health")
async def health():
    return {"service": "Alex API", "status": "healthy", "timestamp": datetime.utcnow().isoformat()}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=False,
        log_level="info",
        access_log=True,
    )

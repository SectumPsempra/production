"""
FastAPI server for the Agents service.
Receives analysis jobs from Cloud Tasks and runs the full planner pipeline.
"""
import os
import sys
import logging
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "database"))

from fastapi import FastAPI, HTTPException, Request, Header
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    from src.client import close_db
    # DB pool is initialised lazily on first request so the container
    # starts listening on the port immediately and passes Cloud Run health checks.
    logger.info("Agents service started")
    yield
    await close_db()
    logger.info("Agents service shut down")


app = FastAPI(
    title="Alex Agents Service",
    description="Hosts the 5 financial advisor agents (tagger/reporter/charter/retirement/planner)",
    version="1.0.0",
    lifespan=lifespan,
)


class AnalyzeRequest(BaseModel):
    job_id: str
    clerk_user_id: str


@app.get("/health")
async def health():
    return {
        "service": "Alex Agents",
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.post("/analyze")
async def analyze(request: AnalyzeRequest):
    """
    Cloud Tasks HTTP target. Receives a job and runs the full analysis pipeline.
    Cloud Tasks will retry on non-2xx responses.
    """
    from planner import run_analysis
    from src.client import get_db

    logger.info(f"▶ Analysis request received: job={request.job_id} user={request.clerk_user_id}")
    start = datetime.utcnow()
    try:
        async with get_db() as conn:
            await run_analysis(request.job_id, request.clerk_user_id, conn)
        elapsed = (datetime.utcnow() - start).total_seconds()
        logger.info(f"[OK] Analysis done: job={request.job_id} elapsed={elapsed:.1f}s")
        return {"status": "completed", "job_id": request.job_id, "elapsed_seconds": elapsed}
    except Exception as e:
        elapsed = (datetime.utcnow() - start).total_seconds()
        logger.exception(f"[ERROR] Analysis failed: job={request.job_id} elapsed={elapsed:.1f}s error={e}")
        # Return 200 so Cloud Tasks doesn't retry a logic failure (DB already has error)
        return {"status": "failed", "job_id": request.job_id, "error": str(e)}


@app.post("/tag")
async def tag_instruments(body: dict):
    """Tag a list of instrument symbols. Used for ad-hoc tagging."""
    from tagger import tag_instruments
    symbols = body.get("symbols", [])
    if not symbols:
        raise HTTPException(400, "symbols list required")
    results = await tag_instruments(symbols)
    return {"tagged": results}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "server:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8081")),
        reload=False,
        log_level="info",
        access_log=True,
    )

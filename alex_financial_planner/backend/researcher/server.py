"""
FastAPI server for the Researcher service.
Endpoints:
  GET  /health        — liveness probe
  POST /research      — run research on a specific topic
  POST /research/auto — scheduled auto-research (Cloud Scheduler target)
"""
import os
import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ─── Lifespan ────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Researcher service starting up")
    yield
    logger.info("Researcher service shutting down")


app = FastAPI(
    title="Alex Researcher Service",
    description="Autonomous financial research agent powered by OpenRouter + Playwright",
    version="1.0.0",
    lifespan=lifespan,
)


# ─── Schemas ─────────────────────────────────────────────────────────────────

class ResearchRequest(BaseModel):
    topic: str | None = None


class ResearchResponse(BaseModel):
    status: str
    topic: str | None
    output: str
    timestamp: str


# ─── Endpoints ───────────────────────────────────────────────────────────────

@app.get("/health")
async def health_check():
    return {
        "service": "Alex Researcher",
        "status": "healthy",
        "openrouter_configured": bool(os.getenv("OPENROUTER_API_KEY")),
        "openai_configured": bool(os.getenv("OPENAI_API_KEY")),
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.post("/research", response_model=ResearchResponse)
async def run_research(request: ResearchRequest):
    """Run a research session on the given topic (or auto-select trending topic)."""
    from agent import run_research as _run

    logger.info(f"Research request: topic={request.topic!r}")
    try:
        result = await asyncio.wait_for(_run(request.topic), timeout=120.0)
        return ResearchResponse(
            status=result["status"],
            topic=result["topic"],
            output=result["output"],
            timestamp=datetime.utcnow().isoformat(),
        )
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="Research timed out after 120s")
    except Exception as e:
        logger.exception("Research failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/research/auto")
async def auto_research():
    """
    Called by Cloud Scheduler every 2 hours to automatically generate
    research on trending financial topics.
    """
    from agent import run_research as _run

    auto_topics = [
        "S&P 500 sector rotation and momentum",
        "Federal Reserve interest rate outlook and bond market impact",
        "Technology sector earnings and AI spending trends",
        "Emerging markets performance vs developed markets",
        "Commodities and inflation hedging strategies",
        "Small cap vs large cap performance divergence",
        "International diversification opportunities",
    ]

    import random
    topic = random.choice(auto_topics)
    logger.info(f"Auto-research triggered for topic: {topic!r}")

    try:
        asyncio.create_task(_run(topic))
        return {"status": "scheduled", "topic": topic, "message": "Research started in background"}
    except Exception as e:
        logger.exception("Auto-research trigger failed")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=int(os.getenv("PORT", "8080")), reload=False)

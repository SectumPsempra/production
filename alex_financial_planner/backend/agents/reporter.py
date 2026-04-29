"""
Report Writer agent — generates comprehensive markdown portfolio analysis.
Uses pgvector to retrieve relevant market research context.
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


def _jsonb(val):
    if val is None:
        return {}
    if isinstance(val, str):
        import json as _json
        return _json.loads(val)
    return dict(val)


async def _fetch_research_context(portfolio_summary: str, conn) -> str:
    """Semantic search of knowledge_base for relevant research.
    Skips embedding lookup if the knowledge_base is empty (avoids unnecessary OpenAI calls)."""
    # Check if any research exists before paying for an embedding
    count = await conn.fetchval("SELECT COUNT(*) FROM knowledge_base")
    if not count:
        return "No market research context available yet. The researcher agent will populate this over time."

    openai_key = os.environ.get("OPENAI_API_KEY", "")
    if not openai_key:
        return "No market research context available (OPENAI_API_KEY not set)."

    try:
        from openai import OpenAI
        embed_client = OpenAI(api_key=openai_key)
        response = embed_client.embeddings.create(
            model="text-embedding-3-small",
            input=portfolio_summary[:2000],
        )
        embedding = response.data[0].embedding

        rows = await conn.fetch(
            """
            SELECT content, topic, created_at
            FROM knowledge_base
            ORDER BY embedding <=> $1::vector
            LIMIT 3
            """,
            json.dumps(embedding),
        )

        if not rows:
            return "No market research context available."

        snippets = []
        for row in rows:
            snippets.append(f"### {row['topic']}\n{row['content'][:800]}")
        return "\n\n".join(snippets)

    except Exception as e:
        logger.warning(f"Could not fetch research context (skipping): {e}")
        return "Market research context unavailable."


async def generate_report(portfolio_data: dict, conn) -> str:
    """
    Generate a markdown portfolio analysis report.

    portfolio_data should contain:
    - user: dict (display_name, years_until_retirement, target_retirement_income)
    - accounts: list of account dicts with positions
    - instruments: dict of symbol -> instrument data
    - total_value: float
    """
    from templates import REPORTER_SYSTEM
    model = os.environ.get("OPENROUTER_MODEL", "anthropic/claude-3.5-sonnet")

    # Build a portfolio summary string for context retrieval
    symbols = []
    for acct in portfolio_data.get("accounts", []):
        for pos in acct.get("positions", []):
            symbols.append(pos["symbol"])
    portfolio_summary = f"Portfolio with {len(symbols)} positions: {', '.join(set(symbols))}"

    research_context = await _fetch_research_context(portfolio_summary, conn)

    portfolio_json = json.dumps(portfolio_data, indent=2, default=str)[:6000]

    user_prompt = f"""Analyze this investment portfolio and write a comprehensive report.

## Portfolio Data
{portfolio_json}

## Current Market Research Context
{research_context}

Write the full markdown report now."""

    response = await _client().chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": REPORTER_SYSTEM},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
        max_tokens=2500,
    )

    report = response.choices[0].message.content
    logger.info(f"Report generated: {len(report)} chars")
    return report

"""
Tools available to the Researcher agent:
- store_research: embed content and upsert into pgvector knowledge_base table
- search_knowledge: semantic search for related research
"""
import os
import json
import asyncio
import asyncpg
from openai import OpenAI
from agents import function_tool


def _get_openai_client() -> OpenAI:
    return OpenAI(api_key=os.environ["OPENAI_API_KEY"])


def _get_embedding(text: str) -> list[float]:
    client = _get_openai_client()
    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=text[:8000],
    )
    return response.data[0].embedding


async def _get_db_conn() -> asyncpg.Connection:
    """Get a direct DB connection (researcher runs standalone, not in the shared pool)."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent / "database"))
    from src.client import init_db, get_db
    await init_db()
    return None  # use the context manager below


async def _store_in_db(content: str, topic: str, source_url: str, metadata: dict) -> str:
    """Store a research article with its embedding in the knowledge_base table."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent / "database"))
    from src.client import init_db, get_db

    await init_db()
    embedding = _get_embedding(content)

    async with get_db() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO knowledge_base (content, topic, source_url, embedding, metadata)
            VALUES ($1, $2, $3, $4::vector, $5::jsonb)
            RETURNING id
            """,
            content,
            topic,
            source_url,
            json.dumps(embedding),
            json.dumps(metadata),
        )
    return str(row["id"])


@function_tool
def store_research(content: str, topic: str, source_url: str = "") -> str:
    """
    Store a research article in the knowledge base.
    Generates an embedding and inserts into pgvector.

    Args:
        content: The full research text (markdown or plain)
        topic: Short topic label, e.g. "NVIDIA AI chip market share"
        source_url: Optional URL where the info was sourced

    Returns:
        The UUID of the stored entry
    """
    metadata = {"topic": topic, "source_url": source_url}
    loop = asyncio.new_event_loop()
    try:
        entry_id = loop.run_until_complete(
            _store_in_db(content, topic, source_url, metadata)
        )
        return f"Stored research '{topic}' with id={entry_id}"
    finally:
        loop.close()


@function_tool
def search_knowledge(query: str, limit: int = 5) -> str:
    """
    Search the knowledge base for research relevant to the query.

    Args:
        query: Natural language search query
        limit: Max number of results to return (1-20)

    Returns:
        JSON list of matching research snippets
    """
    embedding = _get_embedding(query)
    limit = max(1, min(20, limit))

    async def _search() -> list[dict]:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent / "database"))
        from src.client import init_db, get_db

        await init_db()
        async with get_db() as conn:
            rows = await conn.fetch(
                """
                SELECT id, content, topic, source_url,
                       1 - (embedding <=> $1::vector) AS similarity
                FROM knowledge_base
                ORDER BY embedding <=> $1::vector
                LIMIT $2
                """,
                json.dumps(embedding),
                limit,
            )
        return [
            {
                "id": str(r["id"]),
                "topic": r["topic"],
                "source_url": r["source_url"],
                "similarity": float(r["similarity"]),
                "snippet": r["content"][:500],
            }
            for r in rows
        ]

    loop = asyncio.new_event_loop()
    try:
        results = loop.run_until_complete(_search())
        return json.dumps(results, indent=2)
    finally:
        loop.close()

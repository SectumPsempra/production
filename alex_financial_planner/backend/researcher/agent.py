"""
Alex Researcher Agent — autonomously browses financial websites and
generates investment research, storing insights in the pgvector knowledge base.

Uses OpenRouter for LLM inference (any model) via the OpenAI Agents SDK.
Uses Playwright MCP server for web browsing.
"""
import os
import asyncio
from agents import Agent, Runner, Model
from agents.models.openai_provider import OpenAIProvider
from agents.mcp import MCPServerStdio
from tools import store_research, search_knowledge


SYSTEM_PROMPT = """You are Alex's Researcher — an autonomous financial research agent.

Your job is to browse financial websites, analyze market trends, and generate
high-quality investment insights that will be stored in our knowledge base.

For each research session:
1. Browse 2-3 reputable financial sources (Yahoo Finance, Reuters, Bloomberg, CNBC, Seeking Alpha)
2. Identify the most actionable investment insights
3. Write a comprehensive research article (500-1000 words) covering:
   - Key market trends and developments
   - Specific investment opportunities or risks
   - Supporting data and statistics
   - Your assessment and recommendation
4. Store the article using the store_research tool

Focus on practical insights that help investors make better portfolio decisions.
Be specific — cite numbers, dates, company names, and concrete trends.
"""


def create_researcher_agent(topic: str | None = None) -> Agent:
    """Build the researcher agent with OpenRouter model + Playwright MCP + custom tools."""
    model_name = os.environ.get("OPENROUTER_MODEL", "anthropic/claude-3.5-sonnet")
    openrouter_key = os.environ["OPENROUTER_API_KEY"]

    provider = OpenAIProvider(
        api_key=openrouter_key,
        base_url="https://openrouter.ai/api/v1",
    )
    model = Model(model=model_name, provider=provider)

    research_topic = topic or "current equity market trends and opportunities"
    instructions = f"{SYSTEM_PROMPT}\n\nFor this session, focus on: {research_topic}"

    return Agent(
        name="AlexResearcher",
        instructions=instructions,
        model=model,
        tools=[store_research, search_knowledge],
    )


async def run_research(topic: str | None = None) -> dict:
    """
    Execute a research session.
    Uses Playwright MCP for web browsing if ENABLE_PLAYWRIGHT=true,
    otherwise runs the agent in text-only mode using its own knowledge.
    """
    agent = create_researcher_agent(topic)
    runner = Runner()

    enable_playwright = os.environ.get("ENABLE_PLAYWRIGHT", "false").lower() == "true"

    if enable_playwright:
        playwright_path = os.environ.get("PLAYWRIGHT_MCP_PATH", "npx")
        playwright_args = ["-y", "@playwright/mcp@latest", "--headless"]
        async with MCPServerStdio(
            name="playwright",
            params={"command": playwright_path, "args": playwright_args},
        ) as mcp_server:
            agent.mcp_servers = [mcp_server]
            result = await runner.run(
                agent,
                input=f"Browse financial news and research: {topic or 'current equity market trends'}",
                max_turns=15,
            )
    else:
        # Text-only mode: agent uses its training knowledge, no live browsing
        result = await runner.run(
            agent,
            input=(
                f"Using your knowledge, write a detailed research article about: "
                f"{topic or 'current equity market trends and portfolio opportunities'}. "
                "Include specific insights, risks, and actionable recommendations. "
                "Then store the article using the store_research tool."
            ),
            max_turns=8,
        )

    return {
        "status": "completed",
        "topic": topic,
        "output": result.final_output,
        "mode": "playwright" if enable_playwright else "text-only",
    }


if __name__ == "__main__":
    import sys
    topic_arg = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else None
    result = asyncio.run(run_research(topic_arg))
    print(result["output"])

FROM python:3.12-slim

RUN apt-get update && apt-get install -y \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

RUN pip install uv

WORKDIR /app

COPY backend/database /app/database
COPY backend/agents /app/agents

WORKDIR /app/agents

RUN uv pip install --system \
    "openai>=1.78.0" \
    "openai-agents>=0.0.15" \
    "fastapi>=0.115.0" \
    "uvicorn[standard]>=0.30.0" \
    "pydantic>=2.7.0" \
    "asyncpg>=0.29.0" \
    "python-dotenv>=1.0.0" \
    "httpx>=0.27.0"

RUN uv pip install --system /app/database

ENV PORT=8081
EXPOSE 8081

CMD ["python", "server.py"]

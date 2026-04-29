FROM python:3.12-slim

RUN apt-get update && apt-get install -y \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

RUN pip install uv

WORKDIR /app

COPY backend/database /app/database
COPY backend/api /app/api

WORKDIR /app/api

RUN uv pip install --system \
    "fastapi>=0.115.0" \
    "uvicorn[standard]>=0.30.0" \
    "pydantic>=2.7.0" \
    "asyncpg>=0.29.0" \
    "httpx>=0.27.0" \
    "PyJWT>=2.8.0" \
    "cryptography>=42.0.0" \
    "google-cloud-tasks>=2.16.0" \
    "python-dotenv>=1.0.0"

RUN uv pip install --system /app/database

ENV PORT=8000
EXPOSE 8000

CMD ["python", "main.py"]

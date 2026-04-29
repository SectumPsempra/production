# Alex — AI Financial Advisor

A multi-agent AI system that analyzes your investment portfolio, projects your retirement, and continuously researches the markets. Built on **GCP** with **OpenRouter** for LLM inference.

## Architecture

```
User Browser
    │
    ▼
Next.js Frontend (Cloud Run)
    │  Clerk JWT
    ▼
FastAPI API Service (Cloud Run)
    │  REST  │  Cloud Tasks HTTP
    │         ▼
    │      Agents Service (Cloud Run)
    │         ├── Financial Planner (Orchestrator)
    │         ├── InstrumentTagger
    │         ├── Report Writer
    │         ├── Chart Maker
    │         └── Retirement Specialist
    │
    ▼
Cloud SQL (PostgreSQL + pgvector)
    ▲
    │  embed + store
Researcher Service (Cloud Run)
    ├── Playwright MCP (web browsing)
    └── Auto-triggered by Cloud Scheduler every 2h
```

**LLM calls:** All via OpenRouter (`anthropic/claude-3.5-sonnet` by default)
**Embeddings:** OpenAI `text-embedding-3-small` (pgvector semantic search)
**Auth:** Clerk JWT

## Repository Layout

```
alex_financial_planner/
├── .env.example               # All required environment variables
├── backend/
│   ├── database/              # DB client, models, schemas, migrations, seed
│   │   ├── migrations/001_schema.sql
│   │   ├── src/               # client.py, models.py, schemas.py
│   │   ├── run_migrations.py
│   │   ├── seed_data.py       # Seeds 22 ETF instruments
│   │   └── reset_db.py
│   ├── researcher/            # Autonomous research agent + FastAPI server
│   │   ├── agent.py           # Playwright MCP + OpenRouter
│   │   ├── tools.py           # store_research, search_knowledge
│   │   └── server.py
│   ├── agents/                # 5 analysis agents + FastAPI server
│   │   ├── tagger.py          # InstrumentTagger
│   │   ├── reporter.py        # Report Writer
│   │   ├── charter.py         # Chart Maker
│   │   ├── retirement.py      # Monte Carlo Retirement Specialist
│   │   ├── planner.py         # Orchestrator
│   │   ├── templates.py       # System prompts
│   │   └── server.py
│   └── api/                   # FastAPI REST API
│       ├── main.py            # All endpoints
│       └── auth.py            # Clerk JWT validation
├── frontend/                  # Next.js SaaS app
│   ├── pages/                 # index, dashboard, accounts, advisor-team, analysis
│   ├── components/            # Layout, Toast, Skeleton
│   └── lib/                   # api.ts, config.ts
└── terraform/
    ├── 1_database/            # Cloud SQL PostgreSQL + pgvector + Secret Manager
    ├── 2_researcher/          # Researcher Cloud Run + Cloud Scheduler
    ├── 3_agents/              # Agents Cloud Run + Cloud Tasks queue
    └── 4_frontend/            # API + Frontend Cloud Run
```

---

## Prerequisites

1. **GCP project** with billing enabled
2. **gcloud CLI** authenticated (`gcloud auth application-default login`)
3. **Terraform** >= 1.5
4. **Node.js** >= 20 and `npm`
5. **Python** >= 3.12 and `uv` (`pip install uv`)
6. **Clerk account** — create an app at https://clerk.com
7. **OpenRouter API key** — https://openrouter.ai/
8. **OpenAI API key** — https://platform.openai.com/ (for embeddings only)
9. **Docker** (for building and pushing images)

---

## Local Development

### 1. Clone and configure

```bash
cd alex_financial_planner
cp .env.example .env
# Fill in all values in .env
```

### 2. Start PostgreSQL locally

```bash
docker run -d \
  --name alex-postgres \
  -e POSTGRES_DB=alex \
  -e POSTGRES_USER=alex \
  -e POSTGRES_PASSWORD=password \
  -p 5432:5432 \
  ankane/pgvector
```

### 3. Run migrations and seed instruments

```bash
cd backend/database
uv venv
source .venv/bin/activate
uv pip install -e .          # installs the database library (src/ layout)
python run_migrations.py
python seed_data.py
# Optional: add test portfolio
python reset_db.py --with-test-data
```

### 4. Start the API service

```bash
cd backend/api
uv venv
source .venv/bin/activate
uv sync                      # installs deps only (package = false in pyproject.toml)
ENV=development python main.py
# Runs on http://localhost:8000
```

### 5. Start the Agents service

```bash
cd backend/agents
uv venv
source .venv/bin/activate
uv sync
ENV=development python server.py
# Runs on http://localhost:8081
```

### 6. Start the Researcher service (optional — for background research)

```bash
cd backend/researcher
uv venv
source .venv/bin/activate
uv sync
ENV=development python server.py
# Runs on http://localhost:8082
```

### 7. Start the Next.js frontend

```bash
cd frontend
npm install
npm run dev
# Runs on http://localhost:3000
```

---

## Production Deployment on GCP

### Step 1: Provision Cloud SQL

```bash
cd terraform/1_database
terraform init
terraform apply -var="project_id=alex-financial-planner"
# Note the outputs: cloud_sql_connection_name, service_account_email, db_password_secret_id
```

### Step 2: Run migrations against Cloud SQL

```bash
# Use Cloud SQL Auth Proxy to connect locally
cloud_sql_proxy alex-financial-planner:us-central1:alex-postgres &
DATABASE_URL=postgresql://alex:PASSWORD@localhost:5432/alex \
  python backend/database/run_migrations.py
python backend/database/seed_data.py
```

### Step 3: Store secrets in Secret Manager

```bash
# Store OpenRouter key
echo -n "sk-or-v1-..." | gcloud secrets create alex-openrouter-api-key --data-file=-

# Store OpenAI key
echo -n "sk-..." | gcloud secrets create alex-openai-api-key --data-file=-

# Store Clerk secret key
echo -n "sk_test_..." | gcloud secrets create alex-clerk-secret-key --data-file=-
```

### Step 4: Build and push Docker images

```bash
PROJECT=alex-financial-planner
REGION=us-central1
REGISTRY=$REGION-docker.pkg.dev/$PROJECT/alex

# Configure Docker for Artifact Registry
gcloud auth configure-docker $REGION-docker.pkg.dev

# Build and push API
docker build -f backend/api/Dockerfile -t $REGISTRY/api:latest .
docker push $REGISTRY/api:latest

# Build and push Agents
docker build -f backend/agents/Dockerfile -t $REGISTRY/agents:latest .
docker push $REGISTRY/agents:latest

# Build and push Researcher
docker build -f backend/researcher/Dockerfile -t $REGISTRY/researcher:latest .
docker push $REGISTRY/researcher:latest

# Build and push Frontend
cd frontend && docker build -t $REGISTRY/frontend:latest .
docker push $REGISTRY/frontend:latest
```

### Step 5: Deploy Researcher + Cloud Scheduler

```bash
cd terraform/2_researcher
terraform init
terraform apply \
  -var="project_id=$PROJECT" \
  -var="cloud_sql_connection_name=$(cd ../1_database && terraform output -raw cloud_sql_connection_name)" \
  -var="service_account_email=$(cd ../1_database && terraform output -raw service_account_email)" \
  -var="db_password_secret_id=$(cd ../1_database && terraform output -raw db_password_secret_id)"
```

### Step 6: Deploy Agents + Cloud Tasks

```bash
cd terraform/3_agents
terraform init
terraform apply \
  -var="project_id=$PROJECT" \
  -var="cloud_sql_connection_name=..." \
  -var="service_account_email=..." \
  -var="db_password_secret_id=..."
```

### Step 7: Deploy API + Frontend

```bash
cd terraform/4_frontend
terraform init
terraform apply \
  -var="project_id=$PROJECT" \
  -var="cloud_sql_connection_name=..." \
  -var="service_account_email=..." \
  -var="db_password_secret_id=..." \
  -var="agents_url=$(cd ../3_agents && terraform output -raw agents_url)" \
  -var="clerk_jwks_url=https://YOUR_APP.clerk.accounts.dev/.well-known/jwks.json" \
  -var="next_public_clerk_publishable_key=pk_live_..."
# Access your app at the frontend_url output
```

---

## Agent Team Overview

| Agent | File | Responsibility |
|---|---|---|
| Financial Planner | `planner.py` | Orchestrates the full analysis pipeline |
| InstrumentTagger | `tagger.py` | Classifies instruments by asset class, region, sector |
| Report Writer | `reporter.py` | Writes markdown portfolio analysis |
| Chart Maker | `charter.py` | Generates Recharts-compatible JSON visualizations |
| Retirement Specialist | `retirement.py` | Monte Carlo retirement projections |
| Researcher | `researcher/agent.py` | Autonomous web research via Playwright MCP |

All agents use **OpenRouter** as the LLM provider. Change `OPENROUTER_MODEL` in `.env` to use any model available on OpenRouter (e.g., `openai/gpt-4o`, `google/gemini-2.0-flash`, `meta-llama/llama-3.1-405b-instruct`).

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/api/user` | Get/create user profile |
| PATCH | `/api/user` | Update retirement goals |
| GET | `/api/accounts` | List accounts with positions |
| POST | `/api/accounts` | Create account |
| PATCH | `/api/accounts/{id}` | Update account |
| DELETE | `/api/accounts/{id}` | Delete account |
| POST | `/api/positions` | Add/update position |
| DELETE | `/api/positions/{id}` | Remove position |
| GET | `/api/instruments` | List all 22 tracked instruments |
| POST | `/api/analyze` | Trigger portfolio analysis (async) |
| GET | `/api/jobs` | List analysis jobs |
| GET | `/api/jobs/{id}` | Get job result |
| POST | `/api/test-data` | Populate sample portfolio |

---

## Notes

- **Not financial advice.** Alex is an AI assistant for informational and educational purposes only.
- The Monte Carlo simulation uses simplified assumptions. Real financial planning should account for taxes, Social Security, and healthcare costs.
- Instrument prices in the seed data are approximate and not real-time. For production, integrate a market data API.

#!/usr/bin/env bash
# ─── Alex Financial Planner — Full GCP Deployment ────────────────────────────
# Run from alex_financial_planner/ root.
# Safe to re-run: all steps are idempotent.
set -euo pipefail

# ─── Load .env ────────────────────────────────────────────────────────────────
if [ ! -f .env ]; then
  echo "[ERROR]  .env not found. Copy .env.example → .env and fill in your values."
  exit 1
fi
set -a; source .env; set +a

PROJECT=${GCP_PROJECT_ID}
REGION=${GCP_REGION:-us-central1}
REGISTRY="${REGION}-docker.pkg.dev/${PROJECT}/alex"

echo ""
echo "════════════════════════════════════════════════════════"
echo "    Deploying Alex to: ${PROJECT} (${REGION})"
echo "════════════════════════════════════════════════════════"
echo ""

# ─── Helper: idempotent secret upsert ────────────────────────────────────────
store_secret() {
  local name=$1 value=$2
  if gcloud secrets describe "$name" --project="$PROJECT" &>/dev/null; then
    printf '%s' "$value" | gcloud secrets versions add "$name" \
      --data-file=- --project="$PROJECT" --quiet
    echo "  ↻ Updated secret: $name"
  else
    printf '%s' "$value" | gcloud secrets create "$name" \
      --data-file=- --project="$PROJECT" --quiet
    echo "  + Created secret: $name"
  fi
}

# ─── Step 1: Enable APIs ──────────────────────────────────────────────────────
echo "▶ [1/8] Enabling GCP APIs..."
gcloud services enable \
  run.googleapis.com \
  sqladmin.googleapis.com \
  secretmanager.googleapis.com \
  artifactregistry.googleapis.com \
  cloudtasks.googleapis.com \
  cloudscheduler.googleapis.com \
  iam.googleapis.com \
  iamcredentials.googleapis.com \
  --project="$PROJECT" --quiet
echo "[OK]  APIs enabled"
echo ""

# ─── Step 2: Terraform — Database (Cloud SQL + Service Account) ───────────────
echo "▶ [2/8] Provisioning Cloud SQL + Service Account..."
cd terraform/1_database
terraform init -input=false -upgrade -reconfigure 2>&1 | tail -3
terraform apply -auto-approve -input=false \
  -var="project_id=${PROJECT}" \
  -var="region=${REGION}"

CONNECTION_NAME=$(terraform output -raw cloud_sql_connection_name)
PUBLIC_IP=$(terraform output -raw cloud_sql_public_ip)
SA_EMAIL=$(terraform output -raw service_account_email)
DB_SECRET_ID=$(terraform output -raw db_password_secret_id)
# Get the generated DB password from Secret Manager
DB_PASS=$(gcloud secrets versions access latest \
  --secret="$DB_SECRET_ID" --project="$PROJECT" 2>/dev/null)
# URL-encode the password so special chars (@, #, %, etc.) don't break the DSN
DB_PASS_ENCODED=$(DB_PASS_RAW="$DB_PASS" python3 -c \
  "import urllib.parse, os; print(urllib.parse.quote(os.environ['DB_PASS_RAW'], safe=''))")
cd ../..
echo "[OK]  Cloud SQL: ${CONNECTION_NAME} (${PUBLIC_IP})"
echo ""

# ─── Step 3: Create Artifact Registry ────────────────────────────────────────
echo "▶ [3/8] Creating Artifact Registry..."
if ! gcloud artifacts repositories describe alex \
  --location="${REGION}" --project="${PROJECT}" &>/dev/null; then
  gcloud artifacts repositories create alex \
    --repository-format=docker \
    --location="${REGION}" \
    --project="${PROJECT}" \
    --description="Alex Financial Planner images" \
    --quiet
  echo "  + Registry created"
else
  echo "  ↻ Registry already exists"
fi
gcloud auth configure-docker "${REGION}-docker.pkg.dev" --quiet
echo "[OK]  Artifact Registry ready: ${REGISTRY}"
echo ""

# ─── Step 4: Store secrets ────────────────────────────────────────────────────
echo "▶ [4/8] Storing API keys in Secret Manager..."
store_secret "alex-openrouter-api-key" "${OPENROUTER_API_KEY}"
store_secret "alex-openai-api-key"     "${OPENAI_API_KEY:-placeholder}"
store_secret "alex-clerk-secret-key"   "${CLERK_SECRET_KEY}"
echo "[OK]  Secrets stored"
echo ""

# ─── Step 5: Run DB migrations via Cloud SQL Auth Proxy ──────────────────────
echo "▶ [5/8] Running DB migrations..."

# Install Cloud SQL Auth Proxy if not present
if ! command -v cloud-sql-proxy &>/dev/null; then
  echo "  Installing Cloud SQL Auth Proxy via Homebrew..."
  brew install cloud-sql-proxy
fi

# Kill any stale proxy already holding port 5433
lsof -ti tcp:5433 | xargs kill -9 2>/dev/null || true
sleep 1

# Start proxy on port 5433 (avoids conflict with local postgres on 5432)
cloud-sql-proxy "${CONNECTION_NAME}" --port=5433 &
PROXY_PID=$!
echo "  Cloud SQL Auth Proxy PID: ${PROXY_PID}"
sleep 5  # Wait for proxy to be ready

MIGRATION_DB_URL="postgresql://alex:${DB_PASS_ENCODED}@127.0.0.1:5433/alex"

cd backend/database
# Use existing venv if present, otherwise create one
if [ ! -d .venv ]; then
  uv venv
fi
source .venv/bin/activate
uv pip install -e . --quiet

DATABASE_URL="${MIGRATION_DB_URL}" python run_migrations.py
DATABASE_URL="${MIGRATION_DB_URL}" python seed_data.py

deactivate
cd ../..

kill "${PROXY_PID}" 2>/dev/null || true
wait "${PROXY_PID}" 2>/dev/null || true
echo "[OK]  Migrations and seed complete"
echo ""

# ─── Step 6: Build & push Docker images ──────────────────────────────────────
echo "▶ [6/8] Building and pushing Docker images..."

# Backend images (built from root so COPY backend/... works)
# --platform linux/amd64 is required when building on Apple Silicon for Cloud Run
echo "  Building API..."
docker build --platform linux/amd64 -f backend/api/Dockerfile \
  -t "${REGISTRY}/api:latest" . --quiet

echo "  Building Agents..."
docker build --platform linux/amd64 -f backend/agents/Dockerfile \
  -t "${REGISTRY}/agents:latest" . --quiet

echo "  Building Researcher..."
docker build --platform linux/amd64 -f backend/researcher/Dockerfile \
  -t "${REGISTRY}/researcher:latest" .

# Frontend: first pass with placeholder API URL
# (We'll rebuild with the real URL after step 7)
echo "  Building Frontend (initial pass)..."
docker build --platform linux/amd64 \
  --build-arg NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY="${NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY}" \
  --build-arg NEXT_PUBLIC_API_URL="${NEXT_PUBLIC_API_URL:-http://localhost:8000}" \
  -f frontend/Dockerfile \
  -t "${REGISTRY}/frontend:latest" \
  frontend/ --quiet

echo "  Pushing all images..."
docker push "${REGISTRY}/api:latest"       --quiet
docker push "${REGISTRY}/agents:latest"    --quiet
docker push "${REGISTRY}/researcher:latest" --quiet
docker push "${REGISTRY}/frontend:latest"  --quiet

echo "[OK]  All images pushed to ${REGISTRY}"
echo ""

# ─── Step 7: Deploy Researcher + Cloud Scheduler ─────────────────────────────
echo "▶ [7/8] Deploying Researcher + Agents + API + Frontend..."

# Researcher
cd terraform/2_researcher
terraform init -input=false -upgrade -reconfigure 2>&1 | tail -3
terraform apply -auto-approve -input=false \
  -var="project_id=${PROJECT}" \
  -var="region=${REGION}" \
  -var="cloud_sql_connection_name=${CONNECTION_NAME}" \
  -var="service_account_email=${SA_EMAIL}" \
  -var="db_password_secret_id=${DB_SECRET_ID}" \
  -var="image_tag=latest"
RESEARCHER_URL=$(terraform output -raw researcher_url)
cd ../..

# Agents
cd terraform/3_agents
terraform init -input=false -upgrade -reconfigure 2>&1 | tail -3
terraform apply -auto-approve -input=false \
  -var="project_id=${PROJECT}" \
  -var="region=${REGION}" \
  -var="cloud_sql_connection_name=${CONNECTION_NAME}" \
  -var="service_account_email=${SA_EMAIL}" \
  -var="db_password_secret_id=${DB_SECRET_ID}" \
  -var="openrouter_model=${OPENROUTER_MODEL:-openai/gpt-4o-mini}" \
  -var="image_tag=latest"
AGENTS_URL=$(terraform output -raw agents_url)
cd ../..

# API + Frontend
cd terraform/4_frontend
terraform init -input=false -upgrade -reconfigure 2>&1 | tail -3
terraform apply -auto-approve -input=false \
  -var="project_id=${PROJECT}" \
  -var="region=${REGION}" \
  -var="cloud_sql_connection_name=${CONNECTION_NAME}" \
  -var="service_account_email=${SA_EMAIL}" \
  -var="db_password_secret_id=${DB_SECRET_ID}" \
  -var="agents_url=${AGENTS_URL}" \
  -var="clerk_jwks_url=${CLERK_JWKS_URL}" \
  -var="next_public_clerk_publishable_key=${NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY}" \
  -var="tasks_sa_email=alex-tasks-invoker@${PROJECT}.iam.gserviceaccount.com" \
  -var="image_tag=latest"
API_URL=$(terraform output -raw api_url)
FRONTEND_URL=$(terraform output -raw frontend_url)
cd ../..

echo "[OK]  All services deployed"
echo ""

# ─── Step 8: Rebuild frontend with real API URL ───────────────────────────────
echo "▶ [8/8] Rebuilding frontend with production API URL: ${API_URL}"
docker build --platform linux/amd64 \
  --build-arg NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY="${NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY}" \
  --build-arg NEXT_PUBLIC_API_URL="${API_URL}" \
  -f frontend/Dockerfile \
  -t "${REGISTRY}/frontend:latest" \
  frontend/ --quiet

docker push "${REGISTRY}/frontend:latest" --quiet

gcloud run services update alex-frontend \
  --image="${REGISTRY}/frontend:latest" \
  --region="${REGION}" \
  --project="${PROJECT}" \
  --quiet

echo "[OK]  Frontend updated with production API URL"
echo ""

# ─── Done ─────────────────────────────────────────────────────────────────────
echo "════════════════════════════════════════════════════════"
echo "  [OK]  Alex is live!"
echo ""
echo "    Frontend:   ${FRONTEND_URL}"
echo "    API:        ${API_URL}"
echo "    Agents:     ${AGENTS_URL}"
echo "    Researcher: ${RESEARCHER_URL}"
echo ""
echo "  Next: Add ${FRONTEND_URL} to Clerk dashboard"
echo "  → Allowed redirect URLs + Allowed origins"
echo "════════════════════════════════════════════════════════"

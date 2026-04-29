#!/bin/bash
set -e

ENVIRONMENT=${1:-dev}
PROJECT_NAME=${2:-twin}

echo "🚀 Deploying ${PROJECT_NAME} to ${ENVIRONMENT} on GCP..."

# Navigate to project root
cd "$(dirname "$0")/.."

# Load .env if present
if [ -f .env ]; then
  export $(grep -v '^#' .env | xargs)
fi

# Resolve GCP config
PROJECT_ID=${GOOGLE_CLOUD_PROJECT:-$(gcloud config get-value project 2>/dev/null)}
REGION=${DEFAULT_GCP_REGION:-us-central1}
IMAGE_TAG=$(git rev-parse --short HEAD 2>/dev/null || echo "latest")

if [ -z "$PROJECT_ID" ]; then
  echo "❌ GCP project not set. Run: gcloud config set project YOUR_PROJECT_ID"
  exit 1
fi

if [ -z "$OPENROUTER_API_KEY" ]; then
  echo "❌ OPENROUTER_API_KEY is not set in .env or environment"
  exit 1
fi

echo "📦 Project: $PROJECT_ID | Region: $REGION | Tag: $IMAGE_TAG"

REPO_BASE="${REGION}-docker.pkg.dev/${PROJECT_ID}/${PROJECT_NAME}-${ENVIRONMENT}-repo"
BACKEND_IMAGE="${REPO_BASE}/backend:${IMAGE_TAG}"
FRONTEND_IMAGE="${REPO_BASE}/frontend:${IMAGE_TAG}"

# ── Step 1: Ensure Terraform state bucket exists ──────────────────────────────
STATE_BUCKET="twin-terraform-state-${PROJECT_ID}"
if ! gsutil ls "gs://${STATE_BUCKET}" &>/dev/null; then
  echo "📦 Creating Terraform state bucket gs://${STATE_BUCKET}..."
  gsutil mb -p "${PROJECT_ID}" -l "${REGION}" "gs://${STATE_BUCKET}"
  gsutil versioning set on "gs://${STATE_BUCKET}"
fi

# ── Step 2: Terraform init and workspace ─────────────────────────────────────
echo "🏗️  Initialising Terraform..."
cd terraform

terraform init -input=false \
  -backend-config="bucket=${STATE_BUCKET}" \
  -backend-config="prefix=${ENVIRONMENT}"

if ! terraform workspace list | grep -q "^[* ]*${ENVIRONMENT}$"; then
  terraform workspace new "${ENVIRONMENT}"
else
  terraform workspace select "${ENVIRONMENT}"
fi

# ── Step 3: Create Artifact Registry first (images must exist before Cloud Run) ──
echo "📦 Provisioning Artifact Registry and GCP APIs..."
terraform apply \
  -target=google_project_service.run \
  -target=google_project_service.artifactregistry \
  -target=google_project_service.storage \
  -target=google_project_service.iam \
  -target=google_artifact_registry_repository.main \
  -var="project_id=${PROJECT_ID}" \
  -var="project_name=${PROJECT_NAME}" \
  -var="environment=${ENVIRONMENT}" \
  -var="region=${REGION}" \
  -var="backend_image=placeholder" \
  -var="frontend_image=placeholder" \
  -var="openrouter_api_key=${OPENROUTER_API_KEY}" \
  -auto-approve

cd ..

# ── Step 4: Build and push backend image ─────────────────────────────────────
echo "🐳 Building and pushing backend image..."
gcloud auth configure-docker "${REGION}-docker.pkg.dev" --quiet
docker build --platform linux/amd64 -t "${BACKEND_IMAGE}" ./backend
docker push "${BACKEND_IMAGE}"

# ── Step 5: Deploy backend Cloud Run service ──────────────────────────────────
echo "🎯 Deploying backend service..."
cd terraform
terraform apply \
  -target=google_service_account.cloud_run \
  -target=google_storage_bucket.memory \
  -target=google_storage_bucket_iam_member.run_memory_access \
  -target=google_cloud_run_v2_service.backend \
  -target=google_cloud_run_v2_service_iam_member.backend_public \
  -var="project_id=${PROJECT_ID}" \
  -var="project_name=${PROJECT_NAME}" \
  -var="environment=${ENVIRONMENT}" \
  -var="region=${REGION}" \
  -var="backend_image=${BACKEND_IMAGE}" \
  -var="frontend_image=placeholder" \
  -var="openrouter_api_key=${OPENROUTER_API_KEY}" \
  -auto-approve

BACKEND_URL=$(terraform output -raw backend_url)
cd ..

# ── Step 6: Build frontend with backend URL ───────────────────────────────────
echo "📝 Building frontend (API URL: ${BACKEND_URL})..."
cd frontend
echo "NEXT_PUBLIC_API_URL=${BACKEND_URL}" > .env.production
npm install
npm run build
cd ..

# ── Step 7: Build and push frontend image ────────────────────────────────────
echo "🐳 Building and pushing frontend image..."
docker build --platform linux/amd64 -t "${FRONTEND_IMAGE}" -f frontend/Dockerfile ./frontend
docker push "${FRONTEND_IMAGE}"

# ── Step 8: Deploy frontend Cloud Run service ─────────────────────────────────
echo "🎯 Deploying frontend service..."
cd terraform
terraform apply \
  -var="project_id=${PROJECT_ID}" \
  -var="project_name=${PROJECT_NAME}" \
  -var="environment=${ENVIRONMENT}" \
  -var="region=${REGION}" \
  -var="backend_image=${BACKEND_IMAGE}" \
  -var="frontend_image=${FRONTEND_IMAGE}" \
  -var="openrouter_api_key=${OPENROUTER_API_KEY}" \
  -auto-approve

FRONTEND_URL=$(terraform output -raw frontend_url)
cd ..

echo ""
echo "✅ Deployment complete!"
echo "🌐 Frontend : ${FRONTEND_URL}"
echo "📡 Backend  : ${BACKEND_URL}"

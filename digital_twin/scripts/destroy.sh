#!/bin/bash
set -e

if [ $# -eq 0 ]; then
  echo "❌ Error: Environment parameter is required"
  echo "Usage: $0 <environment>"
  echo "Example: $0 dev"
  echo "Available environments: dev, test, prod"
  exit 1
fi

ENVIRONMENT=$1
PROJECT_NAME=${2:-twin}

echo "🗑️  Preparing to destroy ${PROJECT_NAME}-${ENVIRONMENT} on GCP..."

cd "$(dirname "$0")/.."

# Load .env if present
if [ -f .env ]; then
  export $(grep -v '^#' .env | xargs)
fi

PROJECT_ID=${GOOGLE_CLOUD_PROJECT:-$(gcloud config get-value project 2>/dev/null)}
REGION=${DEFAULT_GCP_REGION:-us-central1}

if [ -z "$PROJECT_ID" ]; then
  echo "❌ GCP project not set. Run: gcloud config set project YOUR_PROJECT_ID"
  exit 1
fi

STATE_BUCKET="twin-terraform-state-${PROJECT_ID}"

# ── Terraform init ────────────────────────────────────────────────────────────
cd terraform

echo "🔧 Initialising Terraform with GCS backend..."
terraform init -input=false \
  -backend-config="bucket=${STATE_BUCKET}" \
  -backend-config="prefix=${ENVIRONMENT}"

if ! terraform workspace list | grep -q "^[* ]*${ENVIRONMENT}$"; then
  echo "❌ Error: Workspace '${ENVIRONMENT}' does not exist"
  terraform workspace list
  exit 1
fi

terraform workspace select "${ENVIRONMENT}"

# ── Empty GCS memory bucket ───────────────────────────────────────────────────
MEMORY_BUCKET="${PROJECT_NAME}-${ENVIRONMENT}-memory-${PROJECT_ID}"
echo "📦 Emptying GCS memory bucket..."
if gsutil ls "gs://${MEMORY_BUCKET}" &>/dev/null; then
  gsutil -m rm -r "gs://${MEMORY_BUCKET}/**" 2>/dev/null || true
  echo "  Emptied gs://${MEMORY_BUCKET}"
else
  echo "  Bucket not found or already empty"
fi

# ── Create dummy zip if needed (not required for GCP, kept for parity) ────────

# ── Terraform destroy ─────────────────────────────────────────────────────────
echo "🔥 Running terraform destroy..."
terraform destroy \
  -var="project_id=${PROJECT_ID}" \
  -var="project_name=${PROJECT_NAME}" \
  -var="environment=${ENVIRONMENT}" \
  -var="region=${REGION}" \
  -var="backend_image=placeholder" \
  -var="frontend_image=placeholder" \
  -var="openrouter_api_key=placeholder" \
  -auto-approve

cd ..

echo "✅ Infrastructure for ${ENVIRONMENT} has been destroyed!"
echo ""
echo "💡 To remove the workspace:"
echo "   cd terraform && terraform workspace select default && terraform workspace delete ${ENVIRONMENT}"

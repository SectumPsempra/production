# ──────────────────────────────────────────────────────────────────────────────
# ONE-TIME SETUP FILE — GitHub Actions Workload Identity Federation
#
# Run once from the terraform/ directory (default workspace):
#
#   terraform workspace select default
#   terraform init -backend-config="bucket=twin-terraform-state-<PROJECT_ID>" \
#                  -backend-config="prefix=global"
#
#   terraform apply \
#     -target=google_project_service.iam_credentials \
#     -target=google_iam_workload_identity_pool.github \
#     -target=google_iam_workload_identity_pool_provider.github \
#     -target=google_service_account.github_actions \
#     -target=google_project_iam_member.github_actions_roles \
#     -target=google_service_account_iam_member.github_wif_binding \
#     -var="project_id=YOUR_PROJECT_ID" \
#     -var="github_repository=YOUR_GITHUB_USERNAME/digital-twin" \
#     -var="project_name=twin" \
#     -var="environment=global" \
#     -var="backend_image=placeholder" \
#     -var="openrouter_api_key=placeholder"
#
#   terraform output workload_identity_provider   # → GCP_WORKLOAD_IDENTITY_PROVIDER
#   terraform output github_actions_sa_email      # → GCP_SERVICE_ACCOUNT
#
# Add these to GitHub Secrets, then DELETE this file.
# ──────────────────────────────────────────────────────────────────────────────

variable "github_repository" {
  description = "GitHub repository in 'owner/repo' format (no https:// prefix)"
  type        = string
}

resource "google_project_service" "iam_credentials" {
  service            = "iamcredentials.googleapis.com"
  disable_on_destroy = false
}

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "github-pool"
  display_name              = "GitHub Actions Pool"
  description               = "Workload Identity Pool for GitHub Actions CI/CD"

  depends_on = [google_project_service.iam_credentials]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-provider"
  display_name                       = "GitHub Actions Provider"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }

  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }

  # Only allow tokens from your specific repository
  attribute_condition = "assertion.repository == '${var.github_repository}'"
}

resource "google_service_account" "github_actions" {
  account_id   = "github-actions-deploy"
  display_name = "GitHub Actions Deploy Service Account"
}

resource "google_project_iam_member" "github_actions_roles" {
  for_each = toset([
    "roles/run.admin",
    "roles/storage.admin",
    "roles/artifactregistry.admin",
    "roles/iam.serviceAccountUser",
    "roles/iam.serviceAccountTokenCreator",
    "roles/resourcemanager.projectIamAdmin",
  ])

  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.github_actions.email}"
}

resource "google_service_account_iam_member" "github_wif_binding" {
  service_account_id = google_service_account.github_actions.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.github_repository}"
}

output "workload_identity_provider" {
  description = "Value for GCP_WORKLOAD_IDENTITY_PROVIDER GitHub Secret"
  value       = google_iam_workload_identity_pool_provider.github.name
}

output "github_actions_sa_email" {
  description = "Value for GCP_SERVICE_ACCOUNT GitHub Secret"
  value       = google_service_account.github_actions.email
}

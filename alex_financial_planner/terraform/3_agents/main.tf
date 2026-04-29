terraform {
  required_version = ">= 1.5"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

locals {
  agents_image = "${var.region}-docker.pkg.dev/${var.project_id}/alex/agents:${var.image_tag}"
}

# ─── Enable Cloud Tasks ───────────────────────────────────────────────────────

resource "google_project_service" "tasks" {
  service            = "cloudtasks.googleapis.com"
  disable_on_destroy = false
}

# ─── Service Account for Cloud Tasks → Agents invocation ─────────────────────

resource "google_service_account" "tasks_invoker" {
  account_id   = "alex-tasks-invoker"
  display_name = "Alex Cloud Tasks Invoker"
}

# ─── Agents Cloud Run Service ─────────────────────────────────────────────────

resource "google_cloud_run_v2_service" "agents" {
  name     = "alex-agents"
  location = var.region

  template {
    service_account = var.service_account_email

    scaling {
      min_instance_count = 0
      max_instance_count = 5
    }

    timeout = "300s"

    containers {
      image = local.agents_image

      resources {
        limits = {
          cpu    = "2"
          memory = "2Gi"
        }
      }

      env {
        name  = "ENV"
        value = "production"
      }
      env {
        name  = "DB_NAME"
        value = var.db_name
      }
      env {
        name  = "DB_USER"
        value = var.db_user
      }
      env {
        name  = "CLOUD_SQL_CONNECTION_NAME"
        value = var.cloud_sql_connection_name
      }
      env {
        name  = "CLOUD_SQL_SOCKET_DIR"
        value = "/cloudsql"
      }
      env {
        name  = "OPENROUTER_MODEL"
        value = var.openrouter_model
      }
      env {
        name = "DB_PASSWORD"
        value_source {
          secret_key_ref {
            secret  = var.db_password_secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "OPENROUTER_API_KEY"
        value_source {
          secret_key_ref {
            secret  = var.openrouter_api_key_secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "OPENAI_API_KEY"
        value_source {
          secret_key_ref {
            secret  = var.openai_api_key_secret_id
            version = "latest"
          }
        }
      }

      volume_mounts {
        name       = "cloudsql"
        mount_path = "/cloudsql"
      }
    }

    volumes {
      name = "cloudsql"
      cloud_sql_instance {
        instances = [var.cloud_sql_connection_name]
      }
    }
  }
}

# ─── Cloud Tasks invoker can call Agents ─────────────────────────────────────

resource "google_cloud_run_v2_service_iam_member" "tasks_invoker_agents" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.agents.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.tasks_invoker.email}"
}

# ─── Cloud Tasks Queue ───────────────────────────────────────────────────────

resource "google_cloud_tasks_queue" "alex_analysis" {
  name     = "alex-analysis-jobs"
  location = var.region

  depends_on = [google_project_service.tasks]

  rate_limits {
    max_concurrent_dispatches = 5
    max_dispatches_per_second = 1
  }

  retry_config {
    max_attempts  = 3
    min_backoff   = "30s"
    max_backoff   = "300s"
    max_doublings = 3
  }

  stackdriver_logging_config {
    sampling_ratio = 0.9
  }
}

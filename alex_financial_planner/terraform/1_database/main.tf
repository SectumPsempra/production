terraform {
  required_version = ">= 1.5"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# ─── Random password ─────────────────────────────────────────────────────────

resource "random_password" "db_password" {
  length  = 32
  special = false   # special chars break URL-based DSN parsing
}

# ─── Secret Manager: store DB password ───────────────────────────────────────

resource "google_secret_manager_secret" "db_password" {
  secret_id = "alex-db-password"
  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_version" "db_password" {
  secret      = google_secret_manager_secret.db_password.id
  secret_data = random_password.db_password.result
}

# ─── Enable required APIs ─────────────────────────────────────────────────────

resource "google_project_service" "sqladmin" {
  service            = "sqladmin.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "secretmanager" {
  service            = "secretmanager.googleapis.com"
  disable_on_destroy = false
}

# ─── Cloud SQL PostgreSQL instance ────────────────────────────────────────────

resource "google_sql_database_instance" "alex" {
  name             = "alex-postgres"
  database_version = "POSTGRES_15"
  region           = var.region

  depends_on = [google_project_service.sqladmin]

  settings {
    tier = var.db_instance_tier

    backup_configuration {
      enabled = true
    }

    ip_configuration {
      # Allow Cloud Run services to connect via private IP
      # For simplicity in dev, we also allow all IPs (restrict for production)
      ipv4_enabled    = true
      ssl_mode        = "ALLOW_UNENCRYPTED_AND_ENCRYPTED"

      authorized_networks {
        name  = "allow-all-dev"
        value = "0.0.0.0/0"
      }
    }
  }

  deletion_protection = false
}

resource "google_sql_database" "alex" {
  name     = var.db_name
  instance = google_sql_database_instance.alex.name
}

resource "google_sql_user" "alex" {
  name     = var.db_user
  instance = google_sql_database_instance.alex.name
  password = random_password.db_password.result
}

# ─── Service account for Cloud Run → Cloud SQL ───────────────────────────────

resource "google_service_account" "alex_app" {
  account_id   = "alex-app"
  display_name = "Alex Application Service Account"
}

resource "google_project_iam_member" "alex_app_sql_client" {
  project = var.project_id
  role    = "roles/cloudsql.client"
  member  = "serviceAccount:${google_service_account.alex_app.email}"
}

resource "google_project_iam_member" "alex_app_secret_accessor" {
  project = var.project_id
  role    = "roles/secretmanager.secretAccessor"
  member  = "serviceAccount:${google_service_account.alex_app.email}"
}

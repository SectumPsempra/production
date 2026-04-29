output "cloud_sql_connection_name" {
  description = "Cloud SQL connection name for Auth Proxy"
  value       = google_sql_database_instance.alex.connection_name
}

output "cloud_sql_public_ip" {
  description = "Cloud SQL public IP address"
  value       = google_sql_database_instance.alex.public_ip_address
}

output "database_url" {
  description = "DATABASE_URL for local connections"
  value       = "postgresql://${var.db_user}:${random_password.db_password.result}@${google_sql_database_instance.alex.public_ip_address}:5432/${var.db_name}"
  sensitive   = true
}

output "db_password_secret_id" {
  description = "Secret Manager secret ID for the DB password"
  value       = google_secret_manager_secret.db_password.secret_id
}

output "service_account_email" {
  description = "Service account email for Cloud Run services"
  value       = google_service_account.alex_app.email
}

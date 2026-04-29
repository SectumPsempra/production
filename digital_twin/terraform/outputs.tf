output "backend_url" {
  description = "URL of the backend Cloud Run service"
  value       = google_cloud_run_v2_service.backend.uri
}

output "frontend_url" {
  description = "URL of the frontend Cloud Run service"
  value       = google_cloud_run_v2_service.frontend.uri
}

output "memory_bucket" {
  description = "Name of the GCS bucket for conversation memory"
  value       = google_storage_bucket.memory.name
}

output "artifact_registry_url" {
  description = "Artifact Registry repository base URL for Docker images"
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.main.repository_id}"
}

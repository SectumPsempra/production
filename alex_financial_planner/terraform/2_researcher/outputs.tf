output "researcher_url" {
  description = "Researcher Cloud Run service URL"
  value       = google_cloud_run_v2_service.researcher.uri
}

output "artifact_registry_url" {
  description = "Artifact Registry repository URL"
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/alex"
}

output "api_url" {
  description = "Alex API service URL"
  value       = google_cloud_run_v2_service.api.uri
}

output "frontend_url" {
  description = "Alex Frontend URL — share this with users"
  value       = google_cloud_run_v2_service.frontend.uri
}

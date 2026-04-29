output "agents_url" {
  value = google_cloud_run_v2_service.agents.uri
}

output "cloud_tasks_queue_name" {
  value = google_cloud_tasks_queue.alex_analysis.name
}

output "tasks_invoker_sa_email" {
  value = google_service_account.tasks_invoker.email
}

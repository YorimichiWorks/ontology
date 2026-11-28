output "url" {
  description = "サービスの URL"
  value       = google_cloud_run_v2_service.this.uri
}

output "name" {
  description = "サービス名"
  value       = google_cloud_run_v2_service.this.name
}

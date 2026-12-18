output "url" {
  description = "Webhook の URL"
  value       = google_cloud_run_v2_service.webhook.uri
}

output "runtime_service_account_email" {
  description = "Agent Runtime のサービスアカウント。backend が MCP の読み取りを許可する"
  value       = google_service_account.runtime.email
}

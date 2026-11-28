output "service_account_email" {
  description = "デプロイ用サービスアカウント"
  value       = google_service_account.deploy.email
}

output "workload_identity_provider" {
  description = "Workload Identity プロバイダ名"
  value       = google_iam_workload_identity_pool_provider.github.name
}

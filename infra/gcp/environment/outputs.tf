output "backend_url" {
  description = "backend の URL"
  value       = local.backend_url
}

output "frontend_url" {
  description = "frontend の URL。OAuth クライアントの承認済みの JavaScript 生成元と、GitHub の Variables に設定する"
  value       = local.frontend_url
}

output "artifact_registry_repository" {
  description = "イメージの push 先"
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.app.repository_id}"
}

output "deploy_service_account" {
  description = "GitHub の Variables に設定する値"
  value       = module.deploy.service_account_email
}

output "workload_identity_provider" {
  description = "GitHub の Variables に設定する値"
  value       = module.deploy.workload_identity_provider
}

output "backup_bucket" {
  description = "GitHub の Variables に設定する値"
  value       = module.backup.bucket_name
}

output "backup_service_account" {
  description = "GitHub の Variables に設定する値"
  value       = module.backup.backup_service_account
}

output "restore_service_account" {
  description = "GitHub の Variables に設定する値"
  value       = module.backup.restore_service_account
}

output "document_ai_archive_bucket" {
  description = "Document AI の JSON の保存先バケット"
  value       = module.document_ai.archive_bucket_name
}

output "agent_url" {
  description = "agent の URL。LINE の Webhook URL に使う"
  value       = module.agent.url
}
